"""Action semantics: compile-time folding and run-time evaluation of a scene.

``fold_scene`` walks a scene's actions in time order and makes every one explicit (``from``/``to``
values), which also yields the entities' final state so the next scene can continue from it.
``SceneRuntime`` turns the explicit actions into per-property channels and answers
"what is the state of every entity at absolute time t?" as a pure function: no frame depends on any
other frame, which is what makes previews, parallel chunks and resume possible.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

from ..animations import easing, locomotion
from ..assets.registry import OBJECTS, stable_hash
from ..contracts.animation import PARAM_QUANT_STEPS
from ..characters.expressions import blend
from ..characters.skeleton import Proportions
from ..characters.stickman import StickmanState
from .keyframes import Channel, Segment
from .layout import FrameLayout
from .timeline import CompiledAction, CompiledEntity, CompiledScene

TURN_TIME = 0.22
SIGN = {"left": -1.0, "right": 1.0}


# --------------------------------------------------------------------------- compile-time fold

def default_init(position=None) -> dict:
    return {"position": list(position) if position is not None else [0.0, 0.0], "rotation": 0.0, "scale": 1.0,
            "opacity": 1.0, "facing": 1.0, "emotion": "neutral", "sit": 0.0, "sit_style": "ground",
            "sit_on": None, "attached": None, "draw": 1.0, "params": {}}


def fold_scene(entities: list[CompiledEntity], raw: list[CompiledAction]) -> tuple[list[CompiledAction], dict]:
    """Resolve actions in time order into explicit ``from``/``to`` form; return them plus final states."""
    by_id = {e.id: e for e in entities}
    cur = {e.id: {k: (list(v) if isinstance(v, list) else (dict(v) if isinstance(v, dict) else v))
                  for k, v in e.init.items()} for e in entities}
    for e in entities:
        cur[e.id]["params"] = dict(e.init.get("params", e.params))

    # An entity with an `appear` (or `draw_on`) starts hidden (undrawn) until that action runs.
    for a in raw:
        if a.type == "appear" and cur[a.target]["opacity"] == 1.0:
            cur[a.target]["opacity"] = 0.0
            by_id[a.target].init["opacity"] = 0.0
        if a.type == "draw_on":
            cur[a.target]["draw"] = 0.0
            by_id[a.target].init["draw"] = 0.0

    out: list[CompiledAction] = []
    for a in sorted(raw, key=lambda x: (x.t0, x.t1)):
        c, p, t = cur[a.target], a.params, a.type
        ca = lambda params, t1=a.t1, ease=a.ease: out.append(CompiledAction(a.target, t, a.t0, t1, ease, params))
        if t in ("walk", "run", "step"):
            frm, to = list(c["position"]), [float(p["to"][0]), float(p["to"][1])]
            f_to = (1.0 if to[0] > frm[0] else -1.0) if abs(to[0] - frm[0]) > 0.01 else c["facing"]
            ca({"from": frm, "to": to, "gait": t, "facing_from": c["facing"], "facing_to": f_to})
            c["position"], c["facing"] = to, f_to
        elif t == "turn":
            f_to = SIGN[p["value"]]
            ca({"facing_from": c["facing"], "facing_to": f_to})
            c["facing"] = f_to
        elif t == "hesitate":
            frm = list(c["position"])
            amount = 0.12 * float(p.get("intensity", 1.0)) * (1.0 if c["facing"] >= 0 else -1.0)
            forward = [frm[0] + amount, frm[1]]
            middle = a.t0 + (a.t1 - a.t0) * 0.5
            out.append(CompiledAction(a.target, "keyframes", a.t0, middle, "ease_in_out",
                                      {"property": "position", "keys": [
                                          {"t": a.t0, "v": frm, "ease": "linear"},
                                          {"t": middle, "v": forward, "ease": "ease_in_out"}]}))
            out.append(CompiledAction(a.target, "keyframes", middle, a.t1, "ease_in_out",
                                      {"property": "position", "keys": [
                                          {"t": middle, "v": forward, "ease": "ease_in_out"},
                                          {"t": a.t1, "v": frm, "ease": "linear"}]}))
            out.append(CompiledAction(a.target, "look_down", a.t0, a.t1, "ease_in_out",
                                      {"kind": "down", "hold": False, "intensity": 0.7}))
        elif t == "sit":
            on = p.get("on")
            seat = list(cur[on]["position"]) if on else None
            style = "chair" if on else "ground"
            ca({"from": c["sit"], "to": 1.0, "style": style, "on": on, "seat": seat})
            c.update(sit=1.0, sit_style=style, sit_on=on)
        elif t == "stand":
            ca({"from": c["sit"], "to": 0.0, "style": c["sit_style"], "on": c["sit_on"],
                "seat": list(cur[c["sit_on"]]["position"]) if c["sit_on"] else None})
            c["sit"] = 0.0
        elif t == "emotion":
            ca({"from": c["emotion"], "to": p["value"]})
            c["emotion"] = p["value"]
        elif t in ("look_down", "look_up", "look_forward"):
            ca({"kind": t.split("_", 1)[1], "hold": bool(p.get("hold")), "intensity": float(p.get("intensity") or 1.0)})
        elif t == "point":
            ca({"at": p["at"], "hold": bool(p.get("hold"))})
        elif t in ("inspect", "operate", "present"):
            ca({"kind": t, "at": p.get("at"), "hold": bool(p.get("hold"))})
        elif t == "wave":
            ca({})
        elif t in ("receive", "carry"):
            obj = cur[p["object"]]
            point = p.get("point") or ("back" if t == "receive" else "hands")
            ca({"object": p["object"], "char": a.target, "point": point, "from": list(obj["position"]),
                "weight": by_id[p["object"]].weight})
            obj["attached"] = {"to": a.target, "point": point}
        elif t == "put_down":
            obj = cur[p["object"]]
            f = c["facing"] if c["facing"] != 0 else 1.0
            to = list(p["to"]) if p.get("to") else [c["position"][0] + 0.07 * (1 if f > 0 else -1), c["position"][1]]
            point = (obj["attached"] or {}).get("point", "back")
            ca({"object": p["object"], "char": a.target, "point": point, "to": to,
                "weight": by_id[p["object"]].weight})
            obj["attached"], obj["position"] = None, to
        elif t == "move":
            to = [float(p["to"][0]), float(p["to"][1])]
            ca({"from": list(c["position"]), "to": to})
            c["position"] = to
        elif t in ("rotate", "scale", "fade"):
            key = {"rotate": "rotation", "scale": "scale", "fade": "opacity"}[t]
            ca({"from": c[key], "to": float(p["value"])})
            c[key] = float(p["value"])
        elif t == "param":
            name = p["name"]
            ca({"name": name, "from": float(c["params"][name]), "to": float(p["value"])})
            c["params"][name] = float(p["value"])
        elif t == "appear":
            ca({"from": 0.0, "to": 1.0})
            c["opacity"] = 1.0
        elif t == "disappear":
            ca({"from": c["opacity"], "to": 0.0})
            c["opacity"] = 0.0
        elif t == "draw_on":
            ca({"from": 0.0, "to": 1.0})
            c["draw"] = 1.0
        elif t == "keyframes":
            prop = p["property"]
            keys = [{"t": a.t0 + float(k["t"]), "v": k["v"], "ease": k.get("ease", "linear")} for k in p["keys"]]
            state_key = {"position": "position", "rotation": "rotation", "scale": "scale", "opacity": "opacity"}[prop]
            ca({"property": prop, "keys": keys}, t1=keys[-1]["t"])
            c[state_key] = list(keys[-1]["v"]) if prop == "position" else float(keys[-1]["v"])
        # `idle` carries no state: characters always breathe
    return out, cur


# --------------------------------------------------------------------------- run-time state

@dataclass
class AttachInfo:
    mode: str            # "anchored" | "flying" | "dropping"
    char: str
    point: str
    p: float             # eased flight progress
    since: float         # time the object became anchored / started dropping
    start: tuple[float, float] | None
    end: tuple[float, float] | None
    weight: float
    flight_start: float = 0.0
    order: int = 0


@dataclass
class EntityState:
    id: str
    kind: str
    pos: tuple[float, float]
    rotation: float
    scale: float
    opacity: float
    facing: float
    layer: int
    z: float
    draw: float
    stick: StickmanState | None = None
    attach: AttachInfo | None = None
    body_scale: float = 1.0
    seat_dx: float | None = None
    params: dict = field(default_factory=dict)


def blend_entity_states(a: EntityState, b: EntityState, u: float) -> EntityState:
    """Blend persistent entity state across a scene boundary without drawing it twice."""
    u = max(0.0, min(1.0, u))
    lerp = lambda x, y: x + (y - x) * u
    params = {}
    for name in set(a.params) | set(b.params):
        if name in a.params and name in b.params and isinstance(a.params[name], (int, float)) and isinstance(b.params[name], (int, float)):
            params[name] = lerp(float(a.params[name]), float(b.params[name]))
        else:
            params[name] = b.params.get(name, a.params.get(name))
    stick = replace(
        a.stick,
        t=lerp(a.stick.t, b.stick.t),
        gait_phase=lerp(a.stick.gait_phase, b.stick.gait_phase),
        gait_amount=lerp(a.stick.gait_amount, b.stick.gait_amount),
        step_scale=lerp(a.stick.step_scale, b.stick.step_scale),
        sit=lerp(a.stick.sit, b.stick.sit),
        load=lerp(a.stick.load, b.stick.load),
        impact=lerp(a.stick.impact, b.stick.impact),
        look_down=lerp(a.stick.look_down, b.stick.look_down),
        look_up=lerp(a.stick.look_up, b.stick.look_up),
        point=lerp(a.stick.point, b.stick.point),
        point_dir=lerp(a.stick.point_dir, b.stick.point_dir),
        inspect=lerp(a.stick.inspect, b.stick.inspect),
        inspect_dir=lerp(a.stick.inspect_dir, b.stick.inspect_dir),
        operate=lerp(a.stick.operate, b.stick.operate),
        operate_phase=lerp(a.stick.operate_phase, b.stick.operate_phase),
        present=lerp(a.stick.present, b.stick.present),
        present_dir=lerp(a.stick.present_dir, b.stick.present_dir),
        wave=lerp(a.stick.wave, b.stick.wave),
        wave_phase=lerp(a.stick.wave_phase, b.stick.wave_phase),
        expression=a.stick.expression.mix(b.stick.expression, u),
        carry={name: lerp(a.stick.carry.get(name, 0.0), b.stick.carry.get(name, 0.0))
               for name in set(a.stick.carry) | set(b.stick.carry)},
    ) if a.stick is not None and b.stick is not None else (b.stick if u >= 0.5 else a.stick)
    if a.stick is not None and b.stick is not None:
        stick.gait = b.stick.gait if u >= 0.5 else a.stick.gait
        stick.sit_style = b.stick.sit_style if u >= 0.5 else a.stick.sit_style
    return EntityState(
        id=b.id,
        kind=b.kind,
        pos=(lerp(a.pos[0], b.pos[0]), lerp(a.pos[1], b.pos[1])),
        rotation=lerp(a.rotation, b.rotation),
        scale=lerp(a.scale, b.scale),
        opacity=lerp(a.opacity, b.opacity),
        facing=lerp(a.facing, b.facing),
        layer=b.layer,
        z=lerp(a.z, b.z),
        draw=lerp(a.draw, b.draw),
        stick=stick,
        attach=b.attach if u >= 0.5 else a.attach,
        body_scale=lerp(a.body_scale, b.body_scale),
        seat_dx=(lerp(a.seat_dx, b.seat_dx) if a.seat_dx is not None and b.seat_dx is not None
                 else (b.seat_dx if u >= 0.5 else a.seat_dx)),
        params=params,
    )


class EntityRuntime:
    def __init__(self, spec: CompiledEntity):
        self.spec = spec
        init = spec.init
        self.init = init
        self.pos, self.rot, self.scale = Channel(), Channel(), Channel()
        self.opacity, self.draw, self.facing, self.sit = Channel(), Channel(), Channel(), Channel()
        self.emotion: list[Segment] = []
        self.head: list[Segment] = []
        self.arm: list[Segment] = []
        self.attach = Channel()
        declared_params = OBJECTS[spec.asset].params if spec.kind == "object" and spec.asset in OBJECTS else {}
        self.params = {name: Channel() for name, param in declared_params.items()
                       if param.kind in ("float", "int") or param.accept_bool}
        self._pos: list[Segment] = []
        self._rot: list[Segment] = []
        self._scale: list[Segment] = []
        self._opacity: list[Segment] = []
        self._draw: list[Segment] = []
        self._facing: list[Segment] = []
        self._sit: list[Segment] = []
        self._attach: list[Segment] = []
        self._params: dict[str, list[Segment]] = {name: [] for name in self.params}

    def finish(self) -> None:
        self.pos, self.rot, self.scale = Channel(self._pos), Channel(self._rot), Channel(self._scale)
        self.opacity, self.draw = Channel(self._opacity), Channel(self._draw)
        self.facing, self.sit = Channel(self._facing), Channel(self._sit)
        self.attach = Channel(self._attach)
        self.params = {name: Channel(segments) for name, segments in self._params.items()}
        self.emotion.sort(key=lambda s: s.t0)
        self.head.sort(key=lambda s: s.t0)
        self.arm.sort(key=lambda s: s.t0)


def _gesture_value(segs: list[Segment], t: float, kinds: tuple[str, ...]) -> float:
    """Envelope value of the latest gesture of ``kinds`` that has started; honours `hold` and look_forward."""
    latest: Segment | None = None
    for s in segs:
        if s.t0 > t:
            break
        if s.meta["kind"] in kinds:
            latest = s
    if latest is None:
        return 0.0
    dur = max(latest.t1 - latest.t0, 1e-6)
    intensity = latest.meta.get("intensity", 1.0)
    attack = min(0.35, 0.3 * dur) / dur
    if latest.meta.get("hold"):
        if t < latest.t1:
            return intensity * easing.envelope((t - latest.t0) / dur, attack, 0.0)
        for s in segs:   # a later look_forward releases the held pose
            if s.meta["kind"] == "forward" and s.t0 >= latest.t1 - 1e-6 and t >= s.t0:
                return intensity * (1.0 - easing.smoothstep(easing.clamp01((t - s.t0) / max(s.t1 - s.t0, 1e-6))))
        return intensity
    if t >= latest.t1:
        return 0.0
    return intensity * easing.envelope((t - latest.t0) / dur, attack, min(0.35, 0.3 * dur) / dur)


class SceneRuntime:
    """Pure-function evaluator of one compiled scene."""

    def __init__(self, scene: CompiledScene, characters: dict):
        self.scene = scene
        self.characters = characters
        self.rt: dict[str, EntityRuntime] = {e.id: EntityRuntime(e) for e in scene.entities}
        self.order = [e.id for e in scene.entities]
        for a in scene.actions:
            self._ingest(a)
        for r in self.rt.values():
            r.finish()
        self._objects = [r for r in self.rt.values() if r.spec.kind == "object"]
        self._props_cache: dict[str, Proportions] = {}

    # ---- channel construction
    def _ingest(self, a: CompiledAction) -> None:
        r = self.rt[a.target]
        p, t = a.params, a.type
        if t in ("walk", "run", "step", "move"):
            r._pos.append(Segment(a.t0, a.t1, tuple(p["from"]), tuple(p["to"]), a.ease, {"gait": p.get("gait")}))
            if t != "move" and p["facing_from"] != p["facing_to"]:
                r._facing.append(Segment(a.t0, a.t0 + TURN_TIME, p["facing_from"], p["facing_to"], "ease_in_out"))
        elif t == "turn":
            if p["facing_from"] != p["facing_to"]:
                r._facing.append(Segment(a.t0, a.t1, p["facing_from"], p["facing_to"], "ease_in_out"))
        elif t in ("sit", "stand"):
            r._sit.append(Segment(a.t0, a.t1, p["from"], p["to"], a.ease,
                                  {"style": p["style"], "on": p["on"], "seat": p["seat"]}))
        elif t == "emotion":
            r.emotion.append(Segment(a.t0, a.t1, p["from"], p["to"], a.ease))
        elif t in ("look_down", "look_up", "look_forward"):
            r.head.append(Segment(a.t0, a.t1, 0.0, 1.0, a.ease, {"kind": p["kind"], "hold": p["hold"], "intensity": p["intensity"]}))
        elif t in ("point", "inspect", "operate", "present", "wave"):
            r.arm.append(Segment(a.t0, a.t1, 0.0, 1.0, a.ease, {"kind": t, "at": p.get("at"), "hold": p.get("hold", False), "intensity": 1.0}))
        elif t in ("receive", "carry", "put_down"):
            obj = self.rt[p["object"]]
            if t == "put_down":
                obj._attach.append(Segment(a.t0, a.t1, 0.0, 1.0, a.ease, {"kind": t, "char": p["char"], "point": p["point"],
                                                                          "to": p["to"], "weight": p["weight"]}))
                obj._pos.append(Segment(a.t0, a.t1, tuple(p["to"]), tuple(p["to"]), "linear"))
            else:
                obj._attach.append(Segment(a.t0, a.t1, 0.0, 1.0, a.ease, {"kind": t, "char": p["char"], "point": p["point"],
                                                                          "from": p["from"], "weight": p["weight"]}))
        elif t in ("rotate", "scale", "fade", "appear", "disappear", "draw_on"):
            target = {"rotate": r._rot, "scale": r._scale, "fade": r._opacity, "appear": r._opacity,
                      "disappear": r._opacity, "draw_on": r._draw}[t]
            target.append(Segment(a.t0, a.t1, p["from"], p["to"], a.ease))
        elif t == "param":
            r._params[p["name"]].append(Segment(a.t0, a.t1, p["from"], p["to"], a.ease,
                                                {"steps": PARAM_QUANT_STEPS}))
        elif t == "keyframes":
            target = {"position": r._pos, "rotation": r._rot, "scale": r._scale, "opacity": r._opacity}[p["property"]]
            keys = p["keys"]
            # hold the value before the first key by starting from the prior state: first key at t0 is `v0`
            for k0, k1 in zip(keys, keys[1:]):
                v0 = tuple(k0["v"]) if isinstance(k0["v"], (list, tuple)) else k0["v"]
                v1 = tuple(k1["v"]) if isinstance(k1["v"], (list, tuple)) else k1["v"]
                target.append(Segment(k0["t"], k1["t"], v0, v1, k0["ease"]))

    # ---- queries
    def position_of(self, entity_id: str, t: float) -> tuple[float, float] | None:
        r = self.rt.get(entity_id)
        if r is None:
            return None
        return tuple(r.pos.sample(t, tuple(r.init["position"])))

    def _props(self, character_id: str) -> Proportions:
        if character_id not in self._props_cache:
            ap = self.characters[character_id]["appearance"]
            self._props_cache[character_id] = Proportions().scaled(ap.get("limb_length", 1.0), ap.get("head_scale", 1.0))
        return self._props_cache[character_id]

    def _attach_info(self, r: EntityRuntime, t: float) -> AttachInfo | None:
        seg = r.attach.active(t)
        if seg is None:
            init = r.init.get("attached")
            if not init:
                return None
            return AttachInfo("anchored", init["to"], init["point"], 1.0, -1e9, None, None, r.spec.weight)
        m = seg.meta
        if m["kind"] == "put_down":
            if t >= seg.t1:
                return None
            return AttachInfo("dropping", m["char"], m["point"], easing.apply(seg.ease, seg.progress(t)), seg.t0,
                              None, tuple(m["to"]), m["weight"], flight_start=seg.t0)
        if t < seg.t1:
            return AttachInfo("flying", m["char"], m["point"], easing.apply(seg.ease, seg.progress(t)), seg.t1,
                              tuple(m["from"]), None, m["weight"], flight_start=seg.t0)
        return AttachInfo("anchored", m["char"], m["point"], 1.0, seg.t1, None, None, m["weight"])

    def _param_value(self, r: EntityRuntime, name: str, t: float) -> float:
        channel = r.params[name]
        value = float(channel.sample(t, float(r.init["params"][name])))
        segment = channel.active(t)
        if segment is not None and segment.meta.get("steps"):
            steps = int(segment.meta["steps"])
            progress = easing.apply(segment.ease, segment.progress(t))
            quantized = 1.0 if progress >= 1.0 else math.floor(progress * steps) / steps
            value = float(segment.v0) + (float(segment.v1) - float(segment.v0)) * quantized
        return value

    def evaluate(self, t: float, layout: FrameLayout, abs_t: float | None = None) -> dict[str, EntityState]:
        abs_t = t if abs_t is None else abs_t
        states: dict[str, EntityState] = {}
        attach: dict[str, AttachInfo] = {}
        for r in self._objects:
            info = self._attach_info(r, t)
            if info:
                attach[r.spec.id] = info
        stacks: dict[tuple[str, str], list[tuple[float, str]]] = {}
        for oid, info in attach.items():
            if info.mode == "anchored":
                stacks.setdefault((info.char, info.point), []).append((info.since, oid))
        for items in stacks.values():
            for order, (_, oid) in enumerate(sorted(items)):
                attach[oid].order = order

        for eid in self.order:
            r = self.rt[eid]
            spec, init = r.spec, r.init
            pos = tuple(r.pos.sample(t, tuple(init["position"])))
            facing = float(r.facing.sample(t, init["facing"]))
            params_values = dict(init.get("params", {}))
            params_values.update({name: self._param_value(r, name, t) for name in r.params})
            st = EntityState(
                id=eid, kind=spec.kind, pos=pos, rotation=float(r.rot.sample(t, init["rotation"])),
                scale=float(r.scale.sample(t, init["scale"])), opacity=float(r.opacity.sample(t, init["opacity"])),
                facing=facing, layer=spec.layer, z=spec.z, draw=float(r.draw.sample(t, init["draw"])),
                attach=attach.get(eid), params=params_values)
            if spec.kind == "character":
                self._character(st, r, t, abs_t, layout, attach)
            states[eid] = st
        return states

    def _character(self, st: EntityState, r: EntityRuntime, t: float, abs_t: float, layout: FrameLayout,
                   attach: dict[str, AttachInfo]) -> None:
        spec, init = r.spec, r.init
        ap = self.characters[spec.character]["appearance"]
        body_scale = ap.get("body_scale", 1.0)
        st.body_scale = body_scale
        props = self._props(spec.character)
        s = StickmanState(t=abs_t, seed=(stable_hash(spec.id) % 6283) / 1000.0)
        bx, by = layout.body_per_stage(body_scale * st.scale)
        sign = 1.0 if st.facing >= 0 else -1.0

        seg = r.pos.active(t)
        if seg is not None and seg.meta.get("gait") and t < seg.t1:
            name = seg.meta["gait"]
            dist = math.hypot((seg.v1[0] - seg.v0[0]) * bx, (seg.v1[1] - seg.v0[1]) * by)
            dur = max(seg.t1 - seg.t0, 1e-6)
            g = locomotion.GAITS[name]
            v_avg = dist / dur
            step_scale = max(0.45, min(1.25, v_avg / g.reference_speed))
            p = seg.progress(t)
            d = 0.02
            e0, e1 = easing.apply(seg.ease, p - d), easing.apply(seg.ease, p + d)
            speed = dist * (e1 - e0) / ((min(1.0, p + d) - max(0.0, p - d)) * dur)
            traveled = dist * easing.apply(seg.ease, p)
            s.gait = name
            s.gait_phase = traveled / locomotion.stride_length(name, props, step_scale)
            s.gait_amount = easing.smoothstep(easing.clamp01(speed / (0.6 * max(v_avg, 1e-6))))
            s.step_scale = step_scale

        sit_seg = r.sit.active(t)
        if sit_seg is not None:
            s.sit = float(sit_seg.value(t))
            s.sit_style = sit_seg.meta["style"]
            seat = sit_seg.meta.get("seat")
            if seat is not None:
                s.seat_dx = ((seat[0] - st.pos[0]) * bx) * sign
        else:
            s.sit, s.sit_style = init["sit"], init["sit_style"]
            if init.get("sit_on") and init["sit_on"] in self.rt:
                seat_pos = self.rt[init["sit_on"]].init["position"]
                s.seat_dx = ((seat_pos[0] - st.pos[0]) * bx) * sign

        if r.emotion:
            seg_e = None
            for seg in r.emotion:
                if seg.t0 <= t:
                    seg_e = seg
            if seg_e is None:
                s.expression = blend(init["emotion"], init["emotion"], 0.0)
            else:
                s.expression = blend(seg_e.v0, seg_e.v1, easing.apply(seg_e.ease, seg_e.progress(t)))
        else:
            s.expression = blend(init["emotion"], init["emotion"], 0.0)

        s.look_down = _gesture_value(r.head, t, ("down",))
        s.look_up = _gesture_value(r.head, t, ("up",))
        s.point = _gesture_value([g for g in r.arm if g.meta["kind"] == "point"], t, ("point",))
        s.inspect = _gesture_value([g for g in r.arm if g.meta["kind"] == "inspect"], t, ("inspect",))
        s.operate = _gesture_value([g for g in r.arm if g.meta["kind"] == "operate"], t, ("operate",))
        s.present = _gesture_value([g for g in r.arm if g.meta["kind"] == "present"], t, ("present",))
        s.wave = _gesture_value([g for g in r.arm if g.meta["kind"] == "wave"], t, ("wave",))
        if s.point > 0.0:
            for g in r.arm:
                if g.meta["kind"] == "point" and g.t0 <= t:
                    s.point_dir = self._point_direction(g.meta["at"], st, t, bx, by, sign)
        if s.inspect > 0.0:
            for g in r.arm:
                if g.meta["kind"] == "inspect" and g.t0 <= t:
                    s.inspect_dir = self._point_direction(g.meta["at"], st, t, bx, by, sign)
        if s.present > 0.0:
            for g in r.arm:
                if g.meta["kind"] == "present" and g.t0 <= t:
                    s.present_dir = self._point_direction(g.meta["at"], st, t, bx, by, sign)
        if s.operate > 0.0:
            for g in r.arm:
                if g.meta["kind"] == "operate" and g.t0 <= t:
                    s.operate_phase = t - g.t0
            for g in r.arm:
                if g.meta["kind"] == "wave" and g.t0 <= t:
                    s.wave_phase = t - g.t0

        load = 0.0
        impact = 0.0
        for oid, info in attach.items():
            if info.char != spec.id:
                continue
            w = info.weight if info.point in ("back", "head") else 0.5 * info.weight
            if info.mode == "anchored":
                load += w * easing.smoothstep(easing.clamp01((t - info.since) / 0.7))
                if info.point in ("hands", "hand_r", "hand_l"):
                    ramp = 1.0 if info.since < -1e8 else easing.smoothstep(easing.clamp01((t - info.since) / 0.4))
                    s.carry[info.point] = max(s.carry.get(info.point, 0.0), ramp)
                tau = t - info.since
                if info.since > -1e8 and 0.0 <= tau < 1.2:
                    impact += easing.damped_oscillation(tau) * info.weight * 7.0
            elif info.mode == "flying":
                if info.point in ("hands", "hand_r", "hand_l"):
                    s.carry[info.point] = max(s.carry.get(info.point, 0.0), info.p)
            elif info.mode == "dropping":
                load += w * (1.0 - easing.smoothstep(info.p))
                if info.point in ("hands", "hand_r", "hand_l"):
                    s.carry[info.point] = max(s.carry.get(info.point, 0.0), 1.0 - info.p)
        s.load, s.impact = load, impact
        st.stick = s

    def _point_direction(self, at, st: EntityState, t: float, bx: float, by: float, sign: float) -> float:
        if isinstance(at, str):
            target = self.position_of(at, t) or st.pos
        else:
            target = tuple(at)
        vx = (target[0] - st.pos[0]) * bx * sign
        vy = -(target[1] - st.pos[1]) * by - 0.78
        return max(-20.0, min(170.0, math.degrees(math.atan2(vx, -vy))))
