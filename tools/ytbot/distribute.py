"""Intelligent distribution of new videos across the registered channels."""

from __future__ import annotations

import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from threading import Lock

from . import channels, config, logic

CHANNEL_START_INTERVAL = 30

UPLOAD_ACCOUNTS = {
    "whispers-from-heaven": "youtube-2",
    "zaflas": "zaflas",
    "infinite-random-worlds": "infinite",
    "vocal-pages": "vocal",
    "zanata": "zanata",
    "reflection": "reflection",
    "midnight-tales": "midnight",
    "sepia-atlas": "sepia",
    "bathylora": "bathylora",
    "nine-dollar-popcorn": "infinite",
}

# Channels whose long videos never come from the still-background batch. They enter
# the audit and the allocation like every other channel (owner decision 2026-12-09:
# "distribui" covers ALL channels), but their production stays in their own pipeline;
# distribute logs the allocation instead of batch-running them (batch refuses them).
_OWN_PIPELINE = channels.DOCUMENTARY_CHANNELS + channels.STORYBOARD_CHANNELS


def log(message: str) -> None:
    print(f"[distribute] {message}", flush=True)


def runs_root(slug: str) -> Path:
    if slug == "fallem-prince":
        return config.DATA / "runs"
    return config.DATA / "channels" / slug / "runs"


