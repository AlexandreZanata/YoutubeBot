"""Upload one finished Story & Prayer run (the episode or its Short) to Studio and schedule it.

    PYTHONPATH=. python3 scripts/story_and_prayer/upload_run.py RUN --slot "2026-12-09 21:00" [--dry-run]
    PYTHONPATH=. python3 scripts/story_and_prayer/upload_run.py RUN/short --slot "2026-12-10 12:00"

Owner-approved step only (the pilot format was approved on 2026-12-07). The slot is always explicit, in
America/Cuiaba, at least 60 minutes ahead, and the channel ID `UC66uwKFxDZX6iSTHucYW0QQ` is read from Studio
before anything is mutated. It reuses the bot's own upload path in the shared `infinite` profile: the
episode gets its custom thumbnail, description, tags and the Subscribe + Best for viewer end screen; the
Short is uploaded and scheduled in one dialog. The landing-page call to action is stamped by
`site_cta.stamp_meta` inside that path (a description that already names the site is left alone).

A run that already has a `videoId` in `upload.json` is never uploaded again: only its schedule is completed,
or moved when the requested slot differs from the scheduled one (`reschedule.move_video`, verified in Studio).
An expired session follows the session contract (needs-login marker, one visible window, stop).
Nothing here publishes immediately, links a Related video or pins a comment: a Short's Related video needs
a published long video, and `site-cta pins` posts the pinned comment once a video is public.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

SLUG = "nine-dollar-popcorn"
ACCOUNT = "infinite"
CHANNEL_ID = "UC66uwKFxDZX6iSTHucYW0QQ"
MIN_LEAD = timedelta(minutes=60)


def parse_slot(text: str, now: datetime | None = None) -> datetime:
    """The explicit slot, naive America/Cuiaba wall time, at least an hour in the future."""
    try:
        slot = datetime.strptime(text, "%Y-%m-%d %H:%M")  # noqa: DTZ007  (Cuiaba wall time, like every bot slot)
    except ValueError as error:
        raise SystemExit('the slot is "YYYY-MM-DD HH:MM" in America/Cuiaba') from error
    if slot < (now or datetime.now()) + MIN_LEAD:  # noqa: DTZ005
        raise SystemExit(f"the slot {text} is less than 60 minutes ahead")
    return slot


def kind_of(run: Path, meta: dict) -> str:
    return "short" if meta.get("kind") == "short" or run.name == "short" else "long"


def prepare_short(run: Path) -> None:
    """The upload path reads `video.mp4` and `thumbnail.png`; a Short's picture is its thumbnail, like faith-shorts."""
    video, rendered = run / "video.mp4", run / "short.mp4"
    if not video.is_file():
        if not rendered.is_file():
            raise SystemExit(f"{rendered} is missing: render the Short first")
        try:
            os.link(rendered, video)
        except OSError:
            video.write_bytes(rendered.read_bytes())
    thumbnail, background = run / "thumbnail.png", run / "background.png"
    if not thumbnail.is_file() and background.is_file():
        thumbnail.write_bytes(background.read_bytes())


def finish_draft(context, run: Path, meta: dict, previous: dict, slot: datetime) -> dict:
    """The video is already in Studio as a draft that was never scheduled (an earlier run stopped after the
    upload): redo its details, end screen and schedule on that same draft. Never uploads the file again."""
    from tools.ytbot import upload_guard, video_details, youtube

    page = youtube.open_edit(context, previous["videoId"])
    try:
        video_details.apply_details(page, run, meta, custom_thumbnail=True)
        youtube.wait_for_checks(page)
        try:
            youtube.add_end_screen(page)
            upload_guard.verify_end_screen(page)
        except Exception as error:     # noqa: BLE001  an end-screen warning never blocks the schedule; the final audit fixes it
            print(f"[upload] end screen warning: {error}", flush=True)
    finally:
        page.close()
    previous["endScreen"] = True
    youtube.write_result(run, previous)
    return youtube.schedule_existing(context, run, previous, slot)


def needs_move(previous: dict, slot: datetime) -> bool:
    """A scheduled video is moved only when its recorded slot differs from the requested one."""
    return previous.get("slot") != slot.strftime("%Y-%m-%d %H:%M")


def move_scheduled(context, run: Path, previous: dict, slot: datetime) -> dict:
    """The video is scheduled for another time: move it to the requested slot, keep its record and verify it."""
    from tools.ytbot import reschedule, youtube

    moved = reschedule.move_video(context, {"videoId": previous["videoId"]}, slot, run)
    record = {**previous, **moved}          # move_video rewrites upload.json with only the id, link, slot and state
    youtube.write_result(run, record)
    return record


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("run", type=Path, help="the episode folder, or its short/ folder")
    parser.add_argument("--slot", required=True, help='"YYYY-MM-DD HH:MM" in America/Cuiaba')
    parser.add_argument("--dry-run", action="store_true", help="check everything and print the plan; touch no browser")
    options = parser.parse_args(argv)
    run = options.run.resolve()
    meta_path = run / "metadata.json"
    if not meta_path.is_file():
        raise SystemExit(f"{meta_path} is missing: package the run first")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    if isinstance(meta.get("tags"), list):      # the bot reads tags as one comma-separated string
        meta["tags"] = ", ".join(meta["tags"])
    kind = kind_of(run, meta)
    slot = parse_slot(options.slot)
    if kind == "short":
        prepare_short(run)
    record = run / "upload.json"
    previous = json.loads(record.read_text(encoding="utf-8")) if record.is_file() else {}

    from tools.ytbot import (
        account,
        channels,
        config,
        logic,
        runtime,
        upload_guard,
        youtube,
    )
    from tools.ytbot.accounts_store import AccountStore

    channels.apply(SLUG)
    if config.CHANNEL_ID != CHANNEL_ID:
        raise SystemExit(f"registry channel id {config.CHANNEL_ID} is not {CHANNEL_ID}")
    upload_guard.preflight(run, meta)
    print(f"[upload] {kind} {run} -> {config.CHANNEL_NAME} at {logic.slot_label(slot)}"
          f"{' (already uploaded: ' + previous['videoId'] + ')' if previous.get('videoId') else ''}", flush=True)
    if options.dry_run:
        print(f"[upload] dry run: title {meta['title']!r}, {len(meta['description'].split())} description words, "
              f"video {(run / 'video.mp4').stat().st_size:,} bytes; nothing was touched", flush=True)
        return 0

    from playwright.sync_api import sync_playwright

    store = AccountStore()
    with store.profile_lock(ACCOUNT):
        store.activate(ACCOUNT)
        runtime.start_hidden_chrome()
        with sync_playwright() as playwright:
            _, context = runtime.connect_hidden(playwright)
            account.ensure_channel(context)
            page = context.new_page()
            try:
                page.goto(f"https://studio.youtube.com/channel/{CHANNEL_ID}/videos/upload", timeout=90000)
                page.wait_for_timeout(6000)
                if CHANNEL_ID not in page.url:
                    raise SystemExit(f"Studio is not on channel {CHANNEL_ID} ({page.url}): nothing was changed")
            finally:
                page.close()
            if previous.get("videoId"):
                if previous.get("scheduled"):
                    result = move_scheduled(context, run, previous, slot) if needs_move(previous, slot) else previous
                elif kind == "long":
                    result = finish_draft(context, run, meta, previous, slot)
                else:
                    result = youtube.schedule_existing(context, run, previous, slot)
            elif kind == "short":
                result = youtube.upload_and_schedule_short(context, run, meta, slot)
            else:
                result = youtube.upload_and_schedule_with_context(context, run, meta, slot)
    print(json.dumps(result, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
