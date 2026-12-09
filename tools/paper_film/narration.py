"""The narrator's voice: bring the capture into the project and find when every word is spoken.

The voice is never sped up, slowed down or re-pitched. The timing step only listens: it aligns the script to
the audio (word by word) and measures the silence around every paragraph break, so that shots can be anchored
to words and extra breathing room can be added inside the narrator's own pauses.
"""

import json
import re
import shutil
import subprocess
import wave
from difflib import SequenceMatcher
from pathlib import Path

import numpy as np


def norm(word):
    return re.sub(r"[^a-z0-9']", "", word.lower().replace("’", "'"))


def paragraphs_of(script):
    return [line.strip() for line in script.strip().split("\n") if line.strip()]


def prepare(project, audio, script):
    """Copy the script and convert the narration to the working WAV (48 kHz mono)."""
    folder = project.work / "narration"
    folder.mkdir(parents=True, exist_ok=True)
    (project.work / "audio").mkdir(parents=True, exist_ok=True)
    text = "\n".join(paragraphs_of(open(script, encoding="utf-8").read())) + "\n"
    (folder / "script.txt").write_text(text, encoding="utf-8")
    kept = folder / ("narration" + "".join(c for c in str(audio)[str(audio).rfind("."):] if c.isalnum() or c == "."))
    if str(kept) != str(audio):
        shutil.copyfile(audio, kept)
    target = project.work / "audio" / "narration_48k.wav"
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(audio), "-ac", "1", "-ar", "48000", "-c:a", "pcm_s16le",
                    str(target)], check=True)
    for stale in ("words.json", "timing.json"):
        (folder / stale).unlink(missing_ok=True)
    return target


def transcribe(project, language="en"):
    """Word times from faster-whisper (cached in narration/words.json)."""
    cache = project.work / "narration" / "words.json"
    if cache.is_file():
        return json.loads(cache.read_text(encoding="utf-8"))
    from faster_whisper import WhisperModel
    import torch

    cuda = torch.cuda.is_available()
    model = WhisperModel("large-v3-turbo", device="cuda" if cuda else "cpu", compute_type="int8_float16" if cuda else "int8")
    segments, _ = model.transcribe(str(project.work / "audio" / "narration_48k.wav"), language=language, beam_size=5, vad_filter=True,
                                   word_timestamps=True, condition_on_previous_text=True)
    words = [{"w": w.word.strip(), "start": round(w.start, 3), "end": round(w.end, 3)} for s in segments for w in (s.words or [])]
    cache.write_text(json.dumps(words), encoding="utf-8")
    return words


