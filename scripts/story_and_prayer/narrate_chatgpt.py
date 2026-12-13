"""Narrate a Story & Prayer script with local ZONOS3-Mini (owner decision 2026-12-09).

    PYTHONPATH=. python3 scripts/story_and_prayer/narrate_chatgpt.py RUN/narration.json [--redo] [--align-only]

The file name is historical: narration comes from the local ZONOS3-Mini server (Thaddeus,
tools.ytbot.zonos), like every other channel. faster-whisper then gives every spoken word a
timestamp and each script sentence is laid over those words, which writes `narration.wav` (48 kHz mono,
0.3 s lead-in and 0.6 s tail, never sped up or edited) and `timeline.json` beside `narration.json`: the
same two files `narrate_gemini.py` writes, so the renderer and the packager do not change.

Nothing here uploads or schedules. `narrate-chatgpt.json` records the seconds each phase took.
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


CUDA_FAILURE_MARKERS = ("cuda", "out of memory", "cublas", "cudnn")


def _transcribe(audio: Path, device: str, compute_type: str, vad: bool = False) -> list[dict]:
    from faster_whisper import WhisperModel
    model = WhisperModel("large-v3-turbo", device=device, compute_type=compute_type)
    # no carry-over between segments: one hallucinated or skipped stretch must not swallow the next ones
    options = dict(language="en", beam_size=5, word_timestamps=True, condition_on_previous_text=False)
    if vad:
        # the stretch the first pass skipped: Whisper's own thresholds and the voice-activity filter are what hear it
        segments, _ = model.transcribe(str(audio), vad_filter=True, **options)
    else:
        segments, _ = model.transcribe(str(audio), vad_filter=False, no_speech_threshold=0.95, log_prob_threshold=None,
                                       compression_ratio_threshold=None, **options)
    return [{"word": w.word, "start": w.start, "end": w.end} for s in segments for w in (s.words or [])]


def recognise(audio: Path, vad: bool = False) -> list[dict]:
    """Every spoken word with its time, through the model the bot already uses for subtitles.

    The 8 GB GPU is shared with the ZONOS server and other programs, so a CUDA out-of-memory error is retried once on
    the CPU (slower, never fatal): the recording itself is already on disk and must not be lost to the alignment."""
    try:
        import torch
        cuda = torch.cuda.is_available()
    except ImportError:
        cuda = False
    if cuda:
        try:
            return _transcribe(audio, "cuda", "int8_float16", vad)
        except RuntimeError as error:
            if not any(marker in str(error).lower() for marker in CUDA_FAILURE_MARKERS):
                raise
            print(f"[narrate-chatgpt] the GPU failed for the alignment ({str(error)[:80]}); retrying on the CPU", flush=True)
    return _transcribe(audio, "cpu", "int8", vad)


MISSING_SPEECH_SECONDS = 6.0   # a stretch with no recognised word that is longer than any pause of the narration
MIN_WORDS_PER_SECOND = 1.5      # a recovered stretch with fewer words than this is tried again from another start


def _fill(audio: Path, words: list[dict], begin: float, end: float) -> list[dict]:
    """Recognise one stretch of the recording on its own; the words come back with times from the start of `audio`."""
    piece = audio.with_name("narration-gap.wav")
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{begin:.2f}", "-t", f"{end - begin:.2f}",
                    "-i", str(audio), "-ar", "16000", "-ac", "1", str(piece)], check=True)
    try:
        more = recognise(piece, vad=True)   # the voice-activity filter is what makes it hear a stretch it skipped
    finally:
        piece.unlink(missing_ok=True)
    return [{**w, "start": round(w["start"] + begin, 2), "end": round(w["end"] + begin, 2)} for w in more]


def recover_gaps(audio: Path, words: list[dict], total: float) -> list[dict]:
    """Recognise again every long stretch the first pass left without words, at the end or in the middle.

    Whisper sometimes ends or skips a stretch after a long pause (for example after the prayer's "Amen.") and drops the
    blessing that follows, although the audio holds it; those sentences then get no timing. A stretch with no word that is
    longer than the tail padding plus 6 seconds cannot be a pause, so transcribe it on its own and add its words."""
    if not words:
        return words
    result = list(words)
    edges = [(a["end"], b["start"]) for a, b in zip(words, words[1:])] + [(words[-1]["end"], total - TAIL)]
    for left, right in edges:
        if right - left < MISSING_SPEECH_SECONDS:
            continue
        # Whisper's fallback sampling makes this pass vary with the exact start of the cut: try a few starts and keep the
        # fullest transcript (narration runs at about 2.5 words a second), stopping at the first one that is plausible.
        best: list[dict] = []
        for lead in (0.3, 0.5, 1.0, 0.2, 1.5):
            found = [w for w in _fill(audio, words, max(0.0, left - lead), min(total, right + 0.3))
                     if left - 0.01 <= w["start"] and w["end"] <= right + 0.3]
            if len(found) > len(best):
                best = found
            if len(best) >= MIN_WORDS_PER_SECOND * (right - left):
                break
        print(f"[narrate-chatgpt] no word between {left:.1f} s and {right:.1f} s; recovered {len(best)} more words",
              flush=True)
        result.extend(best)
    return sorted(result, key=lambda w: w["start"])


def record(text: str, folder: Path, timings: dict) -> Path:
    """Local ZONOS3-Mini narration (tools.ytbot.zonos); fails loud if the server is down."""
    from tools.ytbot import zonos

    began = time.time()
    path = zonos.narrate(text, folder / "narration.aac", channel_slug="story-and-prayer", kind="long")
    timings["zonos_seconds"] = round(time.time() - began, 1)
    return path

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
    words = recover_gaps(padded, recognise(padded), duration(padded))
    timings["alignment_seconds"] = round(time.time() - began, 1)
    (folder / "narration-words.json").write_text(json.dumps(words), encoding="utf-8")   # what was really spoken
    rows, report = align(script["sentences"], words)
    total = duration(padded)
    (folder / "timeline.json").write_text(json.dumps({"duration": round(total, 3), "sentences": rows}, indent=2) + "\n",
                                          encoding="utf-8")
    timings["total_seconds"] = round(time.time() - started, 1)
    summary = {"narrator": "zonos3-mini-local", "audio_seconds": round(total, 2), **report, "timings": timings}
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
