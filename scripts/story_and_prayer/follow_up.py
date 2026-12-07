"""After the scheduled episode goes public: link its Short's Related video and pin the call-to-action comments.

    PYTHONPATH=. python3 scripts/story_and_prayer/follow_up.py RUN [--dry-run]

Run it once the long video is public (and again once the Short is public). It is idempotent and never
publishes, uploads or schedules anything:

* Studio's Related video field accepts a published long video only, so while the episode is not public
  the script changes nothing and exits with 3.
* The Short's Related video is linked once and remembered in `RUN/short/follow-up.json`.
* The pinned comments go through the bot's own `site-cta` pin path: the episode gets its packaged
  `pinned-comment.txt`, the Short the generic Short comment. Each video is pinned at most once (the
  private site-cta journal), only when it is public, and an unconfirmed comment is never posted again.

The channel ID is read from Studio before anything is mutated; an expired session follows the session
contract (needs-login marker, one visible window, stop).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

SLUG = "nine-dollar-popcorn"
ACCOUNT = "infinite"
CHANNEL_ID = "UC66uwKFxDZX6iSTHucYW0QQ"
PUBLIC = "VIDEO_PRIVACY_PUBLIC"
NOT_PUBLIC_YET = 3


def video_ids(run: Path) -> tuple[str, str]:
    """The episode's and the Short's Studio video IDs, from the upload records."""
    ids = []
    for folder in (run, run / "short"):
        record = folder / "upload.json"
        if not record.is_file():
            raise SystemExit(f"{record} is missing: upload and schedule it first")
        video_id = json.loads(record.read_text(encoding="utf-8")).get("videoId")
        if not video_id:
            raise SystemExit(f"{record} has no videoId")
        ids.append(video_id)
    return ids[0], ids[1]


def plan(long_id: str, short_id: str, videos: list[dict], linked: bool) -> dict:
    """What is due now: whether to link the Related video, and which of the two videos to pin."""
    by_id = {video["id"]: video for video in videos}
    long_public = by_id.get(long_id, {}).get("privacy") == PUBLIC
    public = [video_id for video_id in (long_id, short_id) if by_id.get(video_id, {}).get("privacy") == PUBLIC]
    return {"long_public": long_public, "link_related": long_public and not linked, "pin": public}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("run", type=Path, help="the episode folder (its short/ folder holds the Short)")
    parser.add_argument("--dry-run", action="store_true", help="check the records and print what would run; touch no browser")
    options = parser.parse_args(argv)
    run = options.run.resolve()
    long_id, short_id = video_ids(run)
    state_path = run / "short" / "follow-up.json"
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.is_file() else {}
    linked = bool(state.get("relatedLinked"))
    print(f"[follow-up] episode {long_id}, Short {short_id}, related video {'linked' if linked else 'not linked yet'}", flush=True)
    if options.dry_run:
        print("[follow-up] dry run: nothing was touched", flush=True)
        return 0

    from playwright.sync_api import sync_playwright

    from tools.ytbot import account, channels, config, faith_shorts, runtime, site_cta
    from tools.ytbot.accounts_store import AccountStore

    channels.apply(SLUG)
    if config.CHANNEL_ID != CHANNEL_ID:
        raise SystemExit(f"registry channel id {config.CHANNEL_ID} is not {CHANNEL_ID}")
    store = AccountStore()
    with store.profile_lock(ACCOUNT):
        store.activate(ACCOUNT)
        runtime.start_hidden_chrome()
        with sync_playwright() as playwright:
            _, context = runtime.connect_hidden(playwright)
            account.ensure_channel(context)
            videos = site_cta.collect(context)
            due = plan(long_id, short_id, videos, linked)
            print(f"[follow-up] due now: {json.dumps(due)}", flush=True)
            if not due["long_public"]:
                print("[follow-up] the episode is not public yet: nothing was changed", flush=True)
                return NOT_PUBLIC_YET
            if due["link_related"]:
                title = next(video["title"] for video in videos if video["id"] == long_id)
                if not faith_shorts.link_related_video(context, short_id, title, target_id=long_id):
                    raise SystemExit("the Related video was not confirmed in Studio: fix it by hand, nothing was posted")
                state_path.write_text(json.dumps({"relatedLinked": True, "target": long_id}, indent=2) + "\n", encoding="utf-8")
                print(f"[follow-up] Related video of {short_id} linked to {long_id}", flush=True)
            mine = [video for video in videos if video["id"] in due["pin"]]
            print(json.dumps(site_cta.run_pins(context, SLUG, mine), indent=2), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
