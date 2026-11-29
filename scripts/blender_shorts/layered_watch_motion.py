"""Define the same periodic transforms for the editable scene and its export."""

from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class Pose:
    x: float = 0.0
    y: float = 0.0
    angle: float = 0.0
    scale_x: float = 1.0
    scale_y: float = 1.0
    opacity: float = 1.0


def smooth(value: float) -> float:
    point = max(0.0, min(1.0, value))
    return point * point * (3.0 - 2.0 * point)


def copies(motion: str) -> int:
    return {"cloud": 2, "mist": 2, "smoke": 2, "ember": 7}.get(motion, 1)


def get_pose(layer: dict, instance: int, phase: float) -> Pose:
    phase %= 1.0
    if layer.get("day_night"):
        from layered_watch_day_motion import cycle_pose

        override = cycle_pose(layer, instance, phase)
        if override is not None:
            return Pose(**override)
    if phase == 0:
        return Pose(opacity=0 if instance or layer["motion"] == "ember" else 1)
    motion = layer["motion"]
    if motion == "hold":
        return Pose()
    name = layer["id"]
    clock = math.tau * phase
    if motion in {"cloud", "mist", "smoke"}:
        track = phase - instance
        incoming = smooth((phase - .40) / .50)
        opacity = incoming if instance else 1.0 - incoming
        if motion == "cloud":
            speed = 120.0 if "banks" in name else 76.0
            return Pose(x=speed * track, y=2.9 * math.sin(clock), opacity=opacity)
        if motion == "mist":
            speed = 90.0 if "low" in name else 60.0
            return Pose(x=speed * track, y=-6.0 * track + 2.7 * math.sin(2 * clock), opacity=opacity)
        # Each pass rises as it travels. The other pass replaces it while still in motion.
        return Pose(x=29.0 * track + 2.4 * math.sin(5 * clock), y=-54.0 * track, opacity=opacity)
    if motion == "pine":
        stagger = int(name.rsplit("-", 1)[1]) * .174
        offset = .73 * (math.sin(9 * clock + stagger) - math.sin(stagger))
        offset += .30 * math.sin(15 * clock)
        return Pose(angle=offset * 1.7)
    if motion == "flame":
        flare = math.sin(42 * clock)
        lick = math.sin(49 * clock)
        return Pose(angle=2.7 * flare + 1.3 * lick,
                    scale_x=1.0 + .042 * lick, scale_y=1.0 + .069 * flare)
    if motion == "ember":
        life = (phase * (17 + instance) + instance * .239) % 1.0
        age = life / .31
        if age >= 1:
            return Pose(opacity=0)
        seed = math.sin(instance * 27.12)
        fade = math.sin(math.pi * age) ** 1.3 * math.sin(math.pi * phase) ** 2
        return Pose(x=seed * 12 + age * (21 + 4 * instance), y=-age * (35 + 6 * instance),
                    scale_x=.66 + .10 * (instance % 4), scale_y=.66 + .10 * (instance % 4),
                    opacity=.75 * fade)
    return Pose()
