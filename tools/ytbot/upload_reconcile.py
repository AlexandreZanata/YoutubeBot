"""Reconcile an unconfirmed upload attempt with Studio before deciding to resume or upload again.

`upload-attempt.json` without `upload.json` fences a run: the bot started sending the file but never read a
video ID. The fence stays until Studio answers clearly (the owner never has to clear it by hand):

- one complete draft with the attempt's title (or the staged file name Studio uses while the title is not
  applied yet) means the upload finished: write the receipt and continue with details and scheduling;
- only incomplete rows (Resume upload / Cancel upload, failed or abandoned processing) or no row at all means
  no playable video exists: keep the attempt record as `upload-attempt.stale-*.json` and let the run upload again;
- anything unclear (several complete rows, a page that cannot be trusted, an attempt younger than ten minutes)
  keeps the fence and is reported. Nothing is ever deleted in Studio.
"""

from __future__ import annotations

import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

from . import account, config, logic, youtube

MIN_ATTEMPT_AGE_SECONDS = 600
DRAFTS_FILTER = "?filter=%5B%7B%22name%22%3A%22VISIBILITY%22%2C%22value%22%3A%5B%22DRAFT%22%5D%7D%5D"
# Studio's own wording in the two interface languages the upload profiles use.
INCOMPLETE_MARKERS = (
    "retomar o envio", "cancelar envio", "falha no envio", "processamento interrompido",
    "resume upload", "cancel upload", "failed to upload", "processing abandoned",
)
EMPTY_MARKERS = ("nenhum conteúdo", "no content available", "no videos")
_ID = re.compile(r"(?:/video/|watch\?v=)([A-Za-z0-9_-]{11})")


def log(message: str) -> None:
    print(f"[reconcile] {message}", flush=True)


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", (text or "").lower())).strip()


def classify(rows: list[dict], attempt_title: str, topic: str, meta_title: str = "") -> tuple[str, str]:
    """Return (decision, video_id). Decision: found, incomplete, none or ambiguous.

    A row is {"text": visible row text, "id": video id or "", "buttons": [labels]}. The title may be the real
    title or the staged file name ("upload <topic words> <hash>") while Studio has not applied it yet.
    """
    wanted = [normalize(value) for value in (attempt_title, meta_title) if value]
    staged = "upload " + normalize(topic)
    matches = []
    for row in rows:
        text = normalize(row.get("text", ""))
        head = text[:260]
        body = re.sub(r"^(?:\d+ )+", "", head)  # drop a leading duration such as "52:37"
        if any(value and value in head for value in wanted) or body.startswith(staged):
            matches.append(row)
    if not matches:
        return "none", ""

    def incomplete(row: dict) -> bool:
        blob = " ".join([row.get("text", ""), *row.get("buttons", [])]).lower()
        return any(marker in blob for marker in INCOMPLETE_MARKERS)

    complete = [row for row in matches if not incomplete(row)]
    if len(complete) == 1 and complete[0].get("id"):
        return "found", complete[0]["id"]
    if complete:
        return "ambiguous", ""
    return "incomplete", ""


def read_draft_rows(context) -> list[dict] | None:
    """Rows of the verified channel's drafts view, or None when the page cannot be trusted."""
    page = context.new_page()
    try:
        page.goto(config.STUDIO_UPLOAD + DRAFTS_FILTER, timeout=90000)
        page.wait_for_timeout(9000)
        account.verify_channel_identity(page.url, config.CHANNEL_ID)
        rows = page.evaluate("""() => [...document.querySelectorAll('ytcp-video-row')].slice(0, 60).map(r => ({
            text: (r.innerText || '').replace(/\\s+/g, ' ').slice(0, 400),
            hrefs: [...r.querySelectorAll('a')].map(a => a.getAttribute('href') || ''),
            buttons: [...r.querySelectorAll('button,ytcp-button')].map(b => (b.getAttribute('aria-label') || b.innerText || '').trim())
        }))""")
        body = page.locator("body").inner_text().lower()
    except Exception as error:
        log(f"could not read the drafts view: {error}")
        return None
    finally:
        page.close()
    if not rows and not any(marker in body for marker in EMPTY_MARKERS):
        return None
    result = []
    for row in rows:
        found = next((m.group(1) for href in row["hrefs"] if (m := _ID.search(href))), "")
        result.append({"text": row["text"], "id": found, "buttons": row["buttons"]})
    return result


def _attempt_age_seconds(attempt: dict) -> float:
    try:
        started = datetime.fromisoformat(attempt["startedAt"])
    except (KeyError, ValueError):
        return float("inf")
    return (datetime.now(timezone.utc) - started).total_seconds()


def _set_aside(run_dir: Path, attempt: Path, reason: str) -> None:
    attempt.rename(run_dir / f"upload-attempt.stale-{time.strftime('%Y%m%dT%H%M%S')}.json")
    logic.record_event(run_dir, "upload", "fence-cleared", reason)


def reconcile_attempt(context, run_dir: Path, topic: str, meta: dict) -> str:
    """Resolve an unconfirmed attempt. Returns found, incomplete, none, ambiguous, unknown, recent or clear."""
    attempt = run_dir / "upload-attempt.json"
    if (run_dir / "upload.json").is_file() or not attempt.is_file():
        return "clear"
    data = json.loads(attempt.read_text(encoding="utf-8"))
    if _attempt_age_seconds(data) < MIN_ATTEMPT_AGE_SECONDS:
        return "recent"
    rows = read_draft_rows(context)
    if rows is None:
        return "unknown"
    decision, video_id = classify(rows, data.get("title", ""), topic, meta.get("title", ""))
    log(f"{topic[:60]}: Studio says {decision}{' ' + video_id if video_id else ''}")
    if decision == "found":
        youtube.write_result(run_dir, {"videoId": video_id, "url": f"https://youtu.be/{video_id}", "slot": "",
                                       "visibility": "scheduled", "endScreen": False, "scheduled": False,
                                       "detailsApplied": False})
        _set_aside(run_dir, attempt, f"completed draft {video_id} found in Studio")
    elif decision in ("incomplete", "none"):
        _set_aside(run_dir, attempt, f"Studio has no playable video for this attempt ({decision})")
    return decision
