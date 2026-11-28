"""Select and resume Shorts without crossing media or Studio upload fences."""

from __future__ import annotations

import json
import re
import subprocess
import uuid
from datetime import datetime, timedelta
from pathlib import Path

from PIL import Image

from . import account, catalog, config, faith_shorts as faith, logic, runtime, upload_dialog
from . import upload_guard, video_details, youtube
from .accounts_store import AccountStore, read_private, write_private
from .production_errors import ProductionBlocked
from .service_jobs import channel_lock
from .shorts_distribute import SHORTS_CHANNELS, last_scheduled, shorts_root


def _read(path: Path, default=None):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else default


def _fenced(root: Path) -> bool:
    return any((root / name).exists() or (root / name).is_symlink()
               for name in ("upload.json", "upload-attempt.json"))


def _fresh_topics(channel: str, root: Path) -> list[str]:
    return [
        topic for topic in faith.queued_topics(channel, root)
        if not (root / logic.slug(topic)).is_symlink() and not _fenced(root / logic.slug(topic))
    ]


def _receipt(root: Path) -> dict:
    path = root / "upload.json"
    if not path.exists() and not path.is_symlink():
        return {}
    try:
        result = _read(path) if not path.is_symlink() else None
        if not isinstance(result, dict) or not _verified_id(result.get("videoId")):
            raise ValueError("missing verified ID")
        return result
    except (OSError, ValueError) as error:
        raise ProductionBlocked("uncertain_upload", "Existing transfer has no verified Studio ID") from error


def _verified_id(value) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_-]{11}", value) is not None


def _slot_key(slot: datetime) -> tuple[int, int, int, int]:
    return slot.year, slot.month, slot.day, slot.hour


def _latest_occupied(occupied: set, hours: tuple[int, ...]) -> datetime | None:
    return max((datetime(*value) for value in occupied if value[-1] in hours), default=None)


def _next_slot(channel: str, previous: datetime | None, now: datetime,
               occupied: set | None = None) -> datetime:
    spec = faith.CHANNELS[channel]
    tomorrow = now.date() + timedelta(days=1)
    interval = spec.get("interval_days", 1)
    start = tomorrow
    if previous:
        elapsed = max(0, (tomorrow - previous.date()).days)
        start = previous.date() + timedelta(days=((elapsed + interval - 1) // interval) * interval)
    reserved = set(occupied or ())
    if previous and start == previous.date():
        reserved.update((start.year, start.month, start.day, hour)
                        for hour in spec["hours"] if hour <= previous.hour)
    return faith.short_slots(1, spec["hours"], start, occupied=reserved,
                             interval_days=interval, now=now)[0]


def plan(count: int) -> list[dict]:
    now = datetime.now()
    channels = list(SHORTS_CHANNELS)
    queues = {slug: _fresh_topics(slug, shorts_root(slug)) for slug in channels}
    ends = {slug: last_scheduled(slug, now) for slug in channels}
    occupied = {slug: faith.occupied_slots(shorts_root(slug)) for slug in channels}
    if count > sum(map(len, queues.values())):
        raise ProductionBlocked("waiting_input", "Add distinct topics to the channel Shorts queues")
    items = []
    for _ in range(count):
        channel = min((slug for slug in channels if queues[slug]),
                      key=lambda slug: ends[slug] or datetime.min)
        topic = queues[channel].pop(0)
        previous = ends[channel] or _latest_occupied(occupied[channel], faith.CHANNELS[channel]["hours"])
        slot = _next_slot(channel, previous, now, occupied[channel])
        ends[channel] = slot
        items.append({"kind": "short", "channel": channel, "topic": topic, "run": logic.slug(topic),
                      "slot": logic.slot_label(slot), "upload_account": faith.CHANNELS[channel]["upload"]})
    return items


def _discard_invalid(path: Path) -> None:
    if path.is_file():
        path.rename(path.with_name(f"{path.name}.{uuid.uuid4().hex}.invalid"))


def _portrait(path: Path) -> bool:
    try:
        with Image.open(path) as image:
            if image.width < 640 or image.height <= image.width:
                return False
            image.verify()
            return True
    except (OSError, SyntaxError):
        return False


def _video_ready(path: Path, duration: float) -> bool:
    if not path.is_file() or duration <= 0:
        return False
    try:
        probe = json.loads(subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries",
             "format=duration:stream=codec_type,width,height", "-of", "json", str(path)],
            text=True, timeout=30, stderr=subprocess.DEVNULL,
        ))
        return (abs(float(probe["format"]["duration"]) - duration) <= 1
                and any(s["codec_type"] == "audio" for s in probe["streams"])
                and any((s.get("width"), s.get("height")) == (1080, 1920) for s in probe["streams"]))
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        return False


