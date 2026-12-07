#!/usr/bin/env python3
"""Opt-in group narration: one Gemini message per paragraph of consecutive sentences.

Reuses narrate_gemini.py (browser hook, read-aloud capture, fingerprint, assemble). A group take is
split back into the same per-sentence `voice/<id>.wav` + `<id>.txt` files at the silence nearest to
each sentence boundary (word timestamps from faster-whisper), so `assemble` and `timeline.json` are
unchanged. The audio is never stretched or pitch-shifted. Only the google-flow profile is used.

    PYTHONPATH=. python3 scripts/nine_dollar_popcorn/narrate_gemini_groups.py narration.json \
        --group-words 80 [--max-groups 3] [--pause 10]
"""
from __future__ import annotations

import argparse
import asyncio
import difflib
import functools
import json
import re
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from scipy.io import wavfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import narrate_gemini as ng  # noqa: E402

SR = ng.SR
LONG_REPLY_SECONDS = 420.0
FIRST_AUDIO_SECONDS = 90.0


def words_of(text: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", text.lower().replace("’", "'"))


def plan_groups(sentences: list[dict], target_words: int) -> list[list[dict]]:
    """Runs of consecutive sentences, each run reaching about `target_words` (never splitting a sentence)."""
    groups, current, count = [], [], 0
    for sentence in sentences:
        current.append(sentence)
        count += len(ng.spoken_text(sentence).split())
        if count >= target_words:
            groups.append(current)
            current, count = [], 0
    if current:
        groups.append(current)
    return groups


def missing_runs(script: dict, folder: Path) -> list[list[dict]]:
    """Maximal runs of consecutive sentences that have no take yet."""
    runs, run = [], []
    for sentence in script["sentences"]:
        if (folder / f"{sentence['id']}.wav").is_file():
            if run:
                runs.append(run)
            run = []
        else:
            run.append(sentence)
    if run:
        runs.append(run)
    return runs


_MODEL = None


def transcribe(path: Path) -> list[tuple[str, float, float]]:
    """Words with start/end seconds."""
    global _MODEL
    if _MODEL is None:
        from faster_whisper import WhisperModel

        try:
            _MODEL = WhisperModel("large-v3-turbo", device="cuda", compute_type="float16")
        except Exception:
            _MODEL = WhisperModel("large-v3-turbo", device="cpu", compute_type="int8", cpu_threads=4)
    segments, _ = _MODEL.transcribe(str(path), language="en", word_timestamps=True, beam_size=5,
                                    condition_on_previous_text=False)
    return [(w.word, w.start, w.end) for segment in segments for w in segment.words]


def quietest_point(data: np.ndarray, low: float, high: float) -> float:
    """Second of lowest energy (10 ms frames) between low and high."""
    frame = int(0.01 * SR)
    start, stop = max(0, int(low * SR)), min(len(data), int(high * SR))
    if stop - start < 2 * frame:
        return (low + high) / 2
    energy = [float(np.mean(data[i:i + frame] ** 2)) for i in range(start, stop - frame, frame)]
    smooth = np.convolve(energy, np.ones(3) / 3, mode="same")
    return (start + int(np.argmin(smooth)) * frame + frame / 2) / SR


def boundaries(group: list[dict], heard: list[tuple[str, float, float]], data: np.ndarray) -> list[float]:
    """Cut seconds between consecutive sentences, found by aligning heard words to the script."""
    expected, owner = [], []
    for index, sentence in enumerate(group):
        for word in words_of(ng.spoken_text(sentence)):
            expected.append(word)
            owner.append(index)
    got = [(words_of(w) or [""])[0] for w, _, _ in heard]
    matcher = difflib.SequenceMatcher(None, expected, got, autojunk=False)
    first, last = {}, {}
    matched = 0
    for block in matcher.get_matching_blocks():
        for offset in range(block.size):
            sentence_index = owner[block.a + offset]
            _, start, end = heard[block.b + offset]
            first.setdefault(sentence_index, start)
            last[sentence_index] = end
            matched += 1
    if matched < 0.9 * len(expected):
        raise ng.NarrationError(f"only {matched} of {len(expected)} words of the group were heard")
    cuts = []
    for index in range(len(group) - 1):
        if index not in last or index + 1 not in first:
            raise ng.NarrationError(f"no timestamps around sentence {group[index]['id']}")
        end, nxt = last[index], first[index + 1]
        cuts.append(quietest_point(data, end - 0.05, max(nxt + 0.05, end + 0.1)))
    return cuts


def trim(source: Path, target: Path) -> None:
    command = ["ffmpeg", "-y", "-v", "error", "-i", str(source), "-af",
               "silenceremove=start_periods=1:start_threshold=-48dB:start_silence=0.03,areverse,"
               "silenceremove=start_periods=1:start_threshold=-48dB:start_silence=0.05,areverse",
               "-ar", str(SR), "-ac", "1", str(target)]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode or not target.is_file():
        raise ng.NarrationError(f"ffmpeg could not trim {target.name}: {result.stderr[-200:]}")


def split_group(group: list[dict], wav: Path, folder: Path, work: Path) -> dict:
    """Write voice/<id>.wav and <id>.txt for every sentence; verify each by transcription."""
    rate, raw = wavfile.read(wav)
    data = raw.astype(np.float64) / 32768
    cuts = boundaries(group, transcribe(wav), data)
    edges = [0.0] + cuts + [len(data) / rate]
    report = []
    pieces = []
    for index, sentence in enumerate(group):
        piece = work / f"{sentence['id']}.cut.wav"
        wavfile.write(piece, rate, raw[int(edges[index] * rate):int(edges[index + 1] * rate)])
        target = work / f"{sentence['id']}.wav"
        trim(piece, target)
        piece.unlink()
        spoken = ng.spoken_text(sentence)
        seconds = len(wavfile.read(target)[1]) / rate
        heard = " ".join(w for w, _, _ in transcribe(target))
        score = difflib.SequenceMatcher(None, words_of(spoken), words_of(heard), autojunk=False).ratio()
        pace = len(spoken.split()) / max(0.05, seconds)
        report.append({"id": sentence["id"], "seconds": round(seconds, 2), "similarity": round(score, 3),
                       "pace": round(pace, 2), "heard": heard})
        pieces.append((sentence, target, score, pace))
    bad = [r["id"] for r, (_, _, score, pace) in zip(report, pieces) if score < 0.93 or not 1.3 <= pace <= 7.0]
    if bad:
        raise ng.NarrationError(f"split check failed for {','.join(bad)}")
    for sentence, target, _, _ in pieces:
        target.replace(folder / f"{sentence['id']}.wav")
        (folder / f"{sentence['id']}.txt").write_text(ng.spoken_text(sentence) + "\n", encoding="utf-8")
    return {"cuts": [round(c, 2) for c in cuts], "sentences": report}


async def run(sentence_groups: list[list[dict]], folder: Path, work: Path, pause: float, stats: Path) -> bool:
    from playwright.async_api import async_playwright

    ng.FIRST_AUDIO_WAIT = FIRST_AUDIO_SECONDS
    ng.last_reply = functools.partial(ng.last_reply, timeout=LONG_REPLY_SECONDS)
    port = ng.start_profile(ng.FLOW)
    async with async_playwright() as playwright:
        browser = await playwright.chromium.connect_over_cdp(f"http://127.0.0.1:{port}", timeout=60000)
        page = await browser.contexts[0].new_page()
        await page.add_init_script(ng.HOOK)
        try:
            await ng.open_chat(page)
            for group in sentence_groups:
                gid = f"g-{group[0]['id']}-{group[-1]['id']}"
                text = " ".join(" ".join(ng.spoken_text(s).split()) for s in group)
                done = False
                for attempt in (1, 2):
                    started = time.time()
                    row = {"group": gid, "words": len(text.split()), "attempt": attempt}
                    try:
                        pseudo = {"id": gid, "say": text, "text": text}
                        await ng.take(page, pseudo, work)
                        row.update(accepted=True, text_equal=True, send_to_audio_s=round(time.time() - started, 1))
                        row["split"] = split_group(group, work / f"{gid}.wav", folder, work)
                        row["split_ok"] = True
                        done = True
                    except ng.TrafficCheck:
                        row.update(accepted=False, stopped="robot check")
                        stats.open("a").write(json.dumps(row) + "\n")
                        ng.hand_to_owner(ng.FLOW)
                        return False
                    except Exception as error:
                        row.update(accepted=row.get("accepted", False), error=str(error)[:160],
                                   send_to_audio_s=round(time.time() - started, 1))
                        row["text_equal"] = "answered something else" not in str(error)
                        ng.log(f"{gid} attempt {attempt} failed: {str(error)[:140]}")
                    stats.open("a").write(json.dumps(row, ensure_ascii=False) + "\n")
                    if done:
                        ng.log(f"{gid} ok: {row['words']} words in {row['send_to_audio_s']} s, split {row['split']['cuts']}")
                        break
                    await ng.open_chat(page)
                await page.wait_for_timeout(pause * 1000)
        finally:
            await page.close()
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("script", type=Path)
    parser.add_argument("--group-words", type=int, required=True)
    parser.add_argument("--max-groups", type=int, default=0, help="stop after this many groups (0 = all)")
    parser.add_argument("--pause", type=float, default=10.0)
    parser.add_argument("--from-id", default="", help="skip missing sentences before this id (for example s013)")
    options = parser.parse_args()
    script = json.loads(options.script.read_text(encoding="utf-8"))
    out_dir = options.script.parent
    folder = out_dir / "voice"
    work = out_dir / "voice-groups"
    work.mkdir(exist_ok=True)
    groups = []
    for run_of_missing in missing_runs(script, folder):
        run_of_missing = [x for x in run_of_missing if x["id"] >= options.from_id]
        if not run_of_missing:
            continue
        groups += plan_groups(run_of_missing, options.group_words)
    if options.max_groups:
        groups = groups[:options.max_groups]
    ng.log(f"{len(groups)} group(s) of about {options.group_words} words")
    if groups and not asyncio.run(run(groups, folder, work, max(0.0, options.pause), work / "stats.jsonl")):
        raise SystemExit("Google's robot check stopped google-flow; a visible window is open for the owner.")
    left = [s["id"] for s in script["sentences"] if not (folder / f"{s['id']}.wav").is_file()]
    if left:
        print(f"{len(left)} sentence(s) still have no take")
        return
    result = ng.assemble(script, folder, out_dir)
    ng.log(f"narration.wav {result['duration']}s, {len(result['sentences'])} sentences -> {out_dir}")


if __name__ == "__main__":
    main()
