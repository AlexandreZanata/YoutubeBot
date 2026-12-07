"""Validate an episode.json against the Story & Prayer format (budgets, structure, banned phrases).

    python3 scripts/story_and_prayer/validate_episode.py RUN/episode.json

Prints a per-segment table and every problem; exits non-zero when anything fails. Warnings never
fail the run.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from common import (
    IMAGE_TYPES,
    SEGMENTS,
    estimate_seconds,
    flatten,
    items,
    load_json,
    shot_ranges,
    word_count,
)

TOTAL_WORDS = (2350, 2850)
TOTAL_SENTENCES = (170, 200)
BUDGETS = {"cold_open": (45, 60), "promise": (40, 50), "story_1": (520, 620), "story_2": (620, 740),
           "story_3": (520, 620), "for_you": (330, 400), "prayer": (230, 300), "blessing": (50, 70)}
MAX_SENTENCE_WORDS = 24
SCENE_SECONDS = (20, 55)
MAX_SHOT_SECONDS = 25
BANNED = ["type amen", "we will pray for you", "we read every", "guarantee", "god will give you", "claim your",
          "seed", "breakthrough is coming"]
ART_TEXT = re.compile(
    r"(?<!no )(?<!without )(?<!never )(?<!any )\b(text|letters?|numbers?|numerals?|digits?|logos?|writing|written|"
    r"inscriptions?|captions?|words|labels?|signage|lettering|calligraphy)\b", re.IGNORECASE)


def _band(value: float, low: float, high: float, slack: float = 0.10) -> str:
    if low <= value <= high:
        return "ok"
    if low * (1 - slack) <= value <= high * (1 + slack):
        return "warn"
    return "fail"


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)


def validate(episode: dict) -> tuple[list[str], list[str], list[dict]]:
    errors: list[str] = []
    warnings: list[str] = []
    scenes = episode.get("scenes", [])
    sentences = flatten(episode)
    characters = episode.get("characters", {})

    total_words = sum(word_count(s["text"]) for s in sentences)
    for label, value, (low, high) in (("words", total_words, TOTAL_WORDS), ("sentences", len(sentences), TOTAL_SENTENCES)):
        state = _band(value, low, high)
        message = f"total {label}: {value} (target {low} to {high})"
        if state == "fail":
            errors.append(message)
        elif state == "warn":
            warnings.append(message)

    # Segment order: present, in canonical order, never interleaved.
    order = []
    for scene in scenes:
        segment = scene.get("segment")
        if segment not in SEGMENTS:
            errors.append(f"{scene.get('id')}: unknown segment {segment!r}")
        elif not order or order[-1] != segment:
            order.append(segment)
    for segment in SEGMENTS:
        if segment not in order:
            errors.append(f"segment missing: {segment}")
    if len(order) != len(set(order)):
        errors.append("segments interleave: " + " > ".join(order))
    elif [s for s in order if s in SEGMENTS] != [s for s in SEGMENTS if s in order]:
        errors.append("segments out of order: " + " > ".join(order))

    table = []
    for segment in SEGMENTS:
        mine = [s for s in sentences if s["segment"] == segment]
        words = sum(word_count(s["text"]) for s in mine)
        low, high = BUDGETS[segment]
        state = "ok" if low <= words <= high else "warn"
        if mine and state == "warn":
            warnings.append(f"{segment}: {words} words (budget {low} to {high})")
        table.append({"segment": segment, "scenes": sum(1 for s in scenes if s.get("segment") == segment),
                      "sentences": len(mine), "words": words, "budget": f"{low}-{high}", "state": state,
                      "seconds": round(estimate_seconds(mine))})

    for sentence in sentences:
        count = word_count(sentence["text"])
        if count > MAX_SENTENCE_WORDS and not sentence["scripture"]:
            errors.append(f"{sentence['scene']}: sentence of {count} words: \"{sentence['text'][:50]}...\"")

    for text in _strings(scenes):
        if "—" in text or "–" in text:
            errors.append(f"em or en dash in: \"{text[:50]}\"")
    for text in _strings(episode):
        lowered = text.lower()
        for phrase in BANNED:
            pattern = r"\bseeds?\b" if phrase == "seed" else re.escape(phrase)
            if re.search(pattern, lowered):
                errors.append(f"banned phrase {phrase!r} in: \"{text[:50]}\"")

    prayers = [s for s in scenes if s.get("type") == "prayer"]
    if len(prayers) != 1:
        errors.append(f"expected exactly one prayer scene, found {len(prayers)}")
    for prayer in prayers:
        lines = items(prayer)
        if prayer.get("segment") != "prayer":
            errors.append(f"{prayer['id']}: the prayer scene belongs to segment 'prayer'")
        if not 18 <= len(lines) <= 24:
            errors.append(f"prayer has {len(lines)} lines (18 to 24)")
        if not lines or lines[-1]["text"] != "Amen.":
            errors.append('the prayer must end with exactly "Amen."')
    if sum(1 for s in scenes if s.get("type") == "title_card") != 1:
        errors.append("exactly one title_card is required")
    if not scenes or scenes[-1].get("type") != "end_card":
        errors.append("the last scene must be an end_card")
    elif not scenes[-1].get("hold"):
        errors.append("the end_card needs a hold (seconds)")

    for scene in scenes:
        sid, kind = scene.get("id"), scene.get("type")
        if kind not in IMAGE_TYPES + ("end_card",):
            errors.append(f"{sid}: unknown scene type {kind!r}")
        if kind not in IMAGE_TYPES:
            continue
        art = scene.get("art", "")
        if not art.strip():
            errors.append(f"{sid}: missing art")
        elif ART_TEXT.search(art):
            errors.append(f"{sid}: art asks for text, letters, numbers or logos: \"{ART_TEXT.search(art).group(0)}\"")
        for name in scene.get("cast", []) or []:
            if name not in characters:
                errors.append(f"{sid}: cast member {name!r} is not in characters")
        mine = [s for s in sentences if s["scene"] == sid]
        seconds = estimate_seconds(mine)
        if kind == "prayer":
            pass  # one calm image under the whole prayer: it pushes in slowly and never freezes
        elif seconds > SCENE_SECONDS[1]:
            errors.append(f"{sid}: estimated {seconds:.0f} s (over {SCENE_SECONDS[1]})")
        elif seconds < SCENE_SECONDS[0] and kind == "scene":
            warnings.append(f"{sid}: estimated {seconds:.0f} s (under {SCENE_SECONDS[0]})")
        if kind in ("scene", "scripture"):
            shots = scene.get("shots") or []
            low = 2 if kind == "scene" else 1
            if not low <= len(shots) <= 3:
                errors.append(f"{sid}: {len(shots)} shots ({low} to 3 required)")
            if shots:
                ats = [shot.get("at") for shot in shots]
                if ats[0] != 0 or any(not isinstance(a, int) for a in ats) or ats != sorted(set(ats)):
                    errors.append(f"{sid}: shot 'at' values must start at 0 and increase: {ats}")
                elif ats[-1] >= len(scene.get("say", [])):
                    errors.append(f"{sid}: a shot starts past the last sentence")
                else:
                    for shot, start, end in shot_ranges(scene):
                        part = [s for s in mine if start <= s["index"] < end]
                        if estimate_seconds(part) > MAX_SHOT_SECONDS:
                            errors.append(f"{sid}: shot {shot.get('frame')} estimated {estimate_seconds(part):.0f} s "
                                          f"(over {MAX_SHOT_SECONDS})")
        if kind == "scripture" and not scene.get("ref"):
            errors.append(f"{sid}: scripture scene has no ref")
    return errors, warnings, table


def print_report(errors: list[str], warnings: list[str], table: list[dict]) -> None:
    print(f"{'segment':<10} {'scenes':>6} {'sent.':>5} {'words':>6} {'budget':>9} {'~sec':>5}  state")
    for row in table:
        print(f"{row['segment']:<10} {row['scenes']:>6} {row['sentences']:>5} {row['words']:>6} "
              f"{row['budget']:>9} {row['seconds']:>5}  {row['state']}")
    print(f"{'total':<10} {sum(r['scenes'] for r in table):>6} {sum(r['sentences'] for r in table):>5} "
          f"{sum(r['words'] for r in table):>6} {'':>9} {sum(r['seconds'] for r in table):>5}")
    for warning in warnings:
        print("WARN:", warning)
    for error in errors:
        print("FAIL:", error)
    print("validate:", f"{len(errors)} problem(s)" if errors else "ok")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("episode", type=Path)
    options = parser.parse_args(argv)
    path = options.episode / "episode.json" if options.episode.is_dir() else options.episode
    try:
        episode = load_json(path)
    except (OSError, json.JSONDecodeError) as error:
        print("FAIL: cannot read episode:", error)
        return 1
    errors, warnings, table = validate(episode)
    print_report(errors, warnings, table)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
