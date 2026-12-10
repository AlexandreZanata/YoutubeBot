"""storyandprayer.com call to action of the religion channels: description block and pinned comment.

Owner decision, 2026-12-07: every video of Whispers From Heaven, the word of reflection and
Story & Prayer, long videos and Shorts, already published or still scheduled, carries the
landing-page link in its description and in a pinned comment, and so does every future video.

* Descriptions are stamped before upload (`stamp_meta`) and repaired on old videos
  (`run_descriptions`). A long video gets the block first, where its link is clickable. A Short
  gets it before the hashtags: YouTube makes URLs in Shorts descriptions and comments
  non-clickable, so the Short's own link is plain text (viewers copy it) and the clickable path
  is the related long video every Short already links to.
* A comment can only exist on a published video, so the pinned comment is posted afterwards
  (`run_pins`), from the watch page as the channel, by a journal that never posts twice.
* Everything is resumable and paced; an expired session stops the channel's run.
"""

from __future__ import annotations

import hashlib
import random
import re
import time
from datetime import datetime
from pathlib import Path

from . import account, catalog, channels, comments, config, runtime, upload_guard, youtube
from .accounts_store import AccountStore, private_directory, read_private, write_private

SITE_HOST = "storyandprayer.com"
LANDING = f"https://{SITE_HOST}/start/"
# The landing page keeps `?src=` for the visit and the checkout sends `<button>.<src>` (40 characters
# at most), so the source stays short. `sap` is Story & Prayer, whose registry slug is historical.
SOURCES = {
    "reflection": "yt-reflection",
    "whispers-from-heaven": "yt-whispers",
    "story-and-prayer": "yt-sap",
}
# The one earlier upload of the converted channel is a private pricing video that stays private.
EXCLUDED = frozenset({"STP5N04RJI8"})
DESCRIPTION_LIMIT = 5000
SOURCE_LIMIT = 29

LONG_BLOCK = (
    "Pray these stories at home. Download the free 7-day journal of Bible stories and prayers, "
    "and see Story & Prayer Monthly, a new large-print devotional every month.\n{link}"
)
SHORT_BLOCK = "Free 7-day journal of Bible stories and prayers: {link}"

LONG_COMMENTS = (
    "Thank you for watching. If this story stayed with you, the free 7-day journal of Bible "
    "stories and prayers is a quiet way to keep going, one page a day, and you can print it: {link}",
    "Want to keep praying after the video ends? Story & Prayer offers a free 7-day journal and a "
    "new large-print devotional every month: {link}",
    "A small gift for the long days of waiting: a free 7-day journal of Bible stories and prayers, "
    "made to print and keep beside your Bible. {link}",
    "If you would like one page to pray with each day, here is a free 7-day journal and the monthly "
    "large-print devotional from Story & Prayer: {link}",
)
SHORT_COMMENTS = (
    "If this moment stayed with you, there is a free 7-day journal of Bible stories and prayers. "
    "YouTube does not open links inside Shorts, so please copy this address into your browser: {link}",
    "Want one page to pray with each day? Story & Prayer has a free 7-day journal and a monthly "
    "large-print devotional. Copy this address into your browser, YouTube does not open links "
    "inside Shorts: {link}",
    "A free 7-day journal of Bible stories and prayers, made to print and keep beside your Bible. "
    "Please copy the address into your browser, links are not clickable in Shorts: {link}",
)

JOURNAL_DIR = config.ROOT / ".local/ytbot/site-cta"
COMMENT_GAP = (200, 380)  # seconds between two comments of one channel
EDIT_GAP = (3, 7)
FAILURES_BEFORE_STOP = 5
SWEEP_LIMIT = 3  # videos a sweep pins per channel visit: about ten minutes at the comment gap


def log(message: str) -> None:
    print(f"[site-cta] {message}", flush=True)


def enabled(slug: str | None) -> bool:
    return bool(slug) and slug in SOURCES


def link(slug: str, kind: str, where: str = "") -> str:
    source = f"{SOURCES[slug]}-{kind}" + (f"-{where}" if where else "")
    if len(source) > SOURCE_LIMIT:
        raise ValueError(f"source {source!r} exceeds {SOURCE_LIMIT} characters")
    return f"{LANDING}?src={source}"


