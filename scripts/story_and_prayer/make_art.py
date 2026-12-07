"""Scene art for a Story & Prayer episode, through the bot's bounded Codex image tool.

    python3 scripts/story_and_prayer/make_art.py make RUN [--redo ID ...] [--only ID ...]
    python3 scripts/story_and_prayer/make_art.py thumbnail RUN [--redo]
    python3 scripts/story_and_prayer/make_art.py sheet RUN
    python3 scripts/story_and_prayer/make_art.py short-image RUN [--redo]

`make` draws one image per scene that has `art`, sequentially and resumably (an existing image is
kept). `sheet` writes contact sheets with a labelled 10x10 grid for placing the shot boxes of
`art/focus.json`: {"sc07": {"face": [x0, y0, x1, y1]}}, normalized 0 to 1 from the top-left.
No other image tool is ever used: when Codex has no credit the run stops and says when it resets.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

from common import IMAGE_TYPES, PROMPTS, ROOT, load_json, run_folder, write_json

sys.path.insert(0, str(ROOT))
FONT = "/usr/share/fonts/opentype/urw-base35/P052-Roman.otf"

RULES = (
    "Use the native image-generation tool exactly once to create one final image. Do not use shell, "
    "browser, other apps, or API/CLI fallback. Do not read credentials or other files. Return only "
    "JSON with the absolute path of the image actually saved by that tool. The image engine creates "
    "the image; you only coordinate the request.\nIMAGE BRIEF:\n"
)
SCHEMA = {"type": "object", "properties": {"image_path": {"type": "string", "maxLength": 4096}},
          "required": ["image_path"], "additionalProperties": False}
NO_TEXT_BODY = "No text, letters, numbers, symbols, logos, watermarks, borders, halos or rays."
NO_TEXT = "Landscape 16:9. " + NO_TEXT_BODY


def cast_block(episode: dict, cast: list[str]) -> str:
    names = [name for name in cast if name in episode.get("characters", {})]
    if not names:
        return ""
    lines = "\n".join(f"- {episode['characters'][name]}" for name in names)
    return f"PEOPLE IN THIS IMAGE (keep them identical in every image):\n{lines}\n\n"


def scene_prompt(episode: dict, scene: dict) -> str:
    identity = (PROMPTS / "identity.txt").read_text(encoding="utf-8").strip()
    return (f"{identity}\n\n{cast_block(episode, scene.get('cast', []))}SCENE: {scene['art'].strip()}\n\n{NO_TEXT}")


def thumbnail_prompt(episode: dict) -> str:
    base = (PROMPTS / "thumbnail.txt").read_text(encoding="utf-8").strip()
    subject = episode.get("thumbnail_art")
    cast = list(episode.get("characters", {}))[:1]
    if not subject:
        story = next((s for s in episode["scenes"] if s.get("segment", "").startswith("story_")
                      and s.get("type") == "scene" and s.get("cast")), None)
        cast = story["cast"][:1] if story else cast
        name = episode.get("person", "the person")
        subject = f"{name} at the emotional peak of this story: {episode.get('title', '')}".strip()
    return f"{base}\n\n{cast_block(episode, cast)}SUBJECT: {subject.strip()}\n\n{NO_TEXT}"


def short_prompt(episode: dict) -> str:
    """The Short's own vertical background: `short_art` of episode.json inside the Shorts background prompt."""
    base = (PROMPTS / "shorts_background.txt").read_text(encoding="utf-8").strip()
    subject = episode.get("short_art")
    if not subject:
        raise SystemExit("episode.json has no `short_art`: describe the Short's own image first.")
    cast = [name for name in episode.get("characters", {}) if name in subject.lower()][:2]
    return f"{base}\n\n{cast_block(episode, cast)}SCENE: {subject.strip()}\n\nVertical 9:16 portrait. {NO_TEXT_BODY}"


def _manifest(art: Path) -> dict:
    path = art / "manifest.json"
    return load_json(path) if path.is_file() else {}


