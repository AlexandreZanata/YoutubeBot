"""Storyboard DSL v1.0: the declarative contract an AI director (or a human) writes.

Pure data, no executable content. Unknown fields are rejected so hallucinated parameters fail at
validation time, before any frame is rendered.
"""

from __future__ import annotations

from typing import Any, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .. import SCHEMA_VERSION
from ..library.composer import Composition
from .animation import ACTIONS, CAMERA_TYPES, EASING_NAMES, TRANSITION_TYPES
from .character import CharacterDef

ID = Field(pattern=r"^[A-Za-z0-9_\-]{1,48}$")
Vec2 = tuple[float, float]


class TimeRef(BaseModel):
    """Anchor to a narration segment. The compiler converts it to real seconds."""

    model_config = ConfigDict(extra="forbid")
    segment: str
    edge: Literal["start", "end"] = "start"
    offset: float = Field(0.0, ge=-30.0, le=30.0)


Time = Union[float, TimeRef]


def _vec(value: Vec2) -> Vec2:
    if not all(-3.0 <= v <= 4.0 for v in value):
        raise ValueError("stage coordinates must be within [-3, 4]")
    return value


class NarrationSegment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = ID
    start: float = Field(ge=0.0)
    end: float = Field(ge=0.0)
    text: str = Field("", max_length=2000)

    @model_validator(mode="after")
    def _order(self):
        if self.end < self.start:
            raise ValueError("segment end precedes its start")
        return self


class Narration(BaseModel):
    model_config = ConfigDict(extra="forbid")
    segments: list[NarrationSegment] = Field(default_factory=list, max_length=20000)


class Attachment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    to: str
    point: Literal["back", "hands", "hand_r", "hand_l", "head"] = "back"