def kind_of(title: str = "", folder: str = "", is_short: bool | None = None) -> str:
    if is_short is not None:
        return "short" if is_short else "long"
    if "#shorts" in (title or "").lower() or folder == "shorts":
        return "short"
    return "long"


def description_block(slug: str, kind: str) -> str:
    template = SHORT_BLOCK if kind == "short" else LONG_BLOCK
    return template.format(link=link(slug, kind))


def stamp_description(description: str, slug: str, kind: str) -> str:
    """Add the call to action once. A long video opens with it; a Short gets it before the hashtags."""
    if not enabled(slug) or SITE_HOST in description:
        return description
    block = description_block(slug, kind)
    body = description.strip()
    if not body:
        return block
    if kind == "short":
        match = re.search(r"\n\s*\n\s*#", body)
        if match:
            return f"{body[:match.start()].rstrip()}\n\n{block}{body[match.start():]}"
        return f"{body}\n\n{block}"
    return f"{block}\n\n{body}"


def stamp_meta(meta: dict, slug: str | None = None, run_dir: Path | None = None,
               kind: str | None = None) -> dict:
    """The upload paths call this with the run's metadata; other channels pass through unchanged."""
    slug = slug or (config.CHANNEL.slug if config.CHANNEL else "")
    if not enabled(slug):
        return meta
    kind = kind or kind_of(meta.get("title", ""), run_dir.parent.name if run_dir else "")
    stamped = stamp_description(meta.get("description", ""), slug, kind)
    if stamped == meta.get("description", ""):
        return meta
    return {**meta, "description": stamped}


def _packaged_comment(slug: str, video_id: str) -> str:
    """Story & Prayer episodes are packaged with their own pinned comment (the episode's `for you`
    prayer line and its story page link): when that run exists, it is the comment, not the generic one."""
    if slug != "story-and-prayer":
        return ""
    root = config.ROOT / ".local/ytbot/channels" / slug
    for upload in root.rglob("upload.json"):
        packaged = upload.parent / "pinned-comment.txt"
        if not packaged.is_file():
            continue
        try:
            if (read_private(upload, {}) or {}).get("videoId") == video_id:
                text = packaged.read_text(encoding="utf-8").strip()
                return text if SITE_HOST in text else ""
        except (OSError, ValueError):
            continue
    return ""


def comment_text(slug: str, kind: str, video_id: str) -> str:
    packaged = _packaged_comment(slug, video_id)
    if packaged:
        return packaged
    variants = SHORT_COMMENTS if kind == "short" else LONG_COMMENTS
    index = int(hashlib.sha256(video_id.encode()).hexdigest(), 16) % len(variants)
    return variants[index].format(link=link(slug, kind, "pin"))


# ---- journal ------------------------------------------------------------------------------

def _journal_path(slug: str) -> Path:
    return JOURNAL_DIR / f"{slug}.json"


def journal(slug: str) -> dict:
    return read_private(_journal_path(slug), {}) or {}


def _record(slug: str, video_id: str, **fields) -> None:
    private_directory(JOURNAL_DIR)
    data = journal(slug)
    entry = data.get(video_id, {})
    entry.update(fields)
    entry["at"] = datetime.now().isoformat(timespec="seconds")
    data[video_id] = entry
    write_private(_journal_path(slug), data)


# ---- the channel's videos ---------------------------------------------------------------------

CATALOG_ATTEMPTS = 3
CATALOG_RETRY_WAIT = 20


def _fetch_complete(context, shorts: bool) -> dict:
    """One complete catalog read; Studio now and then answers a page click with nothing, so retry a few times."""
    for attempt in range(1, CATALOG_ATTEMPTS + 1):
        try:
            return catalog.fetch_creator_videos(context, shorts=shorts, complete=True)
        except RuntimeError as error:
            if attempt == CATALOG_ATTEMPTS:
                raise
            log(f"catalog read {attempt} of {CATALOG_ATTEMPTS} failed ({error}); trying again")
            time.sleep(CATALOG_RETRY_WAIT)
    raise AssertionError("unreachable")


def collect(context) -> list[dict]:
    """Every video of the active channel, Shorts first so a Short is never taken for a long video."""
    found: dict[str, dict] = {}
    for shorts in (True, False):
        payload = _fetch_complete(context, shorts)
        for video in payload.get("videos", []):
            video_id = video.get("videoId")
            if not video_id or video_id in found or video_id in EXCLUDED:
                continue
            scheduled = bool((video.get("scheduledPublishingDetails") or {}).get("scheduledPublishings"))
            found[video_id] = {
                "id": video_id,
                "title": video.get("title", ""),
                "description": video.get("description", ""),
                "privacy": video.get("privacy", ""),
                "scheduled": scheduled,
                "kind": "short" if shorts else "long",
            }
    return list(found.values())


