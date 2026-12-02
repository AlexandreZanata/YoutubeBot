"""Playwright CDP driver for Gemini Read-Aloud voices and Gemini Create Music SFX/ambient."""

from __future__ import annotations

import base64
import os
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

GEMINI_URL = "https://gemini.google.com/app"
CAPTURE_SINK = "tbg_game_audio_capture"

_AUDIO_HOOK_JS = """() => {
  if (window.__gameAudioHookInstalled) return;
  window.__gameAudioHookInstalled = true;
  window.__gameAudioBlobs = [];
  const pushBytes = (bytes, mime) => {
    try {
      const u8 = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
      let bin = "";
      for (let i = 0; i < u8.length; i += 8192) {
        bin += String.fromCharCode(...u8.subarray(i, i + 8192));
      }
      window.__gameAudioBlobs.push({
        type: mime || "audio/mpeg",
        dataUrl: "data:" + (mime || "audio/mpeg") + ";base64," + btoa(bin)
      });
    } catch (_) {}
  };
  const origCreate = URL.createObjectURL.bind(URL);
  URL.createObjectURL = function(obj) {
    const url = origCreate(obj);
    try {
      if (obj && typeof obj.type === "string" && obj.type.startsWith("audio/")) {
        const reader = new FileReader();
        reader.onload = () => window.__gameAudioBlobs.push({
          url, type: obj.type, dataUrl: reader.result
        });
        reader.readAsDataURL(obj);
      }
    } catch (_) {}
    return url;
  };
  const origDecode = BaseAudioContext.prototype.decodeAudioData;
  BaseAudioContext.prototype.decodeAudioData = function(buf, ...rest) {
    try { if (buf && buf.byteLength > 512) pushBytes(buf.slice(0), "audio/mpeg"); } catch (_) {}
    return origDecode.call(this, buf, ...rest);
  };
  const OrigAudio = window.Audio;
  window.Audio = function(src) {
    const el = new OrigAudio(src);
    try {
      el.muted = true;
      if (typeof src === "string" && src.startsWith("data:audio/")) {
        window.__gameAudioBlobs.push({ url: src.slice(0, 32), type: "audio/data", dataUrl: src });
      }
    } catch (_) {}
    return el;
  };
  window.Audio.prototype = OrigAudio.prototype;
  const origPlay = HTMLMediaElement.prototype.play;
  HTMLMediaElement.prototype.play = function(...args) {
    try {
      this.muted = true;
      const src = this.currentSrc || this.src || "";
      if (src.startsWith("data:audio/")) {
        window.__gameAudioBlobs.push({ url: src.slice(0, 32), type: "audio/data", dataUrl: src });
      }
    } catch (_) {}
    return origPlay.apply(this, args);
  };
}"""

_BLOCK_PHRASES = (
    "unusual traffic",
    "tráfego incomum",
    "verify you are human",
    "verifique se você é humano",
    "i'm not a robot",
    "não sou um robô",
    "captcha",
    "recaptcha",
)


class GeminiBlockedError(RuntimeError):
    """Raised immediately if Google presents a robot check, CAPTCHA, or login gate."""


class GeminiGenerationError(RuntimeError):
    """Raised when Gemini fails to return audio within the expected timeout."""


