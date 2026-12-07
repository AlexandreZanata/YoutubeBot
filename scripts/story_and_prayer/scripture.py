"""Scripture ledger tools: fetch a public-domain passage and check an episode against its ledger.

    python3 scripts/story_and_prayer/scripture.py fetch "1 Samuel 1:10" [--translation kjv]
    python3 scripts/story_and_prayer/scripture.py check RUN

`fetch` prints one ledger entry as JSON. Responses are cached under
.local/ytbot/library/story-and-prayer/bible/<translation>/ and the network is used at most once
every two seconds. `check` fails unless every ledger text equals the source and every quoted span
of the episode is a verbatim span of the ledger. Nothing is ever typed from memory.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from common import LIBRARY, items, load_json, normalize_quotes, run_folder

CACHE = LIBRARY / "bible"
API = "https://bible-api.com/"
WAIT_SECONDS = 2.0
_last_request = [0.0]
QUOTE = re.compile(r'"([^"]+)"|“([^”]+)”')


def source_url(reference: str, translation: str) -> str:
    return f"{API}{urllib.parse.quote(reference, safe=":,-")}?translation={translation}"


def entry_id(reference: str) -> str:
    """'1 Samuel 1:10' -> '1sa-1-10', 'Genesis 12:1-3' -> 'gen-12-1-3'."""
    book, _, numbers = reference.strip().rpartition(" ")
    prefix = re.match(r"\d+", book)
    letters = re.sub(r"[^a-z]", "", book.lower())
    head = (prefix.group(0) + letters[:2]) if prefix else letters[:3]
    return head + "-" + re.sub(r"[^0-9]+", "-", numbers).strip("-")


def clean_text(text: str) -> str:
    return re.sub(r"\s*\n\s*", " ", text).strip()


def _cache_file(reference: str, translation: str) -> Path:
    name = re.sub(r"[^a-z0-9]+", "-", reference.lower()).strip("-")
    return CACHE / translation / f"{name}.json"


def load_source(reference: str, translation: str = "kjv") -> dict:
    """The API response for a reference, from the cache or (politely) from the network."""
    translation = translation.lower()
    path = _cache_file(reference, translation)
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    pause = WAIT_SECONDS - (time.monotonic() - _last_request[0])
    if pause > 0 and _last_request[0]:
        time.sleep(pause)
    request = urllib.request.Request(source_url(reference, translation), headers={"User-Agent": "story-and-prayer-kit"})
    _last_request[0] = time.monotonic()
    with urllib.request.urlopen(request, timeout=30) as response:
        data = json.loads(response.read().decode("utf-8"))
    if not clean_text(data.get("text", "")):
        raise SystemExit(f"{reference}: the Bible API returned no text")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return data


def source_text(reference: str, translation: str = "kjv") -> str:
    return clean_text(load_source(reference, translation).get("text", ""))


def ledger_entry(reference: str, translation: str = "kjv", use: str = "quoted") -> dict:
    text = source_text(reference, translation)
    return {"id": entry_id(reference), "ref": reference, "translation": translation.upper(), "use": use,
            "text": text, "source": source_url(reference, translation.lower())}


def quoted_spans(text: str) -> list[str]:
    return [a or b for a, b in QUOTE.findall(text)]


def span_in(span: str, text: str) -> bool:
    """A contiguous verbatim span on word boundaries; only a trailing comma or period may differ."""
    wanted = normalize_quotes(span).rstrip(",.;:!? ").lstrip()
    if not wanted:
        return True
    pattern = r"(?<!\w)" + re.escape(wanted) + r"(?!\w)"
    return re.search(pattern, normalize_quotes(text)) is not None


def check(run: Path) -> list[str]:
    run = run_folder(run)
    problems: list[str] = []
    ledger = load_json(run / "scripture.json")
    entries = {entry["id"]: entry for entry in ledger.get("entries", [])}
    for entry in entries.values():
        try:
            truth = source_text(entry["ref"], entry.get("translation", ledger.get("translation", "kjv")))
        except (OSError, ValueError, SystemExit) as error:  # a network or API failure fails the check
            problems.append(f"{entry['id']}: cannot get the source for {entry['ref']} ({error})")
            continue
        if normalize_quotes(entry["text"]) != normalize_quotes(truth):
            problems.append(f"{entry['id']}: ledger text differs from the source for {entry['ref']}")
    episode = load_json(run / "episode.json")
    for scene in episode["scenes"]:
        for item in items(scene):
            label = f"{scene['id']}: \"{item['text'][:40]}\""
            owner = item.get("scripture")
            if owner and owner not in entries:
                problems.append(f"{label}: scripture id {owner} is not in the ledger")
            if owner in entries:
                for span in quoted_spans(item["text"]):
                    if not span_in(span, entries[owner]["text"]):
                        problems.append(f"{label}: quote not verbatim in {owner}: \"{span}\"")
            else:
                for span in quoted_spans(item["text"]):
                    if not any(span_in(span, e["text"]) for e in entries.values()):
                        problems.append(f"{label}: quoted span is in no ledger entry: \"{span}\"")
        if scene.get("type") == "scripture" and scene.get("ref") not in entries:
            problems.append(f"{scene['id']}: scripture scene ref {scene.get('ref')!r} is not in the ledger")
        for ref_id in scene.get("refs", []) or []:
            if ref_id not in entries:
                problems.append(f"{scene['id']}: refs id {ref_id} is not in the ledger")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    fetch = sub.add_parser("fetch")
    fetch.add_argument("reference")
    fetch.add_argument("--translation", default="kjv")
    fetch.add_argument("--use", default="quoted", choices=["quoted", "paraphrased"])
    sub.add_parser("check").add_argument("run", type=Path)
    options = parser.parse_args(argv)
    if options.command == "fetch":
        print(json.dumps(ledger_entry(options.reference, options.translation, options.use), indent=2,
                         ensure_ascii=False))
        return 0
    problems = check(options.run)
    for problem in problems:
        print("PROBLEM:", problem)
    print("scripture check:", f"{len(problems)} problem(s)" if problems else "ok")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