def _media(store, root: Path, item: dict) -> dict:
    from playwright.sync_api import sync_playwright
    from src.engine.audio_mixer import get_audio_duration

    topic = item["topic"]
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    root.chmod(0o700)
    logic.require_free_space(root.parent, 1, "Short production")
    topic_file = root / "topic.txt"
    if topic_file.exists() and topic_file.read_text(encoding="utf-8").strip() != topic:
        raise ProductionBlocked("topic_reserved", "The saved Short belongs to a different topic")
    if not topic_file.exists():
        topic_file.write_text(topic, encoding="utf-8")
    article = root / "short.txt"
    audio = root / "narration.aac"
    image = root / "thumbnail.png"
    text = ""
    if article.is_file():
        try:
            text = faith._validate_script(article.read_text(encoding="utf-8"), config.CHANNEL.language)
        except (RuntimeError, UnicodeDecodeError):
            _discard_invalid(article)
            _discard_invalid(audio)
            _discard_invalid(image)
            _discard_invalid(root / "video.mp4")
    duration = get_audio_duration(audio) if audio.is_file() and text else 0
    audio_ready = duration > 0
    picture_ready = text and _portrait(image) and faith.similar_background(root.parent, root) is None
    if not audio_ready or not picture_ready:
        with store.generation_slots(), sync_playwright() as pw:
            store.activate("legacy")
            runtime.start_hidden_chrome()
            browser, gen = runtime.connect_hidden(pw)
            runtime.configure_downloads(browser)
            runtime.configure_extension(gen)
            stages = {"narration", "background"}
            if not audio_ready:
                _discard_invalid(audio)
                audio_parent = root / "video.mp4"
                _discard_invalid(audio_parent)
                text = faith._generate_narration(gen, pw, topic, root, stages, saved_text=text)
                duration = get_audio_duration(audio)
            if not picture_ready:
                _discard_invalid(image)
                _discard_invalid(root / "video.mp4")
                faith._generate_background(gen, pw, topic, text, root, root.parent, stages, browser_only=True)
    if not _video_ready(root / "video.mp4", duration):
        _discard_invalid(root / "video.mp4")
        faith.render_short(root)
        if not _video_ready(root / "video.mp4", duration):
            raise RuntimeError("Short render did not pass portrait, audio and duration checks")
    meta = faith.metadata(topic, text, faith.CHANNELS[item["channel"]])
    write_private(root / "metadata.json", meta)
    return meta


def _target(context, root: Path, linked_id: str | None = None) -> dict:
    selection = root / "production-related.json"
    target = read_private(selection)
    if target is not None and (not isinstance(target, dict) or not target.get("videoId")):
        raise ProductionBlocked("waiting_input", "The reserved related video receipt is incomplete")
    reserved_id = target["videoId"] if target else linked_id
    if linked_id and linked_id != reserved_id:
        raise ProductionBlocked("waiting_input", "The recorded related video conflicts with its reservation")
    longs = {long["videoId"]: long for long in faith.published_longs(context)}
    titles = {}
    for long in longs.values():
        title = " ".join(long["title"].split())
        titles[title] = titles.get(title, 0) + 1
    if reserved_id:
        if reserved_id not in longs:
            raise ProductionBlocked("waiting_input", "The reserved related long is no longer public")
        target_long = longs[reserved_id]
        title = " ".join(target_long["title"].split())
        if not linked_id and (not title or titles[title] != 1):
            raise ProductionBlocked("waiting_input", "The reserved related long cannot be identified by exact title")
        if target is None:
            write_private(selection, target_long, exclusive=True)
        return target_long
    reserved = set()
    for neighbor in root.parent.iterdir():
        if neighbor == root or not neighbor.is_dir():
            continue
        for name in ("production-related.json", "upload.json"):
            stored = _read(neighbor / name, {})
            if name == "production-related.json" and stored.get("videoId"):
                reserved.add(stored["videoId"])
            if name == "upload.json" and stored.get("relatedVideoId"):
                reserved.add(stored["relatedVideoId"])
    target = next((long for id_, long in longs.items()
                   if id_ not in reserved and long["title"].strip()
                   and titles[" ".join(long["title"].split())] == 1), None)
    if target is None:
        raise ProductionBlocked("waiting_input", "No distinct published long is available for the related video")
    write_private(selection, target, exclusive=True)
    return target


