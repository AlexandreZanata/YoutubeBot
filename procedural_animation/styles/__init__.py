"""Visual identity of a video, fully separated from the animation logic.

A style is a JSON file in this directory (or a path/dict given at runtime). The engine reads only
palette roles (``ink``, ``bg``, ...), stroke widths, texture amounts and composition rectangles, so a
new look never requires touching engine code. See docs/procedural-animation/STYLE-SYSTEM.md.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

STYLE_DIR = Path(__file__).resolve().parent
REQUIRED_ROLES = ("bg", "paper", "ink", "ink_soft", "accent", "shade", "highlight", "ground")
ASPECTS = ("landscape", "portrait", "square")
STORY_PALETTE = "story_palette_v1"


def _hex(value: str) -> str:
    text = value.strip()
    if len(text) != 7 or not text.startswith("#"):
        raise ValueError(f"colors must look like #RRGGBB, got {value!r}")
    int(text[1:], 16)
    return text.upper()


class Stroke(BaseModel):
    model_config = ConfigDict(extra="forbid")
    base: float = Field(4.6, ge=1.0, le=16.0, description="stroke px at a 1080 px short side")
    far_limb_alpha: float = Field(0.55, ge=0.1, le=1.0)


class CharacterLook(BaseModel):
    model_config = ConfigDict(extra="forbid")
    hand_radius: float = Field(0.024, ge=0.0, le=0.08)
    show_face: bool = True


class Texture(BaseModel):
    model_config = ConfigDict(extra="forbid")
    paper_grain: float = Field(0.07, ge=0.0, le=0.4)
    vignette: float = Field(0.16, ge=0.0, le=0.8)
    boil: float = Field(0.0, ge=0.0, le=3.0, description="hand-drawn line wobble in px")


class Shadow(BaseModel):
    model_config = ConfigDict(extra="forbid")
    opacity: float = Field(0.14, ge=0.0, le=1.0)


class Effects(BaseModel):
    model_config = ConfigDict(extra="forbid")
    intensity: float = Field(1.0, ge=0.0, le=2.0)


class Motion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    speed_scale: float = Field(1.0, ge=0.3, le=2.0)
    camera_intensity: float = Field(1.0, ge=0.0, le=2.0)


class Area(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action_area: tuple[float, float, float, float]
    subtitle_area: tuple[float, float, float, float]
    character_height: float = Field(0.5, ge=0.15, le=0.9, description="standing character / action-area height")

    @field_validator("action_area", "subtitle_area")
    @classmethod
    def _rect(cls, rect):
        x0, y0, x1, y1 = rect
        if not (0.0 <= x0 < x1 <= 1.0 and 0.0 <= y0 < y1 <= 1.0):
            raise ValueError("areas are [x0, y0, x1, y1] fractions of the frame with x0<x1 and y0<y1")
        return rect


class Composition(BaseModel):
    model_config = ConfigDict(extra="forbid")
    landscape: Area
    portrait: Area
    square: Area


class SubtitleLook(BaseModel):
    model_config = ConfigDict(extra="forbid")
    font_size_ratio: float = Field(0.052, ge=0.02, le=0.12, description="of the frame short side")
    outline: float = Field(3.0, ge=0.0, le=10.0)
    primary_color: str = "&H00FFFFFF"
    outline_color: str = "&H00000000"


class SacredLook(BaseModel):
    model_config = ConfigDict(extra="forbid")
    material: Literal["leaded_glass", "engraved_ink", "cut_paper"]
    sky: tuple[str, str, str]
    light: str
    texture: float = Field(0.15, ge=0.0, le=0.4)
    edge_light: float = Field(0.2, ge=0.0, le=0.7)
    paper_shadow: float = Field(0.0, ge=0.0, le=0.6)
    caption_scrim: float = Field(0.82, ge=0.75, le=1.0)

    @field_validator("sky")
    @classmethod
    def _sky(cls, values: tuple[str, str, str]) -> tuple[str, str, str]:
        return _hex(values[0]), _hex(values[1]), _hex(values[2])

    @field_validator("light")
    @classmethod
    def _light(cls, value: str) -> str:
        return _hex(value)


class Style(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    description: str = ""
    palette: dict[str, str]
    stroke: Stroke = Stroke()
    character: CharacterLook = CharacterLook()
    texture: Texture = Texture()
    shadow: Shadow = Shadow()
    effects: Effects = Effects()
    motion: Motion = Motion()
    composition: Composition
    subtitles: SubtitleLook = SubtitleLook()
    sacred: SacredLook | None = None

    @field_validator("palette")
    @classmethod
    def _palette(cls, palette):
        missing = [role for role in REQUIRED_ROLES if role not in palette]
        if missing:
            raise ValueError(f"palette is missing roles: {', '.join(missing)}")
        return {role: _hex(value) for role, value in palette.items()}

    def color(self, role: str) -> str:
        return self.palette[role]

    def area(self, aspect: str) -> Area:
        return getattr(self.composition, aspect)


def available() -> list[str]:
    return sorted(path.stem for path in STYLE_DIR.glob("*.json"))


def load(name_or_data: str | Path | dict[str, Any] | Style) -> Style:
    """Load a built-in style by name, a JSON file by path, a dict, or pass a Style through."""
    if isinstance(name_or_data, Style):
        return name_or_data
    if isinstance(name_or_data, dict):
        return Style.model_validate(name_or_data)
    path = Path(name_or_data)
    if not path.suffix:
        path = STYLE_DIR / f"{name_or_data}.json"
        if not path.is_file():
            raise KeyError(f"unknown style {name_or_data!r}; available: {', '.join(available())}")
    return Style.model_validate(json.loads(path.read_text(encoding="utf-8")))


def load_compiled(name: str, meta: dict) -> Style:
    """Apply a baked, validated story palette without changing the material."""
    style = load(name)
    if STORY_PALETTE not in meta:
        return style
    if not style.sacred or style.sacred.material not in {"engraved_ink", "cut_paper"}:
        raise ValueError("story palette requires a sacred engraving or cut-paper look")
    palette = json.loads(meta[STORY_PALETTE])
    if not isinstance(palette, dict) or set(palette) != set(REQUIRED_ROLES):
        raise ValueError("story palette requires exactly the eight palette roles")
    data = style.model_dump()
    data["palette"] = {role: palette[role] for role in REQUIRED_ROLES}
    data["sacred"]["sky"] = [palette[role] for role in ("bg", "shade", "ground")]
    data["sacred"]["light"] = palette["highlight"]
    return Style.model_validate(data)
