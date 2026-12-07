"""Upload one finished storyboard run to Nine Dollar Popcorn and schedule it.

    PYTHONPATH=. python3 scripts/nine_dollar_popcorn/upload_run.py RUN_DIR [--slot "2026-12-02 21:00"]
    PYTHONPATH=. python3 scripts/nine_dollar_popcorn/upload_run.py RUN_DIR --details

Owner-approved step only. It reuses the bot's own upload path (preflight, upload, details,
thumbnail, checks, end screen, schedule) in the shared `infinite` profile after verifying the
channel identity. A run that already has a video id is never uploaded again: only its schedule
is completed. Without --slot the next free channel slot at least 60 minutes ahead is used.

--details finishes an uploaded video whose details Studio refused: title, description, tags,
custom thumbnail and end screen. A channel that has not done YouTube's one-time verification
cannot take a custom thumbnail; run this again after the owner verifies it.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

CHANNEL = "nine-dollar-popcorn"
ACCOUNT = "infinite"


def occupied_slots(runs: Path) -> set:
    taken = set()
    for record in runs.glob("*/upload.json"):
        try:
            data = json.loads(record.read_text(encoding="utf-8"))
            moment = datetime.strptime(data.get("slot", ""), "%Y-%m-%d %H:%M")
        except (OSError, ValueError):
            continue
        if data.get("videoId"):
            taken.add((moment.date(), moment.hour))
    return taken


def repair_details(context, run: Path, meta: dict, record: dict, video_details, youtube, upload_guard) -> dict:
    """Details first without the thumbnail (so tags are saved), then the thumbnail, then the end screen."""
    page = youtube.open_edit(context, record["videoId"])
    try:
        video_details.apply_details(page, run, meta, custom_thumbnail=False)
        record["tagsApplied"] = True
        try:
            video_details.apply_details(page, run, meta, custom_thumbnail=True)
            record["customThumbnail"] = True
        except upload_guard.UploadBlocked as error:
            record["customThumbnail"] = False
            print(f"[upload] custom thumbnail refused ({error}); the channel may need YouTube's one-time "
                  "verification by the owner", flush=True)
        try:
            youtube.wait_for_checks(page, timeout=600)
            youtube.add_end_screen(page)
            upload_guard.verify_end_screen(page)
            record["endScreen"] = True
        except Exception as error:
            print(f"[upload] end screen warning: {error}", flush=True)
    finally:
        page.close()
    record["detailsApplied"] = bool(record.get("tagsApplied") and record.get("customThumbnail"))
    youtube.write_result(run, record)
    return record


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("run", type=Path)
    parser.add_argument("--slot", help='"YYYY-MM-DD HH:MM" in America/Cuiaba')
    parser.add_argument("--details", action="store_true",
                        help="re-apply details, thumbnail and end screen to the uploaded video; no upload")
    options = parser.parse_args()
    # The channel this kit uploaded to was converted into Story & Prayer on 2026-12-07
    # (docs/channels/story-and-prayer.md). A pricing video must never reach it.
    raise SystemExit("Nine Dollar Popcorn was converted into Story & Prayer on 2026-12-07; "
                     "this kit no longer uploads. See docs/channels/story-and-prayer.md.")

    from playwright.sync_api import sync_playwright

    from tools.ytbot import account, channels, config, logic, runtime, upload_guard, video_details, youtube
    from tools.ytbot.accounts_store import AccountStore

    run = options.run.resolve()
    channels.apply(CHANNEL)
    if run.parent != config.RUNS.resolve():
        raise SystemExit(f"the run must live in {config.RUNS}")
    meta = json.loads((run / "metadata.json").read_text(encoding="utf-8"))
    upload_guard.preflight(run, meta)
    if options.slot:
        slot = datetime.strptime(options.slot, "%Y-%m-%d %H:%M")
    else:
        slot = logic.next_slots(1, occupied_slots(config.RUNS), interval_days=config.CHANNEL.interval_days)[0]
    print(f"[upload] {run.name} -> {config.CHANNEL_NAME} at {logic.slot_label(slot)}", flush=True)

    store = AccountStore()
    with store.profile_lock(ACCOUNT):
        store.activate(ACCOUNT)
        runtime.start_hidden_chrome()
        with sync_playwright() as playwright:
            _, context = runtime.connect_hidden(playwright)
            account.ensure_channel(context)
            record = run / "upload.json"
            previous = json.loads(record.read_text(encoding="utf-8")) if record.is_file() else {}
            if options.details:
                if not previous.get("videoId"):
                    raise SystemExit("this run has no uploaded video yet")
                result = repair_details(context, run, meta, previous, video_details, youtube, upload_guard)
            elif previous.get("videoId"):
                print(f"[upload] {previous['videoId']} already uploaded; completing its schedule only", flush=True)
                result = previous if previous.get("scheduled") else youtube.schedule_existing(
                    context, run, previous, slot)
            else:
                result = youtube.upload_and_schedule_with_context(context, run, meta, slot)
    logic.set_run_field(run, slot=result.get("slot"), video=result.get("url"))
    print(json.dumps(result, indent=2), flush=True)


if __name__ == "__main__":
    main()
