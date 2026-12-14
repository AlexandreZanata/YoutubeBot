"""Intelligent distribution of Shorts across the channels that use them."""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

from . import channels, config, logic
from .distribute import log

SHORTS_CHANNELS = {
    "zaflas": {"command": "faith-shorts", "extra": []},
    "reflection": {"command": "faith-shorts", "extra": []},
    "whispers-from-heaven": {"command": "faith-shorts", "extra": []},
    "zanata": {"command": "faith-shorts", "extra": []},
    "fallem-prince": {"command": "faith-shorts", "extra": []},
    "infinite-random-worlds": {"command": "faith-shorts", "extra": []},
    "vocal-pages": {"command": "faith-shorts", "extra": []},
    "midnight-tales": {"command": "faith-shorts", "extra": []},
    "sepia-atlas": {"command": "faith-shorts", "extra": []},
    "bathylora": {"command": "faith-shorts", "extra": []},
    "story-and-prayer": {"command": "faith-shorts", "extra": []},
}


def shorts_root(slug: str) -> Path:
    if slug == "fallem-prince":
        return config.DATA / "shorts"
    return config.DATA / "channels" / slug / "shorts"


def last_scheduled(slug: str, now: datetime) -> datetime | None:
    latest = None
    for upload in shorts_root(slug).glob("*/upload.json"):
        try:
            data = json.loads(upload.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict) or not data.get("scheduled") or not data.get("videoId"):
            continue
        slot = logic.slot_from_label(data.get("slot"), None)
        if slot and slot > now and (latest is None or slot > latest):
            latest = slot
    return latest


def allocate_by_date(count: int, queue_ends: dict[str, datetime | None],
                     capacity: dict[str, int], now: datetime) -> dict[str, int]:
    from .faith_shorts import CHANNELS, short_slots

    if count < 0 or count > sum(capacity.values()):
        raise ValueError(f"requested {count} Shorts, {sum(capacity.values())} fresh topics available")
    ends = queue_ends.copy()
    plan = dict.fromkeys(ends, 0)
    tomorrow = now.date() + timedelta(days=1)
    for _ in range(count):
        slug = min((name for name in ends if plan[name] < capacity[name]),
                   key=lambda name: ends[name] or datetime.min)
        plan[slug] += 1
        spec = CHANNELS[slug]
        previous = ends[slug]
        start = max(tomorrow, previous.date()) if previous else tomorrow
        occupied = {(start.year, start.month, start.day, hour) for hour in spec["hours"]
                    if previous and previous.date() == start and hour <= previous.hour}
        ends[slug] = short_slots(1, spec["hours"], start, occupied=occupied,
                                 interval_days=spec.get("interval_days", 1), now=now)[0]
    return plan


def plan_distribution(count: int, now: datetime | None = None) -> dict[str, int]:
    from .faith_shorts import PAPER_ONLY_CHANNELS, queued_topics

    now = now or datetime.now()
    # Every Shorts channel auto-generates, Story & Prayer included (owner decision
    # 2026-12-09: the religion channel takes Shorts like reflection/whispers do).
    automatic = list(SHORTS_CHANNELS)
    queue_ends = {slug: last_scheduled(slug, now) for slug in automatic}
    capacity = {slug: len(queued_topics(slug, shorts_root(slug))) for slug in automatic if slug not in PAPER_ONLY_CHANNELS}
    for slug in PAPER_ONLY_CHANNELS:      # owner rule 2026-12-14: Paper Diorama Shorts only; capacity is the specs written
        if slug in automatic:
            from . import paper_shorts

            capacity[slug] = paper_shorts.capacity(slug)
    log("shorts queue ends: " + ", ".join(
        f"{slug}={logic.slot_label(slot) if slot else 'empty'}" for slug, slot in queue_ends.items()))
    return allocate_by_date(count, queue_ends, capacity, now)


def command_for(
    slug: str,
    amount: int,
    *,
    visual_mode: str | None = None,
    video_provider: str | None = None,
    video_model: str | None = None,
    animation_style: str | None = None,
) -> list[str]:
    spec = SHORTS_CHANNELS[slug]
    command = [sys.executable, "-m", "tools.ytbot", spec["command"], "--channel", slug,
               "--count", str(amount)]
    if spec["command"] == "faith-shorts":
        command += ["--engine", "gemini"]
    if animation_style:
        command += ["--animation-style", animation_style]
    if visual_mode:
        command.extend(["--visual-mode", visual_mode])
    if video_provider:
        command.extend(["--video-provider", video_provider])
    if video_model:
        command.extend(["--video-model", video_model])
    return command + spec["extra"]


def run_distribution(
    count: int,
    dry_run: bool = False,
    *,
    visual_mode: str | None = None,
    video_provider: str | None = None,
    video_model: str | None = None,
    animation_style: str | None = None,
    skip_comment_replies: bool = False,
) -> list:
    plan = plan_distribution(count)
    log(f"shorts plan: {plan}")
    failures: list = []
    if dry_run:
        return failures
    if not skip_comment_replies:
        from .comments import answer_all
        try:
            answer_all()
        except Exception as error:
            log(f"comments check warning: {error}")
    for slug in SHORTS_CHANNELS:
        amount = plan.get(slug, 0)
        if not amount:
            continue
        if visual_mode == "ai-video" and slug in ("sepia-atlas", "bathylora"):
            # Documentary Shorts keep still archival/scientific backgrounds by default.
            effective_mode = "static"
        else:
            effective_mode = visual_mode
        log(f"{slug}: generating {amount} short(s)")
        result = subprocess.run(
            command_for(
                slug,
                amount,
                visual_mode=effective_mode,
                video_provider=video_provider,
                video_model=video_model,
                animation_style=animation_style,
            ),
            cwd=config.ROOT,
        )
        if result.returncode:
            failures.append((slug, result.returncode))
    return failures
