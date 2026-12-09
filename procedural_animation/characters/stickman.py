"""Stickman rig: pose composition, anchors and the per-frame display list.

``compose_pose`` turns a resolution-free :class:`StickmanState` (gait phase, sit blend, gestures,
load, emotion) into joint angles; ``build_display`` turns the solved figure into the same
renderer-neutral display-list vocabulary the assets use.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from ..animations import gestures, locomotion
from ..assets.registry import DisplayList, Shape, circle_cmds
from .expressions import EXPRESSIONS, Expression
from .poses import SIT_POSES, STAND, Pose
from .skeleton import Figure, Proportions, foot_center_x


@dataclass
class StickmanState:
    t: float = 0.0
    seed: float = 0.0
    gait: str = "idle"                  # "idle" | "walk" | "run"
    gait_phase: float = 0.0
    gait_amount: float = 0.0            # 0 = standing, 1 = full cycle amplitude
    step_scale: float = 1.0             # shorter steps for slow strolls
    sit: float = 0.0                    # 0 standing ... 1 seated
    sit_style: str = "ground"           # "chair" | "ground"
    seat_dx: float | None = None        # body units from the standing hip to the seat centre
    load: float = 0.0                   # summed weight of carried objects (smoothed)
    impact: float = 0.0                 # extra lean (deg) while an object lands
    look_down: float = 0.0
    look_up: float = 0.0
    point: float = 0.0
    point_dir: float = 90.0             # degrees from straight down, positive forward
    inspect: float = 0.0
    inspect_dir: float = 70.0
    operate: float = 0.0
    operate_phase: float = 0.0
    present: float = 0.0
    present_dir: float = 80.0
    wave: float = 0.0
    wave_phase: float = 0.0
    carry: dict = field(default_factory=dict)  # attach point -> 0..1 amount
    expression: Expression = EXPRESSIONS["neutral"]


def compose_pose(state: StickmanState, props: Proportions) -> tuple[Pose, float]:
    """Joint angles for ``state`` plus the horizontal hip offset that plants the feet while sitting."""
    pose = locomotion.idle_pose(state.t, state.seed)
    if state.gait != "idle" and state.gait_amount > 0.0:
        pose = pose.mix(locomotion.gait_pose(state.gait, state.gait_phase, props, state.step_scale), state.gait_amount)

    sit = state.sit
    if sit > 0.0:
        pose = pose.mix(SIT_POSES[state.sit_style], sit)
        pose = pose.plus(lean=16.0 * math.sin(math.pi * min(1.0, sit)) * (1.0 if sit < 1.0 else 0.0))

    load = max(0.0, state.load)
    if load > 0.0:
        pose = pose.plus(lean=min(30.0, load * 6.2), neck=min(14.0, load * 2.8),
                         shoulder_n=min(10.0, load * 1.8), shoulder_f=min(10.0, load * 1.8),
                         hip_n=min(7.0, load * 1.3) * (1.0 - sit), hip_f=min(7.0, load * 1.3) * (1.0 - sit),
                         knee_n=min(12.0, load * 2.2) * (1.0 - sit), knee_f=min(12.0, load * 2.2) * (1.0 - sit))
    if state.impact:
        pose = pose.plus(lean=state.impact, knee_n=abs(state.impact) * 0.9, knee_f=abs(state.impact) * 0.9)

    expr = state.expression
    pose = pose.plus(lean=expr.posture, neck=expr.droop)

    for point, amount in state.carry.items():
        pose = gestures.carry(pose, point, amount)
    pose = gestures.point_arm(pose, state.point, state.point_dir)
    pose = gestures.inspect(pose, state.inspect, state.inspect_dir)
    pose = gestures.operate(pose, state.operate, state.operate_phase)
    pose = gestures.present(pose, state.present, state.present_dir)
    pose = gestures.wave(pose, state.wave, state.wave_phase)
    pose = gestures.look(pose, state.look_down, state.look_up)

    hip_dx = 0.0
    if sit > 0.0:
        if state.seat_dx is not None:
            hip_dx = sit * state.seat_dx
        else:
            hip_dx = foot_center_x(STAND, props) - foot_center_x(pose, props)
            hip_dx *= 1.0
    return pose, hip_dx


def anchors(fig: Figure) -> dict[str, tuple[float, float, float]]:
    """Attachment points ``(x, y, rotation_deg)`` in body units."""
    p = fig.points
    a = math.radians(fig.torso_angle)
    hip = p["hip"]
    along = (math.sin(a), math.cos(a))
    behind = (-math.cos(a), math.sin(a))
    back = (hip[0] + along[0] * 0.12 + behind[0] * 0.04, hip[1] + along[1] * 0.12 + behind[1] * 0.04)
    mid = ((p["hand_n"][0] + p["hand_f"][0]) / 2.0, (p["hand_n"][1] + p["hand_f"][1]) / 2.0)
    ha = math.radians(fig.head_angle)
    head = (p["head"][0] + math.sin(ha) * (fig.head_r + 0.05), p["head"][1] + math.cos(ha) * (fig.head_r + 0.05))
    return {
        "back": (*back, fig.torso_angle),
        "hands": (*mid, 0.0),
        "hand_r": (*p["hand_n"], 0.0),
        "hand_l": (*p["hand_f"], 0.0),
        "head": (*head, fig.head_angle),
        "feet": ((p["ankle_n"][0] + p["ankle_f"][0]) / 2.0, 0.0, 0.0),
    }


def _noise(k: int, bucket: int, seed: float) -> float:
    v = math.sin(k * 12.9898 + bucket * 78.233 + seed * 37.719) * 43758.5453
    return (v - math.floor(v)) * 2.0 - 1.0


def build_display(fig: Figure, state: StickmanState, *, stroke: float, hand_radius: float, far_alpha: float,
                  show_face: bool, wobble: float = 0.0, bucket: int = 0, outfit: str = "none") -> DisplayList:
    """Display list (body units) for the character, drawn back to front."""
    p = dict(fig.points)
    if wobble > 0.0:
        for k, (name, (x, y)) in enumerate(sorted(p.items())):
            p[name] = (x + wobble * _noise(k, bucket, state.seed), y + wobble * _noise(k + 31, bucket, state.seed))
    items: list = []

    def chain(names, alpha=1.0, width=1.0):
        pts = [p[n] for n in names]
        cmds = [("M", *pts[0])] + [("L", *pt) for pt in pts[1:]]
        items.append(Shape(tuple(cmds), stroke="ink", width=stroke * width, alpha=alpha, cap="round"))

    chain(("shoulder", "elbow_f", "hand_f"), far_alpha)
    chain(("hip", "knee_f", "ankle_f", "toe_f"), far_alpha)
    chain(("hip", "chest", "neck_top"))
    chain(("hip", "knee_n", "ankle_n", "toe_n"))
    r = fig.head_r
    hx, hy = p["head"]
    items.append(Shape(circle_cmds(hx, hy, r), stroke="ink", fill="paper", width=stroke))
    if show_face:
        items.extend(_face(hx, hy, r, fig.head_angle, state, stroke))
    chain(("shoulder", "elbow_n", "hand_n"))
    for hand in ("hand_n", "hand_f"):
        x, y = p[hand]
        items.append(Shape(circle_cmds(x, y, hand_radius), stroke=None, fill="ink", alpha=1.0 if hand == "hand_n" else far_alpha))
    if outfit == "engineer":
        items.extend(_engineer_outfit(p, fig, stroke))

    xs = [pt[0] for pt in p.values()]
    ys = [pt[1] for pt in p.values()]
    return DisplayList("body", items, (min(xs) - 0.12, 0.0, max(xs) + 0.12, max(ys) + r + 0.08))


def _engineer_outfit(p, fig: Figure, stroke: float) -> list[Shape]:
    items: list[Shape] = []
    shoulder, chest, hip = p["shoulder"], p["chest"], p["hip"]
    vest = [
        (shoulder[0] - 0.055, shoulder[1] - 0.01),
        (chest[0] - 0.085, chest[1]),
        (hip[0] - 0.070, hip[1] + 0.02),
        (hip[0] + 0.070, hip[1] + 0.02),
        (chest[0] + 0.085, chest[1]),
        (shoulder[0] + 0.055, shoulder[1] - 0.01),
    ]
    items.append(Shape(tuple([("M", *vest[0])] + [("L", *point) for point in vest[1:]] + [("Z",)]),
                       stroke="accent", fill="accent", width=stroke * 0.65, alpha=0.32))
    for u in (0.42, 0.68):
        y = hip[1] + (shoulder[1] - hip[1]) * u
        x = hip[0] + (shoulder[0] - hip[0]) * u
        items.append(Shape((("M", x - 0.065, y), ("L", x + 0.065, y)),
                           stroke="highlight", width=stroke * 0.55, alpha=0.85))
    for side in ("n", "f"):
        ankle, toe = p[f"ankle_{side}"], p[f"toe_{side}"]
        boot = [(ankle[0] - 0.035, ankle[1] + 0.035), (ankle[0] + 0.035, ankle[1] + 0.030),
                (toe[0] + 0.025, toe[1]), (toe[0] - 0.030, toe[1] - 0.005)]
        items.append(Shape(tuple([("M", *boot[0])] + [("L", *point) for point in boot[1:]] + [("Z",)]),
                           stroke="ink", fill="shade", width=stroke * 0.6, alpha=1.0))
    hx, hy = p["head"]
    r = fig.head_r
    angle = math.radians(fig.head_angle)
    up = (math.sin(angle), math.cos(angle))
    right = (math.cos(angle), -math.sin(angle))
    dome = []
    for index in range(9):
        theta = math.pi * index / 8
        along = math.cos(theta) * r * 0.95
        above = math.sin(theta) * r * 0.78
        dome.append((hx + right[0] * along + up[0] * above,
                     hy + right[1] * along + up[1] * above))
    items.append(Shape(tuple([("M", *dome[0])] + [("L", *point) for point in dome[1:]]),
                       stroke="accent", width=stroke * 1.15, alpha=0.95))
    brim_y = hy + up[1] * r * 0.18
    items.append(Shape((("M", hx - right[0] * r * 1.05, brim_y - right[1] * r * 1.05),
                        ("L", hx + right[0] * r * 1.12, brim_y + right[1] * r * 1.12)),
                       stroke="accent", width=stroke * 0.9, alpha=0.95))
    return items


def _face(hx: float, hy: float, r: float, head_angle: float, state: StickmanState, stroke: float) -> list:
    a = math.radians(head_angle)
    fwd, up = (math.cos(a), -math.sin(a)), (math.sin(a), math.cos(a))

    def at(u: float, v: float) -> tuple[float, float]:
        return hx + (u * fwd[0] + v * up[0]) * r, hy + (u * fwd[1] + v * up[1]) * r

    e = state.expression
    gaze = 0.20 * state.look_down - 0.12 * state.look_up
    thin = stroke * 0.6
    out: list = []
    for u0, inner in ((0.26, 1.0), (0.70, -1.0)):
        ev = 0.10 - gaze
        ex, ey = at(u0, ev)
        if e.eye_smile > 0.45 or e.eye_open < 0.5:
            flat = e.eye_open < 0.5 and e.eye_smile <= 0.45
            (ax, ay), (bx, by) = at(u0 - 0.11, ev), at(u0 + 0.11, ev)
            cx, cy = at(u0, ev + (-0.05 if flat else 0.16))
            out.append(Shape((("M", ax, ay), ("Q", cx, cy, bx, by)), stroke="ink", width=thin))
        else:
            out.append(Shape(circle_cmds(ex, ey, 0.105 * r * max(0.5, e.eye_open)), stroke=None, fill="ink"))
        brow_v = 0.34 + 0.20 * e.brow_raise - gaze * 0.6
        lift = 0.17 * e.brow_tilt
        (b0x, b0y) = at(u0 - 0.13, brow_v + (0.0 if inner > 0 else lift))
        (b1x, b1y) = at(u0 + 0.13, brow_v + (lift if inner > 0 else 0.0))
        out.append(Shape((("M", b0x, b0y), ("L", b1x, b1y)), stroke="ink", width=thin))
    mv = -0.36 - gaze
    (m0x, m0y), (m1x, m1y) = at(0.30, mv), at(0.66, mv)
    if e.mouth_open > 0.35:
        mx, my = at(0.48, mv)
        out.append(Shape(circle_cmds(mx, my, 0.07 * r + 0.03 * r * e.mouth_open), stroke="ink", fill="ink", width=thin * 0.6))
    else:
        cx, cy = at(0.48, mv - 0.26 * e.mouth_curve)
        out.append(Shape((("M", m0x, m0y), ("Q", cx, cy, m1x, m1y)), stroke="ink", width=thin))
    return out
