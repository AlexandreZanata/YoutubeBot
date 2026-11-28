"""Advance prepared archival episodes through the canonical documentary pipeline."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

from . import channels, config, documentary, documentary_commands as doc, logic
from .accounts_store import AccountStore, write_private
from .distribute import UPLOAD_ACCOUNTS, _next_slot, last_scheduled, runs_root
from .production_errors import ProductionBlocked

RUN_NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def plan(references: list[str]) -> list[dict]:
    items = []
    for reference in references:
        channel, _, run = reference.partition("/")
        if channel not in channels.DOCUMENTARY_CHANNELS or not RUN_NAME.fullmatch(run):
            raise ValueError("use --documentary <bathylora|sepia-atlas>/<run>")
        root = runs_root(channel) / run
        topic = root / "topic.txt"
        items.append({
            "kind": "documentary", "channel": channel, "run": run,
            "topic": topic.read_text(encoding="utf-8").strip() if topic.is_file() else run,
            "slot": "", "upload_account": UPLOAD_ACCOUNTS[channel],
        })
    return items


def _read(path: Path, default=None):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else default


def _fingerprint(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _source_inputs(root: Path, item: dict) -> tuple[SimpleNamespace, dict]:
    required = ("topic.txt", "article.txt", "metadata.json")
    if not all((root / name).is_file() for name in required):
        raise ProductionBlocked("waiting_input", "Prepare the archival script, topic and metadata")
    spoken = (root / "article.txt").read_text(encoding="utf-8")
    from .chat import is_brazilian_portuguese
    words = set(re.findall(r"\w+", spoken.casefold()))
    if is_brazilian_portuguese(spoken) or not {"the", "and", "of", "in", "with"} <= words:
        raise ProductionBlocked("waiting_input", "Documentary narration must be in English")
    metadata = _read(root / "metadata.json")
    if (not isinstance(metadata, dict) or not metadata.get("title") or
            not metadata.get("description") or metadata["description"].startswith("Replace with ")):
        raise ProductionBlocked("waiting_input", "Complete the editorial metadata")
    args = SimpleNamespace(
        channel=item["channel"], run=item["run"], min_match=0.80, allow_length=False,
        scenes="", min_photos=20, no_resume=False, min_minutes=14,
    )
    if not (root / "sources.json").is_file() and (root / "scenes.json").is_file():
        doc.cmd_collect(args)
    sources = _read(root / "sources.json", [])
    if not isinstance(sources, list) or len(sources) < 20:
        raise ProductionBlocked("waiting_input", "Prepare at least twenty verified archival scenes")
    for source in sources:
        if (source.get("generated") or not documentary.license_allowed(source.get("license", "")) or
                not str(source.get("source_page", "")).startswith("https://") or
                not Path(source.get("file", "")).is_file()):
            raise ProductionBlocked("waiting_input", "Fix missing or unverified archival sources")
    cover = _read(root / "production-cover.json", {})
    if not isinstance(cover, dict):
        raise ProductionBlocked("waiting_input", "Invalid documentary cover settings")
    args.thumb_photo = ""
    if cover.get("photo"):
        candidate = root / "photos" / (str(cover["photo"]) + ".jpg")
        # The cover must be one of the verified photos, even if an explicit ID was supplied.
        if (not re.fullmatch(r"[0-9]{3}", str(cover["photo"])) or
                candidate.resolve() not in {Path(source["file"]).resolve() for source in sources}):
            raise ProductionBlocked("waiting_input", "Select a verified photo ID for the cover")
        args.thumb_photo = str(cover["photo"])
    args.thumb_title = cover.get("title", "")
    args.thumb_template = cover.get("template", "encounter")
    if (not isinstance(args.thumb_title, str) or len(args.thumb_title) > 60
            or args.thumb_template not in {"encounter", "discovery", "unknown"}):
        raise ProductionBlocked("waiting_input", "Invalid documentary cover title or template")
    return args, metadata


def _make_media(root: Path, item: dict) -> dict:
    args, metadata = _source_inputs(root, item)
    root.chmod(0o700)
    audit_file = root / "production-audit.json"
    audit_inputs = {name: _fingerprint(root / name) for name in ("article.txt", "sources.json")}
    previous_qc = _read(root / "production-qc.json", {})
    if any(previous_qc.get(name) and previous_qc[name] != value for name, value in audit_inputs.items()):
        raise ProductionBlocked("quality_control", "Audited inputs changed after the verified render")
    if _read(audit_file) != audit_inputs:
        try:
            doc.cmd_audit(args)
        except SystemExit as error:
            raise ProductionBlocked("waiting_input", "Narration did not pass the source audit") from error
        write_private(audit_file, audit_inputs)
    narration = root / "narration-90x.aac"
    if (root / "narration.aac").is_file():
        documentary.slow_narration(root, factor=0.9)
    else:
        doc.cmd_narrate(args)
    video = root / "video.mp4"
    original = root / "video-09x.mp4"
    render_inputs = {**audit_inputs, "narration-90x.aac": _fingerprint(narration),
                     "cover": [args.thumb_photo, args.thumb_title, args.thumb_template]}
    render_proof = root / "production-render.json"
    render_record = _read(render_proof, {})
    frozen_inputs = render_record.get("inputs", render_record)
    if frozen_inputs and frozen_inputs != render_inputs:
        raise ProductionBlocked("quality_control", "Documentary inputs changed after the render")
    can_copy = (original.is_file() and render_record.get("video_sha256")
                and _fingerprint(original) == render_record["video_sha256"])
    if can_copy and (not video.is_file() or _fingerprint(video) != render_record["video_sha256"]):
        logic.require_free_space(root, 2, "documentary upload copy")
        doc.copy_rendered_video(original, video)
    elif not video.is_file() or not original.is_file():
        logic.require_free_space(root, 2, "documentary render")
        def record_render(path: Path) -> None:
            write_private(render_proof, {"inputs": render_inputs, "video_sha256": _fingerprint(path)})

        args.on_rendered = record_render
        doc.cmd_render(args)
    meta = _read(root / "metadata.json", metadata)
    if "VIDEO CHAPTERS" not in meta.get("description", ""):
        raise ProductionBlocked("quality_control", "Documentary description is missing source chapters")
    proof_path = root / "production-qc.json"
    signatures = {
        name: _fingerprint(root / name)
        for name in ("video.mp4", "thumbnail.png", "metadata.json", "sources.json", "article.txt")
    }
    if signatures != previous_qc:
        # Duration is a target. QC still checks the video, audio, cover and provenance.
        args.allow_length = True
        try:
            doc.cmd_qc(args)
        except SystemExit as error:
            raise ProductionBlocked("quality_control", "Documentary QC failed") from error
        if not video.samefile(original) and signatures["video.mp4"] != _fingerprint(original):
            raise ProductionBlocked("quality_control", "Upload file differs from the QC render")
        write_private(proof_path, signatures)
    return meta


def _studio_slot(item: dict, payload: dict, result: dict) -> datetime:
    now = datetime.now()
    earliest = now + timedelta(minutes=config.MIN_LEAD_MINUTES)
    occupied = logic.scheduled_slots(payload)
    saved = logic.slot_from_label(result.get("slot") or item["slot"], None)
    if (saved and saved.hour in config.SLOT_HOURS and not saved.minute and
            saved >= earliest and (saved.date(), saved.hour) not in occupied):
        return saved
    latest = last_scheduled(item["channel"], now)
    studio_end = max(
        (datetime.combine(day, datetime.min.time()).replace(hour=hour)
         for day, hour in occupied),
        default=None,
    )
    last = max((moment for moment in (latest, studio_end) if moment and moment >= now), default=None)
    slot = _next_slot(item["channel"], last, now)
    while slot < earliest:
        slot = _next_slot(item["channel"], slot, now)
    return slot


def _publish(root: Path, item: dict, result: dict, meta: dict) -> None:
    from playwright.sync_api import sync_playwright

    from . import account, catalog, runtime, upload_dialog, upload_guard, video_details, youtube
    from .service_jobs import channel_lock

    store = AccountStore()
    with (channel_lock(item["channel"], wait=True), store.profile_lock(item["upload_account"]),
          sync_playwright() as pw):
        store.activate(item["upload_account"])
        runtime.start_hidden_chrome()
        _, context = runtime.connect_hidden(pw)
        account.ensure_channel(context)
        video_id = result.get("videoId")
        saved = logic.slot_from_label(result.get("slot", ""), None)
        confirmed = bool(video_id and saved and upload_dialog.scheduled_at(context, video_id, saved))
        if result.get("scheduled") and not confirmed:
            raise ProductionBlocked("slot_conflict", "Studio no longer confirms the saved schedule")
        if confirmed and result.get("detailsApplied") is not False:
            result.update(scheduled=True, visibility="scheduled")
            youtube.write_result(root, result)
            return

        payload = catalog.fetch_creator_videos(context)
        if not isinstance(payload.get("videos"), list):
            raise RuntimeError("Studio did not return a verified catalog")
        if not any(row.get("privacy") == "VIDEO_PRIVACY_PUBLIC"
                   and row.get("status") == "VIDEO_STATUS_PROCESSED"
                   for row in payload["videos"]):
            raise ProductionBlocked("waiting_input", "The channel's first episode stays private for review")
        slot = saved if confirmed else _studio_slot(item, payload, result)
        if not video_id:
            if any(logic.slug(existing["title"]) == logic.slug(meta["title"])
                   for existing in catalog.studio_videos(payload)):
                raise ProductionBlocked("uncertain_upload", "Matching title already exists in Studio")
            upload_guard.preflight(root, meta)
            video_id = youtube.upload_video(context, root, meta)
            result = {"videoId": video_id, "url": f"https://youtu.be/{video_id}",
                      "slot": logic.slot_label(slot), "visibility": "draft",
                      "scheduled": False, "detailsApplied": False, "endScreen": False}
            youtube.write_result(root, result)
        if not result.get("detailsApplied") or not result.get("endScreen"):
            page = youtube.open_edit(context, video_id)
            try:
                if not result.get("detailsApplied"):
                    video_details.apply_details(page, root, meta, custom_thumbnail=True)
                    result["detailsApplied"] = True
                    youtube.write_result(root, result)
                if not result.get("endScreen"):
                    youtube.wait_for_checks(page, timeout=80)
                    try:
                        youtube.add_end_screen(page)
                        upload_guard.verify_end_screen(page)
                        result["endScreen"] = True
                        youtube.write_result(root, result)
                    except Exception as error:
                        youtube.log(f"end screen requires an audit: {error}")
            finally:
                page.close()
        result.update(slot=logic.slot_label(slot))
        youtube.write_result(root, result)
        if not confirmed:
            result = youtube.schedule_existing(context, root, result, slot)
        result.update(scheduled=True, visibility="scheduled")
        youtube.write_result(root, result)
        logic.set_run_field(root, slot=result["slot"], video=result["url"])


def advance(item: dict) -> None:
    channels.apply(item["channel"])
    root = config.RUNS / item["run"]
    result = _read(root / "upload.json", {})
    if not isinstance(result, dict) or (result.get("videoId") and
            not re.fullmatch(r"[A-Za-z0-9_-]{11}", str(result["videoId"]))):
        raise ProductionBlocked("uncertain_upload", "Existing Studio receipt is invalid")
    if result.get("videoId"):
        # The earlier verified media stays in the draft. Finish details and scheduling in Studio.
        meta = _read(root / "metadata.json", {})
    else:
        if any((root / name).exists() for name in (
                "upload.json", "upload-attempt.json", "documentary-upload-attempt.json")):
            raise ProductionBlocked("uncertain_upload", "Existing transfer has no verified Studio ID")
        meta = _make_media(root, item)
    _publish(root, item, result, meta)