def _record(art: Path, key: str, prompt: str, target: Path, seconds: float) -> None:
    manifest = _manifest(art)
    manifest[key] = {"id": key, "prompt": prompt, "file": target.name,
                     "date": datetime.now().astimezone().isoformat(timespec="seconds"), "seconds": round(seconds, 1)}
    write_json(art / "manifest.json", manifest)


def generate(run: Path, target: Path, prompt: str, task: str) -> float:
    """One Codex image into `target`. Stops the whole run on a usage limit or after two empty answers."""
    from tools.ytbot import (
        codex_media,  # imported late: the kit's offline tools never need it
    )
    if not codex_media.available():
        raise SystemExit("Codex is not available (not installed, signed out or usage-limited). "
                         "No other image tool is used; try again after the reset.")
    root = (Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")) / "generated_images").resolve()
    for attempt in (1, 2):
        name = task if attempt == 1 else f"{task}-retry"
        started = time.time()
        try:
            value = codex_media._execute(run, name, RULES + prompt, SCHEMA, images=True)
        except codex_media.CodexUsageLimit as limit:
            raise SystemExit(f"Codex usage limit while making {target.name}: {limit}. Stop here and resume later.")
        source = (codex_media._bounded_image(value.get("image_path", ""), root)
                  or codex_media._recent_image(root, started))
        if source is not None:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            target.chmod(0o600)
            return time.time() - started
        print(f"{target.name}: Codex returned no image (attempt {attempt})", flush=True)
    raise SystemExit(f"Codex returned no image twice for {target.name}; stopping. Inspect {run}/.codex-media/")


def _task(key: str, prompt: str, redo: int = 0) -> str:
    digest = hashlib.sha256(prompt.encode()).hexdigest()[:8]
    return f"art-{key}-{digest}" + (f"-r{redo}" if redo else "")


def make(run: Path, redo: list[str], only: list[str]) -> int:
    episode = load_json(run / "episode.json")
    art = run / "art"
    art.mkdir(exist_ok=True)
    made = 0
    for scene in episode["scenes"]:
        sid = scene["id"]
        if scene.get("type") not in IMAGE_TYPES or not scene.get("art"):
            continue
        if only and sid not in only:
            continue
        target = art / f"{sid}.png"
        number = 0
        if sid in redo and target.is_file():
            rejected = art / "rejected"
            rejected.mkdir(exist_ok=True)
            number = len(list(rejected.glob(f"{sid}-*.png"))) + 1
            shutil.move(target, rejected / f"{sid}-{number}.png")
        elif target.is_file():
            print(f"{sid}: kept", flush=True)
            continue
        prompt = scene_prompt(episode, scene)
        seconds = generate(run, target, prompt, _task(sid, prompt, number))
        _record(art, sid, prompt, target, seconds)
        made += 1
        print(f"{sid}: {target} ({seconds:.0f} s)", flush=True)
    print(f"art: {made} new image(s)")
    return 0


def thumbnail(run: Path, redo: bool) -> int:
    episode = load_json(run / "episode.json")
    art = run / "art"
    art.mkdir(exist_ok=True)
    target = art / "thumbnail.png"
    number = 0
    if target.is_file():
        if not redo:
            print("thumbnail: kept")
            return 0
        rejected = art / "rejected"
        rejected.mkdir(exist_ok=True)
        number = len(list(rejected.glob("thumbnail-*.png"))) + 1
        shutil.move(target, rejected / f"thumbnail-{number}.png")
    prompt = thumbnail_prompt(episode)
    seconds = generate(run, target, prompt, _task("thumbnail", prompt, number))
    _record(art, "thumbnail", prompt, target, seconds)
    print(f"thumbnail: {target} ({seconds:.0f} s)")
    return 0


def short_image(run: Path, redo: bool) -> int:
    """One 9:16 image for the episode's Short, in `RUN/short/background.png`, resumable like the scene art."""
    episode = load_json(run / "episode.json")
    folder = run / "short"
    folder.mkdir(exist_ok=True)
    target = folder / "background.png"
    number = 0
    if target.is_file():
        if not redo:
            print("short image: kept")
            return 0
        rejected = folder / "rejected"
        rejected.mkdir(exist_ok=True)
        number = len(list(rejected.glob("background-*.png"))) + 1
        shutil.move(target, rejected / f"background-{number}.png")
    prompt = short_prompt(episode)
    seconds = generate(run, target, prompt, _task("short", prompt, number))
    _record(folder, "short", prompt, target, seconds)
    print(f"short image: {target} ({seconds:.0f} s)")
    return 0


def contact_sheets(run: Path) -> list[Path]:
    from PIL import Image, ImageDraw, ImageFont
    episode = load_json(run / "episode.json")
    art = run / "art"
    cells = [(s["id"], art / f"{s['id']}.png", [x["frame"] for x in s.get("shots", [])])
             for s in episode["scenes"] if (art / f"{s['id']}.png").is_file()]
    label_font, tick_font = ImageFont.truetype(FONT, 26), ImageFont.truetype(FONT, 14)
    width, height, gap, pad, head = 640, 360, 24, 28, 48
    outputs = []
    for number, start in enumerate(range(0, len(cells), 6), 1):
        chunk = cells[start:start + 6]
        rows = (len(chunk) + 2) // 3
        sheet = Image.new("RGB", (3 * (width + pad) + gap, rows * (height + pad + head) + gap), (10, 19, 38))
        draw = ImageDraw.Draw(sheet)
        for position, (sid, path, frames) in enumerate(chunk):
            x = gap // 2 + (position % 3) * (width + pad) + pad
            y = gap // 2 + (position // 3) * (height + pad + head) + pad + head
            source = Image.open(path).convert("RGB")
            cell = Image.new("RGB", (width, height))
            cell.paste(source.resize((width, height), Image.Resampling.LANCZOS))
            grid = ImageDraw.Draw(cell, "RGBA")
            for step in range(11):
                at = round(step * (width - 1) / 10), round(step * (height - 1) / 10)
                grid.line([(at[0], 0), (at[0], height)], fill=(255, 255, 255, 110), width=1)
                grid.line([(0, at[1]), (width, at[1])], fill=(255, 255, 255, 110), width=1)
            sheet.paste(cell, (x, y))
            draw.text((x, y - 50), f"{sid}  {' / '.join(frames)}", font=label_font, fill=(244, 236, 218))
            for step in range(11):
                text = f"{step / 10:.1f}"
                draw.text((x + step * (width - 1) / 10 - 8, y - 14), text, font=tick_font, fill=(226, 174, 74))
                draw.text((x - 24, y + step * (height - 1) / 10 - 7), text, font=tick_font, fill=(226, 174, 74))
        target = art / f"sheet-{number}.png"
        sheet.save(target)
        outputs.append(target)
    return outputs


def missing_boxes(run: Path) -> list[str]:
    episode = load_json(run / "episode.json")
    path = run / "art" / "focus.json"
    focus = load_json(path) if path.is_file() else {}
    return [f"{s['id']}.{shot['frame']}" for s in episode["scenes"] for shot in s.get("shots", [])
            if shot["frame"] != "wide" and shot["frame"] not in focus.get(s["id"], {})]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    one = sub.add_parser("make")
    one.add_argument("run", type=Path)
    one.add_argument("--redo", nargs="*", default=[])
    one.add_argument("--only", nargs="*", default=[])
    thumb = sub.add_parser("thumbnail")
    thumb.add_argument("run", type=Path)
    thumb.add_argument("--redo", action="store_true")
    sub.add_parser("sheet").add_argument("run", type=Path)
    shortcut = sub.add_parser("short-image")
    shortcut.add_argument("run", type=Path)
    shortcut.add_argument("--redo", action="store_true")
    options = parser.parse_args(argv)
    run = run_folder(options.run)
    if options.command == "make":
        return make(run, options.redo, options.only)
    if options.command == "thumbnail":
        return thumbnail(run, options.redo)
    if options.command == "short-image":
        return short_image(run, options.redo)
    for path in contact_sheets(run):
        print("sheet:", path)
    missing = missing_boxes(run)
    print(f"shot boxes missing in {run}/art/focus.json: {len(missing)}")
    for name in missing:
        print("  ", name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
