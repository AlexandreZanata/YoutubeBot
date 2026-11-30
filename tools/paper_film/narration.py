"""The narrator's voice: bring the capture into the project and find when every word is spoken.

The voice is never sped up, slowed down or re-pitched. The timing step only listens: it aligns the script to
the audio (word by word) and measures the silence around every paragraph break, so that shots can be anchored
to words and extra breathing room can be added inside the narrator's own pauses.
"""

import json
import os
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


def sentences_of(paragraph):
    """The sentences of one paragraph, each keeping its closing quote. An ellipsis or a stop that is
    followed by a lower-case word is a pause inside the sentence, not its end."""
    pieces = [piece.strip() for piece in re.findall(r".+?(?:[.!?]+[\"'”’)\]]*(?=\s|$)|$)", paragraph.strip())
              if piece.strip()]
    sentences = []
    for piece in pieces:
        first = next((char for char in piece if char.isalpha()), "")
        if sentences and first and first.islower():
            sentences[-1] += " " + piece
        else:
            sentences.append(piece)
    return sentences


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
    """Capture the narration with the owner's approved voice. Generation only: nothing is uploaded.

    ``sentences`` is the default for Shorts and long films (owner decision 2026-11-30): Gemini reads the script
    one sentence at a time in the owner's two Gemini sessions and the takes are joined, so the voice is the
    same in every format, a sentence can be recorded again alone and no text is too long. ``gemini`` (the whole
    Short in one Read aloud) and ``chatgpt`` (the earlier long-film voice) remain for a film that must match an
    older one. A take or capture that already exists is kept, so an interrupted run never records twice.
    """
    engine = engine or project.film.get("voice", {}).get("engine") or "sentences"
    folder = project.work / "narration"
    folder.mkdir(parents=True, exist_ok=True)
    if engine == "sentences":
        return _read_aloud_sentences(project, paragraphs_of(Path(script).read_text(encoding="utf-8")), folder, log)
    for name in ("narration.aac", "narration.webm"):
        if (folder / name).is_file() and (folder / name).stat().st_size > 10000:
            log(f"narration already captured ({folder / name}); keeping it")
            return folder / name
    paragraphs = paragraphs_of(open(script, encoding="utf-8").read())
    if engine == "gemini":
        from tools.ytbot import gemini

        return gemini.read_aloud(" ".join(paragraphs), folder / "narration.aac")
    return _read_aloud_chatgpt(project, paragraphs, folder, log)


def narration_script(paragraphs, sentence_gap=0.32, paragraph_gap=0.6):
    """The script as one entry per sentence, with the silence that follows each one."""
    entries = []
    for p, paragraph in enumerate(paragraphs):
        pieces = sentences_of(paragraph)
        for k, text in enumerate(pieces):
            entries.append({"id": f"p{p:03d}s{k:02d}", "text": text,
                            "pause_after": paragraph_gap if k == len(pieces) - 1 else sentence_gap})
    return {"lead_in": 0.1, "pause": sentence_gap, "tail": 0.25, "sentences": entries}


