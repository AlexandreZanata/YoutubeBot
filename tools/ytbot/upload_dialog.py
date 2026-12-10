"""Schedule a video from the YouTube upload dialog."""

from __future__ import annotations

import json
import time
from pathlib import Path

from . import config, logic


class ChecksPending(RuntimeError):
    """Leave the existing Studio draft available for schedule recovery."""


def answer_audience(page) -> None:
    if not page.locator('ytkc-made-for-kids-select').count():
        return
    page.evaluate(
        "()=>{document.querySelectorAll('ytkc-made-for-kids-select').forEach(c=>{"
        "const g=c.querySelector('tp-yt-paper-radio-group.made-for-kids-group');"
        "if(g)g.selected='VIDEO_MADE_FOR_KIDS_NOT_MFK';"
        "c.madeForKids='VIDEO_MADE_FOR_KIDS_NOT_MFK';"
        "c.onMadeForKidsRatingChange({detail:{selected:'VIDEO_MADE_FOR_KIDS_NOT_MFK'}})})}")
    page.wait_for_timeout(700)
    checked = page.evaluate(
        "()=>[...document.querySelectorAll('ytkc-made-for-kids-select')]"
        ".every(c=>c.madeForKids==='VIDEO_MADE_FOR_KIDS_NOT_MFK'"
        " && !c.getAttribute('crosswalk-rating-error'))")
    if not checked:
        raise RuntimeError("could not answer the audience question")


def _show_visibility(page) -> None:
    page.evaluate("()=>{const b=document.querySelector('#step-badge-3'); if(b)b.click()}")
    page.wait_for_timeout(2500)
    for _ in range(3):
        if page.locator("#datepicker-trigger").is_visible():
            return
        button = page.locator("#next-button")
        if button.count() and button.first.is_visible() and button.first.get_attribute("aria-disabled") != "true":
            page.evaluate("()=>{const b=document.querySelector('#next-button'); if(b)b.click()}")
        page.wait_for_timeout(2500)


def log(message: str) -> None:
    print(f"[schedule] {message}", flush=True)


def _calendar_date(page, slot) -> bool:
    month = logic.format_pt_date(slot.date()).split(" de ")[1][:3].upper()
    english = logic.MONTHS_EN[slot.month - 1]
    for section in page.locator(".calendar-month").all():
        text = section.inner_text().upper()
        if month not in text and english not in text:
            continue
        if str(slot.year) not in text:
            continue
        day = section.get_by_text(str(slot.day), exact=True)
        if day.count():
            day.first.evaluate("el=>el.click()")
            return True
    return False


def _model_date(page) -> dict | None:
    model = page.evaluate(
        "()=>document.querySelector('#publish-from-private-non-sponsor-selector')?.getAttribute('model')")
    if not model:
        return None
    try:
        return json.loads(model).get("date")
    except (TypeError, ValueError):
        return None


def _set_date(page, slot) -> None:
    if page.locator("ytcp-date-picker input").count():
        field = page.locator("ytcp-date-picker input").first
        expected = {"year": slot.year, "month": slot.month - 1, "day": slot.day}
        field.fill(logic.format_pt_date(slot.date()))
        field.press("Enter")
        page.wait_for_timeout(1500)
        if _model_date(page) != expected:
            field.fill(f"{slot.strftime('%b')} {slot.day}, {slot.year}")
            field.press("Enter")
    else:
        page.evaluate("()=>{const b=document.querySelector('#datepicker-trigger'); if(b)b.click()}")
        page.wait_for_timeout(1500)
        if not _calendar_date(page, slot):
            raise RuntimeError("could not select the schedule date")
    page.wait_for_timeout(1000)
    time_input = page.locator("#time-of-day-container input")
    if time_input.count():
        time_input.first.fill(slot.strftime("%H:%M"))
        time_input.first.press("Enter")
        page.wait_for_timeout(1000)


