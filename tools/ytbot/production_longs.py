"""Freeze long-form topics and slots, then continue each run by its Studio receipt."""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import time
from collections import deque
from contextlib import ExitStack
from datetime import datetime, timedelta
from pathlib import Path

from . import (account, catalog, channels, community, config, distribute,
               logic, pipeline, runtime, topics, upload_dialog, video_details, youtube)
from .accounts_store import AccountStore, read_private, write_private
from .production_errors import ProductionBlocked
from .service_jobs import channel_lock


def _receipt(run_dir: Path) -> dict:
    path = run_dir / "upload.json"
    if not path.exists() and not path.is_symlink():
        return {}
    try:
        result = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(result, dict):
            raise ValueError("malformed upload record")
        video_id = result.get("videoId")
        if not isinstance(video_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
            raise ValueError("missing video ID")
        return result
    except (OSError, ValueError) as error:
        raise ProductionBlocked("uncertain_upload", "existing upload record needs reconciliation") from error


def _has_attempt(run_dir: Path) -> bool:
    path = run_dir / "upload-attempt.json"
    return path.exists() or path.is_symlink()


def _queued(root: Path) -> deque[tuple[str, dict]]:
    source = root.parent / "topics.txt"
    if not source.is_file():
        return deque()
    try:
        saved_catalog = json.loads((root.parent / "catalog.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        saved_catalog = []
    known = []
    if isinstance(saved_catalog, list):
        known = [entry for entry in saved_catalog
                 if isinstance(entry, dict) and isinstance(entry.get("title"), str)]
    eligible = {}
    for line in source.read_text(encoding="utf-8").splitlines():
        topic = topics._sanitize_topic(line)
        if not topic:
            continue
        key = logic.slug(topic)
        run_dir = root / key
        if run_dir.is_symlink():
            continue
        try:
            result = _receipt(run_dir)
        except ProductionBlocked:
            continue
        if result.get("scheduled") or (not result and _has_attempt(run_dir)):
            continue
        if key in eligible or (not result and logic.similar_topics(topic, known)):
            continue
        eligible[key] = (topic, result)
        known.append({"title": topic})
    return deque(eligible.values())


def plan(count: int) -> list[dict]:
    """Allocate owner-queued topics first, then durably fill the remaining capacity."""
    if count < 0:
        raise ValueError("long-form count must be nonnegative")
    if not count:
        return []
    now = datetime.now()
    earliest = now + timedelta(minutes=config.MIN_LEAD_MINUTES)
    candidates = {}
    ends = {}
    reserved = {}
    for slug in channels.CHANNELS:
        if slug in channels.DOCUMENTARY_CHANNELS:
            continue
        root = distribute.runs_root(slug)
        queue = _queued(root)
        ends[slug] = None
        reserved[slug] = {}
        for path in sorted(root.glob("*/upload.json")):
            try:
                receipt = _receipt(path.parent)
            except ProductionBlocked:
                continue
            slot = logic.slot_from_label(receipt.get("slot", ""), None)
            if slot and slot >= earliest:
                reserved[slug].setdefault(slot, set()).add(path.parent.name)
            if receipt.get("scheduled") and slot and slot > now:
                ends[slug] = max(ends[slug] or slot, slot)
        channel_hours = channels.get(slug).slots
        candidates[slug] = deque(
            (topic, receipt) for topic, receipt in queue
            if _eligible_draft(receipt, topic, channel_hours, reserved[slug], earliest)
        )

    planned = []
    added = dict.fromkeys(candidates, 0)
    for _ in range(count):
        if not any(candidates.values()):
            _fill_next_channel(candidates, ends, count - len(planned), now)
        slug = min((name for name, queue in candidates.items() if queue),
                   key=lambda name: ends[name] or datetime.min)
        topic, receipt = candidates[slug].popleft()
        run = logic.slug(topic)
        slot = logic.slot_from_label(receipt.get("slot", ""), None)
        if not slot:
            slot = distribute._next_slot(slug, ends[slug], now)
            while slot < earliest or slot in reserved[slug]:
                slot = distribute._next_slot(slug, slot, now)
        reserved[slug][slot] = {run}
        ends[slug] = max(ends[slug] or slot, slot)
        style = logic.thumbnail_style(added[slug]) if slug == "fallem-prince" else "dense"
        planned.append({"kind": "long", "channel": slug, "topic": topic, "run": run,
                        "slot": logic.slot_label(slot), "thumbnail_style": style})
        added[slug] += 1
    return planned


def _eligible_draft(receipt: dict, topic: str, hours: tuple[int, ...],
                    reserved: dict, earliest: datetime) -> bool:
    slot = logic.slot_from_label(receipt.get("slot", ""), None)
    if not slot:
        return True
    return (slot >= earliest and slot.hour in hours and slot.minute == 0
            and reserved.get(slot) == {logic.slug(topic)})


def _cooldown_path(slug: str) -> Path:
    return config.DATA / "production" / "topic-cooldowns" / f"{slug}.json"


def _fill_next_channel(candidates: dict, ends: dict, remaining: int, now: datetime) -> None:
    available = {}
    as_of = now.isoformat(timespec="seconds")
    for slug in candidates:
        state = read_private(_cooldown_path(slug), {})
        if not state or state.get("until", "") <= as_of:
            available[slug] = ends[slug]
    while available:
        slug = min(available, key=lambda name: available[name] or datetime.min)
        amount = min(12, distribute.allocate_by_date(remaining, available)[slug])
        try:
            candidates[slug].extend((topic, {}) for topic in _fill_topic_queue(slug, amount))
            return
        except ProductionBlocked as error:
            if error.code == "login_required":
                raise
            _record_topic_cooldown(slug, error)
        except Exception as error:
            _record_topic_cooldown(slug, error)
        del available[slug]
    raise ProductionBlocked("waiting_input", "no long topic queue could supply the remaining items")


def _record_topic_cooldown(slug: str, error: Exception) -> None:
    until = (datetime.now() + timedelta(minutes=5)).isoformat(timespec="seconds")
    write_private(_cooldown_path(slug), {"until": until})
    print(f"[production-long] {slug} topic generation paused until {until} ({type(error).__name__})",
          flush=True)


def _fill_topic_queue(slug: str, count: int) -> list[str]:
    from playwright.sync_api import sync_playwright

    channels.apply(slug)
    root = config.RUNS
    path = config.TOPICS
    store = AccountStore()
    with channel_lock(slug), store.generation_slots(), sync_playwright() as playwright:
        if path.is_symlink():
            raise ProductionBlocked("waiting_input", "canonical long topic queue is a symlink")
        existing = path.read_text(encoding="utf-8") if path.is_file() else ""
        excluded = [topics._sanitize_topic(line) for line in existing.splitlines() if line.strip()]
        for directory in sorted(root.glob("*")):
            if not directory.is_dir():
                continue
            saved = directory / "topic.txt"
            if saved.is_file():
                excluded.append(saved.read_text(encoding="utf-8").strip())
            else:
                excluded.append(directory.name.replace("-", " "))
        _browser, context = _connect(playwright, store, "legacy")
        try:
            with runtime.defer_login_requests():
                fresh = topics.prepare_topics(context, count, excluded)
        except runtime.DeferredLogin as error:
            _request_login(error)
        names = {logic.slug(topic) for topic in fresh}
        if (len(fresh) != count or len(names) != count or
                any((root / name).exists() or (root / name).is_symlink() for name in names) or
                names.intersection(logic.slug(topic) for topic in excluded if topic)):
            raise RuntimeError("topic selection produced a repeated or previously attempted topic")
        _save_topics(path, existing, fresh)
        return fresh


def _save_topics(path: Path, existing: str, fresh: list[str]) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    separator = "\n" if existing and not existing.endswith("\n") else ""
    with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, prefix=".topics-", delete=False,
    ) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(existing + separator + "\n".join(fresh) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            temporary.unlink(missing_ok=True)
            raise
    try:
        current = path.read_text(encoding="utf-8") if path.is_file() else ""
        if path.is_symlink() or current != existing:
            raise RuntimeError("owner topic queue changed while themes were generated")
        temporary.replace(path)
        descriptor = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
    finally:
        temporary.unlink(missing_ok=True)


def _profile(store: AccountStore, slug: str) -> str:
    binding = store.load()["bindings"].get(slug)
    if binding:
        if binding.get("channel_id") != config.CHANNEL_ID:
            raise ProductionBlocked("identity_mismatch", "saved upload binding does not match the channel")
        return binding["account_id"]
    return distribute.UPLOAD_ACCOUNTS.get(slug, "legacy")


def _connect(playwright, store: AccountStore, profile: str):
    store.activate(profile)
    runtime.start_hidden_chrome()
    return runtime.connect_hidden(playwright)


def _validated_video(path: Path) -> bool:
    if not path.is_file():
        return False
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type",
         "-of", "json", str(path)],
        capture_output=True, text=True, timeout=30,
    )
    if probe.returncode:
        return False
    try:
        info = json.loads(probe.stdout)
        stream_types = {stream.get("codec_type") for stream in info.get("streams", [])}
        return {"audio", "video"} <= stream_types and float(info["format"]["duration"]) > 0
    except (AttributeError, KeyError, TypeError, ValueError):
        return False


def _assets(playwright, store, upload_context, upload_profile, topic, run_dir, item):
    browser, generator = _connect(playwright, store, "legacy")
    runtime.configure_downloads(browser)
    runtime.configure_extension(generator)
    run_dir.mkdir(parents=True, exist_ok=True)
    record = run_dir / "record.json"
    if not record.exists():
        logic.set_run_field(run_dir, thumbnail_style=item.get("thumbnail_style", "dense"))
    video = run_dir / "video.mp4"
    rendered = _validated_video(video)
    if video.exists() and not rendered:
        video.rename(video.with_name(f"video-corrupt-{time.time_ns()}.mp4"))
    try:
        with runtime.defer_login_requests():
            pipeline.asset_stage(generator, topic)
    except runtime.DeferredLogin as error:
        _request_login(error)
    if not rendered and not _validated_video(video):
        raise RuntimeError("long video failed media verification")
    try:
        with runtime.defer_login_requests():
            community.ensure_post(upload_context, [topic], art_context=generator)
    except runtime.DeferredLogin as error:
        store.activate(upload_profile)
        _request_login(error)
    except Exception as error:
        print(f"[production-long] community check warning: {error}", flush=True)


def _repair_details(context, run_dir: Path, receipt: dict) -> None:
    if receipt.get("detailsApplied") is True:
        return
    if receipt.get("scheduled") and receipt.get("detailsApplied") is not False:
        return
    meta = json.loads((run_dir / "metadata.json").read_text(encoding="utf-8"))
    page = youtube.open_edit(context, receipt["videoId"])
    try:
        video_details.apply_details(page, run_dir, meta)
    finally:
        page.close()
    receipt["detailsApplied"] = True
    youtube.write_result(run_dir, receipt)


def _request_login(error: runtime.DeferredLogin) -> None:
    runtime.request_login(error.url, str(error))
    raise ProductionBlocked("login_required", str(error)) from error


def _check_slot(context, run_dir: Path, receipt: dict, slot: datetime) -> None:
    if slot < datetime.now() + timedelta(minutes=config.MIN_LEAD_MINUTES):
        raise ProductionBlocked("slot_conflict", "frozen long slot passed the scheduling lead time")
    payload = catalog.fetch_creator_videos(context)
    if not isinstance(payload.get("videos"), list):
        raise RuntimeError("Studio did not return the channel schedule")
    if (slot.date(), slot.hour) in logic.scheduled_slots(payload):
        if not receipt or not upload_dialog.scheduled_at(context, receipt["videoId"], slot):
            raise ProductionBlocked("slot_conflict", "frozen long slot is occupied in Studio")
        receipt["scheduled"] = True
        youtube.write_result(run_dir, receipt)
    if not receipt:
        title = json.loads((run_dir / "metadata.json").read_text(encoding="utf-8"))["title"]
        if any(logic.slug(existing["title"]) == logic.slug(title)
               for existing in catalog.studio_videos(payload)):
            raise ProductionBlocked("uncertain_upload", "matching long title already exists in Studio")


def advance(item: dict) -> None:
    """Continue one frozen topic through a Studio-confirmed schedule."""
    from playwright.sync_api import sync_playwright

    from . import site_cta

    slug, topic = item["channel"], item["topic"]
    if item["kind"] != "long" or slug in channels.DOCUMENTARY_CHANNELS:
        raise ValueError("production long worker requires a long-form channel item")
    channel = channels.apply(slug)
    config.BROWSER_IMAGES = True
    slot = logic.slot_from_label(item["slot"], None)
    if not slot or slot.hour not in channel.slots or slot.minute:
        raise ValueError("frozen long slot must use a channel publication hour")
    run_dir = logic.run_path(topic)
    if run_dir.name != item["run"] or run_dir.is_symlink():
        raise ValueError("frozen long run does not match the topic")
    with ExitStack() as stack:
        stack.enter_context(channel_lock(slug))
        receipt = _receipt(run_dir)
        scheduled = receipt.get("scheduled")
        previous_slot = logic.slot_from_label(receipt.get("slot", ""), None)
        if previous_slot and previous_slot != slot:
            raise ProductionBlocked("slot_conflict", "frozen long slot differs from the Studio record")
        if scheduled and receipt.get("detailsApplied") is not False:
            return
        if not receipt and _has_attempt(run_dir):
            raise ProductionBlocked(
                "uncertain_upload", "upload attempt has no confirmed video ID; reconcile in Studio")
        if not scheduled and slot < datetime.now() + timedelta(minutes=config.MIN_LEAD_MINUTES):
            raise ProductionBlocked("slot_conflict", "frozen long slot passed the scheduling lead time")
        store = AccountStore()
        upload_profile = _profile(store, slug)
        stack.enter_context(store.profile_lock(upload_profile))
        generation = stack.enter_context(ExitStack())
        if not receipt or upload_profile == "legacy":
            generation.enter_context(store.generation_slots())
        playwright = stack.enter_context(sync_playwright())
        _browser, upload_context = _connect(playwright, store, upload_profile)
        try:
            with runtime.defer_login_requests():
                account.ensure_channel(upload_context)
        except runtime.DeferredLogin as error:
            _request_login(error)
        except RuntimeError as error:
            if "channel identity mismatch" in str(error):
                raise ProductionBlocked("identity_mismatch", str(error)) from error
            raise
        try:
            with runtime.defer_login_requests():
                site_cta.pin_sweep(upload_context)  # religion channels: pin comments on new public videos
        except runtime.DeferredLogin as error:
            _request_login(error)
        try:
            if not receipt:
                _assets(playwright, store, upload_context, upload_profile, topic, run_dir, item)
                if upload_profile != "legacy":
                    generation.close()
                store.activate(upload_profile)
            with runtime.defer_login_requests():
                if not scheduled:
                    _check_slot(upload_context, run_dir, receipt, slot)
                if receipt:
                    _repair_details(upload_context, run_dir, receipt)
                pipeline.upload_stage(upload_context, topic, slot)
        except runtime.DeferredLogin as error:
            _request_login(error)
        result = _receipt(run_dir)
        if (not result.get("scheduled") or result.get("detailsApplied") is False
                or result.get("slot") != logic.slot_label(slot)):
            raise RuntimeError("Studio did not confirm the long video schedule and details")
