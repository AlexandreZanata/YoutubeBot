"""Package a finished episode: subtitles.srt, metadata.json, description.txt and pinned-comment.txt.

    python3 scripts/story_and_prayer/package.py RUN
    python3 scripts/story_and_prayer/package.py RUN --short

Needs episode.json, scripture.json and timeline.json. The description body comes from
episode["description"] (100 to 180 words); nothing here writes copy of its own except the first
line, the chapter list and the scripture line. `--short` writes `RUN/short/metadata.json` for the
episode's Short from `short_title` and `short_description` of episode.json (no link: links are not
clickable in Shorts, and the upload path adds the call to action and the Related video).
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from urllib.parse import urlencode

from common import (
    SEGMENTS,
    flatten,
    load_json,
    run_folder,
    slug,
    word_count,
    write_json,
)

MIN_CHAPTER = 10
HASHTAGS = "#bible #prayer #faith #christian #biblestory"
SHORT_HASHTAGS = "#shorts #biblestories #prayer #faith"
SITE = "https://storyandprayer.com"
DEFAULT_TITLES = {"cold_open": "The question", "promise": "The Waiting Season", "story_1": "Who {person} is",
                  "story_2": "The long wait", "story_3": "The turn", "for_you": "For you tonight",
                  "prayer": "The prayer", "blessing": "Blessing and tomorrow"}


def stamp(seconds: float) -> str:
    whole = int(seconds)
    hours, rest = divmod(whole, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


def srt_time(seconds: float) -> str:
    millis = round(seconds * 1000)
    hours, rest = divmod(millis, 3600000)
    minutes, rest = divmod(rest, 60000)
    return f"{hours:02d}:{minutes:02d}:{rest // 1000:02d},{rest % 1000:03d}"


def wrap_cue(text: str, width: int = 42) -> str:
    lines, current = [], ""
    for word in text.split():
        if current and len(current) + 1 + len(word) > width:
            lines.append(current)
            current = word
        else:
            current = f"{current} {word}".strip()
    lines.append(current)
    return "\n".join(lines)


def subtitles(episode: dict, timeline: dict) -> str:
    """One cue per sentence, in the episode's own words."""
    words = {s["id"]: s["text"] for s in flatten(episode)}
    cues = []
    for number, sentence in enumerate(timeline["sentences"], 1):
        text = words.get(sentence["id"], sentence.get("text", ""))
        cues.append(f"{number}\n{srt_time(sentence['start'])} --> {srt_time(max(sentence['end'], sentence['start'] + 0.2))}"
                    f"\n{wrap_cue(text)}\n")
    return "\n".join(cues)


def chapters(episode: dict, timeline: dict) -> list[dict]:
    """Chapters from segments: the cold open and promise share the first one; short ones merge back."""
    starts = {s["id"]: s["start"] for s in timeline["sentences"]}
    first_of: dict[str, float] = {}
    for sentence in flatten(episode):
        first_of.setdefault(sentence["segment"], starts[sentence["id"]])
    end = max(s["end"] for s in timeline["sentences"]) + float(episode["scenes"][-1].get("hold", 0))
    titles = {**{k: v.format(person=episode.get("person", "")) for k, v in DEFAULT_TITLES.items()},
              **episode.get("chapters", {})}
    chosen = []
    for segment in SEGMENTS:
        if segment == "promise" or segment not in first_of:
            continue
        begin = 0.0 if segment == "cold_open" else float(math.floor(first_of[segment]))
        title = titles[segment]
        if segment == "cold_open":
            custom = episode.get("chapters", {})
            title = custom.get("cold_open") or custom.get("promise") or titles["cold_open"]
        chosen.append({"segment": segment, "start": begin, "title": title})
    merged: list[dict] = []
    for index, chapter in enumerate(chosen):
        following = chosen[index + 1]["start"] if index + 1 < len(chosen) else end
        chapter["length"] = following - chapter["start"]
        if merged and chapter["length"] < MIN_CHAPTER and chapter["segment"] != "prayer":
            continue  # it stays inside the previous chapter
        merged.append(chapter)
    for index, chapter in enumerate(merged):
        chapter["length"] = (merged[index + 1]["start"] if index + 1 < len(merged) else end) - chapter["start"]
        chapter["time"] = stamp(chapter["start"])
    return merged


def link(episode: dict, medium: str) -> str:
    season, day = episode["season"], episode["season"]["day"]
    page = episode.get("page_slug") or slug(episode["person"])
    query = urlencode({"utm_source": "youtube", "utm_medium": medium, "utm_campaign": season["id"],
                       "utm_content": f"day-{day}"})
    return f"{SITE}/stories/{page}/?{query}"


