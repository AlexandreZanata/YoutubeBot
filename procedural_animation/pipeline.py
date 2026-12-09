"""Chunked, cached, resumable rendering of a compiled timeline to MP4.

The timeline is split into frame-aligned chunks (at scene boundaries, at most ``chunk_seconds`` long).
Each chunk is rendered by a worker process straight into its own FFmpeg process (no PNG files),
named by a content hash, so an interrupted run resumes by skipping chunks that already exist and an
unchanged scene is never rendered again. Chunks are stream-copied together and the narration muxed in.
"""

from __future__ import annotations

import hashlib
import json
import math
import multiprocessing
import os
import time
import traceback
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable

from . import RENDERER_VERSION, SCHEMA_VERSION, styles
from .core.timeline import CompiledTimeline
from .renderers import ffmpeg_encoder as enc

INTERNAL_FPS = (10, 12, 15, 20, 24, 30)


class RenderError(RuntimeError):
    def __init__(self, message: str, failed: list[dict] | None = None):
        super().__init__(message)
        self.failed = failed or []


@dataclass
class RenderOptions:
    width: int = 1080
    height: int = 1920
    fps: int = 30
    internal_fps: int = 15
    adaptive: bool = True
    encoder: str = "auto"
    workers: int | None = None
    chunk_seconds: float = 12.0
    min_chunk_seconds: float = 6.0
    audio: Path | None = None
    audio_volume: float = 1.0
    subtitles: Path | None = None
    cache_dir: Path | None = None
    resume: bool = True

    def validate(self) -> None:
        if self.internal_fps not in INTERNAL_FPS:
            raise ValueError(f"internal_fps must be one of {INTERNAL_FPS}")
        if self.fps not in (24, 25, 30, 60) or self.internal_fps > self.fps:
            raise ValueError("fps must be 24, 25, 30 or 60 and not below internal_fps")
        if self.chunk_seconds < 1.0:
            raise ValueError("chunk_seconds must be at least 1")
        if self.min_chunk_seconds < 1.0:
            raise ValueError("min_chunk_seconds must be at least 1")


@dataclass
class ChunkSpec:
    index: int
    start: int      # first output frame
    end: int        # one past the last output frame
    key: str
    path: str


@dataclass
class RenderResult:
    output: Path
    duration: float
    frames: int
    encoder: str
    chunks: list[dict] = field(default_factory=list)
    timings: dict = field(default_factory=dict)
    cached_chunks: int = 0
    rendered_chunks: int = 0
    manifest: Path | None = None


