"""Finish the title, description and tags of a video Studio already holds. Never uploads or schedules.

Studio names a new draft after the staged upload file ("upload <run> <32 hex>"). When the edit page refuses
the details of a fresh draft, the upload path schedules first and edits after. On 2026-12-09 the browser died
between those two steps and a Story & Prayer Short went public on 2026-12-14 under its file name. Three
things now stand in the way (docs/UPLOAD-RECOVERY.md, "Details after the schedule"):

- the receipt says `detailsApplied: false` from the upload until Studio shows the real title;
- the schedule dialog gets the real title first and refuses to schedule a file name (`youtube.title_before_schedule`);
- this module finishes every pending receipt at the start of a `faith-shorts` run and, on request, audits the
  live catalog of one channel: `python3 -m tools.ytbot repair-details --channel <slug> [--dry-run]`.
"""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path

from . import config, upload_guard, video_details, youtube


def log(message: str) -> None:
    print(f"[details-repair] {message}", flush=True)


def _read(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def receipts(root: Path) -> dict[str, Path]:
    """Run folders under `root` by the video ID of their `upload.json`.

    `runs` may be a link to the larger volume (docs/CLEANUP.md), so links are followed, each real folder once.
    """
    found: dict[str, Path] = {}
    seen: set[str] = set()
    for folder, names, files in os.walk(root, followlinks=True):
        real = os.path.realpath(folder)
        if real in seen:
            names[:] = []
            continue
        seen.add(real)
        names.sort()
        if "upload.json" in files:
            video_id = _read(Path(folder) / "upload.json").get("videoId")
            if video_id:
                found.setdefault(video_id, Path(folder))
    return found


def pending(root: Path) -> list[Path]:
    """Run folders whose video is in Studio while its receipt says the details never got there."""
    return [run_dir for run_dir in receipts(root).values()
            if _read(run_dir / "upload.json").get("detailsApplied") is False
            and (run_dir / "metadata.json").is_file()]


def _state(video: dict) -> str:
    if video.get("privacy") == "VIDEO_PRIVACY_PUBLIC":
        return "public"
    return "scheduled" if video.get("scheduled") else "private"


def targets(videos: list[dict], known: dict[str, Path]) -> list[dict]:
    """Videos of the live catalog that need their details: a file-name title, or a receipt that says so.

    `videos` are catalog rows ({"id", "title", "privacy", "scheduled"}); `known` maps video IDs to run folders.
    Only a public or scheduled video is repaired. A private, unscheduled one is a draft (often the leftover of
    an upload that was sent again) and is only listed: the upload path owns it and nothing here touches it.
    A target without a run folder (or without its metadata) is reported for the owner.
    """
    found = []
    for video in videos:
        run_dir = known.get(video["id"])
        placeholder = upload_guard.placeholder_title(video.get("title", ""))
        flagged = run_dir is not None and _read(run_dir / "upload.json").get("detailsApplied") is False
        state = _state(video)
        if not placeholder and not (flagged and state != "private"):
            continue
        usable = run_dir is not None and (run_dir / "metadata.json").is_file()
        found.append({"id": video["id"], "title": video.get("title", ""), "placeholder": placeholder,
                      "state": state, "run": str(run_dir) if usable else ""})
    return found


def _is_short(run_dir: Path, meta: dict) -> bool:
    return (run_dir.parent.name == "shorts" or run_dir.name == "short" or meta.get("kind") == "short"
            or "#shorts" in (meta.get("title") or "").lower())


def repair_run(context, run_dir: Path) -> dict:
    """Apply the run's own metadata to its existing video and record it. Raises when Studio did not keep it."""
    receipt = _read(run_dir / "upload.json")
    meta = _read(run_dir / "metadata.json")
    video_id = receipt.get("videoId")
    if not video_id:
        raise upload_guard.UploadBlocked(f"{run_dir.name} has no video ID; there is nothing to repair")
    title = (meta.get("title") or "").strip()
    if not title or upload_guard.placeholder_title(title) or not (meta.get("description") or "").strip():
        raise upload_guard.UploadBlocked(f"{run_dir.name} has no usable metadata title and description")
    page = youtube.open_edit(context, video_id)
    try:
        video_details.apply_details(page, run_dir, meta, custom_thumbnail=not _is_short(run_dir, meta))
    finally:
        page.close()
    receipt["detailsApplied"] = True
    youtube.write_result(run_dir, receipt)
    log(f"{video_id}: {title}")
    return receipt


def note_pending(run_dir: Path, video_id: str) -> None:
    """Journal a video that was scheduled while its details are still owed, so the run's report names it."""
    log(f"{video_id} is scheduled but its title, description and tags are still owed")
    _incident(run_dir, f"{video_id} scheduled without confirmed details; repair-details finishes it")


def _incident(run_dir: Path, error: Exception | str) -> None:
    detail = " ".join(str(error).split())
    slug = config.CHANNEL.slug if config.CHANNEL else ""
    try:
        with (config.DATA / "incidents.log").open("a", encoding="utf-8") as incidents:
            incidents.write(f"{datetime.now().isoformat(timespec='seconds')} details-repair {slug} "
                            f"{run_dir.name}: {detail}\n")
    except OSError as journal_error:
        log(f"could not record the incident: {journal_error}")


def repair_pending(context, root: Path, limit: int = 6) -> dict:
    """Batch pre-step: finish receipts left with `detailsApplied: false`. One failure never stops the batch."""
    report = {"repaired": [], "failed": []}
    from . import runtime

    for run_dir in pending(root)[:limit]:
        try:
            report["repaired"].append(repair_run(context, run_dir)["videoId"])
        except runtime.DeferredLogin:
            raise
        except Exception as error:
            log(f"{run_dir.name} still needs its details: {error}")
            _incident(run_dir, error)
            report["failed"].append(run_dir.name)
    return report


def run_channel(slug: str, dry_run: bool = False) -> dict:
    """Audit one channel's live catalog and re-apply the details of every video that needs them."""
    from playwright.sync_api import sync_playwright

    from . import account, channels, comments, runtime, site_cta
    from .accounts_store import AccountStore

    store = AccountStore()
    identifier = comments.account_for(store, slug)
    report: dict = {"videos": 0, "repaired": [], "failed": [], "unmatched": [], "drafts": []}
    with store.profile_lock(identifier):
        store.activate(identifier)
        channels.apply(slug)
        runtime.start_hidden_chrome()
        with sync_playwright() as playwright:
            browser = runtime.connect_cdp(
                playwright, f"http://127.0.0.1:{store.account(identifier)['cdp_port']}")
            context = browser.contexts[0]
            account.ensure_channel(context)
            videos = site_cta.collect(context)  # the verified channel's complete catalog, Shorts and long videos
            report["videos"] = len(videos)
            for target in targets(videos, receipts(config.DATA_DIR)):
                label = f"{target['id']} [{target['state']}] {target['title']!r}"
                if target["state"] == "private":
                    log(f"{label}: unscheduled draft or private video; left alone")
                    report["drafts"].append(target["id"])
                elif not target["run"]:
                    log(f"{label}: no local run with metadata; the owner must set its details")
                    report["unmatched"].append(target["id"])
                elif dry_run:
                    log(f"{label}: would re-apply the details from {target['run']}")
                else:
                    try:
                        repair_run(context, Path(target["run"]))
                        report["repaired"].append(target["id"])
                    except Exception as error:
                        log(f"{label}: {error}")
                        _incident(Path(target["run"]), error)
                        report["failed"].append(target["id"])
            if identifier != "legacy":
                browser.close()
    log(f"{slug}: {report}")
    return report
