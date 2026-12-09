"""Asset registry and the renderer-neutral display-list vocabulary.

Assets never import a graphics library. They return a :class:`DisplayList` of paths and text that
use palette *roles* (``ink``, ``shade``, ...), so any renderer (Skia today, a native one later) and
any style can draw them. A future SVG importer must emit the same vocabulary; scripts, external
references and filters are not part of it by design.

Add an asset with ``@register_object`` / ``@register_environment`` in any imported module; the
engine core never changes.
"""

from __future__ import annotations

import hashlib
import json
import math
import random
from dataclasses import dataclass, field
from typing import Any, Callable

Cmd = tuple  # ("M", x, y) ("L", x, y) ("Q", cx, cy, x, y) ("C", c1x, c1y, c2x, c2y, x, y) ("Z",)

SPACE_BODY = "body"  # body units, origin at the bottom centre, y up (1.0 = standing character height)
SPACE_PX = "px"      # frame pixels, y down
DISPLAY_LIST_VERSION = 2


def stable_hash(*parts: Any) -> int:
    """Process-independent hash used to seed asset randomness deterministically."""
    digest = hashlib.sha256("|".join(str(part) for part in parts).encode()).hexdigest()
    return int(digest[:12], 16)


@dataclass(frozen=True)
class Shape:
    cmds: tuple[Cmd, ...]
    stroke: str | None = "ink"
    fill: str | None = None
    width: float = 1.0      # multiplier of the style stroke width
    alpha: float = 1.0
    cap: str = "round"
    dash: tuple[float, float] | None = None  # on/off lengths in the display list's units


@dataclass(frozen=True)
class Text:
    x: float
    y: float
    text: str
    size: float
    role: str = "ink"
    align: str = "center"
    italic: bool = True
    alpha: float = 1.0


@dataclass(frozen=True)
class RadialGlow:
    x: float
    y: float
    rx: float
    ry: float
    role: str
    alpha: float = 1.0


@dataclass
class DisplayList:
    space: str
    items: list[Shape | Text | RadialGlow] = field(default_factory=list)
    bounds: tuple[float, float, float, float] = (-1.0, 0.0, 1.0, 2.0)  # x0, y0, x1, y1 in `space` (y up in body)

    def fingerprint(self) -> str:
        blob = json.dumps([(type(i).__name__, i.__dict__) for i in self.items], default=list, sort_keys=True)
        return hashlib.sha256(blob.encode()).hexdigest()[:16]


class Sketch:
    """Fluent display-list builder with the primitives the built-in assets need."""

    def __init__(self, space: str = SPACE_BODY, bounds: tuple[float, float, float, float] | None = None):
        self.space = space
        self.items: list[Shape | Text | RadialGlow] = []
        self.bounds = bounds or (-1.0, 0.0, 1.0, 2.0)

    def add(self, cmds, **style) -> "Sketch":
        self.items.append(Shape(tuple(cmds), **style))
        return self

    def line(self, x0, y0, x1, y1, **style) -> "Sketch":
        return self.add((("M", x0, y0), ("L", x1, y1)), **style)

    def polyline(self, points, closed=False, **style) -> "Sketch":
        cmds = [("M", *points[0])] + [("L", *p) for p in points[1:]]
        if closed:
            cmds.append(("Z",))
        return self.add(cmds, **style)

    def rect(self, x0, y0, x1, y1, **style) -> "Sketch":
        return self.polyline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], closed=True, **style)

    def circle(self, cx, cy, r, **style) -> "Sketch":
        return self.add(circle_cmds(cx, cy, r), **style)

    def ellipse(self, cx, cy, rx, ry, **style) -> "Sketch":
        return self.add(ellipse_cmds(cx, cy, rx, ry), **style)

    def blob(self, points, **style) -> "Sketch":
        return self.add(smooth_closed(points), **style)

    def text(self, x, y, text, size, **style) -> "Sketch":
        self.items.append(Text(x, y, text, size, **style))
        return self

    def build(self) -> DisplayList:
        return DisplayList(self.space, list(self.items), self.bounds)


_KAPPA = 0.5522847498


