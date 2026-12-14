"""Apply title, description and thumbnail on a video edit page."""

from __future__ import annotations

import time
from pathlib import Path

from . import upload_dialog
from .upload_guard import UploadBlocked


def log(message: str) -> None:
    print(f"[details] {message}", flush=True)


def _show_more(page) -> None:
    if page.locator('input[aria-label="Tags"]').count():
        return
    for label in ("Mostrar mais", "Show more"):
        more = page.get_by_text(label, exact=True)
        if more.count():
            more.last.click()
            page.wait_for_timeout(2000)
            return


def _tag_bar(page):
    return page.locator("ytcp-chip-bar").first


def _requested_tags(meta: dict) -> list[str]:
    stored = meta.get("tags") or ()
    values = stored.split(",") if isinstance(stored, str) else stored
    return list(dict.fromkeys(tag.strip() for tag in values if isinstance(tag, str) and tag.strip()))


def _apply_tags(page, tags: list[str]) -> None:
    if not tags:
        return
    _show_more(page)
    field = page.locator('input[aria-label="Tags"]')
    if not field.count():
        raise UploadBlocked("tags field was not available on the edit page")
    existing = {text.strip() for text in _tag_bar(page).locator("ytcp-chip").all_inner_texts()}
    missing = [tag for tag in tags if tag not in existing]
    if not missing:
        return
    field.click()
    for tag in missing:
        page.keyboard.type(tag + ",", delay=10)
    page.keyboard.press("Tab")
    page.wait_for_timeout(800)


def apply_thumbnail(page, run_dir: Path) -> None:
    """Upload only the custom thumbnail and save the edit page."""
    thumbnail = run_dir / "thumbnail.png"
    if not thumbnail.is_file():
        raise UploadBlocked("thumbnail.png is missing; cannot apply it")
    field = page.locator('input[type=file][accept*="image"]')
    if not field.count():
        raise UploadBlocked("thumbnail input is not available on the edit page")
    try:
        with page.expect_response(
                lambda response: "studiothumbnail" in response.url and response.status == 200,
                timeout=90000):
            field.last.set_input_files(str(thumbnail))
    except Exception as error:
        raise UploadBlocked("thumbnail upload did not complete") from error
    page.wait_for_timeout(2500)
    save = page.locator("#save")
    if save.count() and save.get_attribute("aria-disabled") != "true":
        save.click()
        deadline = time.time() + 60
        while time.time() < deadline:
            if page.evaluate("()=>document.querySelector('#save')?.getAttribute('aria-disabled')") == "true":
                break
            page.wait_for_timeout(2000)
        else:
            raise UploadBlocked("thumbnail save did not finish")
    log("thumbnail saved")


def _visible_field(page, parent_id: str):
    """Studio renders hidden duplicate #textbox nodes; return the visible one of this field."""
    boxes = page.locator("#textbox")
    for index in range(boxes.count()):
        box = boxes.nth(index)
        if not box.is_visible():
            continue
        parent = box.evaluate(
            "el => (el.closest('ytcp-social-suggestions-textbox') || {}).id || ''")
        if parent == parent_id:
            return box
    return None


def field_text(page, parent_id: str) -> str | None:
    """Text of a visible title/description field, or None when the page does not show that field."""
    box = _visible_field(page, parent_id)
    return None if box is None else box.inner_text()


def _fill_field(page, parent_id: str, text: str) -> bool:
    box = _visible_field(page, parent_id)
    if box is None:
        return False
    box.click()
    page.keyboard.press("Control+A")
    page.keyboard.press("Backspace")
    page.keyboard.insert_text(text)
    page.wait_for_timeout(350)
    return True


def _apply_synthetic_disclosure(page, meta: dict) -> None:
    """Select the Altered/Synthetic content disclosure in Studio when requested."""
    if not meta.get("synthetic_media_disclosure"):
        return
    _show_more(page)
    selected = page.evaluate(
        """() => {
          const group = document.querySelector('ytkp-altered-content-select, [name="altered-content"]');
          if (!group) return false;
          const yes = [...group.querySelectorAll('tp-yt-paper-radio-button')].find(
            el => /\\bsim\\b|\\byes\\b/i.test((el.innerText || '').trim())
          );
          if (!yes) return false;
          if (yes.getAttribute('aria-checked') !== 'true') yes.click();
          return true;
        }"""
    )
    if selected:
        page.wait_for_timeout(800)
        log("synthetic/altered content disclosure enabled")
    else:
        log("synthetic/altered content disclosure control not found; verify in Studio")


def apply_details(page, run_dir: Path, meta: dict, *, custom_thumbnail: bool = True) -> None:
    from . import site_cta
    meta = site_cta.stamp_meta(meta, run_dir=run_dir)  # religion channels: landing-page link
    expected = _requested_tags(meta)
    if not _fill_field(page, "title-textarea", meta["title"]):
        upload_dialog.fill_editable(page, 0, meta["title"])
    if not _fill_field(page, "description-textarea", meta["description"]):
        upload_dialog.fill_editable(page, 1, meta["description"])
    try:
        _apply_tags(page, expected)
    except Exception as error:
        log(f"tags warning: {error}")
    try:
        _apply_synthetic_disclosure(page, meta)
    except Exception as error:
        log(f"synthetic disclosure warning: {error}")
    thumbnail = run_dir / "thumbnail.png"
    field = page.locator('input[type=file][accept*="image"]')
    if custom_thumbnail and thumbnail.is_file() and field.count():
        try:
            with page.expect_response(
                    lambda response: "studiothumbnail" in response.url and response.status == 200,
                    timeout=60000):
                field.last.set_input_files(str(thumbnail))
        except Exception as error:
            raise UploadBlocked("thumbnail upload did not complete; retry the details step") from error
        page.wait_for_timeout(2000)
    save = page.locator("#save")
    if save.count() and save.get_attribute("aria-disabled") != "true":
        save.click()
        deadline = time.time() + 60
        while time.time() < deadline:
            if page.evaluate("()=>document.querySelector('#save')?.getAttribute('aria-disabled')") == "true":
                break
            page.wait_for_timeout(2000)
        else:
            raise UploadBlocked("details save did not finish; retry the details step")
    page.reload(wait_until="domcontentloaded")
    page.wait_for_timeout(9000)
    title = page.evaluate("()=>document.querySelectorAll('#textbox')[0]?.innerText || ''")
    description = page.evaluate("()=>document.querySelectorAll('#textbox')[1]?.innerText || ''")
    if title.strip() != meta["title"].strip() or not description.strip():
        raise UploadBlocked("title or description did not persist; retry the details step")
    if expected:
        _show_more(page)
        saved = [text.strip() for text in _tag_bar(page).locator("ytcp-chip").all_inner_texts()]
        if not set(expected).issubset(set(saved)):
            raise UploadBlocked("tags did not persist; retry the details step")
    log("details saved")