class Entity(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = ID
    kind: Literal["character", "object", "group"] | None = None
    character: str | None = None
    asset: str | None = None
    params: dict[str, Any] = Field(default_factory=dict)
    label: str | None = Field(None, max_length=24)
    position: Vec2 | None = None
    rotation: float = Field(0.0, ge=-720.0, le=720.0)
    scale: float = Field(1.0, ge=0.05, le=6.0)
    opacity: float = Field(1.0, ge=0.0, le=1.0)
    layer: int = Field(0, ge=-10, le=10)
    z: float = Field(0.0, ge=-100.0, le=100.0)
    facing: Literal["left", "right"] | None = None
    emotion: str = "neutral"
    parent: str | None = None
    attach: Attachment | None = None
    from_previous: bool = False

    @field_validator("position")
    @classmethod
    def _position(cls, value):
        return None if value is None else _vec(value)

    @model_validator(mode="after")
    def _kind(self):
        inferred = "character" if self.character else "object" if self.asset else None
        if self.kind is None:
            self.kind = inferred
        if self.kind is None:
            raise ValueError("entity needs `character`, `asset`, or kind='group'")
        if inferred and inferred != self.kind:
            raise ValueError(f"entity declares kind={self.kind!r} but has {'character' if self.character else 'asset'} set")
        if self.character and self.asset:
            raise ValueError("an entity cannot have both `character` and `asset`")
        return self


class Key(BaseModel):
    model_config = ConfigDict(extra="forbid")
    t: float = Field(ge=0.0, le=3600.0)
    v: float | Vec2
    ease: str = "linear"


class Action(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str | None = Field(None, pattern=r"^[A-Za-z0-9_\-]{1,48}$")
    target: str
    type: str
    start: Time = 0.0
    duration: float | None = Field(None, gt=0.0, le=3600.0)
    end: Time | None = None
    ease: str | None = None
    to: float | Vec2 | None = None
    value: float | str | None = None
    name: str | None = Field(None, max_length=48, pattern=r"^[A-Za-z_][A-Za-z0-9_]*$")
    on: str | None = None
    at: Vec2 | str | None = None
    object: str | None = None
    point: Literal["back", "hands", "hand_r", "hand_l", "head"] | None = None
    hold: bool | None = None
    intensity: float | None = Field(None, ge=0.0, le=1.0)
    property: Literal["position", "rotation", "scale", "opacity"] | None = None
    keys: list[Key] | None = Field(None, min_length=2, max_length=64)

    @field_validator("type")
    @classmethod
    def _type(cls, value):
        if value not in ACTIONS:
            raise ValueError(f"unknown action type {value!r}; supported: {', '.join(sorted(ACTIONS))}")
        return value

    @field_validator("ease")
    @classmethod
    def _ease(cls, value):
        if value is not None and value not in EASING_NAMES:
            raise ValueError(f"unknown easing {value!r}; supported: {', '.join(EASING_NAMES)}")
        return value

    @field_validator("to")
    @classmethod
    def _to(cls, value):
        if value is None or isinstance(value, (int, float)):
            return value
        return _vec(value)

    @field_validator("at")
    @classmethod
    def _at(cls, value):
        return _vec(value) if isinstance(value, tuple) else value


class CameraMove(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: str = "static"
    start: Time = 0.0
    duration: float | None = Field(None, gt=0.0, le=3600.0)
    end: Time | None = None
    amount: float | None = Field(None, ge=0.0, le=3.0)
    target: str | None = None
    targets: list[str] | None = Field(None, min_length=1, max_length=80)
    at: Vec2 | None = None
    strength: float | None = Field(None, ge=0.0, le=1.0)
    ease: str | None = None

    @field_validator("type")
    @classmethod
    def _type(cls, value):
        if value not in CAMERA_TYPES:
            raise ValueError(f"unknown camera type {value!r}; supported: {', '.join(CAMERA_TYPES)}")
        return value

    @field_validator("ease")
    @classmethod
    def _ease(cls, value):
        if value is not None and value not in EASING_NAMES:
            raise ValueError(f"unknown easing {value!r}")
        return value


class Transition(BaseModel):
    """How a scene enters, from the previous scene (or from the background for the first one)."""

    model_config = ConfigDict(extra="forbid")
    type: str = "fade"
    duration: float = Field(0.5, ge=0.0, le=2.5)
    ease: str | None = None
    at: Vec2 | str | None = None

    @field_validator("type")
    @classmethod
    def _type(cls, value):
        if value not in TRANSITION_TYPES:
            raise ValueError(f"unknown transition {value!r}; supported: {', '.join(TRANSITION_TYPES)}")
        return value

    @field_validator("ease")
    @classmethod
    def _ease(cls, value):
        if value is not None and value not in EASING_NAMES:
            raise ValueError(f"unknown easing {value!r}; supported: {', '.join(EASING_NAMES)}")
        return value

    @field_validator("at")
    @classmethod
    def _at(cls, value):
        return _vec(value) if isinstance(value, tuple) else value


class EnvironmentSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")
    asset: str
    params: dict[str, Any] = Field(default_factory=dict)


class SceneNarration(BaseModel):
    model_config = ConfigDict(extra="forbid")
    segments: list[str] = Field(min_length=1, max_length=2000)


class Scene(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = ID
    start: Time | None = None
    end: Time | None = None
    narration: SceneNarration | None = None
    environment: Union[str, EnvironmentSpec] = "minimal"
    entities: list[Entity] = Field(default_factory=list, max_length=80)
    actions: list[Action] = Field(default_factory=list, max_length=600)
    camera: Union[CameraMove, list[CameraMove], None] = None
    camera_start: Literal["reset", "continue"] = "reset"
    transition: Transition | None = None
    composition: Composition | None = None

    def camera_moves(self) -> list[CameraMove]:
        if self.camera is None:
            return []
        return [self.camera] if isinstance(self.camera, CameraMove) else list(self.camera)

    def environment_spec(self) -> EnvironmentSpec:
        env = self.environment
        return EnvironmentSpec(asset=env) if isinstance(env, str) else env


class Storyboard(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: Literal["1.0"] = SCHEMA_VERSION
    title: str = Field("Untitled", max_length=200)
    seed: int = Field(0, ge=0, le=2**31 - 1)
    style: str = "minimalist_ink"
    duration: float | None = Field(None, gt=0.0, le=10800.0)
    characters: dict[str, CharacterDef] = Field(default_factory=dict)
    scenes: list[Scene] = Field(min_length=1, max_length=3000)
    narration: Narration | None = None
    meta: dict[str, str] = Field(default_factory=dict)

    @field_validator("characters")
    @classmethod
    def _character_ids(cls, value):
        import re
        for key in value:
            if not re.fullmatch(r"[A-Za-z0-9_\-]{1,48}", key):
                raise ValueError(f"invalid character id {key!r}")
        return value


def json_schema() -> dict:
    return Storyboard.model_json_schema()