def ellipse_cmds(cx: float, cy: float, rx: float, ry: float) -> tuple[Cmd, ...]:
    kx, ky = rx * _KAPPA, ry * _KAPPA
    return (
        ("M", cx + rx, cy),
        ("C", cx + rx, cy + ky, cx + kx, cy + ry, cx, cy + ry),
        ("C", cx - kx, cy + ry, cx - rx, cy + ky, cx - rx, cy),
        ("C", cx - rx, cy - ky, cx - kx, cy - ry, cx, cy - ry),
        ("C", cx + kx, cy - ry, cx + rx, cy - ky, cx + rx, cy),
        ("Z",),
    )


def circle_cmds(cx: float, cy: float, r: float) -> tuple[Cmd, ...]:
    return ellipse_cmds(cx, cy, r, r)


def smooth_closed(points: list[tuple[float, float]]) -> tuple[Cmd, ...]:
    """Closed Catmull-Rom curve through ``points`` as cubic Beziers (stones, canopies, clouds)."""
    n = len(points)
    cmds: list[Cmd] = [("M", *points[0])]
    for i in range(n):
        p0, p1, p2, p3 = points[(i - 1) % n], points[i], points[(i + 1) % n], points[(i + 2) % n]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6.0, p1[1] + (p2[1] - p0[1]) / 6.0)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6.0, p2[1] - (p3[1] - p1[1]) / 6.0)
        cmds.append(("C", *c1, *c2, *p2))
    cmds.append(("Z",))
    return tuple(cmds)


@dataclass(frozen=True)
class Param:
    kind: str  # "float" | "int" | "str" | "bool"
    default: Any
    minimum: float | None = None
    maximum: float | None = None
    choices: tuple[str, ...] | None = None
    help: str = ""
    accept_bool: bool = False

    def check(self, name: str, value: Any) -> Any:
        if self.accept_bool and isinstance(value, bool):
            return float(value)
        if self.kind == "bool":
            if not isinstance(value, bool):
                raise ValueError(f"param {name!r} must be a boolean")
            return value
        if self.kind in ("float", "int"):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError(f"param {name!r} must be a finite number")
            if self.minimum is not None and value < self.minimum or self.maximum is not None and value > self.maximum:
                raise ValueError(f"param {name!r} must be within [{self.minimum}, {self.maximum}]")
            return int(value) if self.kind == "int" else float(value)
        if not isinstance(value, str) or len(value) > 48:
            raise ValueError(f"param {name!r} must be a short string")
        if self.choices and value not in self.choices:
            raise ValueError(f"param {name!r} must be one of {', '.join(self.choices)}")
        return value


@dataclass
class ObjectSpec:
    name: str
    builder: Callable[["ObjectContext"], Sketch]
    description: str
    height: float                       # nominal height in body units (layout and culling)
    anchors: dict[str, tuple[float, float]]
    weight: float                       # load added to a character carrying it
    params: dict[str, Param]


@dataclass
class EnvLayer:
    display: DisplayList  # SPACE_PX, covering roughly x in [-2W, 3W]
    parallax: float = 1.0  # 1.0 moves with the camera like the stage, <1 drifts slower (farther away)


@dataclass
class EnvSpec:
    name: str
    builder: Callable[["EnvContext"], list[EnvLayer]]
    description: str
    params: dict[str, Param]


@dataclass
class ObjectContext:
    params: dict[str, Any]
    label: str | None
    rng: random.Random
    spec: ObjectSpec


@dataclass
class EnvContext:
    width: int
    height: int
    unit: float                       # px per body unit
    stroke_scale: float
    x0: float                         # frame-pixel x of stage x=0 (action area)
    x1: float
    y0: float
    y1: float
    params: dict[str, Any]
    rng: random.Random

    @property
    def x_min(self) -> float:
        return -2.0 * self.width

    @property
    def x_max(self) -> float:
        return 3.0 * self.width

    def sx(self, stage_x: float) -> float:
        return self.x0 + stage_x * (self.x1 - self.x0)

    def sy(self, stage_y: float) -> float:
        return self.y0 + stage_y * (self.y1 - self.y0)


