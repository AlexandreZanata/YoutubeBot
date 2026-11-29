"""Periodic motion cues for the day-to-night cut of the layered watch engraving."""

from __future__ import annotations

import math


WIDTH, HEIGHT = 1672, 941
NEW_EFFECTS = {"stars", "sun", "moon", "horizon-glow", "fire-glow"}
ORIGINAL_MOTIONS = {"cloud", "mist", "pine", "smoke", "flame", "ember"}


def _rise(phase: float, start: float, end: float) -> float:
    t = max(0.0, min(1.0, (phase - start) / (end - start)))
    return t * t * (3.0 - 2.0 * t)


def _window(phase: float, start: float, full: float, hold: float, end: float) -> float:
    return _rise(phase, start, full) * (1.0 - _rise(phase, hold, end))


def _night(phase: float) -> float:
    return _window(phase, .448, .505, .723, .810)


def _reference_gate(phase: float, width: float) -> float:
    return _window(phase, 0.0, width, 1.0 - width, 1.0)


def _drifting_layer(motion: str, name: str, instance: int, phase: float) -> dict:
    # While one sheet drifts out, the other approaches the opening pose from behind.
    track = phase - instance
    clock = math.tau * phase
    if motion == "cloud":
        banks = "banks" in name
        incoming = _rise(phase, .24 if banks else .36, .79 if banks else .85)
        speed = 419.0 if banks else 265.0
        rise = -36.0 if banks else -22.0
        return {"x": speed * track, "y": rise * track + 5.8 * math.sin(2 * clock),
                "opacity": incoming if instance else 1.0 - incoming}
    incoming = _rise(phase, .27 if "low" in name else .35, .83)
    speed = 312.0 if "low" in name else 209.0
    lift = -19.0 if "low" in name else -32.0
    return {"x": speed * track, "y": lift * track + 7.5 * math.sin(2 * clock),
            "scale_y": 1.0 + .038 * math.sin(3 * clock),
            "opacity": incoming if instance else 1.0 - incoming}


def _pine(layer: dict, phase: float) -> dict:
    pivot, _ = layer["pivot"]
    delay = .037 * (pivot / WIDTH - .46)
    clock = math.tau * phase
    delayed = math.tau * delay
    main = math.sin(11 * (clock - delayed)) + math.sin(11 * delayed)
    side = math.sin(7 * (clock - delayed) + .63) - math.sin(.63 - 7 * delayed)
    tips = math.sin(23 * (clock - delayed) - .34) - math.sin(-.34 - 23 * delayed)
    swell = .77 + .23 * (.5 - .5 * math.cos(3 * clock))
    lever = max(77.0, float(layer.get("height", 140)))
    gain = min(5.5, 465.0 / lever)
    # Rotation alone keeps the local root on the stationary silhouette beneath it.
    return {"angle": gain * swell * (.67 * main + .24 * side + .09 * tips)}


def _smoke(instance: int, phase: float) -> dict:
    clock = math.tau * phase
    track = phase - instance
    incoming = _rise(phase, .27, .83)
    flow = .61 * math.sin(7 * clock) + .39 * math.sin(13 * clock)
    return {"x": 20.0 * track + 4.2 * flow, "y": -46.0 * track,
            "angle": -8.5 * track + 4.4 * flow,
            "scale_x": 1.0 + .075 * math.sin(5 * clock),
            "scale_y": 1.0 + .18 * math.sin(9 * clock),
            "opacity": incoming if instance else 1.0 - incoming}


def _flame(phase: float) -> dict:
    clock = math.tau * phase
    lick = .66 * math.sin(51 * clock) + .34 * math.sin(67 * clock)
    flare = .58 * math.sin(43 * clock) + .29 * math.sin(31 * clock) + .13 * math.sin(9 * clock)
    return {"x": 3.3 * lick, "angle": 5.3 * lick + 3.2 * flare,
            "scale_x": 1.0 + .092 * lick, "scale_y": 1.0 + .173 * flare}


def _ember(instance: int, phase: float) -> dict:
    gate = _reference_gate(phase, .033)
    seed = math.sin((instance + 1) * 16.12)
    frequency = 21 + (instance * 5) % 17
    drift, life = 23 + 6 * (instance % 6), .30 + .047 * (instance % 5)
    age = ((phase * frequency + instance * .239) % 1.0) / life
    if age >= 1.0:
        return {"opacity": 0.0}
    rise = (72 + 9 * (instance % 6)) * age ** .81
    scale = (.72 + .11 * (instance % 4)) * (1.0 - .31 * age)
    fade = _window(age, 0.0, .13, .47, 1.0)
    return {"x": 7.5 * seed + drift * age + 3.4 * math.sin(4.0 * age) * seed,
            "y": -rise, "scale_x": scale, "scale_y": scale,
            "opacity": gate * fade * (.74 + .24 * _night(phase))}


def _celestial(layer: dict, motion: str, phase: float) -> dict:
    if motion == "sun":
        day = phase if phase >= .807 else phase + 1.0
        t = (day - .807) / .563
        opacity = .70 * _window(t, 0.0, .14, .78, 1.0) * _reference_gate(phase, .035)
        if opacity == 0.0:
            return {"opacity": 0.0}
        x = .442 + .485 * t
        y = .242 - .157 * math.sin(math.pi * t)
    else:
        t = (phase - .438) / .357
        opacity = .72 * _window(t, 0.0, .17, .81, 1.0)
        if opacity == 0.0:
            return {"opacity": 0.0}
        x = .424 + .508 * t
        y = .225 - .144 * math.sin(math.pi * t)
    pivot_x, pivot_y = layer["pivot"]
    return {"x": x * WIDTH - pivot_x, "y": y * HEIGHT - pivot_y, "opacity": opacity}


def cycle_pose(layer: dict, instance: int, phase: float) -> dict | None:
    """Return native Pose arguments for this variant, or defer to the base motion."""
    motion = layer["motion"]
    if motion not in ORIGINAL_MOTIONS and motion not in NEW_EFFECTS:
        return None
    phase %= 1.0
    if phase == 0.0:
        return {"opacity": 0.0} if instance or motion == "ember" or motion in NEW_EFFECTS else {}
    if motion in {"cloud", "mist"}:
        return _drifting_layer(motion, layer["id"], instance, phase)
    if motion == "pine":
        return _pine(layer, phase)
    if motion == "smoke":
        return _smoke(instance, phase)
    if motion == "flame":
        return _flame(phase)
    if motion == "ember":
        return _ember(instance, phase)
    if motion in {"sun", "moon"}:
        return _celestial(layer, motion, phase)
    if motion == "stars":
        night = _night(phase)
        wink = .92 + .08 * math.sin(math.tau * 7 * phase)
        return {"x": 18.0 * (phase - .61), "opacity": .80 * night * wink}
    if motion == "horizon-glow":
        dusk = _window(phase, .212, .341, .389, .489)
        dawn = _window(phase, .755, .830, .880, .979)
        return {"x": 23.0 * dusk - 18.0 * dawn, "opacity": .64 * dusk + .72 * dawn}
    pulse = math.sin(math.tau * 27 * phase)
    return {"x": 1.8 * pulse, "scale_x": 1.0 + .065 * pulse,
            "scale_y": 1.0 + .038 * pulse,
            "opacity": _reference_gate(phase, .047) * (.23 + .64 * _night(phase) + .064 * pulse)}
