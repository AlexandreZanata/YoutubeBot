"""Narrate a script sentence by sentence with Gemini read-aloud, in parallel tabs.

    python3 scripts/nine_dollar_popcorn/narrate_gemini.py RUN_DIR/narration.json [--account vocal]
        [--profiles vocal,google-flow] [--tabs 2] [--pause 10] [--only s03,s07] [--assemble-only]

Each sentence is sent to Gemini on its own, with its delivery written into the text
(punctuation, pauses, emphasis), and the audio Gemini produces for "Ouvir" is taken straight
from the page as a file: nothing is recorded from the sound card, so several tabs can work at
once and every sentence is a clean take that can be regenerated alone. The takes are then
laid on one track with the pause each sentence asks for, and `timeline.json` records the exact
start and end of every sentence so the storyboard can be timed to the voice.

The voice is the Gemini read-aloud voice of the owner's signed-in session. It is never
time-stretched or pitch-shifted here: a take is only trimmed and placed.

Gemini runs in the owner's two signed-in Gemini sessions (`--profiles`: the `vocal` bot
profile and the Shorts engine's `google-flow` profile), which share the sentences so neither
carries the whole load. If Google shows its "unusual traffic" robot check on one of them, that
profile stops, its sentence goes to the other one, the takes already made are kept, and one
visible window opens on the stopped profile for the owner to clear by hand. This script never
answers that check and never retries past it.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from scipy.io import wavfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

SR = 48000
GEMINI_URL = "https://gemini.google.com/app"
# Episode 1 ran six tabs with no pause (about 8 messages a minute) and tripped Google's
# unusual-traffic check after about 165 messages in 25 minutes. The default is now two tabs and
# ten seconds between sentences, about 4.5 a minute. Every run appends its pace and outcome to
# RATE_LOG so the safe ceiling is learned from evidence, one step at a time.
FLOW = "google-flow"                      # the Gemini Shorts engine's own profile
DEFAULT_PROFILES = "vocal,google-flow"    # the owner's two Gemini sessions, sharing every episode
RATE_LOG = ROOT / ".local" / "ytbot" / "gemini-narration-rate.jsonl"
TROUBLE = ("something went wrong", "hard time fulfilling", "try again later")
HOOK = """
(() => {
  if (window.__takes) return;
  window.__takes = [];
  const create = URL.createObjectURL;
  URL.createObjectURL = function (thing) {
    const url = create.call(URL, thing);
    try {
      if (thing instanceof Blob && (thing.type || '').startsWith('audio')) {
        window.__takes.push({ blob: thing, type: thing.type, size: thing.size });
      }
    } catch (error) {}
    return url;
  };
  const play = HTMLMediaElement.prototype.play;
  HTMLMediaElement.prototype.play = function () {
    this.muted = true;            // the take is read from the blob; nothing needs to sound
    return play.apply(this, arguments);
  };
})();
"""
READ_TAKE = """
async (index) => {
  const bytes = new Uint8Array(await window.__takes[index].blob.arrayBuffer());
  let text = '';
  for (let i = 0; i < bytes.length; i += 0x8000) {
    text += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
  }
  return btoa(text);
}
"""


class NarrationError(RuntimeError):
    pass


class TrafficCheck(NarrationError):
    """Google is asking to confirm the requests are not automated. Never retried, never solved here."""


def spoken_text(sentence: dict) -> str:
    return sentence.get("say") or sentence["text"]


def clean(reply: str) -> str:
    """Gemini's reply without the interface label, quotes or stray spacing."""
    return " ".join(reply.replace("O Gemini disse", "").replace("Gemini said", "").split()).strip("\"\u201c\u201d ")


def adopt_existing(script: dict, folder: Path) -> None:
    """Sentence ids shift when a script is edited. Keep every take whose words are unchanged,
    under its new id, and drop the rest (including any take that is not the sentence at all)."""
    kept: dict[str, list[Path]] = {}
    for note in sorted(folder.glob("*.txt")):
        if note.with_suffix(".wav").is_file():
            kept.setdefault(clean(note.read_text(encoding="utf-8")), []).append(note)
    staging = folder / "adopted"
    staging.mkdir(exist_ok=True)
    for sentence in script["sentences"]:
        matches = kept.get(" ".join(spoken_text(sentence).split()), [])
        if matches:
            note = matches.pop(0)
            note.rename(staging / f"{sentence['id']}.txt")
            note.with_suffix(".wav").rename(staging / f"{sentence['id']}.wav")
    for stale in list(folder.glob("*.txt")) + list(folder.glob("*.wav")):
        stale.unlink()
    for item in staging.iterdir():
        item.rename(folder / item.name)
    staging.rmdir()