def _read_aloud_sentences(project, paragraphs, folder, log):
    """One Gemini take per sentence, shared between the owner's two Gemini sessions, then joined.

    The film file may tune it: ``"voice": {"profiles": ["vocal", "google-flow"], "tabs": 2, "pause": 10,
    "sentence_gap": 0.32, "paragraph_gap": 0.6}``. The gaps are the narrator's own short breaths; the film's
    ``"pauses"`` still add the breathing room between paragraphs afterwards. If Google shows a robot check on a
    profile, the engine stops that profile, opens one visible window on it for the owner and goes on with the
    other; this function raises when sentences are still missing so that nothing is timed on a partial voice.
    """
    from tools.ytbot import sentence_voice

    settings = project.film.get("voice", {})
    script = narration_script(paragraphs, float(settings.get("sentence_gap", 0.32)),
                              float(settings.get("paragraph_gap", 0.6)))
    (folder / "sentences.json").write_text(json.dumps(script, indent=1, ensure_ascii=False), encoding="utf-8")
    takes = folder / "voice"
    takes.mkdir(exist_ok=True)
    sentence_voice.adopt_existing(script, takes)        # takes follow their words when the script is edited
    missing = [s for s in script["sentences"] if not (takes / f"{s['id']}.wav").is_file()]
    if missing:
        profiles = list(settings.get("profiles") or sentence_voice.DEFAULT_PROFILES.split(","))
        log(f"recording {len(missing)} of {len(script['sentences'])} sentences with Gemini ({', '.join(profiles)})")
        _, blocked = sentence_voice.generate(missing, takes, int(settings.get("tabs", 2)), profiles,
                                             float(settings.get("pause", 10.0)))
        left = [s["id"] for s in script["sentences"] if not (takes / f"{s['id']}.wav").is_file()]
        if left:
            reason = (f"Google's robot check stopped {', '.join(sorted(blocked))}: a visible window is open for the "
                      "owner to clear it. " if blocked else "")
            raise RuntimeError(f"{reason}{len(left)} sentence(s) still have no voice ({', '.join(left[:6])}...). "
                               "The takes already made are kept; run the same command again.")
    result = sentence_voice.assemble(script, takes, folder)
    log(f"voice joined from {len(result['sentences'])} sentence takes: {result['duration']:.1f}s")
    return folder / "narration.wav"


def _read_aloud_chatgpt(project, paragraphs, folder, log):
    """ChatGPT repeats the script word for word, then Read aloud is captured by the bot's own extension."""
    from playwright.sync_api import sync_playwright

    from tools.ytbot import channels, chat, config, runtime
    from tools.ytbot.accounts_store import AccountStore

    script = "\n\n".join(paragraphs)
    channel = project.film.get("channel")
    if channel:
        channels.apply(channel)
    if not config.EXT_PATH.is_dir() or (config.ROOT / ".local").is_symlink():
        raise RuntimeError(
            "ChatGPT Read aloud can only be captured from the main checkout: the capture extension loaded in the legacy "
            "browser is identified by that checkout's dist/chrome path. Capture there and pass the file with --audio.")
    store = AccountStore()
    store.activate("legacy")                       # generation always uses the main profile
    # a checkout whose .local is a link must name the profile exactly as the browser that is already running does
    config.PROFILE = Path(os.path.realpath(config.PROFILE))
    prompt = ("Repeat the narration below exactly, word for word, keeping every sentence, the punctuation and the paragraph "
              "breaks. Do not add a title, an introduction, a comment or a closing line. Do not change, shorten or improve "
              "anything. Output only the narration text.\n\n" + script)
    with store.generation_slots(), sync_playwright() as playwright:
        runtime.start_hidden_chrome()
        browser, context = runtime.connect_hidden(playwright)
        runtime.configure_downloads(browser)
        runtime.configure_extension(context)
        page = context.new_page()
        try:
            page.goto("https://chatgpt.com/", wait_until="domcontentloaded", timeout=90000)
            page.wait_for_timeout(6000)
            chat.dismiss_notice(page)
            chat.ensure_logged_in(page)
            chat.send_text(page, prompt)
            chat.wait_for_assistant(page, timeout=900)
            spoken = chat.extract_assistant_text(page)
            wanted, got = [norm(w) for w in script.split()], [norm(w) for w in spoken.split()]
            ratio = SequenceMatcher(None, [w for w in wanted if w], [w for w in got if w], autojunk=False).ratio()
            (folder / "spoken.txt").write_text(spoken, encoding="utf-8")
            (folder / "conversation.txt").write_text(page.url, encoding="utf-8")
            log(f"ChatGPT returned {len(got)} words; similarity to the script {ratio:.4f}")
            if ratio < 0.985:
                raise RuntimeError("ChatGPT did not return the script word for word; stopping before Read aloud")
            return chat.capture_audio(page, context, folder, timeout=2400)
        finally:
            try:
                page.close()
            except Exception:
                pass
