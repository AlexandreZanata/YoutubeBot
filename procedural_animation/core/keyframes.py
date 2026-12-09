"""Keyframe tracks and segment channels sampled at absolute time.

A :class:`Channel` is a time-sorted list of :class:`Segment` objects. Sampling a channel at any
``t`` is a binary search plus one interpolation, so frames never depend on earlier frames.
"""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass, field
from typing import Any, Sequence

from ..animations import easing

Value = Any  # float or a tuple/list of floats


def lerp(a: Value, b: Value, u: float) -> Value:
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a + (b - a) * u
    return tuple(x + (y - x) * u for x, y in zip(a, b))


@dataclass(frozen=True)
class Key:
    """One keyframe. ``ease`` shapes the interval that starts at this key."""

    t: float
    value: Value
    ease: str = "linear"


class Track:
    """Piecewise interpolation over sorted keys; clamps before the first and after the last key."""

    def __init__(self, keys: Sequence[Key]):
        if not keys:
            raise ValueError("a track needs at least one key")
        self.keys = sorted(keys, key=lambda key: key.t)
        self._times = [key.t for key in self.keys]

    def sample(self, t: float) -> Value:
        keys = self.keys
        if t <= keys[0].t:
            return keys[0].value
        if t >= keys[-1].t:
            return keys[-1].value
        index = bisect_right(self._times, t) - 1
        k0, k1 = keys[index], keys[index + 1]
        span = k1.t - k0.t
        u = 0.0 if span <= 0 else (t - k0.t) / span
        return lerp(k0.value, k1.value, easing.apply(k0.ease, u))

    @property
    def start(self) -> float:
        return self.keys[0].t

    @property
    def end(self) -> float:
        return self.keys[-1].t


@dataclass
class Segment:
    """Interpolation from ``v0`` to ``v1`` over ``[t0, t1]``; holds ``v1`` afterwards."""

    t0: float
    t1: float
    v0: Value
    v1: Value
    ease: str = "linear"
    meta: dict = field(default_factory=dict)

    def progress(self, t: float) -> float:
        span = self.t1 - self.t0
        return 1.0 if span <= 0 else easing.clamp01((t - self.t0) / span)

    def value(self, t: float) -> Value:
        if t >= self.t1:
            return self.v1
        return lerp(self.v0, self.v1, easing.apply(self.ease, self.progress(t)))


class Channel:
    """Ordered segments of one animated property."""

    def __init__(self, segments: Sequence[Segment] = ()):
        self.segments = sorted(segments, key=lambda s: (s.t0, s.t1))
        self._starts = [s.t0 for s in self.segments]

    def active(self, t: float) -> Segment | None:
        """Latest segment that has started by ``t`` (it may already be complete)."""
        index = bisect_right(self._starts, t) - 1
        return self.segments[index] if index >= 0 else None

    def sample(self, t: float, initial: Value) -> Value:
        segment = self.active(t)
        return initial if segment is None else segment.value(t)

    def __bool__(self) -> bool:
        return bool(self.segments)
