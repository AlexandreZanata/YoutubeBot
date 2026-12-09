"""Command line: ``python3 -m procedural_animation <command>``.

validate | compile | render | frame | preview | plan | schema | catalog | library | benchmark
"""

from __future__ import annotations

import argparse
from io import BytesIO
import json
import subprocess
import sys
from pathlib import Path

from . import SCHEMA_VERSION, __version__, styles
from .contracts import animation as action_catalog
from .contracts.storyboard import json_schema
from .contracts.validation import StoryboardError, validate_storyboard
from .core.timeline import number_segments


def _load_json(path: str) -> object:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _segments(path: str | None) -> list[dict] | None:
    if not path:
        return None
    data = _load_json(path)
    raw = data["segments"] if isinstance(data, dict) else data
    return number_segments(raw) if raw and any("id" not in s for s in raw) else raw


def _audio_duration(args) -> float | None:
    if getattr(args, "audio_duration", None):
        return args.audio_duration
    if getattr(args, "audio", None):
        from .renderers import ffmpeg_encoder as enc
        duration = enc.audio_duration(Path(args.audio))
        if duration <= 0:
            raise SystemExit(f"cannot determine the duration of {args.audio}")
        return duration
    return None


def _compile(args):
    from .director.compiler import compile_storyboard
    return compile_storyboard(_load_json(args.storyboard), segments=_segments(args.transcript),
                              audio_duration=_audio_duration(args))


def cmd_validate(args) -> int:
    board, report = validate_storyboard(_load_json(args.storyboard), segments=_segments(args.transcript),
                                        audio_duration=_audio_duration(args))
    print(report.format())
    return 0 if board is not None else 1


def cmd_compile(args) -> int:
    timeline = _compile(args)
    Path(args.output).write_text(timeline.to_json(), encoding="utf-8")
    print(f"compiled {len(timeline.scenes)} scenes, {timeline.duration:.2f}s -> {args.output}")
    return 0


def cmd_render(args) -> int:
    from .pipeline import RenderOptions, render_timeline
    timeline = _compile(args)
    output = Path(args.output)
    run_dir = Path(args.run_dir) if args.run_dir else output.parent / f"{output.stem}.run"
    opts = RenderOptions(width=args.width, height=args.height, fps=args.fps, internal_fps=args.internal_fps,
                         encoder=args.encoder, workers=args.workers, chunk_seconds=args.chunk_seconds,
                         adaptive=not args.no_adaptive,
                         audio=Path(args.audio) if args.audio else None, audio_volume=args.audio_volume,
                         subtitles=Path(args.subtitles) if args.subtitles else None,
                         cache_dir=Path(args.cache_dir) if args.cache_dir else None, resume=not args.no_resume)

    def progress(done: int, total: int) -> None:
        print(f"\r[render] {done}/{total} frames", end="", file=sys.stderr, flush=True)

    result = render_timeline(timeline, output, opts, run_dir=run_dir, progress=progress)
    print(file=sys.stderr)
    t = result.timings
    print(f"{output}  {result.duration:.2f}s  {result.frames} frames  encoder={result.encoder}  "
          f"chunks={result.rendered_chunks} rendered/{result.cached_chunks} cached  total={t['total_s']:.1f}s")
    return 0


def _frame_image(renderer, t: float):
    from PIL import Image
    # frombytes copies; frombuffer can alias a temporary buffer and returned swapped channels in tests
    return Image.frombytes("RGBA", (renderer.width, renderer.height), bytes(renderer.render_frame(t)),
                           "raw", "BGRA").convert("RGB")


def cmd_frame(args) -> int:
    from .renderers.base import create_renderer
    timeline = _compile(args)
    renderer = create_renderer(timeline, args.width, args.height)
    _frame_image(renderer, args.time).save(args.output)
    print(f"frame at {args.time:.2f}s -> {args.output}")
    return 0


def _preview_subtitles(tile, ass_path: Path, t: float, width: int, height: int):
    from PIL import Image
    from .renderers import ffmpeg_encoder as enc

    escaped = enc.escape_subtitle_path(ass_path)
    filters = f"setpts=PTS+{t:.6f}/TB,subtitles=filename='{escaped}',setpts=PTS-STARTPTS"
    command = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgba",
               "-s", f"{width}x{height}", "-framerate", "30", "-i", "pipe:0", "-vf", filters,
               "-frames:v", "1", "-f", "image2pipe", "-vcodec", "png", "pipe:1"]
    result = subprocess.run(command, input=tile.convert("RGBA").tobytes(), capture_output=True, check=True)
    return Image.open(BytesIO(result.stdout)).convert("RGB")


