"""Sacred animation presets evaluated from local time and a stable seed."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable

from ..animations.easing import clamp01, smoothstep


@dataclass(frozen=True)
class Motion:
    dx: float = 0.0
    dy: float = 0.0
    scale: float = 1.0
    rotation: float = 0.0
    opacity: float = 1.0
    reveal: float = 1.0


# Each effect receives strength, a seeded phase, local seconds and scene progress.
_PRESETS: dict[str, Callable[[float, float, float, float], Motion]] = {
    "still": lambda a, phase, t, p: Motion(),
    "sway": lambda a, phase, t, p: Motion(dx=.018*a*math.sin(.9*t+phase), rotation=3.0*a*math.sin(.9*t+phase)),
    "breathe": lambda a, phase, t, p: Motion(scale=1.0+.018*a*math.sin(1.1*t+phase)),
    "flicker": lambda a, phase, t, p: Motion(scale=1.0+.028*a*math.sin(5*t+phase),
                                          opacity=1.0-.14*a*(.5+.5*math.sin(4*t+phase))),
    "pulse_glow": lambda a, phase, t, p: Motion(scale=1.0+.04*a*math.sin(1.5*t+phase),
                                              opacity=1.0-.30*a*(.5+.5*math.sin(1.5*t+phase))),
    "drift": lambda a, phase, t, p: Motion(dx=.15*a*(p-.5)+.035*a*math.sin(.6*t+phase),
                                         dy=.022*a*math.cos(.55*t+phase)),
    "ripple": lambda a, phase, t, p: Motion(dx=.055*a*math.sin(1.25*t+phase), dy=.022*a*math.cos(1.25*t+phase),
                                          scale=1.0+.022*a*math.sin(1.25*t+phase)),
    "twinkle": lambda a, phase, t, p: Motion(opacity=1.0-.55*a*(.5+.5*math.sin(2.4*t+phase))**3),
    "rise": lambda a, phase, t, p: Motion(dy=-.22*a*p, dx=.04*a*math.sin(.7*t+phase), opacity=1.0-.4*a*p),
    "rain": lambda a, phase, t, p: Motion(dx=-.10*a*p, dy=.30*a*p,
                                        opacity=1.0-.08*a*(.5+.5*math.cos(2.2*t+phase))),
    "light_sweep": lambda a, phase, t, p: Motion(dx=.62*a*(p-.5), opacity=1.0-.4*a*abs(2*p-1)),
    "parallax_push": lambda a, phase, t, p: Motion(scale=1.0+.13*a*p, dy=-.045*a*p),
    "reveal_draw": lambda a, phase, t, p: Motion(reveal=1.0-a*(1.0-smoothstep(clamp01(p*2.9)))),
    "reveal_wash": lambda a, phase, t, p: Motion(scale=1.0+.08*a*p, opacity=1.0-a*(1.0-smoothstep(clamp01(p*2.6)))),
    "fade_through_light": lambda a, phase, t, p: Motion(opacity=1.0-a*(1.0-smoothstep(clamp01(p*4.0)))),
}

PRESETS = tuple(_PRESETS)


def motion_at(preset: str, t: float, duration: float, seed: int, strength: float = 1.0) -> Motion:
    """Return offset, scale, rotation, opacity and reveal for an isolated frame."""
    t = max(0.0, min(t, duration))
    phase = math.tau * ((seed * 2654435761) & 0xFFFF) / 65536.0
    return _PRESETS[preset](strength, phase, t, smoothstep(clamp01(t / max(duration, .001))))
