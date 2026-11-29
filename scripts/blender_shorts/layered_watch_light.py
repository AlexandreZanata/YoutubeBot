"""Depth-dependent light for the seated engraving's day and night loop."""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass


@dataclass(frozen=True)
class Light:
    gain: tuple[float, float, float] = (1.0, 1.0, 1.0)
    lift: tuple[float, float, float] = (0.0, 0.0, 0.0)

    def at_depth(self, strength: float) -> Light:
        return Light(tuple(1.0 + strength * (channel - 1.0) for channel in self.gain),
                     tuple(strength * channel for channel in self.lift))


# RGB gain and lift in the engraving's display space. The first and last entries are neutral.
DAY = (
    (0.00, Light()),
    (0.14, Light((1.00, .981, .926), (.013, .008, .001))),
    (0.27, Light((1.003, .857, .684), (.044, .017, .005))),
    (0.39, Light((.817, .565, .516), (.083, .027, .042))),
    (0.48, Light((.343, .408, .579), (.025, .022, .042))),
    (0.58, Light((.149, .237, .385), (.018, .023, .041))),
    (0.71, Light((.206, .298, .446), (.023, .029, .047))),
    (0.80, Light((.500, .472, .589), (.084, .052, .067))),
    (0.90, Light((.980, .788, .716), (.040, .019, .013))),
    (1.00, Light()),
)
IDENTITY = Light()


def sky_light(phase: float) -> Light:
    phase %= 1.0
    index = bisect_right(DAY, phase, key=lambda point: point[0])
    (start, a), (end, b) = DAY[index - 1:index + 1]
    u = (phase - start) / (end - start)
    eased = u * u * (3.0 - 2.0 * u)
    return Light(tuple(x + (y - x) * eased for x, y in zip(a.gain, b.gain)),
                 tuple(x + (y - x) * eased for x, y in zip(a.lift, b.lift)))


def light_strength(layer: dict) -> float:
    if not layer.get("day_night"):
        return 0.0
    motion, name = layer["motion"], layer["id"]
    if motion in {"stars", "sun", "moon", "horizon-glow", "fire-glow", "flame", "ember"}:
        return 0.0
    if name in {"knight", "cape", "twig"}:
        return 0.0
    if name == "sky-base" or name.startswith("cloud-") or motion == "cloud":
        return 1.0
    if motion == "mist" or name in {"ridge-continuation", "mountains", "distant-forest", "spire", "castle"}:
        return .91
    if motion == "pine" or name == "valley-pines":
        return .83
    if name == "campfire-stones":
        return .26
    return .57