def _publish(context, root: Path, item: dict, result: dict, meta: dict) -> None:
    video_id = result.get("videoId")
    if result.get("scheduled") and result.get("relatedVideoId") and video_id:
        return
    payload = catalog.fetch_creator_videos(context)
    if not isinstance(payload.get("videos"), list):
        raise RuntimeError("Studio did not return the verified channel catalog")
    slot = logic.slot_from_label(result.get("slot") or item["slot"], None)
    saved_confirmed = bool(video_id and slot and upload_dialog.scheduled_at(context, video_id, slot))
    if not saved_confirmed:
        now = datetime.now()
        spec = faith.CHANNELS[item["channel"]]
        old_hours = config.SLOT_HOURS
        try:
            config.SLOT_HOURS = spec["hours"]
            studio_slots = logic.scheduled_slots(payload)
        finally:
            config.SLOT_HOURS = old_hours
        occupied = faith.occupied_slots(root.parent)
        if (slot is None or slot <= now + timedelta(minutes=config.MIN_LEAD_MINUTES)
                or slot.hour not in spec["hours"] or slot.minute):
            previous = last_scheduled(item["channel"], now) or _latest_occupied(occupied, spec["hours"])
            occupied.update((day.year, day.month, day.day, hour) for day, hour in studio_slots)
            slot = _next_slot(item["channel"], previous, now, occupied)
        elif (slot.date(), slot.hour) in studio_slots or (
                _slot_key(slot) in occupied and not result.get("scheduled")):
            raise ProductionBlocked("slot_conflict", "The frozen slot is occupied by another Studio video")
    target = _target(context, root, result.get("relatedVideoId"))
    if not video_id:
        if any(existing["title"] == meta["title"] for existing in catalog.studio_videos(payload)):
            raise ProductionBlocked("uncertain_upload", "A matching Short title already exists in Studio")
        upload_guard.preflight(root, meta)
        # Only a direct receipt from this transfer can identify its draft.
        page, video_id = youtube.open_upload(context, root, meta, require_id=False)
        if not _verified_id(video_id):
            page.close()
            raise ProductionBlocked("uncertain_upload", "Studio did not provide an ID for this Short transfer")
        result = {"videoId": video_id, "url": f"https://youtu.be/{video_id}",
                  "slot": logic.slot_label(slot), "visibility": "draft", "scheduled": False,
                  "detailsApplied": False, "endScreen": False, "customThumbnail": False}
        try:
            youtube.write_result(root, result)
        finally:
            page.close()
    if result.get("detailsApplied") is False:
        page = youtube.open_edit(context, video_id)
        try:
            video_details.apply_details(page, root, meta, custom_thumbnail=False)
        finally:
            page.close()
        result["detailsApplied"] = True
        youtube.write_result(root, result)
    if result.get("relatedVideoId") != target["videoId"]:
        if not faith.link_related_video(context, video_id, target["title"]):
            raise RuntimeError("Studio did not confirm the Short's related video")
        result["relatedVideoId"] = target["videoId"]
        youtube.write_result(root, result)
    if not saved_confirmed:
        result["slot"] = logic.slot_label(slot)
        youtube.write_result(root, result)
        result = youtube.schedule_existing(context, root, result, slot)
    result.update(scheduled=True, visibility="scheduled")
    youtube.write_result(root, result)
    logic.set_run_field(root, slot=result["slot"], video=result["url"])


def advance(item: dict) -> None:
    from playwright.sync_api import sync_playwright
    from . import channels

    channel = item["channel"]
    store = AccountStore()
    with channel_lock(channel):
        channels.apply(channel)
        root = shorts_root(channel) / item["run"]
        if root.is_symlink():
            raise ProductionBlocked("topic_reserved", "The Short run directory is a symlink")
        result = _receipt(root)
        if result:
            root.chmod(0o700)
            meta = _read(root / "metadata.json", {})
        else:
            if _fenced(root):
                raise ProductionBlocked("uncertain_upload", "Existing transfer has no verified Studio ID")
            meta = _media(store, root, item)
        with store.profile_lock(item["upload_account"]), sync_playwright() as pw:
            store.activate(item["upload_account"])
            runtime.start_hidden_chrome()
            _, context = runtime.connect_hidden(pw)
            account.ensure_channel(context)
            _publish(context, root, item, result, meta)