def log(message: str) -> None:
    print(f"[narrate] {message}", flush=True)


async def last_reply(page, previous: int, timeout: float = 120.0) -> str:
    """Wait for a new, finished model reply and return its text."""
    waited, stable, text = 0.0, 0, ""
    while waited < timeout:
        await page.wait_for_timeout(1500)
        waited += 1.5
        bubbles = page.locator("model-response")
        if await bubbles.count() <= previous:
            continue
        current = (await bubbles.last.inner_text()).strip()
        stable = stable + 1 if current and current == text else 0
        text = current
        if stable >= 2:
            return text
    raise NarrationError("Gemini did not answer in time")


async def click_listen(page) -> None:
    for label in ("Mostrar mais opções", "Show more options", "More"):
        button = page.get_by_label(label)
        if await button.count():
            await button.last.click()
            break
    else:
        raise NarrationError("the reply's options menu was not found")
    await page.wait_for_timeout(900)
    for label in ("Ouvir", "Listen"):
        item = page.get_by_text(label, exact=True)
        if await item.count():
            await item.last.click()
            return
    raise NarrationError("the Listen item was not found in the reply's menu")


async def take(page, sentence: dict, folder: Path) -> Path:
    """One sentence in, one audio file out."""
    spoken = spoken_text(sentence)
    editor = page.locator("div.ql-editor[contenteditable=true]").first
    if not await editor.count():
        raise NarrationError("Gemini composer not found; check the signed-in session")
    replies = await page.locator("model-response").count()
    await editor.click()
    await page.keyboard.insert_text("Repeat exactly this text, with no comments and no quotation marks:\n\n" + spoken)
    await page.wait_for_timeout(500)
    await page.keyboard.press("Enter")
    reply = await last_reply(page, replies)
    for _ in range(12):                       # a slow answer can look finished halfway through
        if clean(reply) == " ".join(spoken.split()):
            break
        await page.wait_for_timeout(1500)
        reply = (await page.locator("model-response").last.inner_text()).strip()
    else:
        if "/sorry/" in page.url:
            raise TrafficCheck("Google is showing its unusual-traffic check for Gemini")
        if any(mark in reply.lower() for mark in TROUBLE):
            await page.wait_for_timeout(45000)     # Gemini is pushing back: cool down before the retry
        raise NarrationError(f"Gemini answered something else: {clean(reply)[:60]!r}")
    before = await page.evaluate("() => window.__takes.length")
    await page.wait_for_timeout(1200)
    await click_listen(page)
    chunks, quiet = [], 0.0
    while quiet < 4.0 and (chunks or quiet < 30.0):
        await page.wait_for_timeout(500)
        count = await page.evaluate("() => window.__takes.length")
        if count > before + len(chunks):
            for index in range(before + len(chunks), count):
                chunks.append(base64.b64decode(await page.evaluate(READ_TAKE, index)))
            quiet = 0.0
        else:
            quiet += 0.5
        if chunks and quiet >= 2.5:
            break
    if not chunks:
        raise NarrationError(f"no audio came back for {sentence['id']}")
    parts = []
    for number, data in enumerate(chunks):
        raw = folder / f"{sentence['id']}.{number}.ogg"
        raw.write_bytes(data)
        parts.append(raw)
    target = folder / f"{sentence['id']}.wav"
    command = ["ffmpeg", "-y", "-v", "error"]
    for part in parts:
        command += ["-i", str(part)]
    joined = "".join(f"[{i}:a]" for i in range(len(parts))) + f"concat=n={len(parts)}:v=0:a=1,"
    command += ["-filter_complex", joined +
                "silenceremove=start_periods=1:start_threshold=-48dB:start_silence=0.03,areverse,"
                "silenceremove=start_periods=1:start_threshold=-48dB:start_silence=0.05,areverse",
                "-ar", str(SR), "-ac", "1", str(target)]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode or not target.is_file():
        raise NarrationError(f"ffmpeg could not decode {sentence['id']}: {result.stderr[-200:]}")
    for part in parts:
        part.unlink()
    rate, data = wavfile.read(target)
    pace = len(spoken.split()) / max(0.05, len(data) / rate)
    if not 1.3 <= pace <= 7.0:                # cut-off or runaway audio, never a normal read
        target.unlink()
        raise NarrationError(f"implausible pace {pace:.1f} words/s for {sentence['id']}")
    (folder / f"{sentence['id']}.txt").write_text(reply + "\n", encoding="utf-8")
    return target


