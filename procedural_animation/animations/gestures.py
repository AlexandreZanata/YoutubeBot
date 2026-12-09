"""Pose offsets for head and arm gestures, applied on top of the base posture."""

from __future__ import annotations

import math

from ..characters.poses import Pose

CARRY_ARMS = {
    # pose of both arms holding something in front of the chest
    "hands": dict(shoulder_n=58.0, elbow_n=52.0, shoulder_f=52.0, elbow_f=58.0),
    # one hand raised holding an object at the side
    "hand_r": dict(shoulder_n=48.0, elbow_n=62.0),
    "hand_l": dict(shoulder_f=48.0, elbow_f=62.0),
}


def look(pose: Pose, down: float, up: float) -> Pose:
    pitch = down - up
    return pose.plus(neck=22.0 * pitch, head=16.0 * pitch)


def carry(pose: Pose, point: str, amount: float) -> Pose:
    if amount <= 0.0 or point not in CARRY_ARMS:
        return pose
    target = pose.plus(**{k: v - getattr(pose, k) for k, v in CARRY_ARMS[point].items()})
    return pose.mix(target, amount)


def point_arm(pose: Pose, amount: float, direction_deg: float) -> Pose:
    """Extend the near arm toward ``direction_deg`` (from straight down, positive forward)."""
    if amount <= 0.0:
        return pose
    target = pose.plus(shoulder_n=direction_deg - pose.shoulder_n, elbow_n=4.0 - pose.elbow_n)
    return pose.mix(target, amount)


def inspect(pose: Pose, amount: float, direction_deg: float) -> Pose:
    if amount <= 0.0:
        return pose
    target = pose.plus(lean=12.0, neck=-5.0, head=-3.0,
                       shoulder_n=direction_deg - 28.0, elbow_n=48.0,
                       shoulder_f=direction_deg - 18.0, elbow_f=54.0)
    return pose.mix(target, amount)


def operate(pose: Pose, amount: float, phase: float) -> Pose:
    if amount <= 0.0:
        return pose
    oscillation = 5.0 * math.sin(phase * 5.0)
    target = pose.plus(lean=7.0, neck=-3.0,
                       shoulder_n=72.0 + oscillation, elbow_n=76.0 - oscillation,
                       shoulder_f=66.0 - oscillation, elbow_f=82.0 + oscillation)
    return pose.mix(target, amount)


def present(pose: Pose, amount: float, direction_deg: float) -> Pose:
    if amount <= 0.0:
        return pose
    target = pose.plus(lean=-2.0, neck=-2.0,
                       shoulder_n=min(105.0, direction_deg + 12.0), elbow_n=16.0,
                       shoulder_f=-48.0, elbow_f=22.0)
    return pose.mix(target, amount)


def wave(pose: Pose, amount: float, phase: float) -> Pose:
    if amount <= 0.0:
        return pose
    target = pose.plus(shoulder_n=150.0 - pose.shoulder_n,
                       elbow_n=28.0 + 26.0 * math.sin(2.0 * math.pi * 2.3 * phase) - pose.elbow_n)
    return pose.mix(target, amount)
