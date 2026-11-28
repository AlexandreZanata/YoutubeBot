"""Gemini web generation for Shorts: script, background image and read-aloud narration.

Uses the owner's Google Flow browser profile (the same Google account signed in for
Gemini), so no API key is required. The read-aloud audio is captured from an isolated
PulseAudio monitor, trimmed, and encoded as AAC for the existing Shorts renderer.
"""

from __future__ import annotations

import contextlib
import os
import subprocess
import time
from pathlib import Path

from . import config
from .shorts_video import flow_browser

GEMINI_URL = "https://gemini.google.com/app"
CDP_PORT = flow_browser.FLOW_CDP_PORT


class GeminiUnavailableError(RuntimeError):
    """Gemini could not produce the requested asset."""


class GeminiProfileUnavailableError(GeminiUnavailableError):
    """The shared browser or Gemini composer is unavailable."""


class GeminiCaptureUnavailableError(GeminiUnavailableError):
    """Gemini audio cannot be routed into the isolated monitor."""


def log(message: str) -> None:
    print(f"[gemini] {message}", flush=True)


def available() -> bool:
    """Report owned browser transport. The composer still verifies the session."""
    return flow_browser.configured_flow_browser_running()


@contextlib.contextmanager
def _session(playwright=None):
    """Reuse the caller's Playwright instance when one is already running."""
    if playwright is None:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as own, _session(own) as browser:
            yield browser
        return
    try:
        flow_browser.ensure_configured_flow_browser(GEMINI_URL)
    except (OSError, RuntimeError, ValueError) as error:
        raise GeminiProfileUnavailableError(str(error)) from error
    browser = playwright.chromium.connect_over_cdp(
        f"http://127.0.0.1:{CDP_PORT}", timeout=60000)
    try:
        yield browser
    finally:
        browser.close()


CAPTURE_SINK = "ytbot_gemini_capture"


def _ensure_capture_sink() -> str:
    """Create a private null sink so Gemini audio never mixes with ChatGPT playback."""
    try:
        sinks = subprocess.run(["pactl", "list", "short", "sinks"],
                               capture_output=True, text=True, timeout=10, check=True)
        names = {line.split()[1] for line in sinks.stdout.splitlines() if len(line.split()) > 1}
        if CAPTURE_SINK not in names:
            subprocess.run(["pactl", "load-module", "module-null-sink",
                            f"sink_name={CAPTURE_SINK}",
                            f"sink_properties=device.description={CAPTURE_SINK}"],
                           capture_output=True, text=True, timeout=15, check=True)
    except (OSError, subprocess.SubprocessError) as error:
        raise GeminiCaptureUnavailableError("the isolated PulseAudio sink is unavailable") from error
    return f"{CAPTURE_SINK}.monitor"


def _flow_chrome_pids() -> set[str]:
    result = subprocess.run(["ps", "-eo", "pid=,ppid=,comm=,args="], capture_output=True,
                            text=True, timeout=10, check=True)
    descendants: dict[str, set[str]] = {}
    roots = set()
    port = f"--remote-debugging-port={CDP_PORT}"
    for line in result.stdout.splitlines():
        fields = line.split(maxsplit=3)
        if len(fields) != 4:
            continue
        pid, parent, command, arguments = fields
        descendants.setdefault(parent, set()).add(pid)
        if ("chrome" in command or "chromium" in command) and port in arguments.split():
            roots.add(pid)
    pids = set()
    while roots:
        pid = roots.pop()
        pids.add(pid)
        roots.update(descendants.get(pid, set()) - pids)
    return pids


def _move_chrome_streams() -> list[tuple[str, str]]:
    """Route Flow Chrome audio, including its child audio-service process."""
    pids = _flow_chrome_pids()
    if not pids:
        return []
    listing = subprocess.run(["pactl", "list", "sink-inputs"], capture_output=True,
                             text=True, timeout=10, check=True,
                             env={**os.environ, "LC_ALL": "C"}).stdout
    moved = []
    current = previous_sink = ""
    for line in listing.splitlines():
        line = line.strip()
        if line.startswith("Sink Input #"):
            current = line.split("#", 1)[1]
            previous_sink = ""
        elif line.startswith("Sink: "):
            previous_sink = line.split(": ", 1)[1]
        elif current and previous_sink and line.startswith("application.process.id ="):
            pid = line.split("=", 1)[1].strip().strip('"')
            if pid in pids:
                result = subprocess.run(["pactl", "move-sink-input", current, CAPTURE_SINK],
                                        capture_output=True, timeout=10)
                if result.returncode == 0:
                    moved.append((current, previous_sink))
    return moved


def _route_capture(page) -> list[tuple[str, str]]:
    try:
        for _ in range(8):
            routed = _move_chrome_streams()
            if routed:
                return routed
            page.wait_for_timeout(500)
    except (OSError, subprocess.SubprocessError) as error:
        raise GeminiCaptureUnavailableError("PulseAudio could not route the Gemini stream") from error
    raise GeminiCaptureUnavailableError("no Gemini audio stream reached the isolated monitor")


