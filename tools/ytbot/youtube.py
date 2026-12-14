"""YouTube Studio upload, end screen and scheduled publishing."""

from __future__ import annotations

import json
import os
import re
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from . import account, config, logic, runtime, upload_dialog, upload_guard, upload_staging, video_details


def log(message: str) -> None:
    print(f"[youtube] {message}", flush=True)


def _clear_backdrops(page) -> None:
    page.keyboard.press("Escape")
    page.evaluate(
        "()=>document.querySelectorAll('tp-yt-iron-overlay-backdrop').forEach(e=>e.remove())")


def click_text(page, names: list[str]) -> bool:
    for name in names:
        locator = page.get_by_text(name, exact=True)
        if locator.count():
            try:
                locator.first.click(timeout=15000)
            except Exception:
                _clear_backdrops(page)
                locator.first.evaluate("el => el.click()")
            return True
    return False


def video_id_from(page) -> str:
    match = re.search(r"/video/([A-Za-z0-9_-]{11})/", page.url)
    if match:
        return match.group(1)
    pattern = re.compile(r"(?:youtu\.be/|youtube\.com/shorts/|watch\?v=)([A-Za-z0-9_-]{11})")
    try:
        hrefs = page.locator("a[href*='/shorts/'], a[href*='youtu.be/']").all()
        for element in hrefs:
            found = pattern.search(element.get_attribute("href") or "")
            if found:
                return found.group(1)
    except Exception:
        pass
    try:
        texts = page.get_by_text(re.compile(r"(?:youtu\.be/|youtube\.com/shorts/)")).all_inner_texts()
    except Exception:
        texts = []
    for text in texts:
        found = pattern.search(text)
        if found:
            return found.group(1)
    body = page.locator("body").inner_text()
    found = pattern.search(body)
    return found.group(1) if found else ""


def wait_for_video_id(page, timeout: int = 90) -> str:
    deadline = time.time() + timeout
    while time.time() < deadline:
        video_id = video_id_from(page)
        if video_id:
            return video_id
        page.wait_for_timeout(3000)
    return ""


def upload_video(context, run_dir: Path, meta: dict) -> str:
    page, video_id = open_upload(context, run_dir, meta)
    page.close()
    return video_id