OBJECTS: dict[str, ObjectSpec] = {}
ENVIRONMENTS: dict[str, EnvSpec] = {}


def register_object(name: str, *, height: float, description: str, anchors: dict | None = None,
                    weight: float = 0.0, params: dict[str, Param] | None = None):
    """Decorator registering an object builder ``(ctx) -> Sketch`` in body units."""
    def decorator(builder):
        merged = {"size": Param("float", 1.0, 0.3, 3.0, help="uniform scale")}
        merged.update(params or {})
        OBJECTS[name] = ObjectSpec(name, builder, description, height, dict(anchors or {}), weight, merged)
        return builder
    return decorator


def register_environment(name: str, *, description: str, params: dict[str, Param] | None = None):
    """Decorator registering an environment builder ``(ctx) -> list[EnvLayer]`` in frame pixels."""
    def decorator(builder):
        ENVIRONMENTS[name] = EnvSpec(name, builder, description, dict(params or {}))
        return builder
    return decorator


def check_params(spec_params: dict[str, Param], given: dict[str, Any] | None, owner: str) -> dict[str, Any]:
    """Validate ``given`` against the declared params and fill defaults. Raises ValueError."""
    given = dict(given or {})
    unknown = sorted(set(given) - set(spec_params))
    if unknown:
        raise ValueError(f"{owner} does not accept params {unknown}; accepted: {sorted(spec_params)}")
    resolved = {}
    for name, param in spec_params.items():
        resolved[name] = param.check(name, given[name]) if name in given else param.default
    return resolved


def build_object(name: str, params: dict[str, Any] | None, label: str | None, seed_key: str) -> DisplayList:
    spec = OBJECTS[name]
    resolved = check_params(spec.params, params, f"object {name!r}")
    ctx = ObjectContext(resolved, label, random.Random(stable_hash(name, seed_key)), spec)
    sketch = spec.builder(ctx)
    scale = resolved.get("size", 1.0)
    display = sketch.build()
    if scale != 1.0:
        display = scale_display(display, scale)
    return display


def scale_display(display: DisplayList, k: float) -> DisplayList:
    items: list[Shape | Text | RadialGlow] = []
    for item in display.items:
        if isinstance(item, Text):
            items.append(Text(item.x * k, item.y * k, item.text, item.size * k, item.role, item.align,
                              item.italic, item.alpha))
        elif isinstance(item, RadialGlow):
            items.append(RadialGlow(item.x * k, item.y * k, item.rx * k, item.ry * k, item.role, item.alpha))
        else:
            cmds = tuple((c[0], *[v * k for v in c[1:]]) for c in item.cmds)
            dash = (item.dash[0] * k, item.dash[1] * k) if item.dash else None
            items.append(Shape(cmds, item.stroke, item.fill, item.width, item.alpha, item.cap, dash))
    x0, y0, x1, y1 = display.bounds
    return DisplayList(display.space, items, (x0 * k, y0 * k, x1 * k, y1 * k))


def build_environment(name: str, params: dict[str, Any] | None, *, width: int, height: int, unit: float,
                      stroke_scale: float, area: tuple[float, float, float, float], seed: int) -> list[EnvLayer]:
    spec = ENVIRONMENTS[name]
    resolved = check_params(spec.params, params, f"environment {name!r}")
    ctx = EnvContext(width, height, unit, stroke_scale, area[0] * width, area[2] * width,
                     area[1] * height, area[3] * height, resolved, random.Random(stable_hash(name, seed)))
    return spec.builder(ctx)


def catalog() -> dict[str, Any]:
    """Machine-readable asset catalog used by docs and the AI director prompt."""
    def params(spec):
        return {k: {"kind": p.kind, "default": p.default, "min": p.minimum, "max": p.maximum,
                    "choices": list(p.choices) if p.choices else None} for k, p in spec.items()}
    return {
        "objects": {n: {"description": s.description, "height": s.height, "weight": s.weight,
                        "anchors": sorted(s.anchors), "params": params(s.params)} for n, s in sorted(OBJECTS.items())},
        "environments": {n: {"description": s.description, "params": params(s.params)}
                         for n, s in sorted(ENVIRONMENTS.items())},
    }
