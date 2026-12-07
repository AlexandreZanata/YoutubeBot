"""Review sheets for an episode: one late frame of every scene, before or after narration.

    python3 scripts/nine_dollar_popcorn/preview.py RUN_DIR [--at 0.93]

Writes RUN_DIR/qc/sheet-NN.png (15 scenes each) and prints the scenes that break a rule. With
no timeline.json yet it estimates one from the script (about 20 characters a second, the pace
of the approved voice), so the pictures can be fixed before any narration is recorded.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import skia

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render_storyboard  # noqa: E402

CHARS_PER_SECOND = 20.0


def estimated_timeline(narration: dict) -> dict:
    cursor, sentences = float(narration.get("lead_in", 0.35)), []
    for sentence in narration["sentences"]:
        length = len(sentence.get("say") or sentence["text"]) / CHARS_PER_SECOND
        sentences.append({"id": sentence["id"], "start": round(cursor, 3), "end": round(cursor + length, 3),
                          "text": sentence["text"]})
        cursor += length + float(sentence.get("pause_after", narration.get("pause", 0.3)))
    return {"duration": round(cursor, 3), "sentences": sentences}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("run", type=Path)
    parser.add_argument("--at", type=float, default=0.93, help="position inside each scene, 0 to 1")
    options = parser.parse_args()
    run = options.run
    board = json.loads((run / "storyboard.json").read_text(encoding="utf-8"))
    out = run / "qc"
    out.mkdir(exist_ok=True)
    base = run
    if not (run / "timeline.json").is_file():
        base = out
        estimate = estimated_timeline(json.loads((run / "narration.json").read_text(encoding="utf-8")))
        (out / "timeline.json").write_text(json.dumps(estimate), encoding="utf-8")
        print(f"no timeline yet: estimated {estimate['duration'] / 60:.1f} minutes from the script")
    render_storyboard.resolve_timing(board, base)
    facts = json.loads((run / "facts.json").read_text(encoding="utf-8")) if (run / "facts.json").is_file() else None
    for problem in render_storyboard.validate(board, facts):
        print("PROBLEM:", problem)
    kinds = [scene["type"] for scene in board["scenes"]]
    for index in range(2, len(kinds)):
        if kinds[index] == kinds[index - 1] == kinds[index - 2]:
            print(f"NOTE: three {kinds[index]} scenes in a row end at {board['scenes'][index]['id']}")

    kit = render_storyboard.Kit()
    full, scratch, small = skia.Surface(1920, 1080), skia.Surface(1920, 1080), skia.Surface(480, 270)
    frames = []
    for number, scene in enumerate(board["scenes"]):
        moment = scene["start"] + (scene["end"] - scene["start"]) * options.at
        render_storyboard.draw_frame(full, scratch, kit, board, moment, False)
        small.getCanvas().drawImageRect(full.makeImageSnapshot(), skia.Rect.MakeWH(480, 270), kit.sampling)
        target = out / f"frame-{number:03d}.png"
        small.makeImageSnapshot().save(str(target), skia.kPNG)
        frames.append(target)
    for sheet, start in enumerate(range(0, len(frames), 15)):
        subprocess.run(["montage", *map(str, frames[start:start + 15]), "-tile", "5x3", "-geometry", "480x270+3+3",
                        "-background", "#444", str(out / f"sheet-{sheet:02d}.png")], check=True)
    for frame in frames:
        frame.unlink()
    print(f"{len(frames)} scenes -> {out}/sheet-*.png")


if __name__ == "__main__":
    main()
