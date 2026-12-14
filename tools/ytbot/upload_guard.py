"""Bounded upload preflight, page checks and recovery helpers."""

from __future__ import annotations

import re
import time
from pathlib import Path


class UploadBlocked(RuntimeError):
    """An operator-actionable upload failure; never retry this blindly."""


def log(message: str) -> None:
    print(f"[upload] {message}", flush=True)


# Studio names a new draft after the file it received. `upload_staging` sends `upload-<run>-<32 hex>.mp4`,
# which Studio shows as "upload <run words> <32 hex>" until the real title is saved.
_STAGED_TITLE = re.compile(r"(?:^|[\s_-])[0-9a-f]{32}(?:\.[a-z0-9]{2,4})?$", re.IGNORECASE)


def placeholder_title(title: str) -> bool:
    """True when a title is still the staged upload file name, which must never be scheduled or published."""
    return bool(_STAGED_TITLE.search(" ".join((title or "").split())))


def preflight(run_dir: Path, meta: dict) -> None:
    video = run_dir / "video.mp4"
    if not video.is_file() or video.stat().st_size == 0:
        raise UploadBlocked("video.mp4 is missing; render the topic before uploading")
    if not (meta.get("title") or "").strip():
        raise UploadBlocked("metadata title is missing; regenerate metadata before uploading")
    if placeholder_title(meta["title"]):
        raise UploadBlocked("metadata title is an upload file name; regenerate metadata before uploading")
    if not (meta.get("description") or "").strip():
        raise UploadBlocked("metadata description is missing; regenerate metadata before uploading")
    thumbnail = run_dir / "thumbnail.png"
    if not thumbnail.is_file() or thumbnail.stat().st_size == 0:
        raise UploadBlocked("thumbnail.png is missing; retry the Codex thumbnail before uploading")
    try:
        from PIL import Image
        with Image.open(thumbnail) as image:
            if image.width < 640 or image.height < 360:
                raise UploadBlocked("thumbnail.png is too small; regenerate it")
    except UploadBlocked:
        raise
    except Exception as error:
        raise UploadBlocked(f"thumbnail.png is not a valid image: {error}") from error


LOGIN_MARKERS = ("Fazer login", "Sign in", "Verifique se é você", "Verify it’s you",
                 "Verify it's you", "confirme sua identidade")
UPLOAD_WIZARD_STEP = "#step-badge-3"


def login_required(body: str) -> bool:
    """True when the page is the signed-out / challenge screen, never a retry case."""
    return any(marker in (body or "") for marker in LOGIN_MARKERS)


def page_blocked(page) -> None:
    body = page.locator("body").inner_text()
    if login_required(body):
        from . import runtime
        runtime.request_login("https://studio.youtube.com/",
                              "YouTube session expired or needs a manual verification")
        raise UploadBlocked("YouTube session expired; finish the sign-in in the window that opened")
    if "Selecione um canal" in body or "Select a channel" in body:
        raise UploadBlocked("YouTube channel selection is required; select the channel in the bot profile")


def upload_dialog_visible(page) -> bool:
    return page.locator(f"{UPLOAD_WIZARD_STEP}:visible").count() > 0


def wait_upload(page, timeout: int = 900, *, dialog_seen: bool = False) -> None:
    deadline = time.monotonic() + timeout
    last = float("-inf")
    missing_polls = 0
    wizard = page.locator(UPLOAD_WIZARD_STEP)
    while time.monotonic() < deadline:
        if (page.get_by_text("Envio concluído").count()
                or page.get_by_text("Upload complete").count()
                or page.get_by_text("processamento vai começar").count()):
            log("upload complete")
            return
        if page.get_by_text("Arquivo ilegível").count():
            raise UploadBlocked("Studio cannot read the staged upload file")
        if wizard.count():
            dialog_seen = dialog_seen or upload_dialog_visible(page)
            missing_polls = 0
        elif dialog_seen:
            missing_polls += 1
            if missing_polls >= 3:
                raise UploadBlocked(
                    "Studio closed the upload dialog before confirmation; "
                    "upload is unconfirmed. Check Studio for the existing draft before any retry."
                )
        now = time.monotonic()
        if now - last > 60:
            compact = " ".join(page.locator("body").inner_text().split())
            log(f"upload still running: {compact[:180]}")
            last = now
        page.wait_for_timeout(3000)
    raise UploadBlocked("upload did not finish within 15 minutes; check the connection and Studio")


def verify_end_screen(page) -> None:
    for _ in range(3):
        for label in ("Tela final", "End screen"):
            tabs = page.get_by_text(label, exact=True)
            target = next((tabs.nth(i) for i in range(tabs.count()) if tabs.nth(i).is_visible()), None)
            if target is not None:
                target.click()
                page.wait_for_timeout(3000)
                break
        body = page.locator("body").inner_text()
        checked = page.evaluate(
            "()=>[...document.querySelectorAll('tp-yt-paper-radio-button')]"
            ".some(e=>/melhor para o espectador|best for viewer/i.test(e.innerText||'')"
            " && (e.hasAttribute('checked')||e.getAttribute('aria-checked')==='true'))")
        best = "Melhor para o espectador" in body or "Best for viewer" in body
        subscribe = "Inscrever-se" in body or "Subscribe" in body
        if best and subscribe and checked:
            return
        page.wait_for_timeout(2000)
    raise UploadBlocked("end screen missing Best for viewer or Subscribe; retry the end screen")