def _public(video: dict) -> bool:
    return video["privacy"] == "VIDEO_PRIVACY_PUBLIC"


def _stampable(video: dict) -> bool:
    return _public(video) or video["scheduled"]


# ---- Studio: description -----------------------------------------------------------------

def _description_box(page):
    boxes = page.locator("#textbox")
    for index in range(boxes.count()):
        box = boxes.nth(index)
        if not box.is_visible():
            continue
        parent = box.evaluate("el => (el.closest('ytcp-social-suggestions-textbox') || {}).id || ''")
        if parent == "description-textarea":
            return box
    return None


def _normal(text: str) -> str:
    return " ".join(text.split())


def apply_description(page, slug: str, video: dict) -> str:
    """Stamp one edit page. Returns `done` or `present`; raises when Studio did not keep the text."""
    box = _description_box(page)
    if box is None:
        raise RuntimeError("the description box was not found on the edit page")
    live = box.inner_text()
    if SITE_HOST in live:
        return "present"
    base = video["description"] if _normal(video["description"]) == _normal(live) else live
    new = stamp_description(base, slug, video["kind"])
    if len(new) > DESCRIPTION_LIMIT:
        raise RuntimeError(f"the stamped description would be {len(new)} characters")
    box.fill(new)
    page.wait_for_timeout(500)
    save = page.locator("#save")
    if not save.count() or save.get_attribute("aria-disabled") == "true":
        raise RuntimeError("Studio did not enable Save after the description changed")
    save.click()
    deadline = time.time() + 60
    while time.time() < deadline:
        if page.evaluate("()=>document.querySelector('#save')?.getAttribute('aria-disabled')") == "true":
            break
        page.wait_for_timeout(1500)
    else:
        raise RuntimeError("the description save did not finish")
    page.reload()
    page.wait_for_selector("#textbox", state="attached", timeout=60000)
    page.wait_for_timeout(4000)
    box = _description_box(page)
    if box is None or SITE_HOST not in box.inner_text() or _normal(new) != _normal(box.inner_text()):
        raise RuntimeError("the description did not persist; inspect the video before retrying")
    return "done"


# ---- watch page: pinned comment ------------------------------------------------------------------

THREADS = """() => [...document.querySelectorAll('ytd-comment-thread-renderer')].map((el, index) => {
  const visible = (selector) => { const n = el.querySelector(selector); return !!n && n.offsetParent !== null; };
  const author = ((el.querySelector('#author-text') || {}).innerText || '').trim();
  return {index, author, text: (el.innerText || ''),
          pinned: visible('ytd-pinned-comment-badge-renderer') || /^(Pinned by|Fixado por)/m.test(el.innerText || '')};
})"""


def _is_ours(thread: dict, handle: str) -> bool:
    return SITE_HOST in thread["text"] and handle.lower() in thread["author"].lower()


def _assert_channel(page) -> None:
    """The comment is posted as whoever youtube.com is signed in as: it must be this channel."""
    page.locator("#avatar-btn").click()
    page.wait_for_timeout(2000)
    active = page.evaluate(
        "()=>document.querySelector('ytd-active-account-header-renderer #account-name')?.innerText?.trim() || ''")
    page.keyboard.press("Escape")
    if active != config.CHANNEL_NAME:
        raise RuntimeError(f"youtube.com is signed in as {active!r}, not {config.CHANNEL_NAME!r}")


def _open_watch(context, video_id: str):
    page = context.new_page()
    page.goto(f"https://www.youtube.com/watch?v={video_id}", timeout=90000)
    page.wait_for_timeout(6000)
    upload_guard.page_blocked(page)
    if "/shorts/" in page.url:
        # Shorts redirect off /watch and keep comments in a side panel behind the
        # rail button (aria-label in the profile language: comments/comentários).
        page.evaluate("""() => {
            const btn = [...document.querySelectorAll('button')]
                .find(b => /comment|coment/i.test(b.getAttribute('aria-label') || ''));
            if (btn) btn.click();
        }""")
        page.wait_for_timeout(3000)
    page.mouse.wheel(0, 900)
    deadline = time.time() + 30
    while time.time() < deadline:
        if page.locator("ytd-comments-header-renderer").count() or page.locator("ytd-comment-thread-renderer").count():
            break
        page.wait_for_timeout(1000)
    else:
        raise RuntimeError("the comments section did not load (comments may be off)")
    page.wait_for_timeout(2500)
    return page


