"""Gemini web generation for Shorts: script and background image only.

Uses the owner's Google Flow browser profile (the same Google account signed in for
Gemini), so no API key is required. Narration audio is local ZONOS3-Mini
(tools.ytbot.zonos), never Gemini (owner decision 2026-12-09).
"""

from __future__ import annotations

import contextlib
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