async def open_chat(page) -> None:
    await page.goto(GEMINI_URL, timeout=90000)
    await page.wait_for_timeout(5000)
    if "/sorry/" in page.url:
        raise TrafficCheck("Google is showing its unusual-traffic check for Gemini")
    await page.keyboard.press("Escape")


async def worker(profile: str, context, queue: asyncio.Queue, folder: Path, failures: list, blocked: set,
                 pause: float) -> None:
    """One tab of one profile. A robot check stops that profile only; its sentence goes back
    to the queue so the other profile can record it."""
    page = await context.new_page()
    await page.add_init_script(HOOK)
    sentence = None
    try:
        await open_chat(page)
        while profile not in blocked:
            try:
                sentence = queue.get_nowait()
            except asyncio.QueueEmpty:
                return
            for attempt in (1, 2):
                try:
                    path = await take(page, sentence, folder)
                    log(f"{sentence['id']} ok via {profile} ({path.stat().st_size // 1024} KiB)")
                    sentence = None
                    await page.wait_for_timeout(pause * 1000)
                    break
                except TrafficCheck:
                    raise
                except Exception as error:  # one retry in a fresh chat, then report
                    log(f"{sentence['id']} attempt {attempt} failed on {profile}: {str(error)[:120]}")
                    if attempt == 2:
                        failures.append(sentence["id"])
                        sentence = None
                    else:
                        await open_chat(page)
    except TrafficCheck as error:
        blocked.add(profile)
        if sentence is not None:
            queue.put_nowait(sentence)
        log(f"{profile} stopped: {error}. Not retried; the owner clears it in a visible window.")
    finally:
        await page.close()


async def run_profiles(ports: dict[str, int], sentences: list[dict], folder: Path, tabs: int,
                       pause: float) -> tuple[list[str], set[str]]:
    from playwright.async_api import async_playwright

    queue: asyncio.Queue = asyncio.Queue()
    for sentence in sentences:
        queue.put_nowait(sentence)
    failures: list[str] = []
    blocked: set[str] = set()
    async with async_playwright() as playwright:
        contexts = {}
        for profile, port in ports.items():
            browser = await playwright.chromium.connect_over_cdp(f"http://127.0.0.1:{port}", timeout=60000)
            contexts[profile] = browser.contexts[0]
        while not queue.empty() and len(blocked) < len(contexts):
            await asyncio.gather(*(worker(profile, context, queue, folder, failures, blocked, pause)
                                   for profile, context in contexts.items() if profile not in blocked
                                   for _ in range(tabs)))
    return sorted(set(failures)), blocked


def start_profile(profile: str) -> int:
    """A hidden browser on the profile, and its debug port."""
    if profile == FLOW:
        from tools.ytbot.shorts_video import flow_browser

        flow_browser.ensure_hidden_flow_browser(url=GEMINI_URL)
        return flow_browser.FLOW_CDP_PORT
    from tools.ytbot import config, runtime
    from tools.ytbot.accounts_store import AccountStore

    AccountStore().activate(profile)
    runtime.start_hidden_chrome()
    if not _port_open(config.CDP_PORT):
        raise NarrationError(f"the '{profile}' profile is open in a visible window; close that window first")
    return config.CDP_PORT


def _port_open(port: int) -> bool:
    import socket

    with socket.socket() as probe:
        probe.settimeout(1.0)
        return probe.connect_ex(("127.0.0.1", port)) == 0


def hand_to_owner(profile: str) -> None:
    """The session contract for a robot check: one visible window on that profile, then stop."""
    reason = "Google asks to confirm it is not a robot (Gemini narration)"
    if profile == FLOW:
        from tools.ytbot.shorts_video import flow_browser

        flow_browser.open_visible_login(url=GEMINI_URL)
    else:
        from tools.ytbot import runtime
        from tools.ytbot.accounts_store import AccountStore

        AccountStore().activate(profile)
        runtime.request_login(GEMINI_URL, reason)
    subprocess.run(["notify-send", "YoutubeBot", f"Gemini ({profile}): verificação de robô. Resolva na janela aberta."],
                   check=False, timeout=5)
    log(f"a visible window is open on '{profile}' for the owner")


