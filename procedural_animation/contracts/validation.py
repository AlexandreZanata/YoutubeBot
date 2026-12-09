"""Storyboard validation: structure, references, time ranges, conflicts and limits.

Everything that can be checked without rendering is checked here, before a single frame is drawn.
The report lists *all* problems with JSON paths so an AI director can repair its output in one
round trip. Timing semantics (``resolve_*``) are shared with the compiler so both always agree.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from .. import SCHEMA_VERSION, styles
from ..animations.easing import EASINGS
from ..assets.registry import ENVIRONMENTS, OBJECTS, check_params
from ..core.timeline import SegmentIndex, number_segments
from ..library.composer import CompositionError, SACRED_LOOKS, resolve_composition
from .animation import ACTIONS, ALL_FIELDS, COMMON_FIELDS, EMOTIONS, KEYFRAME_PROPERTIES
from .storyboard import Action, CameraMove, Scene, Storyboard, TimeRef

MAX_TOTAL_ACTIONS = 60000
MAX_TOTAL_ENTITIES = 30000
GAP_TOLERANCE = 1.5      # seconds of silence/overlap between scenes that the compiler snaps shut
EDGE_TOLERANCE = 0.25    # an action may overrun its scene by this much
MIN_SCENE = 0.4
MAX_SCENE = 900.0
OVERLAP = 0.03


@dataclass
class Issue:
    path: str
    code: str
    message: str
    level: str = "error"

    def __str__(self) -> str:
        return f"[{self.level}] {self.path}: {self.message} ({self.code})"


@dataclass
class ValidationReport:
    issues: list[Issue] = field(default_factory=list)

    @property
    def errors(self) -> list[Issue]:
        return [i for i in self.issues if i.level == "error"]

    @property
    def warnings(self) -> list[Issue]:
        return [i for i in self.issues if i.level == "warning"]

    @property
    def ok(self) -> bool:
        return not self.errors

    def error(self, path: str, code: str, message: str) -> None:
        self.issues.append(Issue(path, code, message, "error"))

    def warn(self, path: str, code: str, message: str) -> None:
        self.issues.append(Issue(path, code, message, "warning"))

    def format(self) -> str:
        return "\n".join(str(i) for i in self.issues) or "ok"

    def to_dicts(self) -> list[dict]:
        return [i.__dict__.copy() for i in self.issues]


class StoryboardError(ValueError):
    def __init__(self, report: ValidationReport):
        self.report = report
        super().__init__("invalid storyboard:\n" + report.format())


def _path(loc) -> str:
    out = ""
    for part in loc:
        out += f"[{part}]" if isinstance(part, int) else (f".{part}" if out else str(part))
    return out or "$"


# --------------------------------------------------------------------------- timing (shared)

def resolve_ref(ref: TimeRef, segments: SegmentIndex) -> float | None:
    if ref.segment not in segments:
        return None
    seg = segments.get(ref.segment)
    return (seg.end if ref.edge == "end" else seg.start) + ref.offset


def scene_span(scene: Scene, segments: SegmentIndex) -> tuple[float | None, float | None, str | None]:
    """Raw (unsnapped) absolute scene span, or ``(None, None, reason)``."""
    if scene.narration is not None:
        missing = [s for s in scene.narration.segments if s not in segments]
        if missing:
            return None, None, f"unknown narration segment(s): {', '.join(missing)}"
        spans = [segments.get(s) for s in scene.narration.segments]
        return min(s.start for s in spans), max(s.end for s in spans), None
    values = []
    for name, v in (("start", scene.start), ("end", scene.end)):
        if v is None:
            return None, None, f"scene needs `narration` or both `start` and `end` (missing {name})"
        if isinstance(v, TimeRef):
            r = resolve_ref(v, segments)
            if r is None:
                return None, None, f"unknown segment {v.segment!r} in `{name}`"
            values.append(r)
        else:
            values.append(float(v))
    return values[0], values[1], None


def plan_scene_times(spans: list[tuple[float, float]], target_duration: float | None,
                     report: ValidationReport | None = None) -> list[tuple[float, float]]:
    """Make scenes contiguous over ``[0, duration]``: snap small gaps/overlaps, stretch the ends."""
    rep = report or ValidationReport()
    times = [list(s) for s in spans]
    if times[0][0] > 0.0:
        rep.warn("scenes[0].start", "snapped_start", f"first scene starts at {times[0][0]:.2f}s; stretched back to 0")
        times[0][0] = 0.0
    for i in range(len(times) - 1):
        gap = times[i + 1][0] - times[i][1]
        if abs(gap) > GAP_TOLERANCE:
            rep.error(f"scenes[{i + 1}].start", "scene_gap" if gap > 0 else "scene_overlap",
                      f"scene {i + 1} starts {abs(gap):.2f}s {'after' if gap > 0 else 'before'} scene {i} ends "
                      f"(tolerance {GAP_TOLERANCE}s)")
        times[i][1] = times[i + 1][0]
    if target_duration is not None:
        if abs(times[-1][1] - target_duration) > max(3.0, 0.1 * target_duration):
            rep.warn(f"scenes[{len(times) - 1}].end", "duration_mismatch",
                     f"last scene ends at {times[-1][1]:.2f}s but the narration lasts {target_duration:.2f}s; adjusted")
        times[-1][1] = target_duration
    return [(a, b) for a, b in times]


def resolve_action_times(action: Action | CameraMove, t0: float, t1: float, segments: SegmentIndex,
                         default_duration: float) -> tuple[float | None, float | None, str | None]:
    """Absolute action span. Numbers are relative to the scene start; segment refs are absolute."""
    def one(v) -> float | None:
        if isinstance(v, TimeRef):
            return resolve_ref(v, segments)
        return t0 + float(v)

    start = one(action.start)
    if start is None:
        return None, None, f"unknown segment {action.start.segment!r} in `start`"
    if action.duration is not None and action.end is not None:
        return None, None, "give `duration` or `end`, not both"
    if action.end is not None:
        end = one(action.end)
        if end is None:
            return None, None, f"unknown segment {action.end.segment!r} in `end`"
    else:
        end = start + (action.duration if action.duration is not None else default_duration)
    if end <= start:
        return None, None, "action ends before it starts"
    return start, end, None


# --------------------------------------------------------------------------- validation

def validate_storyboard(data: dict | Storyboard, *, segments: list[dict] | None = None,
                        audio_duration: float | None = None) -> tuple[Storyboard | None, ValidationReport]:
    report = ValidationReport()
    if isinstance(data, Storyboard):
        board = data
    else:
        if isinstance(data, dict) and data.get("schema_version", SCHEMA_VERSION) != SCHEMA_VERSION:
            report.error("schema_version", "schema_version",
                         f"unsupported schema_version {data.get('schema_version')!r}; this engine reads {SCHEMA_VERSION}")
            return None, report
        try:
            board = Storyboard.model_validate(data)
        except ValidationError as exc:
            for e in exc.errors():
                report.error(_path(e["loc"]), e["type"], e["msg"])
            return None, report

    seg_list = segments if segments is not None else (
        [s.model_dump() for s in board.narration.segments] if board.narration else [])
    index = SegmentIndex(number_segments(seg_list) if segments is not None and any("id" not in s for s in seg_list)
                         else seg_list)
    _semantic(board, index, audio_duration, report)
    return (board if report.ok else None), report


def load_storyboard(source: Any, *, segments: list[dict] | None = None,
                    audio_duration: float | None = None) -> Storyboard:
    """Load from a dict, a JSON string or a path; raise :class:`StoryboardError` on any problem."""
    if isinstance(source, (str, Path)):
        text = str(source)
        raw = Path(source).read_text(encoding="utf-8") if not text.lstrip().startswith("{") else text
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            rep = ValidationReport()
            rep.error("$", "json", f"not valid JSON: {exc}")
            raise StoryboardError(rep) from exc
    else:
        data = source
    board, report = validate_storyboard(data, segments=segments, audio_duration=audio_duration)
    if board is None:
        raise StoryboardError(report)
    return board


def _semantic(board: Storyboard, segs: SegmentIndex, audio: float | None, rep: ValidationReport) -> None:
    try:
        styles.load_compiled(board.style, board.meta)
    except KeyError as exc:
        rep.error("style", "unknown_style", str(exc.args[0]))
    except Exception as exc:  # a broken style file is a configuration error, not a storyboard one
        rep.error("style", "bad_style", str(exc))

    seen_scene: set[str] = set()
    spans: list[tuple[float, float]] = []
    timing_errors = False
    for i, scene in enumerate(board.scenes):
        if scene.id in seen_scene:
            rep.error(f"scenes[{i}].id", "duplicate_id", f"duplicate scene id {scene.id!r}")
        seen_scene.add(scene.id)
        if scene.composition is not None:
            _composition(board, scene, i, rep)
        if scene.narration is not None and (scene.start is not None or scene.end is not None):
            rep.error(f"scenes[{i}]", "ambiguous_time", "use `narration` or `start`/`end`, not both")
        a, b, why = scene_span(scene, segs)
        if why:
            rep.error(f"scenes[{i}]", "scene_time", why)
            timing_errors = True
            a, b = (spans[-1][1] if spans else 0.0), (spans[-1][1] if spans else 0.0) + 1.0
        if b - a < MIN_SCENE or b - a > MAX_SCENE:
            rep.error(f"scenes[{i}]", "scene_length", f"scene lasts {b - a:.2f}s; allowed {MIN_SCENE}-{MAX_SCENE}s")
            timing_errors = True
        spans.append((a, b))
    if timing_errors:
        return  # entity and action checks need trustworthy scene times

    target = audio if audio is not None else board.duration
    times = plan_scene_times(spans, target, rep)

    total_actions = sum(len(s.actions) for s in board.scenes)
    total_entities = sum(len(s.entities) for s in board.scenes)
    if total_actions > MAX_TOTAL_ACTIONS or total_entities > MAX_TOTAL_ENTITIES:
        rep.error("scenes", "too_large", f"{total_entities} entities / {total_actions} actions exceed the "
                                         f"limits {MAX_TOTAL_ENTITIES} / {MAX_TOTAL_ACTIONS}")

    posture: dict[str, str] = {}
    attached: dict[str, str | None] = {}
    seats: dict[str, str | None] = {}
    prev_ids: set[str] = set()
    for i, scene in enumerate(board.scenes):
        t0, t1 = times[i]
        _scene(board, scene, i, t0, t1, segs, prev_ids, posture, attached, rep, seats)
        prev_ids = {e.id for e in scene.entities}
        if scene.transition and i > 0 and scene.transition.duration > 0.5 * min(t1 - t0, times[i - 1][1] - times[i - 1][0]):
            rep.warn(f"scenes[{i}].transition", "long_transition",
                     "transition is longer than half of an adjacent scene; it will be shortened")


def _env(scene: Scene, i: int, rep: ValidationReport) -> None:
    spec = scene.environment_spec()
    if spec.asset not in ENVIRONMENTS:
        rep.error(f"scenes[{i}].environment", "unknown_environment",
                  f"unknown environment {spec.asset!r}; available: {', '.join(sorted(ENVIRONMENTS))}")
        return
    try:
        check_params(ENVIRONMENTS[spec.asset].params, spec.params, f"environment {spec.asset!r}")
    except ValueError as exc:
        rep.error(f"scenes[{i}].environment.params", "bad_params", str(exc))


def _composition(board: Storyboard, scene: Scene, i: int, rep: ValidationReport) -> None:
    base = f"scenes[{i}].composition"
    if board.style not in SACRED_LOOKS:
        rep.error(base, "look_required", f"composition requires a sacred look: {', '.join(SACRED_LOOKS)}")
    if scene.entities or scene.actions or scene.environment != "minimal":
        rep.error(base, "mixed_scene", "use only composition or use environment, entities and actions")
    try:
        resolve_composition(scene.composition, seed=board.seed)
    except CompositionError as exc:
        for path, message in exc.issues:
            rep.error(f"{base}.{path}", "bad_composition", message)


def _scene(board, scene: Scene, i: int, t0: float, t1: float, segs: SegmentIndex, prev_ids: set[str],
           posture: dict, attached: dict, rep: ValidationReport, seats: dict) -> None:
    base = f"scenes[{i}]"
    _env(scene, i, rep)
    ents: dict[str, Any] = {}
    ents_ids = {e.id for e in scene.entities}
    for j, e in enumerate(scene.entities):
        path = f"{base}.entities[{j}]"
        if e.id in ents:
            rep.error(f"{path}.id", "duplicate_id", f"duplicate entity id {e.id!r} in scene {scene.id!r}")
        ents[e.id] = e
        if e.kind == "character" and e.character not in board.characters:
            rep.error(f"{path}.character", "unknown_character",
                      f"character {e.character!r} is not defined in `characters`")
        if e.kind == "object":
            if e.asset not in OBJECTS:
                rep.error(f"{path}.asset", "unknown_asset", f"unknown asset {e.asset!r}; available: {', '.join(sorted(OBJECTS))}")
            else:
                try:
                    check_params(OBJECTS[e.asset].params, e.params, f"asset {e.asset!r}")
                except ValueError as exc:
                    rep.error(f"{path}.params", "bad_params", str(exc))
        elif e.params:
            rep.error(f"{path}.params", "bad_params", "params are only valid on object entities")
        if e.emotion not in EMOTIONS:
            rep.error(f"{path}.emotion", "unknown_emotion", f"unknown emotion {e.emotion!r}; use {', '.join(EMOTIONS)}")
        if e.from_previous:
            if e.id not in prev_ids:
                rep.error(f"{path}.from_previous", "no_previous_entity",
                          f"`from_previous` needs an entity with id {e.id!r} in the previous scene")
        elif e.position is None and e.parent is None and e.attach is None:
            rep.error(f"{path}.position", "missing_position",
                      "entity needs a `position` (or `from_previous`, `parent` or `attach`)")
        if e.kind == "group" and (e.character or e.asset):
            rep.error(path, "bad_group", "a group has neither `character` nor `asset`")
    for j, e in enumerate(scene.entities):
        path = f"{base}.entities[{j}]"
        if e.parent is not None:
            parent = ents.get(e.parent)
            if parent is None:
                rep.error(f"{path}.parent", "unknown_ref", f"parent {e.parent!r} is not an entity of this scene")
            elif parent.kind == "character":
                rep.error(f"{path}.parent", "bad_parent", "characters cannot be parents; use `attach` to hold objects")
            else:
                hop, node = 0, parent
                while node is not None and node.parent is not None and hop < 100:
                    node, hop = ents.get(node.parent), hop + 1
                if hop >= 100 or e.parent == e.id:
                    rep.error(f"{path}.parent", "cycle", "parent chain forms a cycle")
        if e.attach is not None:
            target = ents.get(e.attach.to)
            if e.kind != "object":
                rep.error(f"{path}.attach", "bad_attach", "only objects can be attached")
            elif target is None or target.kind != "character":
                rep.error(f"{path}.attach.to", "unknown_ref", f"attach target {e.attach.to!r} must be a character of this scene")
            else:
                attached[e.id] = e.attach.to
        elif not e.from_previous and e.id in attached:
            attached[e.id] = None
        if not e.from_previous:
            posture[e.id] = "stand"
            seats[e.id] = None
        elif posture.get(e.id) == "sit" and seats.get(e.id) and seats[e.id] not in ents_ids:
            rep.error(f"{path}.from_previous", "missing_seat",
                      f"{e.id!r} is still sitting on {seats[e.id]!r}; declare that seat in this scene "
                      f"(`from_previous`) or add a `stand` action before it disappears")

    cam = scene.camera_moves()
    for j, m in enumerate(cam):
        path = f"{base}.camera[{j}]" if isinstance(scene.camera, list) else f"{base}.camera"
        _camera(m, path, t0, t1, segs, ents, rep)
    if scene.transition and scene.transition.type == "iris" and isinstance(scene.transition.at, str):
        if scene.transition.at not in ents:
            rep.error(f"{base}.transition.at", "unknown_ref",
                      f"iris target {scene.transition.at!r} is not in scene {scene.id!r}")

    timed: list[tuple[Action, int, float, float]] = []
    for j, a in enumerate(scene.actions):
        path = f"{base}.actions[{j}]"
        spec = ACTIONS.get(a.type)
        target = ents.get(a.target)
        if target is None:
            rep.error(f"{path}.target", "unknown_ref", f"target {a.target!r} is not an entity of scene {scene.id!r}")
            continue
        if target.kind not in spec.targets:
            hint = " (use walk/run to move characters)" if a.type == "move" else ""
            rep.error(f"{path}.type", "bad_target", f"action {a.type!r} cannot target a {target.kind}{hint}")
            continue
        given = {f for f in ALL_FIELDS if getattr(a, f, None) is not None}
        allowed = set(COMMON_FIELDS) | set(spec.required) | set(spec.optional)
        for f in sorted(given - allowed):
            rep.error(f"{path}.{f}", "bad_param", f"action {a.type!r} does not accept `{f}`")
        for f in spec.required:
            if getattr(a, f, None) is None:
                rep.error(f"{path}.{f}", "missing_param", f"action {a.type!r} requires `{f}`")
        s, e_, why = resolve_action_times(a, t0, t1, segs, spec.default_duration)
        if why:
            rep.error(path, "action_time", why)
            continue
        if s < t0 - EDGE_TOLERANCE or e_ > t1 + EDGE_TOLERANCE:
            maximum = max(0.0, t1 - max(s, t0))
            rep.error(path, "outside_scene",
                      f"action spans {s - t0:.2f}-{e_ - t0:.2f}s but scene {scene.id!r} lasts {t1 - t0:.2f}s; "
                      f"maximum duration from this start is {maximum:.2f}s")
        _action_refs(a, path, ents, rep)
        timed.append((a, j, s, e_))

    _conflicts(scene, timed, base, rep)
    _state_machine(scene, timed, base, ents, posture, attached, rep, seats)


def _camera(m: CameraMove, path: str, t0: float, t1: float, segs, ents, rep) -> None:
    s, e, why = resolve_action_times(m, t0, t1, segs, max(0.5, t1 - t0))
    if why:
        rep.error(path, "camera_time", why)
        return
    if s < t0 - EDGE_TOLERANCE or e > t1 + EDGE_TOLERANCE:
        maximum = max(0.0, t1 - max(s, t0))
        rep.warn(path, "outside_scene",
                 f"camera move spans {s - t0:.2f}-{e - t0:.2f}s but the scene lasts {t1 - t0:.2f}s; "
                 f"clamped to the scene (maximum duration {maximum:.2f}s)")
    if m.type == "follow" and (m.target is None or m.target not in ents):
        rep.error(f"{path}.target", "unknown_ref", "`follow` needs a `target` entity of this scene")
    if m.type == "focus" and m.target is None and m.at is None:
        rep.error(path, "missing_param", "`focus` needs `target` or `at`")
    if m.type == "frame":
        if not m.targets:
            rep.error(f"{path}.targets", "missing_param", "`frame` needs a non-empty `targets` list")
        for target in m.targets or []:
            if target not in ents:
                rep.error(f"{path}.targets", "unknown_ref", f"unknown target {target!r}")
    if m.target is not None and m.target not in ents:
        rep.error(f"{path}.target", "unknown_ref", f"unknown target {m.target!r}")


def _action_refs(a: Action, path: str, ents: dict, rep: ValidationReport) -> None:
    if a.type in ("turn",) and a.value not in ("left", "right"):
        rep.error(f"{path}.value", "bad_param", "`turn` value must be 'left' or 'right'")
    if a.type == "emotion" and a.value not in EMOTIONS:
        rep.error(f"{path}.value", "unknown_emotion", f"unknown emotion {a.value!r}; use {', '.join(EMOTIONS)}")
    if a.type in ("rotate", "scale", "fade") and not isinstance(a.value, (int, float)):
        rep.error(f"{path}.value", "bad_param", f"`{a.type}` value must be a number")
    if a.type == "fade" and isinstance(a.value, (int, float)) and not 0.0 <= a.value <= 1.0:
        rep.error(f"{path}.value", "bad_param", "`fade` value must be within [0, 1]")
    if a.type == "scale" and isinstance(a.value, (int, float)) and not 0.05 <= a.value <= 6.0:
        rep.error(f"{path}.value", "bad_param", "`scale` value must be within [0.05, 6]")
    if a.type in ("walk", "run", "step") and not isinstance(a.to, tuple):
        rep.error(f"{path}.to", "bad_param", f"`{a.type}` needs `to: [x, y]`")
    if a.type == "param":
        asset = ents[a.target].asset
        declared = OBJECTS.get(asset, type("x", (), {"params": {}})).params
        spec = declared.get(a.name or "")
        if spec is None:
            rep.error(f"{path}.name", "bad_param", f"asset {asset!r} has no parameter {a.name!r}")
        elif spec.kind not in ("float", "int") and not (asset == "lamp" and a.name == "lit"):
            rep.error(f"{path}.name", "bad_param", f"parameter {a.name!r} is not numeric")
        if not isinstance(a.value, (int, float)) or isinstance(a.value, bool):
            rep.error(f"{path}.value", "bad_param", "`param` value must be a number")
        elif spec is not None:
            try:
                if asset == "lamp" and a.name == "lit":
                    if not 0.0 <= float(a.value) <= 1.0:
                        raise ValueError("lamp lit must be within [0, 1]")
                else:
                    spec.check(a.name, a.value)
            except ValueError as error:
                rep.error(f"{path}.value", "bad_param", str(error))
    if a.on is not None:
        seat = ents.get(a.on)
        if seat is None or seat.kind != "object":
            rep.error(f"{path}.on", "unknown_ref", f"`on` must be an object entity of this scene, got {a.on!r}")
        elif "seat" not in OBJECTS.get(seat.asset, type("x", (), {"anchors": {}})).anchors:
            rep.error(f"{path}.on", "no_seat", f"asset {seat.asset!r} has no `seat` anchor (use chair, bench)")
    if isinstance(a.at, str) and a.at not in ents:
        rep.error(f"{path}.at", "unknown_ref", f"`at` entity {a.at!r} is not in this scene")
    if a.object is not None:
        obj = ents.get(a.object)
        if obj is None or obj.kind != "object":
            rep.error(f"{path}.object", "unknown_ref", f"`object` must be an object entity of this scene, got {a.object!r}")
    if a.type == "keyframes" and a.keys:
        prop = a.property
        times = [k.t for k in a.keys]
        if times != sorted(times) or len(set(times)) != len(times):
            rep.error(f"{path}.keys", "bad_keys", "keyframe times must be strictly increasing")
        for k, key in enumerate(a.keys):
            ok = isinstance(key.v, tuple) if prop == "position" else isinstance(key.v, (int, float))
            if not ok:
                rep.error(f"{path}.keys[{k}].v", "bad_keys", f"value for `{prop}` must be {'[x, y]' if prop == 'position' else 'a number'}")
            if key.ease not in EASINGS:
                rep.error(f"{path}.keys[{k}].ease", "bad_keys", f"unknown easing {key.ease!r}")
        if a.property not in KEYFRAME_PROPERTIES:
            rep.error(f"{path}.property", "bad_param", "unknown keyframe property")


def _channel(a: Action, target) -> str:
    spec = ACTIONS[a.type]
    if a.type == "param":
        return f"param:{a.name}"
    if a.type == "keyframes":
        return "locomotion" if a.property == "position" and target.kind == "character" else (
            {"position": "position", "rotation": "rotation", "scale": "scale", "opacity": "opacity"}[a.property])
    return spec.channel


def _conflicts(scene: Scene, timed, base: str, rep: ValidationReport) -> None:
    ents = {e.id: e for e in scene.entities}
    by: dict[tuple[str, str], list] = {}
    for a, j, s, e in timed:
        ch = _channel(a, ents[a.target])
        if ch == "none":
            continue
        by.setdefault((a.target, ch), []).append((s, e, j, a))
    for (target, ch), items in by.items():
        items.sort(key=lambda x: (x[0], x[1]))
        for (s0, e0, j0, a0), (s1, e1, j1, a1) in zip(items, items[1:]):
            if s1 < e0 - OVERLAP:
                if ch == "head" and (a0.hold or a1.type == "look_forward"):
                    continue
                rep.error(f"{base}.actions[{j1}]", "conflict",
                          f"{a1.type!r} overlaps {a0.type!r} (actions[{j0}]) on `{target}` in the same channel `{ch}`")


def _state_machine(scene: Scene, timed, base: str, ents: dict, posture: dict, attached: dict,
                   rep: ValidationReport, seats: dict) -> None:
    for a, j, s, e in sorted(timed, key=lambda x: (x[2], x[3])):
        path = f"{base}.actions[{j}]"
        who = a.target
        if a.type in ("walk", "run") and posture.get(who, "stand") == "sit":
            rep.error(path, "bad_state", f"{who!r} is sitting; add a `stand` action before `{a.type}`")
        elif a.type == "sit":
            if posture.get(who, "stand") == "sit":
                rep.error(path, "bad_state", f"{who!r} is already sitting")
            posture[who] = "sit"
            seats[who] = a.on
        elif a.type == "stand":
            if posture.get(who, "stand") != "sit":
                rep.warn(path, "bad_state", f"{who!r} is not sitting; `stand` has no effect")
            posture[who] = "stand"
            seats[who] = None
        elif a.type in ("receive", "carry") and a.object:
            if attached.get(a.object):
                rep.error(path, "bad_state", f"object {a.object!r} is already held by {attached[a.object]!r}")
            attached[a.object] = who
        elif a.type == "put_down" and a.object:
            if attached.get(a.object) != who:
                rep.error(path, "bad_state", f"{who!r} is not holding {a.object!r}")
            attached[a.object] = None
