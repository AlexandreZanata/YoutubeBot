"""Forward kinematics and ground contact for the side-view stick figure.

Body units: a standing figure is 1.0 tall, x grows toward the facing direction, y grows up and the
origin sits on the floor under the character. Every limb is a bone with a fixed length, so identity
and proportions cannot drift between frames or scenes.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .poses import Pose

Point = tuple[float, float]


@dataclass(frozen=True)
class Proportions:
    thigh: float = 0.24
    shin: float = 0.25          # shin + ankle height equals the seat height of chairs and benches
    torso: float = 0.30
    neck: float = 0.035
    head_r: float = 0.0775
    upper_arm: float = 0.16
    forearm: float = 0.15
    ankle_h: float = 0.02
    foot: float = 0.07
    shoulder_frac: float = 0.92

    def scaled(self, limb: float = 1.0, head: float = 1.0) -> "Proportions":
        return Proportions(self.thigh * limb, self.shin * limb, self.torso, self.neck, self.head_r * head,
                           self.upper_arm * limb, self.forearm * limb, self.ankle_h, self.foot, self.shoulder_frac)

    @property
    def standing_height(self) -> float:
        return self.ankle_h + self.thigh + self.shin + self.torso + self.neck + 2 * self.head_r


@dataclass
class Figure:
    points: dict[str, Point]
    head_r: float
    head_angle: float   # degrees from vertical, positive toward facing
    torso_angle: float  # degrees from vertical, positive toward facing
    hip_y: float


def _down(angle_deg: float, length: float) -> Point:
    a = math.radians(angle_deg)
    return math.sin(a) * length, -math.cos(a) * length


def _up(angle_deg: float, length: float) -> Point:
    a = math.radians(angle_deg)
    return math.sin(a) * length, math.cos(a) * length


def _add(p: Point, v: Point) -> Point:
    return p[0] + v[0], p[1] + v[1]


def _foot_angle(shin_abs: float) -> float:
    return 0.35 * shin_abs


def solve(pose: Pose, props: Proportions, hip_dx: float = 0.0) -> Figure:
    """Pose -> joint positions, with the lowest foot resting on the floor (y = 0)."""
    hip = (0.0, 0.0)
    torso_vec = _up(pose.lean, props.torso)
    chest = _add(hip, torso_vec)
    shoulder = (torso_vec[0] * props.shoulder_frac, torso_vec[1] * props.shoulder_frac)
    neck_angle = pose.lean + pose.neck
    neck_top = _add(chest, _up(neck_angle, props.neck))
    head_angle = neck_angle + pose.head
    head_c = _add(neck_top, _up(head_angle, props.head_r))

    pts: dict[str, Point] = {"hip": hip, "chest": chest, "shoulder": shoulder, "neck_top": neck_top, "head": head_c}
    for side in ("n", "f"):
        upper = getattr(pose, f"shoulder_{side}")
        elbow = _add(shoulder, _down(upper, props.upper_arm))
        hand = _add(elbow, _down(upper + getattr(pose, f"elbow_{side}"), props.forearm))
        thigh_abs = getattr(pose, f"hip_{side}")
        knee = _add(hip, _down(thigh_abs, props.thigh))
        shin_abs = thigh_abs - getattr(pose, f"knee_{side}")
        ankle = _add(knee, _down(shin_abs, props.shin))
        fa = math.radians(_foot_angle(shin_abs))
        toe = (ankle[0] + props.foot * math.cos(fa), ankle[1] - props.foot * math.sin(fa))
        pts.update({f"elbow_{side}": elbow, f"hand_{side}": hand, f"knee_{side}": knee,
                    f"ankle_{side}": ankle, f"toe_{side}": toe})

    lowest = min(pts[k][1] for k in ("ankle_n", "toe_n", "ankle_f", "toe_f"))
    dy = props.ankle_h - lowest + pose.root_dy
    pts = {k: (x + hip_dx, y + dy) for k, (x, y) in pts.items()}
    return Figure(pts, props.head_r, head_angle, pose.lean, dy)


def leg_ik(thigh: float, shin: float, x: float, y: float) -> tuple[float, float]:
    """Two-bone IK for a leg. ``(x, y)`` is the ankle relative to the hip (y negative is down).

    Returns ``(hip_angle, knee_flexion)`` in degrees with the knee bending forward.
    """
    reach = math.hypot(x, y)
    reach = min(max(reach, abs(thigh - shin) + 1e-4), (thigh + shin) * 0.9995)
    toward = math.degrees(math.atan2(x, -y))
    cos_hip = (thigh * thigh + reach * reach - shin * shin) / (2.0 * thigh * reach)
    hip = toward + math.degrees(math.acos(max(-1.0, min(1.0, cos_hip))))
    cos_knee = (thigh * thigh + shin * shin - reach * reach) / (2.0 * thigh * shin)
    flex = 180.0 - math.degrees(math.acos(max(-1.0, min(1.0, cos_knee))))
    return hip, flex


def foot_center_x(pose: Pose, props: Proportions) -> float:
    """Horizontal position of the feet relative to the hip, used to plant feet while sitting."""
    fig = solve(pose, props)
    return (fig.points["ankle_n"][0] + fig.points["ankle_f"][0]) / 2.0
