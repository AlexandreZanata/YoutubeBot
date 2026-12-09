"""Catalog and deterministic expansion of the original sacred artwork."""
from __future__ import annotations

from dataclasses import dataclass
from difflib import get_close_matches
from functools import lru_cache
import json
from pathlib import Path
import random
import re
from typing import Any

from procedural_animation.assets.registry import (
    DisplayList,
    Param,
    RadialGlow,
    Shape,
    Sketch,
    check_params,
    circle_cmds,
    scale_display,
    stable_hash,
)
from procedural_animation.styles import REQUIRED_ROLES


COMPONENT_PARAMS = {
    "size": Param("float", 1.0, 0.3, 3.0, help="Uniform scale in body units."),
    "mood": Param("str", "calm", choices=("calm", "solemn", "radiant"),
                  help="Controls the emphasis of fine marks and accents."),
    "variant": Param("int", 0, 0, 15, help="Selects a deterministic material variation."),
    "color_role": Param("str", "accent", choices=REQUIRED_ROLES,
                        help="Palette role used for the accent marks."),
}
LABEL = Param("str", "", help="Short English display text.")
DRAW_COMMANDS = {"M": 2, "L": 2, "Q": 4, "C": 6, "Z": 0}
ART_DIR = Path(__file__).resolve().parent / "art"


@dataclass(frozen=True)
class Component:
    id: str
    description: str
    tags: dict[str, tuple[str, ...]]
    bounds: tuple[float, float, float, float]
    anchors: dict[str, tuple[float, float]]
    primitives: tuple[tuple, ...]
    accepts_label: bool = False

    @property
    def example(self) -> dict[str, Any]:
        return {"component": self.id, "params": {"size": 1.0, "variant": 0}}

    @property
    def params(self) -> dict[str, Param]:
        if self.accepts_label:
            return {**COMPONENT_PARAMS, "label": LABEL}
        return COMPONENT_PARAMS


def _catalog() -> dict[str, Component]:
    catalog = {}
    for path in sorted(ART_DIR.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        for component_id, item in data.items():
            if component_id in catalog:
                raise ValueError(f"Duplicate component ID: {component_id}")
            x0, y0, x1, y1 = item["bounds"]
            anchors = {
                "base": (0, 0),
                "center": ((x0 + x1) / 2, (y0 + y1) / 2),
                "top": ((x0 + x1) / 2, y1),
                **{name: tuple(point) for name, point in item.get("anchors", {}).items()},
            }
            catalog[component_id] = Component(
                component_id, item["description"],
                {lang: tuple(words.split(" | ")) for lang, words in item["tags"].items()},
                (x0, y0, x1, y1), anchors,
                tuple(tuple(primitive) for primitive in item["art"]),
                item.get("label", False),
            )
    return catalog


COMPONENTS = _catalog()


def validate_params(component_id: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    if component_id not in COMPONENTS:
        matches = get_close_matches(component_id, COMPONENTS, n=3)
        suggestion = f"; did you mean {', '.join(matches)}?" if matches else ""
        raise ValueError(f"unknown component {component_id!r}{suggestion}")
    if params is not None and not isinstance(params, dict):
        raise ValueError(f"params for {component_id!r} must be an object")
    if params and "variant" in params and type(params["variant"]) is not int:
        raise ValueError("param 'variant' must be an integer in [0, 15]")
    return check_params(COMPONENTS[component_id].params, params, f"component {component_id!r}")


@lru_cache(maxsize=2048)
def _commands(path: str) -> tuple:
    tokens = iter(re.findall(r"[MLQCZ]|-?(?:\d+(?:\.\d*)?|\.\d+)", path))
    return tuple((command, *(float(next(tokens)) for _ in range(DRAW_COMMANDS[command])))
                 for command in tokens)


def _paint(primitive: tuple, offset: int, accent: str, mood: str, rng: random.Random) -> dict:
    fill, stroke, width, alpha = (primitive[offset:] + (None, None, 1.0, 1.0))[:4]
    strength = 1.0 if alpha is None else alpha
    if strength < 1.0:
        strength = min(1.0, strength * {"calm": 1.0, "solemn": 0.84, "radiant": 1.12}[mood]
                       * rng.uniform(0.94, 1.06))
    return {
        "fill": accent if fill == "accent" else fill,
        "stroke": accent if stroke == "accent" else stroke,
        "width": 1.0 if width is None else width,
        "alpha": strength,
    }


def _grain(sketch: Sketch, primitive: tuple, accent: str, rng: random.Random) -> None:
    _, x, y, rx, ry, count, radius, role, alpha = primitive
    marks = []
    for _ in range(count):
        dx, dy = rng.uniform(-1, 1), rng.uniform(-1, 1)
        if dx * dx + dy * dy <= 1:
            marks.extend(circle_cmds(x + dx * rx, y + dy * ry, radius * rng.uniform(0.42, 1)))
    sketch.items.append(Shape(tuple(marks), stroke=None, fill=accent if role == "accent" else role, alpha=alpha))


def _hatch(sketch: Sketch, primitive: tuple, accent: str, rng: random.Random) -> None:
    _, x, y, rx, ry, count, run, rise, role, width, alpha = primitive
    marks = []
    for _ in range(count):
        dx, dy = rng.uniform(-1, 1), rng.uniform(-1, 1)
        if dx * dx + dy * dy <= 0.82:
            start_x, start_y = x + dx * rx, y + dy * ry
            length = rng.uniform(0.35, 1)
            marks.extend((("M", start_x, start_y), ("L", start_x + run * length, start_y + rise * length)))
    sketch.items.append(Shape(tuple(marks), stroke=accent if role == "accent" else role, width=width, alpha=alpha))


def build_component(component_id: str, seed: int = 0, params: dict[str, Any] | None = None) -> DisplayList:
    """Build a renderer-neutral component, using named colors and body-unit geometry."""
    values = validate_params(component_id, params)
    spec = COMPONENTS[component_id]
    rng = random.Random(stable_hash(component_id, seed, values["variant"]))
    sketch = Sketch(bounds=spec.bounds)
    accent, mood = values["color_role"], values["mood"]
    for primitive in spec.primitives:
        kind = primitive[0]
        if kind == "ellipse":
            sketch.ellipse(*primitive[1:5], **_paint(primitive, 5, accent, mood, rng))
        elif kind == "grain":
            _grain(sketch, primitive, accent, rng)
        elif kind == "hatch":
            _hatch(sketch, primitive, accent, rng)
        elif kind == "glow":
            _, x, y, rx, ry, role, alpha = primitive
            sketch.items.append(RadialGlow(x, y, rx, ry, accent if role == "accent" else role, alpha))
        elif kind == "text":
            _, x, y, content, size, role = primitive
            sketch.text(x, y, values.get("label") or content, size,
                        role=accent if role == "accent" else role, italic=False)
        else:
            sketch.add(_commands(kind), **_paint(primitive, 1, accent, mood, rng))
    display = sketch.build()
    return display if values["size"] == 1 else scale_display(display, values["size"])