def _verify_model(page, slot) -> None:
    model = page.evaluate(
        "()=>document.querySelector('#publish-from-private-non-sponsor-selector')?.getAttribute('model')")
    if not model:
        raise RuntimeError("schedule model was not created")
    parsed = json.loads(model)
    expected = {"year": slot.year, "month": slot.month - 1, "day": slot.day}
    if parsed.get("date") != expected or parsed.get("selectedTimeOfDayValue") != slot.hour * 3600:
        raise RuntimeError(f"schedule model mismatch: {model}")


def _click_done(page) -> None:
    log("clicking schedule")
    deadline = time.time() + 180
    words = ("Programar", "Schedule", "Salvar", "Save", "Concluir", "Done", "Publish",
             "Atualizar", "Update")
    while time.time() < deadline:
        state = page.evaluate(
            "()=>{const b=document.querySelector('#done-button'); return b?{text:(b.innerText||'').trim(),disabled:b.getAttribute('aria-disabled')}:null}")
        if state and state.get("disabled") != "true" and any(word in state.get("text", "") for word in words):
            break
        page.wait_for_timeout(3000)
    else:
        raise RuntimeError("schedule button did not become ready")
    page.evaluate("()=>{const b=document.querySelector('#done-button'); if(b)b.click()}")
    _wait_for_schedule_ack(page)


_ACK_JS = """()=>{const t=(document.body.innerText||'').replace(/\\s+/g,' ');
    return {scheduled: /(Video programado|Video scheduled|Vídeo programado|Programado para|Scheduled for)/i.test(t),
            dialog: !!document.querySelector('#step-badge-3') || !!document.querySelector('#done-button')}}"""
ACK_TIMEOUT = 120
ACK_RECLICK_AFTER = 25


def schedule_acknowledged(state: dict) -> bool:
    """Studio acknowledged the save when the dialog shows the schedule summary or has closed."""
    return bool(state.get("scheduled")) or not state.get("dialog")


def _wait_for_schedule_ack(page, timeout: int = ACK_TIMEOUT, reclick_after: int = ACK_RECLICK_AFTER) -> bool:
    """Keep the dialog open until Studio acknowledges the schedule save.

    The caller closes the page right after this returns, which aborts a save still in flight. A fixed 10 s
    pause lost the save under load (two upload tabs, render and narration running); on 2026-12-10 it left six
    drafts unscheduled. If nothing is acknowledged after `reclick_after` seconds, one real mouse click is
    sent (programmatic clicks on the footer buttons can be swallowed). The caller still verifies the result.
    """
    started = time.time()
    reclicked = False
    while time.time() - started < timeout:
        page.wait_for_timeout(2000)
        if schedule_acknowledged(page.evaluate(_ACK_JS)):
            return True
        if not reclicked and time.time() - started >= reclick_after:
            reclicked = True
            log("no acknowledgement yet; sending one real click")
            try:
                _mouse_click_center(page, "#done-button")
            except RuntimeError:
                pass
    log("Studio did not acknowledge the schedule save in time")
    return False


def _mouse_click_center(page, selector: str) -> None:
    """Click the element's exact center with a real input event.

    Studio's yt-touch-feedback layers swallow programmatic clicks on some footer
    buttons, so the raw mouse event is the reliable path.
    """
    point = page.evaluate(
        "(selector)=>{const b=document.querySelector(selector); if(!b) return null;"
        "const r=b.getBoundingClientRect(); return [r.x+r.width/2, r.y+r.height/2]}",
        selector)
    if not point:
        raise RuntimeError(f"{selector} was not found")
    page.mouse.click(point[0], point[1])