def _our_thread(page, handle: str) -> dict | None:
    for thread in page.evaluate(THREADS):
        if _is_ours(thread, handle):
            return thread
    return None


def _post(page, text: str) -> None:
    page.locator("#placeholder-area").first.click()
    page.wait_for_timeout(1200)
    box = page.locator("ytd-comment-simplebox-renderer #contenteditable-root").first
    box.click()
    page.keyboard.insert_text(text)
    page.wait_for_timeout(800)
    page.locator("ytd-comment-simplebox-renderer #submit-button").first.click()


# The comment menu speaks the browser's interface language: the youtube-2 profile (Whispers From Heaven)
# is Portuguese and words the item "Fixar no topo", the other profiles word it "Pin".
PIN_ITEM = re.compile(r"^\s*(Pin|Fixar)(\s+(comment|no topo|coment\w+))?\s*$", re.IGNORECASE)


def _pin(page, thread: dict) -> bool:
    node = page.locator("ytd-comment-thread-renderer").nth(thread["index"])
    node.scroll_into_view_if_needed()
    node.hover()
    node.locator("#action-menu button").first.click()
    page.wait_for_timeout(1200)
    item = page.locator("ytd-menu-popup-renderer tp-yt-paper-item").filter(
        has_text=PIN_ITEM)
    if not item.count():
        page.keyboard.press("Escape")
        return False
    item.first.click()
    page.wait_for_timeout(1500)
    # A confirmation dialog replaces an earlier pinned comment; Studio words it "Pin" or "Fixar".
    confirm = page.locator("yt-confirm-dialog-renderer #confirm-button")
    if confirm.count():
        button = confirm.first.locator("button")
        (button.first if button.count() else confirm.first).click()
    page.wait_for_timeout(3000)
    return True


def pin_video(context, slug: str, video: dict, *, check_channel: bool = False) -> str:
    """Post (once) and pin the call-to-action comment. Returns the journal state reached."""
    handle = config.CHANNEL.handle
    entry = journal(slug).get(video["id"], {})
    page = _open_watch(context, video["id"])
    try:
        if check_channel:
            _assert_channel(page)
        thread = _our_thread(page, handle)
        if thread is None:
            if entry.get("comment") in ("started", "unconfirmed"):
                _record(slug, video["id"], comment="unconfirmed")
                return "unconfirmed"
            _record(slug, video["id"], kind=video["kind"], comment="started")
            _post(page, comment_text(slug, video["kind"], video["id"]))
            for _ in range(20):
                page.wait_for_timeout(1500)
                thread = _our_thread(page, handle)
                if thread:
                    break
            if thread is None:
                _record(slug, video["id"], comment="unconfirmed")
                return "unconfirmed"
            _record(slug, video["id"], comment="posted")
            page.wait_for_timeout(2000)
        if thread["pinned"]:
            _record(slug, video["id"], comment="pinned")
            return "pinned"
        if not _pin(page, thread):
            _record(slug, video["id"], comment="posted", note="the Pin item was not in the menu")
            return "posted"
        page.wait_for_timeout(2000)
        thread = _our_thread(page, handle)
        if thread and thread["pinned"]:
            _record(slug, video["id"], comment="pinned")
            return "pinned"
        _record(slug, video["id"], comment="posted", note="pin not confirmed on the page")
        return "posted"
    finally:
        page.close()


# ---- channel runs --------------------------------------------------------------------------------