def default_workers() -> int:
    env = os.environ.get("PROCEDURAL_WORKERS")
    if env and env.isdigit():
        return max(1, int(env))
    return max(1, min(4, (os.cpu_count() or 2) // 2))


# --------------------------------------------------------------------------- planning

def output_frames(duration: float, fps: int) -> int:
    return max(1, math.ceil(duration * fps - 1e-6))


def plan_chunks(timeline: CompiledTimeline, fps: int, internal_fps: int, chunk_seconds: float,
                min_chunk_seconds: float = 6.0) -> list[tuple[int, int]]:
    """Frame-aligned ranges, merging short scene chunks without exceeding the maximum size."""
    total = output_frames(timeline.duration, fps)
    align = enc.alignment(fps, internal_fps)
    cuts = {0}
    for scene in timeline.scenes[1:]:
        cuts.add(int(round(scene.t0 * fps)) // align * align)
    cuts = sorted(c for c in cuts if 0 <= c < total)
    cuts.append(total)
    max_frames = max(align, int(chunk_seconds * fps) // align * align)
    min_frames = min(max_frames, max(align, int(min_chunk_seconds * fps) // align * align))
    atomic: list[tuple[int, int]] = []
    for a, b in zip(cuts, cuts[1:]):
        length = b - a
        parts = max(1, math.ceil(length / max_frames))
        step = max(align, math.ceil(length / parts / align) * align)
        pos = a
        while pos < b:
            atomic.append((pos, min(b, pos + step)))
            pos += step
    ranges: list[tuple[int, int]] = []
    index = 0
    while index < len(atomic):
        a, b = atomic[index]
        if b - a >= min_frames or index + 1 >= len(atomic):
            ranges.append((a, b))
            index += 1
            continue
        next_a, next_b = atomic[index + 1]
        if next_b - a <= max_frames:
            ranges.append((a, next_b))
            index += 2
        elif ranges and b - ranges[-1][0] <= max_frames:
            ranges[-1] = (ranges[-1][0], b)
            index += 1
        else:
            ranges.append((a, b))
            index += 1
    return ranges


def _sha(*parts: str) -> str:
    h = hashlib.sha256()
    for p in parts:
        h.update(p.encode())
        h.update(b"\0")
    return h.hexdigest()


def file_hash(path: Path | None) -> str:
    if path is None or not Path(path).is_file():
        return ""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()[:20]


def chunk_key(timeline: CompiledTimeline, opts: RenderOptions, encoder: str, a: int, b: int) -> str:
    """Hash of everything that influences the pixels of frames ``[a, b)``."""
    lo, hi = a / opts.fps - 1.5, b / opts.fps + 1.5
    scenes = [s.fingerprint for s in timeline.scenes if s.t1 > lo and s.t0 < hi]
    style = styles.load_compiled(timeline.style, timeline.meta).model_dump_json()
    subs = ""
    if opts.subtitles is not None:
        events = enc.ass_window_events(opts.subtitles, a / opts.fps, b / opts.fps)
        header = Path(opts.subtitles).read_text(encoding="utf-8", errors="replace").split("[Events]")[0]
        subs = _sha(header, *events)
    return _sha(RENDERER_VERSION, SCHEMA_VERSION, str(timeline.seed), json.dumps(timeline.characters, sort_keys=True),
                style, str(opts.width), str(opts.height), str(opts.fps), str(opts.internal_fps), str(opts.adaptive), "adaptive-frame-plan-v1", encoder,
                str(a), str(b), *scenes, subs)[:20]


# --------------------------------------------------------------------------- worker

_WORKER: dict = {}


def _renderer_for(timeline_path: str, fingerprint: str, width: int, height: int):
    key = (timeline_path, fingerprint, width, height)
    if _WORKER.get("key") != key:
        from .renderers.skia_renderer import SkiaRenderer
        timeline = CompiledTimeline.from_json(Path(timeline_path).read_text(encoding="utf-8"))
        _WORKER["key"], _WORKER["renderer"] = key, SkiaRenderer(timeline, width, height)
    return _WORKER["renderer"]


def render_chunk(task: dict) -> dict:
    """Render one chunk into its own FFmpeg process. Never raises: failures are returned as data."""
    started = time.perf_counter()
    try:
        renderer = _renderer_for(task["timeline"], task["fingerprint"], task["width"], task["height"])
        fps, ifps, a, b = task["fps"], task["internal_fps"], task["start"], task["end"]
        final = Path(task["path"])
        part = final.with_suffix(".part.mp4")
        frames = b - a
        adaptive = bool(task.get("adaptive", True))
        cmd = enc.chunk_command(part, width=task["width"], height=task["height"], fps=fps, internal_fps=ifps,
                                frames=frames, encoder=task["encoder"], input_fps=fps if adaptive else None,
                                subtitle=Path(task["subtitles"]) if task["subtitles"] else None, offset=a / fps)
        render_seconds = 0.0
        drawn_frames = 0
        encoder_type = enc.AsyncFrameEncoder if adaptive else enc.FrameEncoder
        with encoder_type(cmd) as encoder:
            if adaptive:
                previous_frame = None
                previous_j = None
                previous_full = False
                for n in range(a, b):
                    t = n / fps
                    full = renderer.full_rate(t, fps)
                    j = n * ifps // fps
                    if full or previous_frame is None or j != previous_j or previous_full:
                        started_frame = time.perf_counter()
                        previous_frame = renderer.render_frame(t if full else j / ifps,
                                                               None if not full else j / ifps)
                        render_seconds += time.perf_counter() - started_frame
                        drawn_frames += 1
                    encoder.write(previous_frame)
                    previous_j, previous_full = j, full
            else:
                j0 = a * ifps // fps
                j1 = (b - 1) * ifps // fps
                for j in range(j0, j1 + 1):
                    t0 = time.perf_counter()
                    frame = renderer.render_frame(j / ifps)
                    render_seconds += time.perf_counter() - t0
                    drawn_frames += 1
                    encoder.write(frame)
        got = enc.probe_frames(part)
        if got != frames:
            raise enc.EncodeError(f"chunk has {got} frames, expected {frames}")
        os.replace(part, final)
        return {"ok": True, "index": task["index"], "frames": frames, "drawn_frames": drawn_frames,
                "render_s": render_seconds, "wall_s": time.perf_counter() - started}
    except Exception:  # noqa: BLE001 - reported through the manifest, never swallowed
        return {"ok": False, "index": task["index"], "error": traceback.format_exc()[-2500:],
                "wall_s": time.perf_counter() - started}


# --------------------------------------------------------------------------- orchestration

def render_timeline(timeline: CompiledTimeline, output: Path, options: RenderOptions, *, run_dir: Path | None = None,
                    progress: Callable[[int, int], None] | None = None) -> RenderResult:
    options.validate()
    if not enc.ffmpeg_available():
        raise RenderError("ffmpeg/ffprobe were not found on PATH")
    output = Path(output)
    run_dir = Path(run_dir) if run_dir else output.parent
    run_dir.mkdir(parents=True, exist_ok=True)
    cache = Path(options.cache_dir) if options.cache_dir else run_dir / "scenes"
    cache.mkdir(parents=True, exist_ok=True)
    clock = time.perf_counter()

    encoder_name = enc.select_encoder(options.encoder, options.width, options.height)
    timeline_path = run_dir / "compiled_timeline.json"
    timeline_path.write_text(timeline.to_json(), encoding="utf-8")
    fingerprint = timeline.fingerprint()
    ranges = plan_chunks(timeline, options.fps, options.internal_fps, options.chunk_seconds,
                         options.min_chunk_seconds)
    specs = []
    for i, (a, b) in enumerate(ranges):
        key = chunk_key(timeline, options, encoder_name, a, b)
        specs.append(ChunkSpec(i, a, b, key, str(cache / f"chunk-{i:04d}-{key}.mp4")))
    plan_seconds = time.perf_counter() - clock

    total_frames = output_frames(timeline.duration, options.fps)
    results: dict[int, dict] = {}
    todo: list[ChunkSpec] = []
    for spec in specs:
        path = Path(spec.path)
        if options.resume and path.is_file() and enc.probe_frames(path) == spec.end - spec.start:
            results[spec.index] = {"ok": True, "index": spec.index, "frames": spec.end - spec.start,
                                   "cached": True, "render_s": 0.0, "wall_s": 0.0}
        else:
            todo.append(spec)
    done_frames = sum(r["frames"] for r in results.values())
    if progress:
        progress(done_frames, total_frames)

    tasks = [{"timeline": str(timeline_path), "fingerprint": fingerprint, "width": options.width,
              "height": options.height, "fps": options.fps, "internal_fps": options.internal_fps,
              "adaptive": options.adaptive, "encoder": encoder_name,
              "subtitles": (str(options.subtitles) if options.subtitles and
                            enc.ass_window_events(options.subtitles, s.start / options.fps, s.end / options.fps) else ""),
              "index": s.index, "start": s.start, "end": s.end, "path": s.path} for s in todo]
    workers = min(options.workers or default_workers(), max(1, len(tasks)))
    render_clock = time.perf_counter()
    if workers <= 1:
        for task in tasks:
            results[task["index"]] = render_chunk(task)
            done_frames += task["end"] - task["start"]
            if progress:
                progress(done_frames, total_frames)
    elif tasks:
        ctx = multiprocessing.get_context("spawn")
        with ProcessPoolExecutor(max_workers=workers, mp_context=ctx) as pool:
            futures = {pool.submit(render_chunk, t): t for t in tasks}
            for future in as_completed(futures):
                task = futures[future]
                try:
                    results[task["index"]] = future.result()
                except Exception:  # noqa: BLE001 - a crashed worker fails that chunk only
                    results[task["index"]] = {"ok": False, "index": task["index"], "error": traceback.format_exc()[-2500:]}
                done_frames += task["end"] - task["start"]
                if progress:
                    progress(done_frames, total_frames)
    render_wall = time.perf_counter() - render_clock

    failed = [r for r in results.values() if not r["ok"]]
    manifest = {
        "renderer_version": RENDERER_VERSION, "schema_version": SCHEMA_VERSION, "encoder": encoder_name,
        "width": options.width, "height": options.height, "fps": options.fps, "internal_fps": options.internal_fps,
        "adaptive": options.adaptive, "timeline_fingerprint": fingerprint, "audio_hash": file_hash(options.audio),
        "subtitles_hash": file_hash(options.subtitles), "duration": timeline.duration,
        "frames": total_frames, "workers": workers,
        "chunks": [{**asdict(s), **{k: v for k, v in results.get(s.index, {}).items() if k != "index"}} for s in specs],
    }
    manifest_path = run_dir / "render_manifest.json"
    if failed:
        manifest["status"] = "failed"
        manifest_path.write_text(json.dumps(manifest, indent=1), encoding="utf-8")
        raise RenderError(f"{len(failed)} of {len(specs)} chunks failed (see {manifest_path}); completed chunks are "
                          f"kept and a re-run only redoes the failed ones", failed)

    mux_clock = time.perf_counter()
    enc.concat_and_mux([Path(s.path) for s in specs], output, audio=options.audio, duration=timeline.duration,
                       audio_volume=options.audio_volume, list_path=run_dir / "concat.txt")
    mux_seconds = time.perf_counter() - mux_clock
    total = time.perf_counter() - clock
    render_cpu = sum(r.get("render_s", 0.0) for r in results.values())
    manifest.update(status="complete", output=str(output), output_bytes=output.stat().st_size,
                    timings={"plan_s": plan_seconds, "render_wall_s": render_wall, "render_cpu_s": render_cpu,
                             "mux_s": mux_seconds, "total_s": total})
    manifest_path.write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    cached = sum(1 for r in results.values() if r.get("cached"))
    return RenderResult(output, timeline.duration, total_frames, encoder_name, manifest["chunks"], manifest["timings"],
                        cached, len(specs) - cached, manifest_path)