def _click_save(page) -> None:
    """Confirm the schedule inside the Edit-visibility dialog of a scheduled video."""
    log("clicking schedule")
    deadline = time.time() + 180
    words = ("Programar", "Schedule", "Salvar", "Save", "Concluir", "Done", "Publish",
             "Atualizar", "Update")
    while time.time() < deadline:
        state = page.evaluate(
            "()=>{const b=document.querySelector('#save-button'); if(!b) return null;"
            "const text=(b.innerText||(b.shadowRoot?b.shadowRoot.textContent:'')||'').trim();"
            "return {text, disabled: b.getAttribute('aria-disabled') || (b.disabled ? 'true' : '')}}")
        if state and state.get("disabled") != "true" and any(word in state.get("text", "") for word in words):
            break
        page.wait_for_timeout(3000)
    else:
        raise RuntimeError("schedule button did not become ready")
    _mouse_click_center(page, "#save-button")
    page.wait_for_timeout(3000)


def _save_edit_page(page) -> None:
    """Persist the dirty visibility form with the edit page's top save button."""
    deadline = time.time() + 30
    while time.time() < deadline:
        state = page.evaluate(
            "()=>{const b=document.querySelector('#save'); if(!b) return null;"
            "return {disabled: b.getAttribute('aria-disabled') || (b.disabled ? 'true' : '')}}")
        if state is None:
            log("edit page save button absent; the dialog may have persisted directly")
            return
        if state.get("disabled") != "true":
            _mouse_click_center(page, "#save")
            page.wait_for_timeout(8000)
            return
        page.wait_for_timeout(2000)
    log("edit page save button never became enabled; verification will decide")


def change_scheduled_time(page, slot) -> None:
    """Set a new date and time inside the open dialog of an already-scheduled video."""
    if not page.locator("#datepicker-trigger").count() and not page.locator("ytcp-date-picker input").count():
        page.evaluate("()=>{const b=document.querySelector('#second-container-expand-button'); if(b)b.click()}")
        page.wait_for_timeout(1500)
    if not page.locator("#datepicker-trigger").count() and not page.locator("ytcp-date-picker input").count():
        raise RuntimeError("the schedule dialog did not open")
    log("setting schedule date")
    _set_date(page, slot)
    _verify_model(page, slot)
    _click_save(page)
    _save_edit_page(page)


def schedule_in_dialog(page, slot) -> None:
    log("answering audience")
    answer_audience(page)
    _show_visibility(page)
    if not page.locator("#datepicker-trigger").count() and not page.locator("ytcp-date-picker input").count():
        page.evaluate("()=>{const e=[...document.querySelectorAll('*')].find(x=>x.children.length===0 && ['Programar','Schedule'].includes((x.innerText||'').trim())); if(e){const c=e.closest('#second-container')||e.parentElement; if(c)c.click()}}")
        page.wait_for_timeout(2500)
    if not page.locator("#datepicker-trigger").count() and not page.locator("ytcp-date-picker input").count():
        raise RuntimeError("the schedule dialog did not open")
    log("waiting for checks")
    import re

    deadline = time.time() + 300
    started = time.time()
    while time.time() < deadline:
        body = page.locator("body").inner_text()
        state = page.evaluate(
            "()=>{const b=document.querySelector('#done-button'); return b?{text:(b.innerText||'').trim(),disabled:b.getAttribute('aria-disabled')}:null}")
        done_enabled = bool(state) and state.get("disabled") != "true"
        complete = ("Verificações concluídas" in body or "Checks complete" in body
                    or "Nenhum problema" in body)
        running = re.search(r"Verifica(?:ç|c)[aã]o\s+\d+%", body, re.I) is not None
        if done_enabled and (complete or not running):
            break
        if done_enabled and time.time() - started > 240:
            raise ChecksPending("Studio checks are still running; existing draft retained")
        if not page.locator("#step-badge-3").count() and not page.locator("#datepicker-trigger").count():
            raise RuntimeError("the dialog closed during checks")
        page.wait_for_timeout(5000)
    else:
        raise ChecksPending("Studio checks did not finish; existing draft retained")
    log("setting schedule date")
    if not page.locator("#datepicker-trigger").count() and not page.locator("ytcp-date-picker input").count():
        page.evaluate("()=>{const e=[...document.querySelectorAll('*')].find(x=>x.children.length===0 && ['Programar','Schedule'].includes((x.innerText||'').trim())); if(e){const c=e.closest('#second-container')||e.parentElement; if(c)c.click()}}")
        page.wait_for_timeout(2500)
    if not page.locator("#datepicker-trigger").is_visible():
        page.evaluate("()=>{const b=document.querySelector('#second-container-expand-button'); if(b)b.click()}")
        page.wait_for_timeout(1500)
    _set_date(page, slot)
    _verify_model(page, slot)
    _click_done(page)