def run_descriptions(context, slug: str, videos: list[dict], limit: int | None = None,
                     dry_run: bool = False) -> dict:
    todo = [v for v in videos if _stampable(v) and SITE_HOST not in v["description"]
            and journal(slug).get(v["id"], {}).get("description") != "done"]
    log(f"{slug}: {len(todo)} description(s) to stamp of {len(videos)} videos")
    result = {"done": 0, "present": 0, "failed": 0, "todo": len(todo)}
    if dry_run:
        return result
    streak = 0
    for video in todo[:limit]:
        try:
            page = youtube.open_edit(context, video["id"])
            try:
                state = apply_description(page, slug, video)
            finally:
                page.close()
            _record(slug, video["id"], kind=video["kind"], description=state)
            result[state] += 1
            streak = 0
            log(f"{slug} {video['id']} {video['kind']} description {state}")
        except upload_guard.UploadBlocked:
            raise
        except Exception as error:
            result["failed"] += 1
            streak += 1
            _record(slug, video["id"], description="failed", error=str(error)[:300])
            log(f"{slug} {video['id']} description failed: {error}")
            if streak >= FAILURES_BEFORE_STOP:
                raise RuntimeError(f"{streak} description edits failed in a row; Studio may have changed") from error
        time.sleep(random.uniform(*EDIT_GAP))
    return result


def run_pins(context, slug: str, videos: list[dict], limit: int | None = None,
             dry_run: bool = False) -> dict:
    done = journal(slug)
    todo = [v for v in videos if _public(v) and done.get(v["id"], {}).get("comment") != "pinned"]
    # `unconfirmed` is only re-checked by reading the page, never by posting again.
    log(f"{slug}: {len(todo)} public video(s) without a pinned call to action")
    result = {"pinned": 0, "posted": 0, "unconfirmed": 0, "failed": 0, "todo": len(todo)}
    if dry_run:
        return result
    streak = 0
    for number, video in enumerate(todo[:limit]):
        try:
            state = pin_video(context, slug, video, check_channel=number % 25 == 0)
            result[state] += 1
            streak = 0 if state == "pinned" else streak
            log(f"{slug} {video['id']} {video['kind']} comment {state}")
        except upload_guard.UploadBlocked:
            raise
        except Exception as error:
            result["failed"] += 1
            streak += 1
            _record(slug, video["id"], commentError=str(error)[:300])
            log(f"{slug} {video['id']} comment failed: {error}")
            if streak >= FAILURES_BEFORE_STOP:
                raise RuntimeError(f"{streak} comments failed in a row; stopping to inspect the page") from error
        if number + 1 < len(todo[:limit]):
            time.sleep(random.uniform(*COMMENT_GAP))
    return result


def pin_published(context, limit: int = 6) -> dict:
    """Batch pre-step: pin the call to action on videos that went public since the last visit."""
    slug = config.CHANNEL.slug if config.CHANNEL else ""
    if not enabled(slug):
        return {}
    return run_pins(context, slug, collect(context), limit=limit)


def pin_sweep(context, limit: int = SWEEP_LIMIT) -> dict:
    """The pin task of every channel visit, next to the daily Community post.

    Whenever the bot opens a religion channel for any action, it first pins the call to action on the
    videos that went public since the last visit. The journal makes it idempotent and it never posts a
    comment twice. A failure is logged and never stops the action that called it; only a login request
    passes through, because the caller owns that decision."""
    slug = config.CHANNEL.slug if config.CHANNEL else ""
    if not enabled(slug):
        return {}
    try:
        return pin_published(context, limit=limit)
    except runtime.DeferredLogin:
        raise
    except Exception as error:
        log(f"{slug}: pin sweep warning: {error}")
        return {}


def run_channel(slug: str, actions: tuple[str, ...], limit: int | None, dry_run: bool) -> dict:
    """Open the channel's own browser profile and run the requested actions."""
    from playwright.sync_api import sync_playwright

    if not enabled(slug):
        raise SystemExit(f"{slug} is not a religion channel with a landing-page call to action")
    store = AccountStore()
    identifier = comments.account_for(store, slug)
    with store.profile_lock(identifier):
        store.activate(identifier)
        channels.apply(slug)
        runtime.start_hidden_chrome()
        with sync_playwright() as playwright:
            browser = playwright.chromium.connect_over_cdp(
                f"http://127.0.0.1:{store.account(identifier)['cdp_port']}", timeout=60000)
            context = browser.contexts[0]
            account.ensure_channel(context)
            videos = collect(context)
            report = {"videos": len(videos)}
            if "descriptions" in actions:
                report["descriptions"] = run_descriptions(context, slug, videos, limit, dry_run)
            if "pins" in actions:
                report["pins"] = run_pins(context, slug, videos, limit, dry_run)
            if identifier != "legacy":
                browser.close()
    log(f"{slug}: {report}")
    return report