def quoted_refs(episode: dict, ledger: dict) -> list[str]:
    entries = {e["id"]: e["ref"] for e in ledger.get("entries", [])}
    used = []
    for sentence in flatten(episode):
        ref = entries.get(sentence["scripture"])
        if ref and ref not in used:
            used.append(ref)
    return used or [e["ref"] for e in ledger.get("entries", []) if e.get("use") == "quoted"]


def tags(episode: dict) -> list[str]:
    """The tag list; the metadata file stores it the way the bot reads it: one comma-separated string."""
    if episode.get("tags"):
        return list(episode["tags"])
    book = episode.get("book")
    base = [episode["person"], book, "bible story", "prayer", "waiting on God", "christian encouragement", "devotional"]
    return [t for t in base if t]


def description(episode: dict, ledger: dict, timeline: dict) -> str:
    body = (episode.get("description") or "").strip()
    count = word_count(body)
    if not body:
        raise SystemExit('episode.json needs a "description" (100 to 180 words)')
    if not 100 <= count <= 180:
        raise SystemExit(f'episode["description"] has {count} words (100 to 180 required)')
    season = episode["season"]
    first = (f"{season['name']}, day {season['day']}: {episode['person']}. "
             f"The page for this story and prayer is free: {link(episode, 'description')}")
    chapter_lines = "\n".join(f"{c['time']} {c['title']}" for c in chapters(episode, timeline))
    refs = ", ".join(quoted_refs(episode, ledger))
    return f"{first}\n\n{body}\n\n{chapter_lines}\n\nScripture: {refs}, King James Version.\n\n{HASHTAGS}\n"


def pinned_comment(episode: dict) -> str:
    last = [s for s in flatten(episode) if s["segment"] == "for_you"]
    if not last:
        raise SystemExit("the episode has no for_you segment to take the pinned comment from")
    texts = [s["text"] for s in last]
    asked = texts[-2:] if len(texts) > 1 and texts[-2].rstrip().endswith("?") else texts[-1:]   # question + invitation
    return f"{' '.join(asked)}\n\n{link(episode, 'comment')}\n"


def package(run: Path) -> dict:
    episode, timeline = load_json(run / "episode.json"), load_json(run / "timeline.json")
    ledger = load_json(run / "scripture.json")
    text = description(episode, ledger, timeline)
    (run / "description.txt").write_text(text, encoding="utf-8")
    (run / "pinned-comment.txt").write_text(pinned_comment(episode), encoding="utf-8")
    (run / "subtitles.srt").write_text(subtitles(episode, timeline), encoding="utf-8")
    title = episode["title"]
    if len(title) > 70:
        print(f"WARN: the title has {len(title)} characters (70 at most)")
    metadata = {"title": title, "description": text, "tags": ", ".join(tags(episode)), "language": "en",
                "made_for_kids": False, "link": link(episode, "description"),
                "chapters": [{"time": c["time"], "title": c["title"]} for c in chapters(episode, timeline)],
                "scripture": quoted_refs(episode, ledger)}
    write_json(run / "metadata.json", metadata)
    return metadata


def package_short(run: Path) -> dict:
    """Title, description and tags of the episode's Short, beside its video in `RUN/short/`."""
    episode = load_json(run / "episode.json")
    folder = run / "short"
    title, body = (episode.get("short_title") or "").strip(), (episode.get("short_description") or "").strip()
    if not title or not body:
        raise SystemExit('episode.json needs "short_title" and "short_description" for the Short')
    if not title.lower().endswith("#shorts"):
        title = f"{title} #Shorts"
    if len(title) > 100:
        raise SystemExit(f"the Short title has {len(title)} characters (100 at most)")
    if "storyandprayer.com" in body:
        raise SystemExit("a Short description carries no link of its own: the upload path adds the call to action")
    ledger = load_json(run / "scripture.json")
    script = load_json(folder / "narration.json")
    entries = {e["id"]: e["ref"] for e in ledger.get("entries", [])}
    refs = [entries.get(s["ref"], s["ref"]) for s in script["sentences"] if s.get("ref")]
    text = f"{body}\n\n{SHORT_HASHTAGS}\n"
    (folder / "description.txt").write_text(text, encoding="utf-8")
    metadata = {"title": title, "description": text, "tags": ", ".join(tags(episode)), "language": "en",
                "made_for_kids": False, "kind": "short", "scripture": refs, "related_video": None}
    write_json(folder / "metadata.json", metadata)
    return metadata


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("run", type=Path)
    parser.add_argument("--short", action="store_true", help="package the episode's Short instead")
    options = parser.parse_args(argv)
    run = run_folder(options.run)
    if options.short:
        metadata = package_short(run)
        print(f"packaged the Short {metadata['title']!r} into {run / 'short'}")
        return 0
    metadata = package(run)
    print(f"packaged {len(metadata['chapters'])} chapters, {len(metadata['tags'].split(', '))} tags into {run}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
