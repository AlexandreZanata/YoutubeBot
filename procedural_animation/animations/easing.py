"""Easing functions mapping normalized progress [0, 1] to eased progress.

Every function is pure and defined on the clamped unit interval so a frame can be
sampled at any absolute time without simulating the frames before it.
"""

from __future__ import annotations

import math
from typing import Callable


def linear(t: float) -> float:
    return t


def ease_in(t: float) -> float:
    return t * t * t


def ease_out(t: float) -> float:
    return 1.0 - (1.0 - t) ** 3


def ease_in_out(t: float) -> float:
    return 4.0 * t * t * t if t < 0.5 else 1.0 - ((-2.0 * t + 2.0) ** 3) / 2.0


def ease_out_back(t: float) -> float:
    c1, c3 = 1.70158, 2.70158
    return 1.0 + c3 * (t - 1.0) ** 3 + c1 * (t - 1.0) ** 2


def bounce_out(t: float) -> float:
    n1, d1 = 7.5625, 2.75
    if t < 1.0 / d1:
        return n1 * t * t
    if t < 2.0 / d1:
        t -= 1.5 / d1
        return n1 * t * t + 0.75
    if t < 2.5 / d1:
        t -= 2.25 / d1
        return n1 * t * t + 0.9375
    t -= 2.625 / d1
    return n1 * t * t + 0.984375


def trapezoid(t: float, ramp: float = 0.18) -> float:
    """Constant-speed travel with short acceleration and deceleration ramps (walking)."""
    v = 1.0 / (1.0 - ramp)
    if t < ramp:
        return v * t * t / (2.0 * ramp)
    if t <= 1.0 - ramp:
        return v * (t - ramp / 2.0)
    return 1.0 - v * (1.0 - t) ** 2 / (2.0 * ramp)


def smoothstep(t: float) -> float:
    return t * t * (3.0 - 2.0 * t)


EASINGS: dict[str, Callable[[float], float]] = {
    "linear": linear,
    "ease_in": ease_in,
    "ease_out": ease_out,
    "ease_in_out": ease_in_out,
    "ease_out_back": ease_out_back,
    "bounce_out": bounce_out,
    "trapezoid": trapezoid,
}


def clamp01(value: float) -> float:
    return 0.0 if value <= 0.0 else 1.0 if value >= 1.0 else value


def apply(name: str, t: float) -> float:
    """Evaluate the named easing at the clamped progress ``t``."""
    try:
        function = EASINGS[name]
    except KeyError:
        raise KeyError(f"unknown easing {name!r}; supported: {', '.join(sorted(EASINGS))}") from None
    return function(clamp01(t))


def envelope(t: float, attack: float, release: float) -> float:
    """Smooth 0 -> 1 -> 0 gesture envelope on normalized time with fractional ramps."""
    t = clamp01(t)
    if attack > 0.0 and t < attack:
        return smoothstep(t / attack)
    if release > 0.0 and t > 1.0 - release:
        return smoothstep((1.0 - t) / release)
    return 1.0


def damped_oscillation(tau: float, amplitude: float = 1.0, decay: float = 6.0, hz: float = 3.5) -> float:
    """Impact response used when a heavy object lands on a character."""
    if tau < 0.0:
        return 0.0
    return amplitude * math.exp(-decay * tau) * math.sin(2.0 * math.pi * hz * tau)
