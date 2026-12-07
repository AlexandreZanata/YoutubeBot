"""Build a synthetic Story & Prayer episode (placeholder art, made-up timeline, quiet noise voice).

    python3 scripts/story_and_prayer/demo.py [FOLDER]

It exercises every scene type of the renderer without Codex, Gemini or a network. The default
folder is .local/ytbot/library/story-and-prayer/demo. It is a smoke test, not an episode.
"""

from __future__ import annotations

import sys
import wave
from pathlib import Path

import numpy as np
from common import GLOW, GOLD, INK, LIBRARY, NIGHT, VELLUM, flatten, items, write_json
from PIL import Image, ImageDraw, ImageFilter

SCENES = [
    {"id": "sc01", "segment": "cold_open", "type": "scene", "cast": ["mara"], "art": "Mara at a long table.",
     "say": ["Mara has not slept in three nights.", "The lamp burns low.", "Tonight the answer must come.",
             {"text": "Will it?", "pause": 0.9}],
     "shots": [{"frame": "wide", "at": 0}, {"frame": "hands", "at": 2}]},
    {"id": "title", "segment": "promise", "type": "title_card", "art": "A road at dusk with one lamp.",
     "say": ["This is day one of a short series.", "Tonight, a woman who waited."]},
    {"id": "sc02", "segment": "story_1", "type": "scene", "cast": ["mara"], "art": "Mara at the door.",
     "say": ["She lives in a small stone house.", "Every morning she walks to the well.",
             "Every evening she walks back with the same empty hands.", "The years do not hurry.",
             "They simply pass."],
     "shots": [{"frame": "wide", "at": 0}, {"frame": "face", "at": 2}, {"frame": "wide", "at": 4}]},
    {"id": "sc03", "segment": "story_2", "type": "scripture", "ref": "demo-1", "cast": ["mara"],
     "art": "Mara praying under an olive tree.",
     "say": [{"text": "\"The lamp is lit and the night is long.\"", "scripture": "demo-1", "pause": 0.9}],
     "shots": [{"frame": "wide", "at": 0}]},
    {"id": "sc04", "segment": "story_3", "type": "scene", "cast": ["mara"], "art": "Mara at first light.",
     "say": ["Then, quietly, something changes.", "Her face is calm before anything else is.",
             "Nothing has been answered yet.", "And still she goes home in peace."],
     "shots": [{"frame": "wide", "at": 0}, {"frame": "face", "at": 1}]},
    {"id": "sc05", "segment": "for_you", "type": "scene", "art": "An empty road at first light.",
     "say": ["Maybe you are waiting too.", "That is not a failure of faith.",
             {"text": "What are you waiting on God for?", "pause": 0.9}],
     "shots": [{"frame": "wide", "at": 0}, {"frame": "wide", "at": 2}]},
    {"id": "prayer", "segment": "prayer", "type": "prayer", "art": "A single candle in a window.",
     "say": [{"text": t, "pause": 1.2} for t in [
         "Lord, I have asked for a long time.", "You know how long.", "My words have run out.",
         "Please hear me anyway, when I only have silence.", "Give me the peace before the answer.",
         "Hold what I cannot hold.", "Be near to everyone who is waiting tonight.", "Amen."]]},
    {"id": "end", "segment": "blessing", "type": "end_card", "hold": 4,
     "say": ["May you rest tonight.", "The page for today's story and prayer is free at story and prayer dot com."]},
]
EPISODE = {"title": "Mara: A Demo", "season": {"id": "demo-season", "name": "The Waiting Season", "day": 1, "days": 7},
           "person": "Mara", "tomorrow": "Noor", "site": "storyandprayer.com", "pause": 0.5,
           "characters": {"mara": "Mara: a woman of about thirty in a vellum robe."}, "scenes": SCENES}
FOCUS = {"sc01": {"hands": [0.30, 0.52, 0.52, 0.72]}, "sc02": {"face": [0.46, 0.26, 0.60, 0.44]},
         "sc04": {"face": [0.50, 0.24, 0.64, 0.42]}}
LEDGER = {"translation": "KJV", "entries": [{"id": "demo-1", "ref": "Demo 1:1", "translation": "KJV", "use": "quoted",
                                              "text": "The lamp is lit and the night is long.", "source": "demo"}]}


