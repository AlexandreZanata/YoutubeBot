"""Narrate a Story & Prayer script in ONE pass with ChatGPT web Read aloud (the default narrator).

    PYTHONPATH=. python3 scripts/story_and_prayer/narrate_chatgpt.py RUN/narration.json [--redo] [--align-only]

The whole text goes to ChatGPT in one message (the legacy profile: ChatGPT login plus the audio-capture
extension), Read aloud plays the reply in the voice the owner selected (Cove) and the extension records
it, exactly like the other channels' long videos. faster-whisper then gives every spoken word a
timestamp and each script sentence is laid over those words, which writes `narration.wav` (48 kHz mono,
0.3 s lead-in and 0.6 s tail, never sped up or edited) and `timeline.json` beside `narration.json`: the
same two files `narrate_gemini.py` writes, so the renderer and the packager do not change.

The Gemini sentence-by-sentence script stays as the alternative. Nothing here uploads or schedules.
`narrate-chatgpt.json` records the seconds each phase took, so the two narrators can be compared.
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

LEAD_IN, TAIL = 0.3, 0.6
MIN_COVERAGE, MIN_SENTENCE = 0.90, 0.6      # words matched overall, and per sentence
PROMPT = ("Repeat the following English narration verbatim, word for word, from the first word to the last "
          "word, keeping the paragraph breaks. Do not add any introduction, headings, notes, quotation marks "
          "or closing remarks. Output only the narration text itself:\n\n")


def spoken(sentence: dict) -> str:
    return sentence.get("say") or sentence["text"]


def tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+(?:'[a-z]+)?", text.lower().replace("’", "'"))


def script_text(script: dict) -> str:
    """The text ChatGPT reads: a sentence that asks for a long pause ends its paragraph."""
    parts, long_pause = [], float(script.get("pause", 0.5)) * 2
    for index, sentence in enumerate(script["sentences"]):
        parts.append(spoken(sentence).strip())
        last = index == len(script["sentences"]) - 1
        parts.append("" if last else ("\n\n" if float(sentence.get("pause_after", 0)) >= long_pause else " "))
    return "".join(parts)


def align(sentences: list[dict], words: list[dict]) -> tuple[list[dict], dict]:
    """Lay each script sentence over the recognised words: ({id, start, end, text} rows, quality report).

    Words are matched with difflib on their letters; a script word nobody recognised takes its time from
    the nearest matched neighbours, so one misheard word never moves a sentence."""
    script_tokens, owner = [], []
    for index, sentence in enumerate(sentences):
        for token in tokens(spoken(sentence)):
            script_tokens.append(token)
            owner.append(index)
    heard = [(tokens(word["word"]) or [""])[0] for word in words]
    matcher = difflib.SequenceMatcher(None, script_tokens, heard, autojunk=False)
    start = [None] * len(script_tokens)
    end = [None] * len(script_tokens)
    for block in matcher.get_matching_blocks():
        for offset in range(block.size):
            start[block.a + offset] = words[block.b + offset]["start"]
            end[block.a + offset] = words[block.b + offset]["end"]
    known = [i for i, value in enumerate(start) if value is not None]
    if not known:
        raise SystemExit("no spoken word matches the script: the recording is not this text")
    for i, value in enumerate(start):
        if value is not None:
            continue
        before = max((k for k in known if k < i), default=None)
        after = min((k for k in known if k > i), default=None)
        if before is None:
            start[i], end[i] = start[after], start[after]
        elif after is None:
            start[i], end[i] = end[before], end[before]
        else:
            fraction = (i - before) / (after - before)
            start[i] = end[before] + (start[after] - end[before]) * fraction
            end[i] = start[i]
    rows, floor = [], 0.0
    matched = [0] * len(sentences)
    for i in known:
        matched[owner[i]] += 1
    for index, sentence in enumerate(sentences):
        mine = [i for i, o in enumerate(owner) if o == index]
        first, last = start[mine[0]], max(end[i] for i in mine)
        first = max(first, floor)
        last = max(last, first + 0.05)
        rows.append({"id": sentence["id"], "start": round(first, 3), "end": round(last, 3), "text": sentence["text"]})
        floor = last
    count = [len(tokens(spoken(s))) or 1 for s in sentences]
    weak = [s["id"] for s, m, c in zip(sentences, matched, count) if m / c < MIN_SENTENCE]
    report = {"words": len(script_tokens), "matched": len(known), "coverage": round(len(known) / len(script_tokens), 3),
              "weak_sentences": weak}
    return rows, report


def duration(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True).stdout
    return float(out.strip())


def recognise(audio: Path) -> list[dict]:
    """Every spoken word with its time, through the model the bot already uses for subtitles."""
    from faster_whisper import WhisperModel
    try:
        import torch
        cuda = torch.cuda.is_available()
    except ImportError:
        cuda = False
    model = WhisperModel("large-v3-turbo", device="cuda" if cuda else "cpu",
                         compute_type="int8_float16" if cuda else "int8")
    # no carry-over between segments: one hallucinated or skipped stretch must not swallow the next ones
    segments, _ = model.transcribe(str(audio), language="en", beam_size=5, vad_filter=False, word_timestamps=True,
                                   condition_on_previous_text=False, no_speech_threshold=0.95,
                                   log_prob_threshold=None, compression_ratio_threshold=None)
    return [{"word": w.word, "start": w.start, "end": w.end} for s in segments for w in (s.words or [])]


def record(text: str, folder: Path, timings: dict) -> Path:
    """One ChatGPT message, then Read aloud captured by the extension (the bot's own capture)."""
    from playwright.sync_api import sync_playwright

    from tools.ytbot import channels, chat, runtime
    from tools.ytbot.accounts_store import AccountStore

    store = AccountStore()
    with store.profile_lock("legacy"):
        store.activate("legacy")
        channels.apply("nine-dollar-popcorn")
        runtime.start_hidden_chrome()
        with sync_playwright() as playwright:
            browser, context = runtime.connect_hidden(playwright)
            runtime.configure_downloads(browser)
            runtime.configure_extension(context)
            page = context.new_page()
            try:
                page.goto("https://chatgpt.com/", timeout=90000)
                page.wait_for_timeout(5000)
                began = time.time()
                chat.send_text(page, PROMPT + text)
                chat.wait_for_assistant(page, timeout=900)
                timings["chatgpt_reply_seconds"] = round(time.time() - began, 1)
                reply = chat.extract_assistant_text(page)
                if len(reply) < int(len(text) * 0.85):
                    raise SystemExit(f"ChatGPT returned {len(reply)} of {len(text)} characters: not reading a short copy")
                began = time.time()
                path = chat.capture_audio(page, context, folder, timeout=3600)
                timings["read_aloud_capture_seconds"] = round(time.time() - began, 1)
                return path
            finally:
                page.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("script", type=Path, help="narration.json with the sentences")
    parser.add_argument("--redo", action="store_true", help="record again even if narration.aac exists")
    parser.add_argument("--align-only", action="store_true", help="use the existing narration.aac")
    options = parser.parse_args(argv)
    script = json.loads(options.script.read_text(encoding="utf-8"))
    folder = options.script.resolve().parent
    timings: dict = {}
    started = time.time()
    raw = next((p for p in (folder / "narration.aac", folder / "narration.webm") if p.is_file() and p.stat().st_size > 10000), None)
    if raw is not None and options.redo and not options.align_only:
        for old in (folder / "narration.aac", folder / "narration.webm"):
            if old.is_file():
                old.rename(old.with_suffix(old.suffix + ".previous"))
        raw = None
    if raw is None:
        if options.align_only:
            raise SystemExit("--align-only needs an existing narration.aac")
        raw = record(script_text(script), folder, timings)
    else:
        print(f"[narrate-chatgpt] reusing {raw.name} ({raw.stat().st_size:,} bytes)", flush=True)
    padded = folder / "narration.wav"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(raw), "-af",
                    f"adelay={int(LEAD_IN * 1000)}:all=1,apad=pad_dur={TAIL}", "-ar", "48000", "-ac", "1", str(padded)],
                   check=True)
    began = time.time()
    words = recognise(padded)
    timings["alignment_seconds"] = round(time.time() - began, 1)
    (folder / "narration-words.json").write_text(json.dumps(words), encoding="utf-8")   # what was really spoken
    rows, report = align(script["sentences"], words)
    total = duration(padded)
    (folder / "timeline.json").write_text(json.dumps({"duration": round(total, 3), "sentences": rows}, indent=2) + "\n",
                                          encoding="utf-8")
    timings["total_seconds"] = round(time.time() - started, 1)
    summary = {"narrator": "chatgpt-web-read-aloud", "audio_seconds": round(total, 2), **report, "timings": timings}
    (folder / "narrate-chatgpt.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"[narrate-chatgpt] narration.wav {total:.1f} s, {len(rows)} sentences, coverage {report['coverage']:.0%}, "
          f"{timings['total_seconds']:.0f} s in all ({json.dumps(timings)})", flush=True)
    if report["coverage"] < MIN_COVERAGE or report["weak_sentences"]:
        print(f"[narrate-chatgpt] CHECK: coverage {report['coverage']:.0%}, weak sentences {report['weak_sentences']}: "
              "listen to them before rendering", flush=True)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
