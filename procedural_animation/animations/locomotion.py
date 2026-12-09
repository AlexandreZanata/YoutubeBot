"""Walk and run cycles built from foot trajectories and two-bone IK.

The cycle phase is ``distance_travelled / stride``. During stance the foot target moves backward
relative to the hip at exactly the hip's speed, so a planted foot is stationary in the world for any
walking speed or screen aspect ratio: feet never skate. Stride is a property of the gait and the
rig's leg length, not a measured approximation.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from ..characters.poses import STAND, Pose
from ..characters.skeleton import Proportions, leg_ik


@dataclass(frozen=True)
class Gait:
    duty: float             # fraction of the cycle a foot is on the ground
    step: float             # stance-foot travel as a fraction of leg length
    h_min: float            # hip height (above the ankle) range as a fraction of leg length
    h_max: float
    h_peak: float           # phase of the near foot at which the hip is highest
    lift: float             # swing-foot clearance as a fraction of leg length
    flight: float           # airborne lift of the whole body (body units)
    arm: float              # shoulder swing (deg)
    elbow: float            # forearm flexion (deg)
    lean: float             # forward torso lean (deg)
    reference_speed: float  # body units/second at which the cycle is shown at full amplitude


DEFAULT_PROPS = Proportions()

GAITS = {
    "walk": Gait(duty=0.62, step=0.90, h_min=0.90, h_max=0.975, h_peak=0.31, lift=0.20, flight=0.0,
                 arm=26.0, elbow=24.0, lean=4.0, reference_speed=0.76),
    "step": Gait(duty=0.68, step=0.42, h_min=0.93, h_max=0.98, h_peak=0.30, lift=0.10, flight=0.0,
                 arm=16.0, elbow=16.0, lean=2.0, reference_speed=0.42),
    "run": Gait(duty=0.36, step=0.95, h_min=0.84, h_max=0.95, h_peak=0.43, lift=0.46, flight=0.05,
                arm=60.0, elbow=84.0, lean=14.0, reference_speed=1.8),
}


def _leg_length(props: Proportions) -> float:
    return props.thigh + props.shin


def stride_length(name: str, props: Proportions = DEFAULT_PROPS, step_scale: float = 1.0) -> float:
    """Body units travelled per cycle; exact by construction (stance travel / duty factor).

    ``step_scale`` shortens or lengthens the step: slow strolls take short steps so the cadence stays
    natural instead of turning into slow motion."""
    g = GAITS[name]
    return g.step * step_scale * _leg_length(props) / g.duty


def _foot(phase: float, g: Gait, travel: float) -> tuple[float, float]:
    """Foot x (relative to the hip) and swing progress for a foot at ``phase`` in [0, 1)."""
    if phase < g.duty:
        return travel / 2.0 - travel * (phase / g.duty), 0.0
    u = (phase - g.duty) / (1.0 - g.duty)
    return -travel / 2.0 + travel * (0.5 - 0.5 * math.cos(math.pi * u)), math.sin(math.pi * u)


def gait_pose(name: str, phase: float, props: Proportions = DEFAULT_PROPS, step_scale: float = 1.0) -> Pose:
    """Full-amplitude pose of gait ``name`` at cycle ``phase`` (cycles, any real number)."""
    g = GAITS[name]
    leg = _leg_length(props)
    travel = g.step * step_scale * leg
    phase = phase % 1.0
    hip_h = leg * (g.h_min + (g.h_max - g.h_min) * 0.5 * (1.0 + math.cos(4.0 * math.pi * (phase - g.h_peak))))

    angles = {}
    fractions = {}
    for side, offset in (("n", 0.0), ("f", 0.5)):
        x, swing = _foot((phase + offset) % 1.0, g, travel)
        y = -hip_h + g.lift * leg * swing
        angles[side] = leg_ik(props.thigh, props.shin, x, y)
        fractions[side] = x / (travel / 2.0)

    fn = fractions["n"]
    flight = 0.0
    if g.flight > 0.0:
        for offset in (0.0, 0.5):
            local = (phase - offset) % 1.0
            span = 0.5 - g.duty
            if g.duty <= local < 0.5:
                flight = g.flight * math.sin(math.pi * (local - g.duty) / span)
    return Pose(
        lean=g.lean + 1.2 * math.sin(2.0 * math.pi * phase),
        neck=-g.lean * 0.35 - 0.6 * math.sin(2.0 * math.pi * phase),
        head=0.5 * math.sin(2.0 * math.pi * phase),
        shoulder_n=4.0 - g.arm * fn,
        elbow_n=10.0 + g.elbow * (1.0 if name == "run" else 0.5 - 0.5 * fn),
        shoulder_f=-2.0 + g.arm * fn,
        elbow_f=8.0 + g.elbow * (1.0 if name == "run" else 0.5 + 0.5 * fn),
        hip_n=angles["n"][0], knee_n=angles["n"][1], hip_f=angles["f"][0], knee_f=angles["f"][1],
        root_dy=flight,
    )


def idle_pose(t: float, seed: float = 0.0) -> Pose:
    """Standing pose with subtle breathing; ``seed`` desynchronises characters."""
    w = 2.0 * math.pi * t / 3.8 + seed
    b = math.sin(w)
    return STAND.plus(lean=0.5 + 0.9 * b, neck=0.6 * math.sin(w + 0.6), head=0.8 * math.sin(w * 0.5 + seed),
                      shoulder_n=1.5 * b, shoulder_f=-1.2 * b, elbow_n=1.5 * b, elbow_f=1.0 * b)