def _trim_audio(source: Path, destination: Path) -> Path:
    command = [
        "ffmpeg", "-y", "-v", "error", "-i", str(source),
        "-af",
        "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.2,"
        "areverse,"
        "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.2,"
        "areverse",
        "-ar", "48000", "-ac", "1", "-c:a", "aac", "-b:a", "128k", str(destination),
    ]
    result = subprocess.run(command, capture_output=True, text=True, timeout=600)
    if result.returncode != 0:
        raise GeminiUnavailableError(f"narration trim failed: {(result.stderr or '')[-200:]}")
    if not destination.is_file() or destination.stat().st_size < 2048:
        raise GeminiCaptureUnavailableError("the isolated monitor produced no usable narration")
    return destination


def _open_chat(page) -> None:
    page.goto(GEMINI_URL, timeout=90000)
    page.wait_for_timeout(6000)
    page.keyboard.press("Escape")


def _send(page, prompt: str) -> None:
    editor = page.locator("div.ql-editor[contenteditable=true]").first
    if not editor.count():
        raise GeminiProfileUnavailableError("Gemini composer was not found; check the session")
    editor.click()
    page.keyboard.insert_text(prompt)
    page.wait_for_timeout(600)
    page.keyboard.press("Enter")


def _last_reply(page, timeout: int = 240) -> str:
    deadline = time.monotonic() + timeout
    previous = ""
    while time.monotonic() < deadline:
        page.wait_for_timeout(3000)
        bubbles = page.locator("model-response, .model-response-text")
        if bubbles.count():
            text = bubbles.last.inner_text().strip()
            if text and "O Gemini é uma IA" not in text and text == previous:
                return text
            previous = text
    raise GeminiUnavailableError("Gemini did not answer in time")


def generate_script(topic: str, language: str = "en", max_words: int = 130,
                    playwright=None) -> str:
    """Ask Gemini for the Short narration in the channel language."""
    with _session(playwright) as browser:
        context = browser.contexts[0]
        page = context.new_page()
        try:
            _open_chat(page)
            if language == "pt-BR":
                prompt = (
                    f"Escreva uma narração de Short de até {max_words} palavras em português do "
                    f"Brasil, em segunda pessoa, com imagens concretas, sem introdução, sem "
                    f"conclusão e sem hashtags. Tema: {topic}. Responda apenas com a narração.")
            else:
                prompt = (
                    f"Write a Short narration of up to {max_words} English words, second person, "
                    f"concrete images, no intro, no summary, no hashtags. Topic: {topic}. "
                    f"Return only the narration text.")
            _send(page, config.prompt("shorts.txt") + "\n\n" + prompt)
            text = _last_reply(page)
            return text
        finally:
            page.close()


def generate_image(prompt: str, destination: Path, playwright=None) -> Path:
    """Generate one vertical 9:16 image in Gemini and save the original size."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    with _session(playwright) as browser:
        page = browser.contexts[0].new_page()
        try:
            _open_chat(page)
            _send(page, prompt)
            deadline = time.time() + 240
            while time.time() < deadline:
                page.wait_for_timeout(4000)
                images = page.locator("img[src^='blob:']")
                if images.count():
                    images.last.hover()
                    page.wait_for_timeout(800)
                    with page.expect_download(timeout=90000) as info:
                        page.get_by_label("Baixar imagem no tamanho original").last.click()
                    info.value.save_as(destination)
                    if destination.is_file() and destination.stat().st_size > 20000:
                        return destination
                if "erro" in page.locator("body").inner_text().lower()[-500:]:
                    raise GeminiUnavailableError("Gemini image generation returned an error")
            raise GeminiUnavailableError("Gemini did not return an image in time")
        finally:
            page.close()


def read_aloud(text: str, destination: Path, *, timeout: int = 600,
               playwright=None) -> Path:
    """Read the text in Gemini and capture the audio from the private sink."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    with _session(playwright) as browser:
        monitor = _ensure_capture_sink()
        page = browser.contexts[0].new_page()
        raw = destination.with_suffix(".capture.wav")
        recorder = None
        routed = []
        try:
            _open_chat(page)
            _send(page, "Repeat the following text exactly, without comments:\n\n" + text)
            echoed = _last_reply(page)
            if echoed.split() != text.split():
                raise GeminiUnavailableError("Gemini read-aloud text differs from the validated narration")
            words = max(20, len(text.split()))
            record_seconds = min(timeout, int(words / 2.1) + 25)
            recorder = subprocess.Popen(
                ["ffmpeg", "-y", "-v", "error", "-f", "pulse", "-i", monitor,
                 "-t", str(record_seconds), "-ac", "1", "-ar", "48000", str(raw)],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            page.wait_for_timeout(1500)
            page.get_by_label("Mostrar mais opções").last.click()
            page.wait_for_timeout(1200)
            page.get_by_text("Ouvir", exact=True).last.click()
            routed = _route_capture(page)
            if recorder.wait(timeout=record_seconds + 60) != 0:
                raise GeminiCaptureUnavailableError("FFmpeg could not record the Gemini monitor")
        finally:
            if recorder is not None and recorder.poll() is None:
                recorder.kill()
                recorder.wait(timeout=5)
            for stream, prior_sink in routed:
                try:
                    subprocess.run(["pactl", "move-sink-input", stream, prior_sink],
                                   capture_output=True, timeout=5)
                except (OSError, subprocess.SubprocessError):
                    log("could not restore a Gemini playback stream")
            page.close()
    if not raw.is_file() or raw.stat().st_size < 4096:
        raise GeminiCaptureUnavailableError("Gemini read-aloud audio was not captured")
    return _trim_audio(raw, destination)