def generate(sentences: list[dict], folder: Path, tabs: int, profiles: list[str], pause: float) -> tuple[list[str], set[str]]:
    """Share the sentences between the profiles; hand any robot check to the owner."""
    import contextlib

    from tools.ytbot.accounts_store import AccountStore

    store = AccountStore()
    with contextlib.ExitStack() as locks:
        for profile in profiles:
            if profile != FLOW:
                locks.enter_context(store.profile_lock(profile))
        ports = {profile: start_profile(profile) for profile in profiles}
        started = time.time()
        failures, blocked = asyncio.run(run_profiles(ports, sentences, folder, tabs, pause))
        done = sum(1 for sentence in sentences if (folder / f"{sentence['id']}.wav").is_file())
        minutes = max(0.01, (time.time() - started) / 60)
        RATE_LOG.parent.mkdir(parents=True, exist_ok=True)
        with RATE_LOG.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps({"at": time.strftime("%Y-%m-%d %H:%M"), "profiles": profiles, "tabs_each": tabs,
                                     "pause": pause, "takes": done, "minutes": round(minutes, 1),
                                     "per_minute": round(done / minutes, 1),
                                     "outcome": "traffic-check" if blocked else "ok",
                                     "blocked": sorted(blocked)}) + "\n")
        for profile in sorted(blocked):
            hand_to_owner(profile)
    return failures, blocked


VOICE_FILE = ROOT / ".local" / "ytbot" / "gemini-voice.json"
VOICE_LINE = "This is Nine Dollar Popcorn. Everything has a price... Here's who sets it."


def fingerprint(path: Path) -> dict:
    """What identifies a voice in one take: length, pitch and the shape of its spectrum."""
    rate, data = wavfile.read(path)
    samples = data.astype(np.float64) / 32768
    frame, hop = int(0.04 * rate), int(0.01 * rate)
    window = np.hanning(frame)
    peak = np.abs(samples).max()
    pitches, spectra = [], []
    bands = np.geomspace(80, 8000, 25)
    frequencies = np.fft.rfftfreq(frame, 1 / rate)
    for start in range(0, len(samples) - frame, hop):
        piece = samples[start:start + frame] * window
        if np.sqrt(np.mean(piece ** 2)) < 0.03 * peak:
            continue
        power = np.abs(np.fft.rfft(piece)) ** 2
        spectra.append([np.log(power[(frequencies >= low) & (frequencies < high)].sum() + 1e-9)
                        for low, high in zip(bands[:-1], bands[1:])])
        correlation = np.correlate(piece, piece, "full")[frame - 1:]
        low, high = int(rate / 320), int(rate / 70)
        lag = low + int(np.argmax(correlation[low:high]))
        if correlation[lag] > 0.45 * correlation[0]:
            pitches.append(rate / lag)
    shape = np.mean(spectra, axis=0)
    return {"seconds": round(len(samples) / rate, 3), "pitch": round(float(np.median(pitches)), 1),
            "shape": [round(float(value), 3) for value in shape - shape.mean()]}


def same_voice(first: dict, second: dict) -> tuple[bool, str]:
    a, b = np.array(first["shape"]), np.array(second["shape"])
    likeness = float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b)))
    length = second["seconds"] / first["seconds"]
    pitch = second["pitch"] / first["pitch"]
    verdict = likeness >= 0.985 and 0.92 <= length <= 1.08 and 0.94 <= pitch <= 1.06
    return verdict, f"spectrum {likeness:.3f}, length x{length:.2f}, pitch x{pitch:.2f}"


def check_voices(profiles: list[str]) -> None:
    """Record the fixed line in each profile and compare it with the voice the owner approved."""
    reference = json.loads(VOICE_FILE.read_text(encoding="utf-8"))
    folder = VOICE_FILE.parent / "gemini-voice-check"
    folder.mkdir(parents=True, exist_ok=True)
    different = []
    for profile in profiles:
        target = folder / f"{profile}.wav"
        target.unlink(missing_ok=True)
        _, blocked = generate([{"id": profile, "text": VOICE_LINE}], folder, 1, [profile], 0.0)
        if blocked or not target.is_file():
            raise SystemExit(f"{profile}: no take for the voice check (robot check: {bool(blocked)})")
        matches, detail = same_voice(reference["fingerprint"], fingerprint(target))
        log(f"voice on {profile}: {'same as approved' if matches else 'DIFFERENT'} ({detail})")
        if not matches:
            different.append(profile)
    if different:
        raise SystemExit(f"these profiles do not speak with the approved voice: {', '.join(different)}. "
                         "Do not narrate with them until the owner sets the same voice.")


