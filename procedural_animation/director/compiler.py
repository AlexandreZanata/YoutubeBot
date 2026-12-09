"""Compile a validated storyboard into the absolute-time :class:`CompiledTimeline`.

Responsibilities, in order: resolve narration segment references into real seconds (the model never
invents durations), make scenes contiguous and fit the narration length, resolve continuity between
scenes, make every action explicit (``from``/``to``), fingerprint each scene for caching.
"""

from __future__ import annotations

import copy

from .. import RENDERER_VERSION, SCHEMA_VERSION
from ..assets.registry import OBJECTS, check_params
from ..contracts.animation import ACTIONS
from ..contracts.storyboard import Action, CameraMove, Entity, Storyboard
from ..contracts.validation import (StoryboardError, ValidationReport, plan_scene_times, resolve_action_times,
                                    scene_span, validate_storyboard)
from ..core.scene import default_init, fold_scene
from ..core.timeline import (CompiledAction, CompiledCamera, CompiledEntity, CompiledScene, CompiledTimeline,
                             SegmentIndex, number_segments, scene_fingerprint)
from ..library.composer import COMPOSITION_ASSET, resolve_composition

SIGN = {"left": -1.0, "right": 1.0}
CAMERA_EASE = {"slow_zoom_in": "linear", "slow_zoom_out": "linear", "follow": "linear"}


def _plain(value):
    if isinstance(value, tuple):
        return [_plain(v) for v in value]
    if isinstance(value, list):
        return [_plain(v) for v in value]
    return value


def _entity_params(e: Entity, prev_final: dict | None) -> dict:
    if e.kind != "object":
        return {}
    previous = prev_final.get(e.id, {}).get("params", {}) if e.from_previous and prev_final else {}
    merged = {**previous, **e.params}
    return check_params(OBJECTS[e.asset].params, merged, f"asset {e.asset!r}")


def _entity_init(e: Entity, prev_final: dict | None) -> dict:
    if e.from_previous and prev_final and e.id in prev_final:
        init = copy.deepcopy(prev_final[e.id])
    else:
        init = default_init(e.position)
    given = e.model_fields_set
    if not (e.from_previous and prev_final) or "position" in given:
        if e.position is not None:
            init["position"] = list(e.position)
    if "rotation" in given or not e.from_previous:
        init["rotation"] = e.rotation
    if "scale" in given or not e.from_previous:
        init["scale"] = e.scale
    if "opacity" in given or not e.from_previous:
        init["opacity"] = e.opacity
    if "facing" in given and e.facing:
        init["facing"] = SIGN[e.facing]
    if "emotion" in given or not e.from_previous:
        init["emotion"] = e.emotion
    if e.attach is not None:
        init["attached"] = {"to": e.attach.to, "point": e.attach.point}
    elif not e.from_previous:
        init["attached"] = None
    if e.from_previous and "attach" not in given and "attached" not in init:
        init["attached"] = None
    init["params"] = _entity_params(e, prev_final)
    return init


def _raw_action(a: Action, t0: float, t1: float) -> CompiledAction:
    spec = ACTIONS[a.type]
    params = {}
    for name in (*spec.required, *spec.optional):
        if name == "ease":
            continue
        value = getattr(a, name, None)
        if value is None:
            continue
        if name == "keys":
            value = [{"t": k.t, "v": _plain(k.v), "ease": k.ease} for k in value]
        params[name] = _plain(value)
    return CompiledAction(a.target, a.type, t0, t1, a.ease or spec.default_ease, params)


def _camera(m: CameraMove, t0: float, t1: float) -> CompiledCamera:
    params = {k: _plain(getattr(m, k)) for k in ("amount", "target", "targets", "at", "strength")
              if getattr(m, k) is not None}
    return CompiledCamera(m.type, t0, t1, m.ease or CAMERA_EASE.get(m.type, "ease_in_out"), params)


def compile_storyboard(source: Storyboard | dict, *, segments: list[dict] | None = None,
                       audio_duration: float | None = None) -> CompiledTimeline:
    """Validate and compile. Raises :class:`StoryboardError` with the full report on invalid input."""
    board, report = validate_storyboard(source, segments=segments, audio_duration=audio_duration)
    if board is None:
        raise StoryboardError(report)
    seg_raw = segments if segments is not None else ([s.model_dump() for s in board.narration.segments] if board.narration else [])
    index = SegmentIndex(number_segments(seg_raw) if seg_raw and any("id" not in s for s in seg_raw) else seg_raw)

    spans = []
    for scene in board.scenes:
        a, b, _ = scene_span(scene, index)
        spans.append((a, b))
    times = plan_scene_times(spans, audio_duration if audio_duration is not None else board.duration, ValidationReport())

    compiled: list[CompiledScene] = []
    prev_final: dict | None = None
    for i, scene in enumerate(board.scenes):
        t0, t1 = times[i]
        entities: list[CompiledEntity] = []
        for e in scene.entities:
            resolved_params = _entity_params(e, prev_final)
            weight = 0.0
            if e.kind == "object" and e.asset in OBJECTS:
                weight = OBJECTS[e.asset].weight * float(resolved_params.get("size", 1.0))
            entities.append(CompiledEntity(
                id=e.id, kind=e.kind, character=e.character, asset=e.asset, params=_plain(resolved_params),
                label=e.label, parent=e.parent, layer=e.layer, z=e.z, weight=weight,
                seed_key=f"{board.seed}:{e.id}", init=_entity_init(e, prev_final)))
        raw: list[CompiledAction] = []
        for a in scene.actions:
            spec = ACTIONS[a.type]
            s, e_, _ = resolve_action_times(a, t0, t1, index, spec.default_duration)
            raw.append(_raw_action(a, s, e_))
        actions, finals = fold_scene(entities, raw)
        cams = sorted((_camera(m, *_cam_times(m, t0, t1, index)) for m in scene.camera_moves()), key=lambda c: c.t0)

        trans = scene.transition.model_dump() if scene.transition else (
            {"type": "cut", "duration": 0.0} if i == 0 else {"type": "fade", "duration": 0.5})
        if i > 0:
            limit = 0.5 * min(t1 - t0, times[i - 1][1] - times[i - 1][0])
            trans["duration"] = min(float(trans["duration"]), limit)
            if trans["duration"] < 0.05:
                trans = {"type": "cut", "duration": 0.0}
        else:
            trans["duration"] = min(float(trans["duration"]), 0.5 * (t1 - t0))
        environment = scene.environment_spec().model_dump()
        if scene.composition is not None:
            environment = {"asset": COMPOSITION_ASSET, "params": resolve_composition(scene.composition, seed=board.seed)}
        cs = CompiledScene(id=scene.id, t0=t0, t1=t1, environment=environment,
                           entities=entities, actions=actions, camera=cams, transition=trans,
                           camera_start=scene.camera_start)
        cs.fingerprint = scene_fingerprint(cs)
        compiled.append(cs)
        prev_final = finals

    characters = {cid: {"type": c.type, "appearance": c.appearance.model_dump(), "outfit": c.outfit}
                  for cid, c in board.characters.items()}
    return CompiledTimeline(SCHEMA_VERSION, RENDERER_VERSION, board.seed, board.style, board.title,
                            compiled[-1].t1, characters, compiled, dict(board.meta))


def _cam_times(m: CameraMove, t0: float, t1: float, index: SegmentIndex) -> tuple[float, float]:
    s, e, _ = resolve_action_times(m, t0, t1, index, t1 - t0)
    return max(t0, s), min(t1, e)
