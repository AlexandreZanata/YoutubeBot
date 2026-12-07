"""Shared helpers of the Story & Prayer kit: episode file, sentence ids, palette and paths."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BRANDING = ROOT / ".local/ytbot/branding/story-and-prayer"
LIBRARY = ROOT / ".local/ytbot/library/story-and-prayer"
PROMPTS = ROOT / "tools/ytbot/prompts/story_and_prayer"

SEGMENTS = ["cold_open", "promise", "story_1", "story_2", "story_3", "for_you", "prayer", "blessing"]
IMAGE_TYPES = ("scene", "title_card", "scripture", "prayer")
DEFAULT_PAUSE = 0.5
WORDS_PER_SECOND = 3.2

NIGHT = (16, 30, 60)
INK = (10, 19, 38)
GOLD = (226, 174, 74)
GLOW = (246, 223, 164)
VELLUM = (244, 236, 218)


def load_json(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path: Path, value) -> None:
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def run_folder(argument: str | Path) -> Path:
    """RUN may be given as the folder or as its episode.json."""
    path = Path(argument)
    return path.parent if path.is_file() else path


def word_count(text: str) -> int:
    return len(text.split())


def items(scene: dict) -> list[dict]:
    """The scene's `say` entries as dicts with at least `text`."""
    return [{"text": item} if isinstance(item, str) else dict(item) for item in scene.get("say", [])]


def flatten(episode: dict) -> list[dict]:
    """Every sentence in order with the id build_episode.py assigns (s001, s002, ...)."""
    out, counter = [], 0
    pause = float(episode.get("pause", DEFAULT_PAUSE))
    for scene in episode.get("scenes", []):
        for index, item in enumerate(items(scene)):
            counter += 1
            out.append({"id": f"s{counter:03d}", "scene": scene.get("id"), "index": index,
                        "segment": scene.get("segment"), "text": item["text"],
                        "pause": float(item.get("pause", pause)), "scripture": item.get("scripture")})
    return out


def estimate_seconds(sentences: list[dict]) -> float:
    return sum(word_count(s["text"]) / WORDS_PER_SECOND + s["pause"] for s in sentences)


def shot_ranges(scene: dict) -> list[tuple[dict, int, int]]:
    """(shot, first sentence index, one past the last) for each shot of a scene."""
    shots = scene.get("shots") or []
    count = len(scene.get("say", []))
    out = []
    for position, shot in enumerate(shots):
        end = shots[position + 1]["at"] if position + 1 < len(shots) else count
        out.append((shot, shot["at"], end))
    return out


def normalize_quotes(text: str) -> str:
    table = {"“": '"', "”": '"', "‘": "'", "’": "'", " ": " "}
    return " ".join("".join(table.get(ch, ch) for ch in text).split())


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
