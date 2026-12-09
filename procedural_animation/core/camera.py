"""Camera: pans, zooms, follow and focus, evaluated as a pure function of scene time.

State is ``(pan_x, pan_y, zoom)`` where pan is in stage units relative to the neutral view. Moves
compose in time order: each starts from where the previous one ended. ``follow`` and ``focus`` read the
target position through a resolver so the camera tracks moving characters without frame history.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from ..animations import easing
from . import transforms as T
from .layout import FrameLayout
from .timeline import CompiledCamera

Resolver = Callable[[str, float], tuple[float, float] | None]


@dataclass(frozen=True)
class CameraState:
    pan_x: float = 0.0
    pan_y: float = 0.0
    zoom: float = 1.0


DEFAULTS = {
    "pan_left": 0.12, "pan_right": 0.12, "pan_up": 0.10, "pan_down": 0.10,
    "zoom_in": 0.28, "zoom_out": 0.28, "slow_zoom_in": 0.12, "slow_zoom_out": 0.12, "focus": 0.30, "frame": 0.12,
}
PAN_LIMIT = 2.6
ZOOM_RANGE = (0.55, 3.0)


def _neutral_center(layout: FrameLayout) -> tuple[float, float]:
    return layout.px_to_stage(layout.width / 2.0, layout.height / 2.0)


def _target(move: CompiledCamera, t: float, resolver: Resolver, layout: FrameLayout) -> tuple[float, float]:
    at = move.params.get("at")
    pos = resolver(move.params["target"], t) if move.params.get("target") else None
    pos = pos or (tuple(at) if at else _neutral_center(layout))
    cx, cy = _neutral_center(layout)
    return pos[0] - cx, pos[1] - cy


def _clamp(state: CameraState) -> CameraState:
    return CameraState(max(-PAN_LIMIT, min(PAN_LIMIT, state.pan_x)), max(-PAN_LIMIT, min(PAN_LIMIT, state.pan_y)),
                       max(ZOOM_RANGE[0], min(ZOOM_RANGE[1], state.zoom)))


def camera_at(moves: list[CompiledCamera], t: float, layout: FrameLayout, resolver: Resolver,
              intensity: float = 1.0, start: CameraState | None = None) -> CameraState:
    state = start or CameraState()
    continuing = start is not None
    for move in moves:
        if t < move.t0:
            break
        span = max(move.t1 - move.t0, 1e-6)
        p = easing.clamp01((t - move.t0) / span)
        e = easing.apply(move.ease, p)
        amount = move.params.get("amount")
        amount = DEFAULTS.get(move.type, 0.0) if amount is None else amount
        amount *= intensity
        kind = move.type
        if kind == "static":
            continue
        if kind.startswith("pan_"):
            dx = {"pan_left": -1.0, "pan_right": 1.0}.get(kind, 0.0) * amount
            dy = {"pan_up": -1.0, "pan_down": 1.0}.get(kind, 0.0) * amount
            state = CameraState(state.pan_x + dx * e, state.pan_y + dy * e, state.zoom)
        elif kind.endswith("zoom_in"):
            state = CameraState(state.pan_x, state.pan_y, state.zoom * (1.0 + amount * e))
        elif kind.endswith("zoom_out"):
            state = CameraState(state.pan_x, state.pan_y, state.zoom / (1.0 + amount * e))
        elif kind == "follow":
            strength = move.params.get("strength")
            strength = 0.9 if strength is None else strength
            lag = 0.35  # trailing average of the target keeps the pan smooth without frame history
            samples = [_target(move, max(move.t0, min(t, move.t1) - lag * k / 4.0), resolver, layout) for k in range(5)]
            desired_x = sum(s[0] for s in samples) / len(samples) * strength
            desired_y = sum(s[1] for s in samples) / len(samples) * strength * 0.5
            if continuing:
                state = CameraState(state.pan_x + (desired_x - state.pan_x) * e,
                                    state.pan_y + (desired_y - state.pan_y) * e, state.zoom)
            else:
                state = CameraState(desired_x, desired_y, state.zoom)
        elif kind == "focus":
            tx, ty = _target(move, min(t, move.t1), resolver, layout)
            state = CameraState(state.pan_x + (tx * 0.9 - state.pan_x) * e, state.pan_y + (ty * 0.9 - state.pan_y) * e,
                                state.zoom * (1.0 + amount * e))
        elif kind == "frame":
            points = [resolver(target, t) for target in move.params.get("targets", [])]
            points = [point for point in points if point is not None]
            if points:
                pixels = [layout.stage_to_px(*point) for point in points]
                x0, y0, x1, y1 = layout.area_px
                area_w, area_h = x1 - x0, y1 - y0
                extent_x, extent_y = 1.10 * layout.unit, 0.65 * layout.unit
                pad_x, pad_y = extent_x + amount * area_w, extent_y + amount * area_h
                left, right = min(p[0] for p in pixels) - pad_x, max(p[0] for p in pixels) + pad_x
                top, bottom = min(p[1] for p in pixels) - pad_y, max(p[1] for p in pixels) + pad_y
                zoom = max(ZOOM_RANGE[0], min(ZOOM_RANGE[1], min(area_w / max(right - left, 1e-6),
                                                                  area_h / max(bottom - top, 1e-6))))
                pan_x = ((left + right) / 2.0 - layout.width / 2.0) / area_w
                pan_y = ((top + bottom) / 2.0 - layout.height / 2.0) / area_h
                state = CameraState(state.pan_x + (pan_x - state.pan_x) * e,
                                    state.pan_y + (pan_y - state.pan_y) * e,
                                    state.zoom + (zoom - state.zoom) * e)
    return _clamp(state)


def camera_matrix(state: CameraState, layout: FrameLayout, parallax: float = 1.0) -> T.Mat:
    """World px -> screen px. ``parallax`` < 1 makes far layers pan and zoom less."""
    x0, y0, x1, y1 = layout.area_px
    cx, cy = layout.width / 2.0, layout.height / 2.0
    zoom = 1.0 + (state.zoom - 1.0) * parallax
    px = state.pan_x * (x1 - x0) * parallax
    py = state.pan_y * (y1 - y0) * parallax
    return T.chain(T.translate(cx, cy), T.scale(zoom), T.translate(-(cx + px), -(cy + py)))
