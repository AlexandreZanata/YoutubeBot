"""Gemini to ChatGPT web fallback policy for the Shorts engine (owner decision 2026-12-07).

Gemini is the engine new Shorts start with; ChatGPT web is the default that keeps working. A run keeps
trying Gemini only while it behaves. After `STRIKES` Gemini stages in a row that failed, or one stage
slower than `STAGE_BUDGET_SECONDS`, every Short generated during the next `COOLDOWN_SECONDS` (by any
process, so two channels at once do not both keep paying for a bad Gemini) goes straight to ChatGPT web
for the script, the background and the narration. Gemini is tried again after the cooldown, and one good
stage resets the count. A single Short that fails still falls back on its own, as before.

The state is the private file `.local/ytbot/gemini-fallback.json`: no account data, only counters and a time.
If that file cannot be read or written, the counters live in memory for the rest of the process: the policy
never stops a Short.
"""

from __future__ import annotations

import time
from pathlib import Path

from . import config
from .accounts_store import read_private, write_private

STRIKES = 2                    # failed Gemini stages in a row before Gemini is paused
STAGE_BUDGET_SECONDS = 420     # script plus read-aloud (or the image) of one Short, normally 2 to 4 minutes
COOLDOWN_SECONDS = 3600        # how long Gemini stays paused once it trips
STATE = config.DATA / "gemini-fallback.json"


_memory: dict = {}     # used only when the private file cannot be read or written (no explicit path)


def _state(path: Path | None = None) -> dict:
    """The saved counters. The policy is best effort: a state file that cannot be read never fails a Short."""
    try:
        return read_private(path or STATE, {}) or {}
    except (OSError, ValueError):
        return dict(_memory) if path is None else {}


def _save(state: dict, path: Path | None = None) -> None:
    try:
        write_private(path or STATE, state)
    except (OSError, ValueError):
        if path is None:
            _memory.clear()
            _memory.update(state)


def paused_until(now: float | None = None, path: Path | None = None) -> float:
    """The moment Gemini may be tried again, or 0 when it is in use."""
    until = float(_state(path).get("paused_until", 0))
    return until if until > (time.time() if now is None else now) else 0.0


def usable(now: float | None = None, path: Path | None = None) -> bool:
    return paused_until(now, path) == 0.0


def failed(reason: str, now: float | None = None, path: Path | None = None) -> bool:
    """One Gemini stage failed. Returns True when this strike pauses Gemini."""
    now = time.time() if now is None else now
    state = _state(path)
    state["strikes"] = int(state.get("strikes", 0)) + 1
    state["last_reason"] = reason[:200]
    tripped = state["strikes"] >= STRIKES
    if tripped:
        state["paused_until"] = now + COOLDOWN_SECONDS
        state["strikes"] = 0
    _save(state, path)
    return tripped


def succeeded(seconds: float, now: float | None = None, path: Path | None = None) -> bool:
    """One Gemini stage finished. A stage over the budget pauses Gemini at once (it was too slow); a stage
    inside it clears the failure count. Returns True when Gemini was paused."""
    now = time.time() if now is None else now
    state = _state(path)
    if seconds > STAGE_BUDGET_SECONDS:
        state.update(paused_until=now + COOLDOWN_SECONDS, strikes=0,
                     last_reason=f"a stage took {seconds:.0f} s (budget {STAGE_BUDGET_SECONDS} s)")
        _save(state, path)
        return True
    if state.get("strikes"):
        state["strikes"] = 0
        _save(state, path)
    return False


def describe(now: float | None = None, path: Path | None = None) -> str:
    now = time.time() if now is None else now
    until = paused_until(now, path)
    if not until:
        return "Gemini in use"
    return f"Gemini paused for {max(1, round((until - now) / 60))} more minute(s): {_state(path).get('last_reason', '')}"
