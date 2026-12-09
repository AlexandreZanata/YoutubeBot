"""Scene graph: entity states -> an ordered list of positioned, renderer-neutral draw nodes.

Resolves the parent hierarchy, attachments (objects on a character's back or hands, including the
flight of an object while it is received or dropped), facing flips, ground shadows and draw order.
Output matrices map *body units* (y up, 1.0 = a standing character) to frame pixels.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from ..assets.registry import OBJECTS, DisplayList
from ..characters import stickman
from ..characters.skeleton import Figure, Proportions, solve
from ..styles import Style
from . import transforms as T
from .layout import FrameLayout
from .scene import AttachInfo, EntityState, SceneRuntime

MIRROR_FLOOR = 0.03
BEHIND_POINTS = ("back",)
# (along-the-back, away-from-the-back) offsets in body units: a pile that grows backward, not into the head
PILE = ((0.05, 0.0), (0.12, 0.035), (0.06, 0.085), (0.16, 0.09), (0.02, 0.135), (0.11, 0.14))


@dataclass
class RenderNode:
    kind: str                       # "character" | "object"
    entity_id: str
    matrix: T.Mat
    alpha: float
    sort_key: tuple
    display: DisplayList | None = None          # characters (per frame)
    asset: str | None = None                    # objects (cached by the renderer)
    params: dict = field(default_factory=dict)
    label: str | None = None
    seed_key: str = ""
    draw: float = 1.0
    shadow: tuple[float, float, float, float, float] | None = None  # cx, cy, rx, ry, alpha (px)
    behind: list["RenderNode"] = field(default_factory=list)
    front: list["RenderNode"] = field(default_factory=list)


def _lerp_mat(a: T.Mat, b: T.Mat, u: float) -> T.Mat:
    return tuple(x + (y - x) * u for x, y in zip(a, b))  # type: ignore[return-value]


def _mirror(facing: float) -> float:
    if abs(facing) < MIRROR_FLOOR:
        return MIRROR_FLOOR if facing >= 0 else -MIRROR_FLOOR
    return facing


class GraphBuilder:
    def __init__(self, runtime: SceneRuntime, layout: FrameLayout, style: Style):
        self.rt, self.layout, self.style = runtime, layout, style
        self.stroke_px = style.stroke.base * layout.stroke_scale
        self._root: dict[str, T.Mat] = {}

    # ---- matrices
    def top_matrix(self, st: EntityState, pos: tuple[float, float] | None = None) -> T.Mat:
        px, py = self.layout.stage_to_px(*(pos or st.pos))
        k = self.layout.unit * st.body_scale * st.scale
        return T.chain(T.translate(px, py), T.rotate(st.rotation), T.scale(k * _mirror(st.facing), -k))

    def entity_matrix(self, eid: str, states: dict[str, EntityState]) -> tuple[T.Mat, float]:
        if eid in self._root:
            return self._root[eid], self._alpha[eid]
        st = states[eid]
        parent_id = self.rt.rt[eid].spec.parent
        if parent_id and parent_id in states:
            pm, pa = self.entity_matrix(parent_id, states)
            m = T.chain(pm, T.translate(*st.pos), T.rotate(-st.rotation), T.scale(st.scale * _mirror(st.facing), st.scale))
            alpha = pa * st.opacity
        else:
            m, alpha = self.top_matrix(st), st.opacity
        self._root[eid], self._alpha[eid] = m, alpha
        return m, alpha

    # ---- characters
    def figure(self, st: EntityState) -> tuple[Figure, Proportions]:
        props = self.rt._props(self.rt.rt[st.id].spec.character)
        pose, hip_dx = stickman.compose_pose(st.stick, props)
        return solve(pose, props, hip_dx), props

    def anchored_matrix(self, info: AttachInfo, char_state: EntityState, fig: Figure, char_m: T.Mat,
                        obj_state: EntityState) -> T.Mat:
        ax, ay, rot = stickman.anchors(fig)[info.point]
        spec = self.rt.rt[obj_state.id].spec
        height = OBJECTS[spec.asset].height * float(obj_state.params.get("size", 1.0))
        extra_rot, ox, oy = 0.0, 0.0, 0.0
        if info.point == "back":
            i = info.order
            a = math.radians(rot)
            along, behind = (math.sin(a), math.cos(a)), (-math.cos(a), math.sin(a))
            up, away = PILE[i % len(PILE)]
            up += 0.05 * (i // len(PILE))
            ox = along[0] * up + behind[0] * away
            oy = along[1] * up + behind[1] * away
            extra_rot = (-1) ** i * 6.0 * (1 + i % 3)
        elif info.point in ("hands", "hand_r", "hand_l"):
            oy = -height * 0.5
            rot = 0.0
        return T.chain(char_m, T.translate(ax + ox, ay + oy), T.rotate(-(rot + extra_rot)),
                       T.scale(obj_state.scale, obj_state.scale))

    def free_object_matrix(self, st: EntityState, pos: tuple[float, float]) -> T.Mat:
        return self.top_matrix(st, pos)

    def build(self, t: float, abs_t: float | None = None) -> list[RenderNode]:
        states = self.rt.evaluate(t, self.layout, abs_t)
        return self.build_states(states, t, abs_t)

    def build_states(self, states: dict[str, EntityState], t: float, abs_t: float | None = None,
                     order: list[str] | None = None) -> list[RenderNode]:
        self._root, self._alpha = {}, {}
        nodes: list[RenderNode] = []
        attached: dict[str, list[tuple[EntityState, AttachInfo]]] = {}
        for st in states.values():
            if st.kind == "object" and st.attach is not None:
                attached.setdefault(st.attach.char, []).append((st, st.attach))

        shadow_alpha = self.style.shadow.opacity
        boil = self.style.texture.boil * self.layout.stroke_scale
        for eid in order or self.rt.order:
            st = states[eid]
            spec = self.rt.rt[eid].spec
            if st.kind == "group":
                continue
            m, alpha = self.entity_matrix(eid, states)
            if alpha <= 0.001:
                continue
            if st.kind == "character":
                nodes.append(self._character_node(st, spec, m, alpha, attached.get(eid, []), states, t, abs_t, boil,
                                                  shadow_alpha))
            elif st.attach is None:
                node = self._object_node(st, spec, m, alpha, shadow_alpha)
                nodes.append(node)
        nodes.sort(key=lambda n: n.sort_key)
        return nodes

    def _object_node(self, st: EntityState, spec, matrix: T.Mat, alpha: float, shadow_alpha: float) -> RenderNode:
        px, py = matrix[4], matrix[5]
        shadow = None
        obj = OBJECTS[spec.asset]
        if obj.height < 0.6 and st.draw >= 1.0 and not spec.parent:
            k = abs(matrix[0]) + abs(matrix[1])
            shadow = (px, py, 0.12 * k * max(1.0, st.scale), 0.018 * k, shadow_alpha * alpha)
        return RenderNode("object", spec.id, matrix, alpha, (spec.layer, py, spec.z), asset=spec.asset,
                          params=dict(st.params), label=spec.label, seed_key=spec.seed_key or spec.id, draw=st.draw,
                          shadow=shadow)

    def _character_node(self, st, spec, matrix, alpha, attached, states, t, abs_t, boil, shadow_alpha) -> RenderNode:
        fig, props = self.figure(st)
        ap = self.rt.characters[spec.character]["appearance"]
        stroke = (ap.get("stroke_width") or self.style.stroke.base) / self.style.stroke.base
        bucket = int((abs_t if abs_t is not None else t) * 8)
        wobble = (boil / (self.layout.unit * st.body_scale * st.scale)) if boil > 0 else 0.0
        display = stickman.build_display(
            fig, st.stick, stroke=stroke, hand_radius=self.style.character.hand_radius,
            far_alpha=self.style.stroke.far_limb_alpha, show_face=self.style.character.show_face,
            wobble=wobble, bucket=bucket, outfit=self.rt.characters[spec.character].get("outfit", "none"))
        k = abs(matrix[0]) + abs(matrix[1])
        feet = stickman.anchors(fig)["feet"][0]
        px, py = matrix[4] + matrix[0] * feet, matrix[5] + matrix[1] * feet
        shadow = (px, py, 0.21 * k, 0.034 * k, shadow_alpha * alpha)
        node = RenderNode("character", spec.id, matrix, alpha, (spec.layer, matrix[5], spec.z), display=display,
                          shadow=shadow)
        for obj_state, info in attached:
            obj_spec = self.rt.rt[obj_state.id].spec
            anchored_m = self.anchored_matrix(info, st, fig, matrix, obj_state)
            if info.mode == "anchored":
                m = anchored_m
            elif info.mode == "flying":
                start = self.free_object_matrix(obj_state, info.start)
                m = _lerp_mat(start, anchored_m, info.p)
            else:  # dropping: from where the object hung when released to its resting spot
                from_state = self._state_at(info.flight_start, st.id)
                from_m = self._matrix_at(info, obj_state, from_state, obj_spec)
                m = _lerp_mat(from_m, self.free_object_matrix(obj_state, info.end), info.p)
            child = RenderNode("object", obj_spec.id, m, alpha * obj_state.opacity,
                               (0, 0, obj_spec.z), asset=obj_spec.asset, params=dict(obj_state.params), label=obj_spec.label,
                               seed_key=obj_spec.seed_key or obj_spec.id, draw=obj_state.draw)
            (node.behind if info.point in BEHIND_POINTS else node.front).append(child)
        return node

    def _state_at(self, t0: float, char_id: str) -> tuple[EntityState, Figure, T.Mat]:
        states = self.rt.evaluate(t0, self.layout)
        st = states[char_id]
        fig, _ = self.figure(st)
        return st, fig, self.top_matrix(st)

    def _matrix_at(self, info: AttachInfo, obj_state: EntityState, from_state, obj_spec) -> T.Mat:
        st, fig, m = from_state
        held = AttachInfo("anchored", info.char, info.point, 1.0, info.since, None, None, info.weight, order=info.order)
        return self.anchored_matrix(held, st, fig, m, obj_state)