def envelope(path):
    with wave.open(str(path), "rb") as source:
        rate = source.getframerate()
        samples = np.frombuffer(source.readframes(source.getnframes()), dtype="<i2").astype(np.float32) / 32768
    hop = rate // 100       # 10 ms
    frames = samples[: len(samples) // hop * hop].reshape(-1, hop)
    return np.sqrt((frames ** 2).mean(axis=1)), len(samples) / rate


def align(paragraphs, heard, rms, duration):
    """Timing table from the script paragraphs, the heard words [{w, start, end}] and the 10 ms loudness curve."""
    quiet = rms < max(0.004, np.percentile(rms, 20) * 1.5)
    script_words, owner, sentences = [], [], []
    for p, paragraph in enumerate(paragraphs):
        for sentence in re.findall(r"[^.!?]+[.!?]+|[^.!?]+$", paragraph):
            tokens = [t for t in (norm(t) for t in sentence.split()) if t]
            if not tokens:
                continue
            sentences.append({"p": p, "text": sentence.strip(), "first": len(script_words), "last": len(script_words) + len(tokens) - 1})
            script_words.extend(tokens)
            owner.extend([p] * len(tokens))
    matcher = SequenceMatcher(None, script_words, [norm(w["w"]) for w in heard], autojunk=False)
    start, end, matched = [None] * len(script_words), [None] * len(script_words), 0
    for block in matcher.get_matching_blocks():
        for k in range(block.size):
            start[block.a + k], end[block.a + k] = heard[block.b + k]["start"], heard[block.b + k]["end"]
            matched += 1
    known = [i for i, value in enumerate(start) if value is not None]
    for i in range(len(script_words)):      # words the recogniser missed sit evenly between their neighbours
        if start[i] is None:
            before = max((k for k in known if k < i), default=None)
            after = min((k for k in known if k > i), default=None)
            a = end[before] if before is not None else 0.0
            b = start[after] if after is not None else duration
            gap = (after if after is not None else len(script_words)) - (before if before is not None else -1)
            u = (i - (before if before is not None else -1)) / gap
            start[i] = a + (b - a) * u
            end[i] = min(b, start[i] + (b - a) / gap)

    def quiet_run(a, b):
        """The pause after a sentence: the longest quiet stretch that begins near the last word's end."""
        lo, hi = max(0, int((a - 0.30) * 100)), min(len(quiet), int((max(a, b) + 0.95) * 100))
        best, run_start = (0, lo), None
        for i in range(lo, hi + 1):
            if i < hi and quiet[i]:
                run_start = i if run_start is None else run_start
            elif run_start is not None:
                if i - run_start > best[0] and run_start <= int((max(a, b) + 0.40) * 100):
                    best = (i - run_start, run_start)
                run_start = None
        length, first = best
        if length >= 6:
            return (first + length / 2) / 100, length / 100
        lo, hi = max(0, int((a - 0.12) * 100)), min(len(rms) - 3, int((b + 0.15) * 100))
        if hi <= lo:
            return a, 0.0
        window = [rms[i:i + 3].mean() for i in range(lo, hi)]
        return (lo + int(np.argmin(window)) + 1.5) / 100, 0.0

    for sentence in sentences:
        sentence["start"], sentence["end"] = round(start[sentence["first"]], 3), round(end[sentence["last"]], 3)
    for a, b in zip(sentences, sentences[1:]):
        cut, silence = quiet_run(a["end"], b["start"])
        a["cut_after"], a["silence_after"] = round(cut, 3), round(silence, 3)
    sentences[-1]["cut_after"], sentences[-1]["silence_after"] = round(duration, 3), 0.0
    rows = []
    for p, paragraph in enumerate(paragraphs):
        mine = [s for s in sentences if s["p"] == p]
        rows.append({"p": p, "text": paragraph, "start": mine[0]["start"], "end": mine[-1]["end"], "words": len(paragraph.split()),
                     "cut_after": mine[-1]["cut_after"], "gap_after": mine[-1]["silence_after"]})
    return {"duration": duration, "matched": matched, "script_words": len(script_words), "heard_words": len(heard), "paragraphs": rows,
            "sentences": [{k: s[k] for k in ("p", "text", "start", "end", "cut_after", "silence_after")} for s in sentences],
            "words": [[owner[i], script_words[i], round(start[i], 3)] for i in range(len(script_words))]}


def time(project, log=print):
    """Write narration/timing.json and report how well the script was heard."""
    folder = project.work / "narration"
    paragraphs = paragraphs_of((folder / "script.txt").read_text(encoding="utf-8"))
    heard = transcribe(project, project.film.get("language", "en"))
    rms, duration = envelope(project.work / "audio" / "narration_48k.wav")
    table = align(paragraphs, heard, rms, duration)
    (folder / "timing.json").write_text(json.dumps(table, indent=1, ensure_ascii=False), encoding="utf-8")
    share = table["matched"] / max(1, table["script_words"])
    log(f"narration {duration:.2f}s; {len(paragraphs)} paragraphs; {table['matched']}/{table['script_words']} script words heard ({share:.1%})")
    if share < 0.9:
        log("WARNING: less than 90% of the script was recognised. The capture may be cut short or it may not be this script.")
    return table


def read_aloud(project, script, engine=None, log=print):
    """Generate narration locally with ZONOS3-Mini. Generation only: nothing is uploaded.

    ``engine`` is accepted for CLI compatibility and ignored: since 2026-12-09 every
    channel voice is the local ZONOS3 server (tools.ytbot.zonos), never ChatGPT/Gemini
    web audio. A capture that already exists is kept, so an interrupted run resumes.
    """
    folder = project.work / "narration"
    folder.mkdir(parents=True, exist_ok=True)
    for name in ("narration.aac", "narration.webm"):
        if (folder / name).is_file() and (folder / name).stat().st_size > 10000:
            log(f"narration already captured ({folder / name}); keeping it")
            return folder / name
    from tools.ytbot import zonos

    paragraphs = paragraphs_of(open(script, encoding="utf-8").read())
    channel = project.film.get("channel")
    kind = "short" if project.format == "tall" else "long"
    return zonos.narrate("\n\n".join(paragraphs), folder / "narration.aac",
                         channel_slug=channel, kind=kind)