def assemble(script: dict, folder: Path, out_dir: Path) -> dict:
    """Lay the takes on one track with each sentence's pause and write the timeline."""
    lead = float(script.get("lead_in", 0.4))
    default_pause = float(script.get("pause", 0.28))
    pieces, timeline, cursor = [np.zeros(int(lead * SR))], [], lead
    takes = {}
    for sentence in script["sentences"]:
        rate, data = wavfile.read(folder / f"{sentence['id']}.wav")
        assert rate == SR
        takes[sentence["id"]] = data.astype(np.float64) / 32768
    # One static gain per take (at most 4 dB) so sentences sit at the same level.
    levels = {name: np.sqrt(np.mean(data[np.abs(data) > 0.02] ** 2)) for name, data in takes.items()}
    target = float(np.median(list(levels.values())))
    for sentence in script["sentences"]:
        data = takes[sentence["id"]] * float(np.clip(target / levels[sentence["id"]], 0.63, 1.58))
        pause = float(sentence.get("pause_after", default_pause))
        timeline.append({"id": sentence["id"], "start": round(cursor, 3), "end": round(cursor + len(data) / SR, 3),
                         "text": sentence["text"]})
        pieces += [data, np.zeros(int(pause * SR))]
        cursor += len(data) / SR + pause
    track = np.concatenate(pieces + [np.zeros(int(float(script.get("tail", 0.8)) * SR))])
    wavfile.write(out_dir / "narration.wav", SR, (np.clip(track, -1, 1) * 32767).astype(np.int16))
    result = {"duration": round(len(track) / SR, 3), "sentences": timeline}
    (out_dir / "timeline.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("script", type=Path, help="narration.json with the sentences")
    parser.add_argument("--tabs", type=int, default=2, help="Gemini tabs per profile (1 to 3)")
    parser.add_argument("--pause", type=float, default=10.0, help="seconds each tab waits between sentences")
    parser.add_argument("--profiles", default=DEFAULT_PROFILES,
                        help="comma-separated Gemini profiles that share the sentences (bot account ids or "
                             "google-flow); both of the owner's by default")
    parser.add_argument("--only", default="", help="comma-separated sentence ids to regenerate")
    parser.add_argument("--assemble-only", action="store_true", help="rebuild narration.wav from existing takes")
    parser.add_argument("--check-voice", action="store_true",
                        help="record one fixed line per profile and compare it with the approved voice, then exit")
    options = parser.parse_args()
    if options.check_voice:
        check_voices([name.strip() for name in options.profiles.split(",") if name.strip()])
        return
    script = json.loads(options.script.read_text(encoding="utf-8"))
    out_dir = options.script.parent
    folder = out_dir / "voice"
    folder.mkdir(exist_ok=True)
    wanted = {item for item in options.only.split(",") if item}
    adopt_existing(script, folder)
    for name in wanted:
        (folder / f"{name}.wav").unlink(missing_ok=True)
    todo = [s for s in script["sentences"]
            if (s["id"] in wanted) or (not wanted and not (folder / f"{s['id']}.wav").is_file())]
    if todo and not options.assemble_only:
        log(f"{len(todo)} sentence(s) in {min(options.tabs, len(todo))} tab(s)")
        profiles = [name.strip() for name in options.profiles.split(",") if name.strip()]
        failures, blocked = generate(todo, folder, max(1, min(3, options.tabs)), profiles, max(0.0, options.pause))
        left = [s["id"] for s in todo if not (folder / f"{s['id']}.wav").is_file()]
        if blocked:
            note = (f"Google's robot check stopped: {', '.join(sorted(blocked))}. A visible window is open on each "
                    "for the owner to clear by hand. ")
            if left:
                raise SystemExit(note + f"{len(left)} sentence(s) still have no audio; run the same command again "
                                        "after the owner closes the window(s).")
            log(note + "The other profile finished every sentence.")
        if failures:
            raise SystemExit(f"these sentences have no audio, run again with --only: {','.join(failures)}")
    result = assemble(script, folder, out_dir)
    log(f"narration.wav {result['duration']}s, {len(result['sentences'])} sentences -> {out_dir}")


if __name__ == "__main__":
    main()