def placeholder(path: Path, seed: int) -> None:
    """A night-blue landscape in the palette with one off-centre light and a seated figure."""
    rng = np.random.default_rng(seed)
    w, h = 1536, 1024
    image = Image.new("RGB", (w, h), NIGHT)
    draw = ImageDraw.Draw(image)
    for y in range(h):
        mix = y / h
        draw.line([(0, y), (w, y)], fill=tuple(round(INK[i] * (1 - mix) + NIGHT[i] * mix) for i in range(3)))
    for layer in range(3):
        base = 600 + layer * 120
        points = [(0, h)] + [(x, base + rng.integers(-70, 70)) for x in range(0, w + 200, 200)] + [(w, h)]
        shade = tuple(round(c * (0.55 + 0.2 * layer)) for c in NIGHT)
        draw.polygon(points, fill=shade)
    glow = Image.new("RGB", (w, h), (0, 0, 0))
    lx, ly = int(w * (0.3 + 0.4 * rng.random())), int(h * 0.55)
    ImageDraw.Draw(glow).ellipse([lx - 260, ly - 260, lx + 260, ly + 260], fill=tuple(c // 2 for c in GOLD))
    image = Image.blend(image, Image.composite(glow, image, Image.new("L", (w, h), 90)), 0.0)
    image = Image.fromarray(np.clip(np.asarray(image, dtype=np.float32) + np.asarray(
        glow.filter(ImageFilter.GaussianBlur(120)), dtype=np.float32) * 0.9, 0, 255).astype(np.uint8))
    draw = ImageDraw.Draw(image)
    draw.ellipse([lx - 22, ly - 30, lx + 22, ly + 30], fill=GLOW)
    fx = int(w * 0.53)
    draw.polygon([(fx - 120, 900), (fx - 60, 520), (fx + 60, 520), (fx + 130, 900)], fill=VELLUM)
    draw.ellipse([fx - 62, 270, fx + 62, 470], fill=GLOW)
    draw.ellipse([fx - 170, 640, fx - 90, 720], fill=GLOW)
    draw.ellipse([fx + 90, 640, fx + 170, 720], fill=GLOW)
    image.save(path)


def timeline(episode: dict) -> dict:
    sentences, cursor = [], 0.35
    for sentence in flatten(episode):
        duration = max(1.2, len(sentence["text"].split()) * 0.3)
        sentences.append({"id": sentence["id"], "start": round(cursor, 3), "end": round(cursor + duration, 3),
                          "text": sentence["text"]})
        cursor += duration + sentence["pause"]
    return {"duration": round(cursor + 0.6, 3), "sentences": sentences}


def voice(path: Path, spans: list[tuple[float, float]], total: float) -> None:
    rate = 48000
    t = np.arange(int(total * rate)) / rate
    audio = np.zeros_like(t)
    rng = np.random.default_rng(3)
    for start, end in spans:
        mask = ((t >= start) & (t < end)).astype(float)
        syllable = 0.5 + 0.5 * np.sin(2 * np.pi * 4.2 * t)
        audio += mask * syllable * (np.sin(2 * np.pi * 150 * t) + 0.4 * np.sin(2 * np.pi * 450 * t)
                                     + 0.1 * rng.normal(size=t.size))
    audio = audio / max(abs(audio).max(), 1e-6) * 0.03
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes((audio * 32767).astype(np.int16).tobytes())


def build(root: Path) -> Path:
    (root / "art").mkdir(parents=True, exist_ok=True)
    write_json(root / "episode.json", EPISODE)
    write_json(root / "scripture.json", LEDGER)
    for number, scene in enumerate(SCENES):
        if scene["type"] != "end_card":
            placeholder(root / "art" / f"{scene['id']}.png", number + 1)
    placeholder(root / "art" / "thumbnail.png", 99)
    write_json(root / "art" / "focus.json", FOCUS)
    line = timeline(EPISODE)
    write_json(root / "timeline.json", line)
    voice(root / "narration.wav", [(s["start"], s["end"]) for s in line["sentences"]], line["duration"])
    assert all(items(s) for s in SCENES)
    return root


if __name__ == "__main__":
    print("demo built in", build(Path(sys.argv[1]) if len(sys.argv) > 1 else LIBRARY / "demo"))
