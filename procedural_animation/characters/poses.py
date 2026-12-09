"""Joint-angle poses for a side-view figure and the canonical rest/sit poses.

Angles are degrees. Limbs are measured from straight down, positive toward the facing direction;
the torso from straight up. ``knee`` is flexion (the shin swings backward), ``elbow`` is forearm
flexion relative to the upper arm. "near" is the limb closest to the viewer, "far" the one behind.
"""

from __future__ import annotations

from dataclasses import dataclass, fields


@dataclass
class Pose:
    lean: float = 0.0
    neck: float = 0.0
    head: float = 0.0
    shoulder_n: float = 4.0
    elbow_n: float = 10.0
    shoulder_f: float = -2.0
    elbow_f: float = 8.0
    hip_n: float = 2.0
    knee_n: float = 2.0
    hip_f: float = -2.0
    knee_f: float = 2.0
    root_dy: float = 0.0  # extra lift in body units (running flight)

    def mix(self, other: "Pose", u: float) -> "Pose":
        return Pose(**{f.name: getattr(self, f.name) + (getattr(other, f.name) - getattr(self, f.name)) * u
                       for f in fields(self)})

    def plus(self, **delta: float) -> "Pose":
        values = {f.name: getattr(self, f.name) for f in fields(self)}
        for key, value in delta.items():
            values[key] += value
        return Pose(**values)


STAND = Pose()

# Hips on a seat: thighs level, shins vertical, forearms resting near the knees.
SIT_CHAIR = Pose(lean=3.0, neck=2.0, head=0.0, shoulder_n=2.0, elbow_n=42.0, shoulder_f=-2.0, elbow_f=50.0,
                 hip_n=90.0, knee_n=90.0, hip_f=93.0, knee_f=99.0)

# Hips on the floor, knees up, feet planted, arms loosely over the knees.
SIT_GROUND = Pose(lean=8.0, neck=4.0, head=0.0, shoulder_n=34.0, elbow_n=36.0, shoulder_f=26.0, elbow_f=44.0,
                  hip_n=125.0, knee_n=70.0, hip_f=122.0, knee_f=66.0)

SIT_POSES = {"chair": SIT_CHAIR, "ground": SIT_GROUND}