@dataclass
class GeminiAudioDriver:
    """Rate-limited multi-profile CDP driver targeting signed-in Gemini sessions."""

    cdp_en: list[int] | int = 9306
    cdp_pt: list[int] | int = 9345
    min_pause_s: float = 10.5
    timeout_s: float = 180.0
    _last_request_at: dict[int, float] = field(default_factory=dict)
    _rr_cursor: dict[str, int] = field(default_factory=dict)

    def _ports_for(self, key: str, raw: list[int] | int) -> list[int]:
        if isinstance(raw, int):
            return [raw]
        return list(raw) if raw else ([9345] if key == "pt" else [9306])

    def port_for(self, locale: str, mode: str) -> int:
        key = "pt" if (mode == "read_aloud" and locale.lower().startswith("pt")) else "en"
        ports = self._ports_for(key, self.cdp_pt if key == "pt" else self.cdp_en)
        idx = self._rr_cursor.get(key, 0) % len(ports)
        self._rr_cursor[key] = idx + 1
        return ports[idx]

    def _pace(self, port: int) -> None:
        last = self._last_request_at.get(port)
        if last is not None:
            wait = self.min_pause_s - (time.monotonic() - last)
            if wait > 0:
                time.sleep(wait)
        self._last_request_at[port] = time.monotonic()

    def _check_not_blocked(self, page: Any) -> None:
        url = (page.url or "").lower()
        if "accounts.google.com" in url or "sorry/index" in url:
            raise GeminiBlockedError(f"Gemini session requires sign-in or verification ({url})")
        snippet = (page.locator("body").inner_text(timeout=5000) or "")[:2000].lower()
        for marker in _BLOCK_PHRASES:
            if marker in snippet:
                raise GeminiBlockedError(f"Gemini blocked by anti-bot check ({marker!r}); stopping cleanly")

    def _open_fresh_tab(self, playwright: Any, port: int) -> tuple[Any, Any]:
        browser = playwright.chromium.connect_over_cdp(f"http://127.0.0.1:{port}", timeout=15000)
        if not browser.contexts:
            browser.close()
            raise GeminiGenerationError(f"No browser context open on CDP port {port}")
        page = browser.contexts[0].new_page()
        page.add_init_script(_AUDIO_HOOK_JS)
        page.goto(GEMINI_URL, wait_until="domcontentloaded", timeout=45000)
        page.wait_for_timeout(4500)
        page.keyboard.press("Escape")
        page.wait_for_timeout(400)
        self._check_not_blocked(page)
        editor = page.locator("div.ql-editor[contenteditable=true]").first
        if not editor.count():
            page.close()
            browser.close()
            raise GeminiBlockedError(f"Gemini composer unavailable on CDP port {port} (check login)")
        return browser, page

    def generate_music(self, prompt: str, destination: Path, *, port: int | None = None, playwright: Any = None) -> Path:
        """Use Gemini Create Music tool to synthesize ambient/SFX track and save MP3 cleanly."""
        target_port = port or self.port_for("en-US", "music_gen")
        destination.parent.mkdir(parents=True, exist_ok=True)
        self._pace(target_port)

        if playwright is None:
            from playwright.sync_api import sync_playwright

            with sync_playwright() as own:
                return self.generate_music(prompt, destination, port=target_port, playwright=own)

        browser, page = self._open_fresh_tab(playwright, target_port)
        try:
            self._click_first(page, [
                page.get_by_label("Upload & tools"),
                page.get_by_label("Envio e ferramentas"),
            ], "Gemini tools menu button")
            page.wait_for_timeout(900)
            overlay = page.locator(".cdk-overlay-container")
            self._click_first(page, [
                overlay.get_by_text("Create music", exact=True),
                overlay.get_by_text("Criar música", exact=True),
            ], "Create music tool item")
            page.wait_for_timeout(1200)

            editor = page.locator("div.ql-editor[contenteditable=true]").first
            editor.click(force=True)
            page.keyboard.insert_text(prompt)
            page.wait_for_timeout(600)
            page.keyboard.press("Enter")

            start = time.monotonic()
            deadline = start + self.timeout_s
            while time.monotonic() < deadline:
                page.wait_for_timeout(3000)
                self._check_not_blocked(page)
                dl_btn = page.locator(
                    "model-response button[aria-label='Download track'], "
                    "model-response button[aria-label*='Download' i], "
                    "model-response button[aria-label*='Baixar' i], "
                    "model-response button[aria-label*='Fazer download' i]"
                ).last
                if dl_btn.count():
                    dl_btn.click(timeout=10000)
                    page.wait_for_timeout(800)
                    with page.expect_download(timeout=60000) as dinfo:
                        self._click_first(page, [
                            overlay.get_by_text("Audio only", exact=True),
                            overlay.get_by_text("Somente áudio", exact=True),
                            overlay.get_by_text("Apenas áudio", exact=True),
                            overlay.get_by_text("MP3 track", exact=True),
                        ], "Audio only download menu entry")
                    dinfo.value.save_as(destination)
                    if destination.is_file() and destination.stat().st_size >= 4096:
                        return destination
                # Fail fast if Gemini answered in long prose instead of invoking Create music.
                if time.monotonic() - start >= 25.0:
                    resp_loc = page.locator("model-response")
                    if resp_loc.count():
                        body_txt = resp_loc.last.inner_text().strip()
                        has_play = resp_loc.last.locator("button[aria-label*='Play' i], button[aria-label*='Reproduzir' i]").count() > 0
                        if len(body_txt) > 220 and not has_play:
                            raise GeminiGenerationError(
                                f"Gemini replied with text instead of audio on CDP {target_port}: {body_txt[:200]}"
                            )
            raise GeminiGenerationError(f"Gemini music generation timed out for {destination.name}")
        finally:
            page.close()
            browser.close()

    def generate_read_aloud(
        self,
        text: str,
        locale: str,
        destination: Path,
        *,
        port: int | None = None,
        playwright: Any = None,
    ) -> Path:
        """Synthesize verbatim voice line via Gemini Read-Aloud blob hook without audio loopback."""
        target_port = port or self.port_for(locale, "read_aloud")
        destination.parent.mkdir(parents=True, exist_ok=True)
        self._pace(target_port)

        if playwright is None:
            from playwright.sync_api import sync_playwright

            with sync_playwright() as own:
                return self.generate_read_aloud(
                    text, locale, destination, port=target_port, playwright=own
                )

        browser, page = self._open_fresh_tab(playwright, target_port)
        try:
            is_pt = locale.lower().startswith("pt")
            if is_pt:
                prompt = (
                    "Repita exatamente a frase abaixo em português brasileiro, sem comentários, "
                    f"sem aspas e sem alterações:\n\n{text}"
                )
            else:
                prompt = (
                    "Repeat the exact line below in English, without comments, without quotes, "
                    f"and without changes:\n\n{text}"
                )
            editor = page.locator("div.ql-editor[contenteditable=true]").first
            editor.click(force=True)
            page.keyboard.insert_text(prompt)
            page.wait_for_timeout(600)
            page.keyboard.press("Enter")

            self._wait_for_reply(page)
            self._click_first(page, [
                page.locator("model-response button[aria-label='Mostrar mais opções']").last,
                page.locator("model-response button[aria-label='Show more options']").last,
                page.locator("model-response button[aria-label='More options']").last,
                page.locator("model-response button[aria-label*='opções' i]").last,
                page.locator("model-response button[aria-label*='options' i]").last,
            ], "Read-Aloud options button")
            page.wait_for_timeout(900)
            self._click_first(page, [
                page.get_by_role("menuitem", name="Ouvir").last,
                page.get_by_role("menuitem", name="Listen").last,
                page.get_by_text("Ouvir", exact=True).last,
                page.get_by_text("Listen", exact=True).last,
            ], "Listen / Ouvir button")

            # Wait briefly for digital blob hook; otherwise capture isolated PipeWire null sink.
            for _ in range(5):
                page.wait_for_timeout(400)
                blobs = page.evaluate("() => window.__gameAudioBlobs || []")
                if blobs:
                    data_url = blobs[-1].get("dataUrl", "")
                    if "," in data_url:
                        _, b64 = data_url.split(",", 1)
                        raw = base64.b64decode(b64)
                        if len(raw) >= 1024:
                            destination.write_bytes(raw)
                            return destination

            monitor = _ensure_capture_sink()
            record_s = min(20, max(9, int(len(text.split()) / 1.4) + 6))
            raw_wav = destination.with_suffix(".wav")
            routed: list[tuple[str, str]] = []
            recorder = subprocess.Popen(
                [
                    "ffmpeg", "-y", "-v", "error", "-f", "pulse", "-i", monitor,
                    "-t", str(record_s), "-ac", "1", "-ar", "48000", str(raw_wav),
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            try:
                routed = _route_cdp_audio(page, target_port)
                if recorder.wait(timeout=record_s + 20) != 0:
                    raise GeminiGenerationError("FFmpeg failed recording isolated Gemini Read-Aloud sink")
            finally:
                if recorder.poll() is None:
                    recorder.kill()
                    recorder.wait(timeout=5)
                for stream_id, prior_sink in routed:
                    subprocess.run(
                        ["pactl", "move-sink-input", stream_id, prior_sink],
                        capture_output=True,
                        timeout=5,
                    )
            if raw_wav.is_file() and raw_wav.stat().st_size >= 4096:
                raw_wav.replace(destination)
                return destination
            raise GeminiGenerationError(f"Gemini Read-Aloud captured empty audio for {destination.name}")
        finally:
            page.close()
            browser.close()

    def _wait_for_reply(self, page: Any, timeout: float = 90.0) -> str:
        deadline = time.monotonic() + timeout
        previous = ""
        stable_hits = 0
        while time.monotonic() < deadline:
            page.wait_for_timeout(1500)
            self._check_not_blocked(page)
            bubbles = page.locator("model-response, .model-response-text")
            if bubbles.count():
                current = bubbles.last.inner_text().strip()
                if current and current == previous:
                    stable_hits += 1
                    if stable_hits >= 2:
                        return current
                else:
                    previous = current
                    stable_hits = 0
        raise GeminiGenerationError("Gemini did not finish text response in time")

    @staticmethod
    def _click_first(page: Any, locators: list[Any], desc: str) -> None:
        for loc in locators:
            try:
                target = loc.first if hasattr(loc, "first") else loc
                if target.count():
                    target.click(timeout=6000)
                    return
            except Exception:
                continue
        raise GeminiGenerationError(f"Could not find clickable {desc}")


def _ensure_capture_sink() -> str:
    sinks = subprocess.run(
        ["pactl", "list", "short", "sinks"],
        capture_output=True, text=True, timeout=10, check=True,
    ).stdout
    names = {line.split()[1] for line in sinks.splitlines() if len(line.split()) > 1}
    if CAPTURE_SINK not in names:
        subprocess.run(
            [
                "pactl", "load-module", "module-null-sink",
                f"sink_name={CAPTURE_SINK}",
                f"sink_properties=device.description={CAPTURE_SINK}",
            ],
            capture_output=True, text=True, timeout=15, check=True,
        )
    return f"{CAPTURE_SINK}.monitor"


def _cdp_chrome_pids(port: int) -> set[str]:
    result = subprocess.run(
        ["ps", "-eo", "pid=,ppid=,comm=,args="],
        capture_output=True, text=True, timeout=10, check=True,
    )
    descendants: dict[str, set[str]] = {}
    roots: set[str] = set()
    flag = f"--remote-debugging-port={port}"
    for line in result.stdout.splitlines():
        fields = line.split(maxsplit=3)
        if len(fields) != 4:
            continue
        pid, parent, command, arguments = fields
        descendants.setdefault(parent, set()).add(pid)
        if ("chrome" in command or "chromium" in command) and flag in arguments.split():
            roots.add(pid)
    pids: set[str] = set()
    while roots:
        pid = roots.pop()
        pids.add(pid)
        roots.update(descendants.get(pid, set()) - pids)
    return pids


def _move_cdp_streams(port: int) -> list[tuple[str, str]]:
    pids = _cdp_chrome_pids(port)
    if not pids:
        return []
    listing = subprocess.run(
        ["pactl", "list", "sink-inputs"],
        capture_output=True, text=True, timeout=10, check=True,
        env={**os.environ, "LC_ALL": "C"},
    ).stdout
    moved: list[tuple[str, str]] = []
    current = prior = ""
    for raw_line in listing.splitlines():
        line = raw_line.strip()
        if line.startswith("Sink Input #"):
            current = line.split("#", 1)[1]
            prior = ""
        elif line.startswith("Sink: "):
            prior = line.split(": ", 1)[1]
        elif current and prior and line.startswith("application.process.id ="):
            pid = line.split("=", 1)[1].strip().strip('"')
            if pid in pids:
                res = subprocess.run(
                    ["pactl", "move-sink-input", current, CAPTURE_SINK],
                    capture_output=True, timeout=10,
                )
                if res.returncode == 0:
                    moved.append((current, prior))
    return moved


def _route_cdp_audio(page: Any, port: int) -> list[tuple[str, str]]:
    for _ in range(14):
        routed = _move_cdp_streams(port)
        if routed:
            return routed
        page.wait_for_timeout(450)
    raise GeminiGenerationError(f"No Gemini Read-Aloud stream detected for CDP port {port}")