def lookup_video_id(context, title: str, timeout: int = 90) -> str:
    """Read a unique exact title in the verified channel when the dialog ID is absent."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        page = context.new_page()
        try:
            page.goto(config.STUDIO_UPLOAD, timeout=90000)
            page.wait_for_timeout(6000)
            account.verify_channel_identity(page.url, config.CHANNEL_ID)
            rows = page.evaluate("""(title) => {
                const normalize = text => text.trim().replace(/\\s+/g, ' ');
                return [...document.querySelectorAll('ytcp-video-row a[href*="/video/"]')]
                    .filter(a => normalize(a.innerText || '') === normalize(title))
                    .map(a => a.href);
            }""", title)
            ids = {match.group(1) for href in rows
                   if (match := re.search(r"/video/([A-Za-z0-9_-]{11})/", href or ""))}
            if len(ids) == 1:
                return ids.pop()
            if len(ids) > 1:
                return ""
        finally:
            page.close()
        time.sleep(4)
    return ""


def _check_new_upload(run_dir: Path) -> Path:
    attempt = run_dir / "upload-attempt.json"
    if os.path.lexists(run_dir / "upload.json") or os.path.lexists(attempt):
        raise upload_guard.UploadBlocked(
            "upload already recorded or unconfirmed; use the existing Studio draft before retrying")
    return attempt


def _record_upload_attempt(run_dir: Path, title: str) -> None:
    attempt = _check_new_upload(run_dir)
    try:
        descriptor = os.open(attempt, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    except FileExistsError:
        raise upload_guard.UploadBlocked("another attempt already selected the upload file") from None
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        json.dump({"channelId": config.CHANNEL_ID, "title": title,
                   "startedAt": datetime.now(timezone.utc).isoformat(timespec="seconds")}, handle)
        handle.flush()
        os.fsync(handle.fileno())
    directory = os.open(run_dir, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def open_upload(context, run_dir: Path, meta: dict, require_id: bool = True):
    _check_new_upload(run_dir)
    from . import site_cta
    meta = site_cta.stamp_meta(meta, run_dir=run_dir)  # religion channels: landing-page link
    page = context.new_page()
    try:
        page.goto(config.STUDIO_UPLOAD, timeout=90000)
        _clear_backdrops(page)
        runtime.select_channel(page)
        upload_guard.page_blocked(page)
        account.verify_channel_identity(page.url, config.CHANNEL_ID)
        for name in ("Criar", "Create"):
            button = page.get_by_role("button", name=name, exact=True)
            if button.count():
                button.first.evaluate("el => el.click()")
                break
        else:
            raise RuntimeError("Studio Create button was not found")
        page.wait_for_timeout(1200)
        click_text(page, ["Enviar vídeos", "Upload videos"])
        page.wait_for_timeout(1500)
        page.wait_for_selector('input[type=file][name="Filedata"]', state="attached", timeout=60000)
        with upload_staging.staged_upload(run_dir) as upload_file:
            _record_upload_attempt(run_dir, meta["title"])
            upload_dialog.set_file_input(page, str(upload_file))
            page.wait_for_selector("#textbox", state="attached", timeout=120000)
            dialog_seen = upload_guard.upload_dialog_visible(page)
            page.wait_for_timeout(4000)
            upload_dialog.fill_editable(page, 0, meta["title"])
            upload_dialog.fill_editable(page, 1, meta["description"])
            try:
                upload_dialog.answer_audience(page)
                log("audience set to not made for kids")
            except Exception as error:
                log(f"audience pending on the draft: {error}")
            upload_guard.wait_upload(page, dialog_seen=dialog_seen)
        try:
            upload_dialog.ensure_title(page, meta["title"])
        except Exception as error:
            log(f"title will be re-applied on the edit page: {error}")
        video_id = wait_for_video_id(page)
        if not video_id and require_id:
            video_id = lookup_video_id(context, meta["title"])
        if not video_id and require_id:
            raise RuntimeError("could not read the uploaded video id")
    except Exception:
        page.close()
        raise
    log(f"uploaded video id: {video_id}")
    return page, video_id


def open_edit(context, video_id: str):
    page = context.new_page()
    page.goto(config.STUDIO_EDIT.format(video_id=video_id), timeout=90000)
    page.wait_for_timeout(8000)
    upload_guard.page_blocked(page)
    return page


def add_end_screen(page) -> None:
    for label in ("Tela final", "End screen"):
        tab = page.get_by_text(label, exact=True)
        if tab.count():
            tab.last.click()
            break
    else:
        raise RuntimeError("end screen tab was not found")
    page.wait_for_timeout(4000)
    page.locator("#add-element-menu-button").first.click()
    page.wait_for_timeout(1000)
    page.evaluate("""()=>{const els=[...document.querySelectorAll('tp-yt-paper-item')]; const v=els.find(e=>['Vídeo','Video'].includes((e.innerText||'').trim())); if(v)v.click()}""")
    page.wait_for_timeout(1800)
    page.evaluate("""()=>{const r=[...document.querySelectorAll('tp-yt-paper-radio-button')].find(e=>/melhor para o espectador|best for viewer/i.test(e.innerText||'')); if(r)r.click()}""")
    page.wait_for_timeout(1200)
    log("end screen video element set to best for viewer")
    page.locator("#add-element-menu-button").first.click()
    page.wait_for_timeout(1000)
    page.evaluate("""()=>{const els=[...document.querySelectorAll('tp-yt-paper-item')]; const v=els.find(e=>['Inscrever-se','Subscribe'].includes((e.innerText||'').trim())); if(v)v.click()}""")
    page.wait_for_timeout(1200)
    page.evaluate("""()=>{const modal=document.querySelector('ytve-endscreen-modal')||document; const b=[...modal.querySelectorAll('#save-button, button, ytcp-button')].filter(e=>e.offsetWidth>0 && /salvar|save/i.test((e.innerText||''))).pop(); if(b)b.click()}""")
    page.wait_for_timeout(4000)
    log("end screen saved")


def wait_for_checks(page, timeout: int = 1800) -> None:
    deadline = time.time() + timeout
    stable = 0
    while time.time() < deadline:
        body = page.locator("body").inner_text()
        match = re.search(r"Verifica[çc][ãa]o\s+(\d+)%", body)
        if match:
            stable = 0
            page.wait_for_timeout(20000)
            continue
        stable += 1
        if stable >= 2:
            return
        page.wait_for_timeout(20000)


def write_result(run_dir: Path, result: dict) -> None:
    # A crash during an edit must not erase the only durable copy of the Studio ID.
    with tempfile.NamedTemporaryFile(dir=run_dir, prefix=".upload-", delete=False,
                                     mode="w", encoding="utf-8") as stream:
        temporary = Path(stream.name)
        try:
            json.dump(result, stream, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
            os.replace(temporary, run_dir / "upload.json")
        finally:
            temporary.unlink(missing_ok=True)
    descriptor = os.open(run_dir, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def open_upload_dialog(context, video_id: str, title: str = ""):
    page = open_edit(context, video_id)
    draft = page.get_by_text("Editar rascunho", exact=True)
    if not draft.count():
        draft = page.get_by_text("Edit draft", exact=True)
    if draft.count():
        draft.first.click()
        page.wait_for_timeout(8000)
        return page
    page.close()
    url = (config.STUDIO_UPLOAD + "?d=ud&filter=%5B%5D&sort=%7B%22columnType%22%3A%22date%22%2C%22sortOrder%22%3A%22DESCENDING%22%7D&udvid=" + video_id)
    page = context.new_page()
    page.goto(url, timeout=90000)
    page.wait_for_timeout(8000)
    if page.locator("#step-badge-3").count() == 0 and title:
        page.goto(config.STUDIO_UPLOAD, timeout=90000)
        page.wait_for_timeout(10000)
        link = page.get_by_text(title, exact=True)
        if link.count():
            link.first.click()
            page.wait_for_timeout(7000)
    return page


def title_before_schedule(page, title: str) -> None:
    """Put the real title in the open upload dialog, and never schedule a staged file name.

    Studio names a new draft after the uploaded file ("upload <run> <32 hex>") and the schedule click saves
    whatever the dialog shows. The real title used to arrive only with an edit after the schedule, which a
    dead browser skipped on 2026-12-09: the Short went public under its file name. A dialog whose title
    cannot be read is left to that later edit; a file-name title that cannot be replaced stops here and the
    draft is kept.
    """
    if not (title or "").strip():
        return
    current = video_details.field_text(page, "title-textarea")
    if current is None or current.strip() == title.strip():
        return
    for _ in range(2):
        video_details._fill_field(page, "title-textarea", title)
        page.wait_for_timeout(800)
        current = video_details.field_text(page, "title-textarea") or ""
        if current.strip() == title.strip():
            log("title set in the dialog before scheduling")
            return
    if upload_guard.placeholder_title(current):
        raise upload_guard.UploadBlocked(
            "the draft still has the upload file name as its title; it was not scheduled")
    log("the dialog did not keep the title; the edit after the schedule applies it")


def upload_and_schedule_short(context, run_dir: Path, meta: dict, slot) -> dict:
    """Upload and schedule in one dialog, without the edit page or custom tags."""
    upload_guard.preflight(run_dir, meta)
    page, video_id = open_upload(context, run_dir, meta, require_id=False)
    schedule_error = None
    try:
        if (run_dir / "thumbnail.png").is_file():
            upload_dialog.set_thumbnail(page, run_dir / "thumbnail.png")
        title_before_schedule(page, meta["title"])
        upload_dialog.schedule_in_dialog(page, slot)
    except Exception as error:
        schedule_error = error
    finally:
        page.close()
    video_id = video_id or lookup_video_id(context, meta["title"])
    if not video_id:
        raise schedule_error or RuntimeError("could not find the short in Studio")
    if not upload_dialog.scheduled_at(context, video_id, slot):
        raise schedule_error or RuntimeError("the short schedule was not confirmed")
    result = {"videoId": video_id, "url": f"https://youtu.be/{video_id}",
              "slot": logic.slot_label(slot), "visibility": "scheduled",
              "endScreen": False, "customThumbnail": False, "scheduled": True}
    write_result(run_dir, result)
    log(f"scheduled {video_id} at {result['slot']}")
    return result


def schedule_existing(context, run_dir, result: dict, slot) -> dict:
    title = ""
    try:
        if run_dir is not None:
            title = json.loads((run_dir / "metadata.json").read_text(encoding="utf-8")).get("title", "")
    except (OSError, ValueError):
        pass
    if upload_dialog.scheduled_at(context, result["videoId"], slot):
        result["scheduled"] = True
        result["slot"] = logic.slot_label(slot)
        if run_dir is not None:
            write_result(run_dir, result)
        log(f"scheduled {result['videoId']} at {result['slot']}")
        return result
    for attempt in range(2):
        page = open_upload_dialog(context, result["videoId"], title)
        try:
            title_before_schedule(page, title)
            upload_dialog.schedule_in_dialog(page, slot)
        except (upload_dialog.ChecksPending, upload_guard.UploadBlocked):
            raise
        except Exception as error:
            log(f"schedule attempt {attempt + 1} failed: {error}")
        finally:
            page.close()
        if upload_dialog.scheduled_at(context, result["videoId"], slot):
            result["scheduled"] = True
            result["slot"] = logic.slot_label(slot)
            if run_dir is not None:
                write_result(run_dir, result)
            log(f"scheduled {result['videoId']} at {result['slot']}")
            return result
        log(f"schedule not confirmed, retry {attempt + 1}")
    raise RuntimeError("could not confirm the schedule")


def upload_and_schedule_with_context(context, run_dir: Path, meta: dict, slot, *,
                                     custom_thumbnail: bool = True, end_screen: bool = True) -> dict:
    upload_guard.preflight(run_dir, meta)
    video_id = upload_video(context, run_dir, meta)
    # `detailsApplied` is false on disk until Studio shows the real title, so a run that dies in between
    # leaves a receipt that `details_repair` (and the long-form resume) finishes instead of a silent file name.
    result = {"videoId": video_id, "url": f"https://youtu.be/{video_id}",
              "slot": logic.slot_label(slot), "visibility": "scheduled",
              "endScreen": False, "scheduled": False, "detailsApplied": False}
    write_result(run_dir, result)
    page = open_edit(context, video_id)
    try:
        try:
            video_details.apply_details(page, run_dir, meta, custom_thumbnail=custom_thumbnail)
            result["detailsApplied"] = True
            write_result(run_dir, result)
        except upload_guard.UploadBlocked as error:
            log(f"details blocked ({error}); scheduling first and editing after")
            page.close()
            result["endScreen"] = end_screen
            write_result(run_dir, result)
            result = schedule_existing(context, run_dir, result, slot)
            try:
                page = open_edit(context, video_id)
                video_details.apply_details(page, run_dir, meta, custom_thumbnail=custom_thumbnail)
                result["detailsApplied"] = True
            except runtime.DeferredLogin:
                raise
            except Exception as error:
                # The video is already scheduled; a failed detail re-save must not
                # mark the whole upload as failed. The receipt keeps it for the repair pass.
                log(f"details deferred for repair: {error}")
                result["detailsApplied"] = False
            write_result(run_dir, result)
            return result
        if end_screen:
            wait_for_checks(page)
            try:
                add_end_screen(page)
                upload_guard.verify_end_screen(page)
            except Exception as error:
                log(f"end screen warning: {error}")
    finally:
        page.close()
    result["endScreen"] = end_screen
    write_result(run_dir, result)
    return schedule_existing(context, run_dir, result, slot)
