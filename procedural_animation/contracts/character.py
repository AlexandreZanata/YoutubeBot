"""Persistent character identity: the only knobs a storyboard has over a character's body."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Appearance(BaseModel):
    """Body parameters fixed for the whole video. Entities cannot override them, so a character's
    size, proportions and line weight never drift between scenes."""

    model_config = ConfigDict(extra="forbid")
    body_scale: float = Field(1.0, ge=0.5, le=1.8, description="size relative to the standard figure")
    stroke_width: float | None = Field(None, ge=1.0, le=14.0, description="px at 1080 short side; default: style")
    head_scale: float = Field(1.0, ge=0.8, le=1.35)
    limb_length: float = Field(1.0, ge=0.85, le=1.15)


class CharacterDef(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: Literal["stickman"] = "stickman"
    name: str | None = Field(None, max_length=40)
    outfit: Literal["none", "engineer"] = "none"
    appearance: Appearance = Appearance()