def scheduled_at(context, video_id: str, slot) -> bool:
    for attempt in range(3):
        page = context.new_page()
        matched = False
        try:
            page.goto(config.STUDIO_EDIT.format(video_id=video_id), timeout=90000)
            page.wait_for_timeout(8000)
            page.mouse.wheel(0, 4000)
            page.wait_for_timeout(1200)
            if page.evaluate("()=>document.querySelector('#visibility-text')?.innerText") in ("Programado", "Scheduled"):
                for name in ("Editar status de visibilidade", "Edit video visibility status", "Edit visibility"):
                    button = page.get_by_role("button", name=name)
                    if not button.count():
                        continue
                    button.click()
                    page.wait_for_timeout(1500)
                    model = page.evaluate(
                        "()=>document.querySelector('#publish-from-private-non-sponsor-selector')?.getAttribute('model')")
                    if model:
                        parsed = json.loads(model)
                        expected = {"year": slot.year, "month": slot.month - 1, "day": slot.day}
                        matched = (parsed.get("date") == expected
                                   and parsed.get("selectedTimeOfDayValue") == slot.hour * 3600)
                    break
        except Exception:
            pass
        finally:
            page.close()
        if matched:
            return True
        if attempt < 2:
            time.sleep(3)
    return False


def fill_editable(page, index: int, text: str) -> None:
    page.evaluate("(i)=>{const e=document.querySelectorAll('#textbox')[i]; if(e)e.focus()}", index)
    page.keyboard.press("Control+A")
    page.keyboard.press("Backspace")
    page.keyboard.insert_text(text)
    page.wait_for_timeout(350)


def ensure_title(page, title: str) -> None:
    for _ in range(3):
        current = page.evaluate("()=>document.querySelectorAll('#textbox')[0]?.innerText || ''")
        if current.strip() == title.strip():
            return
        fill_editable(page, 0, title)
        page.wait_for_timeout(800)
    raise RuntimeError("YouTube overwrote the video title")


def set_thumbnail(page, path) -> None:
    button = page.get_by_text("Enviar arquivo", exact=True)
    if not button.count():
        raise RuntimeError("the thumbnail upload button is not available")
    with page.expect_file_chooser() as chooser:
        button.first.click()
    chooser.value.set_files(str(path))
    page.wait_for_timeout(6000)
    log(f"thumbnail uploaded: {Path(path).name}")


def set_file_input(page, path: str) -> None:
    client = page.context.new_cdp_session(page)
    client.send("DOM.enable")
    expression = """(() => {
      const found = [];
      const walk = (root) => {
        for (const el of root.querySelectorAll('*')) {
          if (el.tagName === 'INPUT' && el.type === 'file' && el.name === 'Filedata') found.push(el);
          if (el.shadowRoot) walk(el.shadowRoot);
        }
      };
      walk(document);
      return found.length ? found[found.length - 1] : null;
    })()"""
    result = client.send("Runtime.evaluate", {"expression": expression, "returnByValue": False})
    object_id = result.get("result", {}).get("objectId")
    if not object_id:
        raise RuntimeError("upload file input not found")
    client.send("DOM.setFileInputFiles", {"files": [path], "objectId": object_id})
