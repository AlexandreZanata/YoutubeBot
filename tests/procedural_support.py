"""Shared fixtures for the procedural-animation tests (offline: no model, account or network)."""

from __future__ import annotations

import copy
import importlib.util
import shutil
import subprocess
from pathlib import Path

HAS_SKIA = importlib.util.find_spec("skia") is not None
HAS_FFMPEG = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None
CAN_RENDER = HAS_SKIA and HAS_FFMPEG

# Real Whisper segments of the demo narration (local espeak-ng voice), see docs/procedural-animation/BENCHMARKS.md.
DEMO_SEGMENTS = [
    (0.0, 3.58, "He started the daylight, walking at his own pace."),
    (4.08, 6.32, "Then someone handed him a stone."),
    (6.82, 8.68, "Be successful, they said."),
    (9.14, 10.52, "Another stone arrived."),
    (11.04, 11.84, "Be responsible."),
    (12.6, 13.6, "And another one."),
    (14.02, 14.8, "Be perfect."),
    (15.34, 18.18, "Each expectation looked small by itself."),
    (18.8, 22.0, "Together, they were heavy enough to bend his back."),
    (22.0, 24.04, "His steps grew shorter."),
    (24.6, 26.26, "His eyes fell to the ground."),
    (26.26, 31.36, "At last, he sat down, tired of carrying what was never his."),
    (31.84, 35.04, "In that silence, he asked a quiet question."),
    (35.56, 36.76, "Whose life is this?"),
    (37.32, 41.76, "Slowly, he took one stone off his back and set it down."),
    (42.28, 46.02, "Then he stood up, a little lighter, and walked on."),
]


def demo_segments(with_ids: bool = True) -> list[dict]:
    return [{**({"id": f"seg_{i + 1:03d}"} if with_ids else {}), "start": a, "end": b, "text": t}
            for i, (a, b, t) in enumerate(DEMO_SEGMENTS)]


BOARD = {
    "schema_version": "1.0", "title": "Test", "seed": 5, "style": "minimalist_ink",
    "characters": {"hero": {"type": "stickman"}},
    "scenes": [
        {"id": "a", "start": 0, "end": 6, "environment": "empty_landscape",
         "entities": [{"id": "p", "character": "hero", "position": [0.2, 0.78]},
                      {"id": "s1", "asset": "stone", "label": "duty", "position": [0.5, -0.3]},
                      {"id": "bench", "asset": "bench", "position": [0.95, 0.78]}],
         "actions": [{"target": "p", "type": "walk", "to": [0.55, 0.78], "start": 0, "duration": 2.5},
                     {"target": "p", "type": "receive", "object": "s1", "point": "back", "start": 2.6, "duration": 0.9},
                     {"target": "p", "type": "emotion", "value": "sad", "start": 3.5}],
         "camera": [{"type": "slow_zoom_in"}]},
        {"id": "b", "start": 6, "end": 12, "environment": "empty_landscape",
         "transition": {"type": "fade", "duration": 0.5},
         "entities": [{"id": "p", "character": "hero", "from_previous": True},
                      {"id": "s1", "asset": "stone", "label": "duty", "from_previous": True},
                      {"id": "bench", "asset": "bench", "position": [0.95, 0.78]}],
         "actions": [{"target": "p", "type": "walk", "to": [0.93, 0.78], "start": 0, "duration": 2},
                     {"target": "p", "type": "sit", "on": "bench", "start": 2.2, "duration": 1.4},
                     {"target": "p", "type": "look_down", "start": 2.4, "duration": 1.5, "hold": True}],
         "camera": [{"type": "pan_right", "amount": 0.1}]},
    ],
}


def board(**changes) -> dict:
    data = copy.deepcopy(BOARD)
    data.update(changes)
    return data


def make_tone(path: Path, seconds: float, codec: str = "aac") -> Path:
    """Fixture narration: a quiet sine tone (the framework never needs a real voice)."""
    args = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
            f"sine=frequency=220:duration={seconds}", "-ac", "1"]
    args += ["-c:a", "aac", "-b:a", "64k"] if codec == "aac" else []
    subprocess.run([*args, str(path)], check=True)
    return path


def probe(path: Path, entries: str, stream: str | None = None) -> str:
    cmd = ["ffprobe", "-v", "error"] + (["-select_streams", stream] if stream else []) + [
        "-show_entries", entries, "-of", "default=noprint_wrappers=1:nokey=1", str(path)]
    return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout.strip()