def future_scheduled(slug: str, now: datetime | None = None) -> int:
    """Count scheduled uploads whose slot is still in the future."""
    now = now or datetime.now()
    total = 0
    for upload in runs_root(slug).glob("*/upload.json"):
        try:
            data = json.loads(upload.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        slot = logic.slot_from_label(data.get("slot", ""), None)
        if data.get("scheduled") and slot and slot > now:
            total += 1
    return total


def allocate(count: int, scheduled: dict[str, int]) -> dict[str, int]:
    """Water-fill: every video goes to the channel with the fewest scheduled ones."""
    if count < 0:
        raise ValueError("count must be zero or positive")
    order = list(scheduled)
    current = dict(scheduled)
    added = {slug: 0 for slug in order}
    for _ in range(count):
        slug = min(order, key=lambda name: (current[name], order.index(name)))
        current[slug] += 1
        added[slug] += 1
    return added


def last_scheduled(slug: str, now: datetime | None = None) -> datetime | None:
    """Latest future scheduled slot for a channel (None when the queue is empty)."""
    now = now or datetime.now()
    latest = None
    for upload in runs_root(slug).glob("*/upload.json"):
        try:
            data = json.loads(upload.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        slot = logic.slot_from_label(data.get("slot", ""), None)
        if data.get("scheduled") and slot and slot > now:
            if latest is None or slot > latest:
                latest = slot
    return latest


def audit_dates() -> dict[str, datetime | None]:
    """Latest scheduled slot per channel (all of them); the queue end drives distribution."""
    return {slug: last_scheduled(slug) for slug in channels.CHANNELS}


def _next_slot(slug: str, last: datetime | None, now: datetime | None = None) -> datetime:
    """Advance a channel's queue end by one video, following its own slots and cadence."""
    channel = channels.get(slug)
    hours = sorted(set(channel.slots)) or (0,)
    if last is None:
        base = now or datetime.now()
        earliest = base + timedelta(minutes=config.MIN_LEAD_MINUTES)
        for hour in hours:
            candidate = base.replace(hour=hour, minute=0, second=0, microsecond=0)
            if candidate >= earliest:
                return candidate
        return (base + timedelta(days=1)).replace(
            hour=hours[0], minute=0, second=0, microsecond=0)
    for hour in hours:
        if hour > last.hour:
            return last.replace(hour=hour, minute=0, second=0, microsecond=0)
    return (last + timedelta(days=max(1, channel.interval_days))).replace(
        hour=hours[0], minute=0, second=0, microsecond=0)


def allocate_by_date(count: int, last_dates: dict[str, datetime | None]) -> dict[str, int]:
    """Water-fill by queue end: every video goes to the channel that runs out first."""
    if count < 0:
        raise ValueError("count must be zero or positive")
    order = list(last_dates)
    current = dict(last_dates)
    added = {slug: 0 for slug in order}
    for _ in range(count):
        slug = min(order, key=lambda name: (
            current[name] or datetime.min, order.index(name)))
        current[slug] = _next_slot(slug, current[slug])
        added[slug] += 1
    return added


def audit() -> dict[str, int]:
    return {slug: future_scheduled(slug) for slug in channels.CHANNELS}


def command_for(slug: str, count: int, *, skip_comment_replies: bool = False,
                browser_images: bool = False) -> list[str]:
    command = [sys.executable, "-m", "tools.ytbot", "run", "--channel", slug,
               "--account", "legacy", "--count", str(count)]
    upload = UPLOAD_ACCOUNTS.get(slug)
    if upload:
        command += ["--upload-account", upload]
    if skip_comment_replies:
        command.append("--skip-comment-replies")
    if browser_images:
        command.append("--browser-images")
    return command


def _run_channel(slug: str, amount: int, *, skip_comment_replies: bool = False,
                 browser_images: bool = False) -> int:
    """Run one channel batch into its own log."""
    log_path = config.DATA / f"distribute-{slug}.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("w", encoding="utf-8") as handle:
        command = command_for(slug, amount, skip_comment_replies=skip_comment_replies,
                              browser_images=browser_images)
        result = subprocess.run(command, cwd=config.ROOT,
                                 stdout=handle, stderr=subprocess.STDOUT)
    log(f"{slug}: exit={result.returncode} (log: {log_path.name})")
    return result.returncode


def run_distribution(count: int, dry_run: bool = False, concurrency: int = 2,
                     *, skip_comment_replies: bool = False,
                     browser_images: bool = False) -> list:
    scheduled = audit()
    dates = audit_dates()
    plan = allocate_by_date(count, dates)
    log(f"future scheduled: {scheduled}")
    log("queue ends: " + ", ".join(
        f"{slug}={value:%Y-%m-%d %H:%M}" if value else f"{slug}=empty"
        for slug, value in dates.items()))
    log(f"plan: {plan}")
    failures: list = []
    if dry_run:
        return failures
    if not skip_comment_replies:
        from .comments import answer_all
        try:
            answer_all()
        except Exception as error:
            log(f"comments check warning: {error}")
    for slug in _OWN_PIPELINE:
        if plan.get(slug):
            if slug in channels.DOCUMENTARY_CHANNELS:
                log(f"{slug}: allocated {plan[slug]} (own documentary pipeline, not batch: "
                    f"python3 -m tools.ytbot documentary init|collect|audit|narrate|render|qc --channel {slug})")
            else:
                log(f"{slug}: allocated {plan[slug]} (own episode pipeline, not batch: "
                    "docs/channels/story-and-prayer-pipeline.md)")
    jobs = [(slug, plan[slug]) for slug in channels.CHANNELS
            if plan.get(slug) and slug not in _OWN_PIPELINE]
    if concurrency <= 1 or len(jobs) <= 1:
        for slug, amount in jobs:
            log(f"{slug}: generating {amount}")
            if _run_channel(slug, amount, skip_comment_replies=skip_comment_replies,
                            browser_images=browser_images):
                failures.append((slug, 1))
        return failures
    workers = min(concurrency, len(jobs))
    log(f"channel tabs: {workers}")
    start_lock = Lock()
    last_start = None

    def run_staggered(slug: str, amount: int) -> int:
        nonlocal last_start
        with start_lock:
            if last_start is not None:
                delay = last_start + CHANNEL_START_INTERVAL - time.monotonic()
                if delay > 0:
                    time.sleep(delay)
            last_start = time.monotonic()
        return _run_channel(slug, amount, skip_comment_replies=skip_comment_replies,
                            browser_images=browser_images)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(run_staggered, slug, amount): slug for slug, amount in jobs}
        for future, slug in futures.items():
            if future.result():
                failures.append((slug, 1))
    return failures