def _preview_safe_areas(tile, layout):
    from PIL import ImageDraw

    draw = ImageDraw.Draw(tile)
    for area, label, color in ((layout.area, "ACTION AREA", (85, 220, 210)),
                               (layout.subtitle_area, "SUBTITLE AREA", (235, 180, 80))):
        x0, y0, x1, y1 = area
        box = (round(x0 * tile.width), round(y0 * tile.height), round(x1 * tile.width), round(y1 * tile.height))
        draw.rectangle(box, outline=color, width=max(2, tile.width // 270))
        draw.text((box[0] + 6, box[1] + 6), label, fill=color)
    return tile


def cmd_preview(args) -> int:
    from PIL import Image
    from .renderers.base import create_renderer
    timeline = _compile(args)
    renderer = create_renderer(timeline, args.width, args.height)
    count = args.count
    times = [timeline.duration * (i + 0.5) / count for i in range(count)]
    tiles = []
    for t in times:
        tile = _frame_image(renderer, t)
        if args.subtitles:
            tile = _preview_subtitles(tile, Path(args.subtitles), t, args.width, args.height)
        if args.safe_area:
            tile = _preview_safe_areas(tile, renderer.layout)
        tiles.append(tile)
    w, h = int(args.width * args.scale), int(args.height * args.scale)
    cols = min(args.columns, count)
    rows = (count + cols - 1) // cols
    sheet = Image.new("RGB", (w * cols, h * rows), "white")
    for i, tile in enumerate(tiles):
        sheet.paste(tile.resize((w, h), Image.LANCZOS), ((i % cols) * w, (i // cols) * h))
    sheet.save(args.output)
    print(f"contact sheet of {count} frames -> {args.output}")
    return 0


def cmd_plan(args) -> int:
    from .library.composer import SACRED_LOOKS, plan_sacred
    from .director.planner import DeterministicPlanner
    segments = _segments(args.transcript)
    if not segments:
        raise SystemExit("plan needs --transcript (narration segments with timestamps)")
    if args.style in SACRED_LOOKS:
        if args.language != "en":
            raise ValueError("sacred composition uses English narration")
        storyboard = plan_sacred(args.title, segments, args.style, args.seed)
    else:
        storyboard = DeterministicPlanner(style=args.style, seed=args.seed, language=args.language,
                                          portrait=args.aspect == "portrait").plan(args.title, segments)
    Path(args.output).write_text(json.dumps(storyboard, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"planned {len(storyboard['scenes'])} scenes -> {args.output}")
    return 0


def cmd_schema(args) -> int:
    print(json.dumps(json_schema(), indent=2))
    return 0


def cmd_catalog(args) -> int:
    from .assets.registry import catalog as asset_catalog
    from .library.catalog import load_index

    library = load_index()
    print(json.dumps({"schema_version": SCHEMA_VERSION, "styles": styles.available(), "actions": action_catalog.catalog(),
                      "emotions": list(action_catalog.EMOTIONS), "camera": list(action_catalog.CAMERA_TYPES),
                      "easings": list(action_catalog.EASING_NAMES), "transitions": list(action_catalog.TRANSITION_TYPES),
                      "sacred_library": {kind: list(library[kind]) for kind in ("looks", "components", "recipes", "presets")},
                      **asset_catalog()}, indent=2))
    return 0


def cmd_library(args) -> int:
    from .library import catalog

    action = args.library_action
    if action == "list":
        index = catalog.load_index()
        for kind in ("looks", "components", "presets", "recipes"):
            print(f"{kind} ({len(index[kind])})  " + ", ".join(index[kind]))
    elif action == "search":
        for kind, name, description in catalog.search(args.query):
            print(f"{name} ({kind}): {description}")
    elif action == "show":
        print(json.dumps(catalog.describe(args.id), indent=2, ensure_ascii=False))
    elif action == "index":
        catalog.write_index()
        print(catalog.INDEX_PATH)
    elif action == "gallery":
        for path in catalog.generate_gallery(Path(args.output)):
            print(path)
    elif action == "validate":
        index = catalog.validate_index()
        print(f"Checked {len(index['components'])} components and {len(index['recipes'])} scene recipes")
        if args.storyboard:
            return cmd_validate(args)
    return 0


def cmd_benchmark(args) -> int:
    from .benchmarks.run import main as run_benchmarks
    if args.encode_only:
        from .benchmarks.run import encode_ceiling
        return encode_ceiling(args.output)
    return run_benchmarks(args.output, quick=args.quick, workers=args.workers)


def _timeline_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--storyboard", required=True)
    p.add_argument("--transcript", help="JSON with narration segments {start,end,text}; ids become seg_001...")
    p.add_argument("--audio", help="narration audio; its length fits the timeline")
    p.add_argument("--audio-duration", type=float, help="narration seconds when no audio file is given")


def _frame_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--width", type=int, default=1080)
    p.add_argument("--height", type=int, default=1920)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="procedural_animation", description="Procedural storyboard animation renderer")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__} (schema {SCHEMA_VERSION})")
    sub = p.add_subparsers(dest="command", required=True)

    v = sub.add_parser("validate", help="validate a storyboard without rendering")
    _timeline_args(v)
    v.set_defaults(func=cmd_validate)

    c = sub.add_parser("compile", help="compile a storyboard to the absolute-time timeline JSON")
    _timeline_args(c)
    c.add_argument("--output", required=True)
    c.set_defaults(func=cmd_compile)

    r = sub.add_parser("render", help="render a storyboard to MP4")
    _timeline_args(r)
    _frame_args(r)
    r.add_argument("--output", required=True)
    r.add_argument("--fps", type=int, default=30)
    r.add_argument("--internal-fps", type=int, default=15, choices=(10, 12, 15, 20, 24, 30))
    r.add_argument("--encoder", default="auto", choices=("auto", "nvenc", "libx264"))
    r.add_argument("--workers", type=int)
    r.add_argument("--chunk-seconds", type=float, default=12.0)
    r.add_argument("--no-adaptive", action="store_true", help="render every frame at the internal rate for speed")
    r.add_argument("--audio-volume", type=float, default=1.0)
    r.add_argument("--subtitles", help="ASS file burned in (use the YoutubeBot subtitle generator)")
    r.add_argument("--run-dir")
    r.add_argument("--cache-dir")
    r.add_argument("--no-resume", action="store_true", help="ignore cached chunks")
    r.set_defaults(func=cmd_render)

    f = sub.add_parser("frame", help="render one frame to PNG without rendering any other")
    _timeline_args(f)
    _frame_args(f)
    f.add_argument("--time", type=float, required=True)
    f.add_argument("--output", required=True)
    f.set_defaults(func=cmd_frame)

    pv = sub.add_parser("preview", help="contact sheet of evenly spaced frames")
    _timeline_args(pv)
    _frame_args(pv)
    pv.add_argument("--output", required=True)
    pv.add_argument("--subtitles", help="ASS file burned into every preview tile")
    pv.add_argument("--safe-area", action="store_true", help="draw action and subtitle safe areas")
    pv.add_argument("--count", type=int, default=8)
    pv.add_argument("--columns", type=int, default=4)
    pv.add_argument("--scale", type=float, default=0.3)
    pv.set_defaults(func=cmd_preview)

    pl = sub.add_parser("plan", help="deterministic planner: narration segments -> storyboard JSON")
    pl.add_argument("--transcript", required=True)
    pl.add_argument("--output", required=True)
    pl.add_argument("--title", default="Untitled")
    pl.add_argument("--style", default="minimalist_ink", choices=styles.available())
    pl.add_argument("--seed", type=int, default=1)
    pl.add_argument("--language", default="en", choices=("en", "pt"))
    pl.add_argument("--aspect", default="portrait", choices=("portrait", "landscape"))
    pl.set_defaults(func=cmd_plan)

    sub.add_parser("schema", help="print the storyboard JSON Schema").set_defaults(func=cmd_schema)
    sub.add_parser("catalog", help="print actions, assets, styles and camera moves").set_defaults(func=cmd_catalog)

    library = sub.add_parser("library", help="browse and validate the sacred component library")
    library.set_defaults(func=cmd_library)
    ls = library.add_subparsers(dest="library_action", required=True)
    ls.add_parser("list", help="list components, recipes, presets and looks")
    ls.add_parser("search", help="search names and tags in English or Portuguese").add_argument("query")
    ls.add_parser("show", help="show an example and valid parameters").add_argument("id")
    ls.add_parser("index", help="regenerate the library catalog")
    gallery = ls.add_parser("gallery", help="render thumbnails and contact sheets for all looks")
    gallery.add_argument("--output", default=".local/procedural-animation/sacred-library")
    validate = ls.add_parser("validate", help="check the index, recipes and an optional storyboard")
    validate.add_argument("--storyboard")
    validate.add_argument("--transcript")
    validate.add_argument("--audio")
    validate.add_argument("--audio-duration", type=float)

    b = sub.add_parser("benchmark", help="run the rendering benchmarks")
    b.add_argument("--output", default="benchmark_results.json")
    b.add_argument("--quick", action="store_true", help="skip the 10 and 30 minute videos")
    b.add_argument("--encode-only", action="store_true", help="measure encoder throughput without drawing")
    b.add_argument("--workers", type=int)
    b.set_defaults(func=cmd_benchmark)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except StoryboardError as exc:
        print(exc, file=sys.stderr)
        return 2
    except (KeyError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
