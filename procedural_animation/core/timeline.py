"""Compiled, absolute-time timeline: the renderer's only input.

Everything here is plain data (JSON round-trippable) so a worker process, a cache key and a future
native renderer all consume exactly the same description.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from typing import Any

from .. import RENDERER_VERSION, SCHEMA_VERSION


@dataclass
class Segment:
    id: str
    start: float
    end: float
    text: str = ""


class SegmentIndex:
    """Narration segments by id, used to turn segment references into real seconds."""

    def __init__(self, segments: list[dict] | list[Segment] | None = None):
        self._by_id: dict[str, Segment] = {}
        for i, raw in enumerate(segments or []):
            seg = raw if isinstance(raw, Segment) else Segment(
                str(raw.get("id", f"seg_{i + 1:03d}")), float(raw["start"]), float(raw["end"]), str(raw.get("text", "")))
            self._by_id[seg.id] = seg

    def __contains__(self, segment_id: str) -> bool:
        return segment_id in self._by_id

    def __bool__(self) -> bool:
        return bool(self._by_id)

    def get(self, segment_id: str) -> Segment:
        return self._by_id[segment_id]

    def all(self) -> list[Segment]:
        return list(self._by_id.values())

    @property
    def end(self) -> float:
        return max((s.end for s in self._by_id.values()), default=0.0)


def number_segments(raw_segments: list[dict]) -> list[dict]:
    """Give transcript segments stable ids (``seg_001`` ...) when they have none."""
    out = []
    for i, seg in enumerate(raw_segments):
        out.append({"id": str(seg.get("id_label") or f"seg_{i + 1:03d}"), "start": float(seg["start"]),
                    "end": float(seg["end"]), "text": str(seg.get("text", "")).strip()})
    return out


@dataclass
class CompiledEntity:
    id: str
    kind: str                       # "character" | "object" | "group"
    character: str | None = None
    asset: str | None = None
    params: dict = field(default_factory=dict)
    label: str | None = None
    parent: str | None = None
    layer: int = 0
    z: float = 0.0
    weight: float = 0.0
    seed_key: str = ""
    init: dict = field(default_factory=dict)  # resolved initial state (position, facing, emotion, attached...)


@dataclass
class CompiledAction:
    target: str
    type: str
    t0: float
    t1: float
    ease: str
    params: dict = field(default_factory=dict)  # fully resolved: from/to states are explicit


@dataclass
class CompiledCamera:
    type: str
    t0: float
    t1: float
    ease: str
    params: dict = field(default_factory=dict)


@dataclass
class CompiledScene:
    id: str
    t0: float
    t1: float
    environment: dict
    entities: list[CompiledEntity]
    actions: list[CompiledAction]
    camera: list[CompiledCamera]
    transition: dict
    camera_start: str = "reset"
    fingerprint: str = ""


@dataclass
class CompiledTimeline:
    schema_version: str
    renderer_version: str
    seed: int
    style: str
    title: str
    duration: float
    characters: dict
    scenes: list[CompiledScene]
    meta: dict = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), sort_keys=True, ensure_ascii=False, indent=1)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CompiledTimeline":
        scenes = [CompiledScene(
            id=s["id"], t0=s["t0"], t1=s["t1"], environment=s["environment"],
            entities=[CompiledEntity(**e) for e in s["entities"]],
            actions=[CompiledAction(**a) for a in s["actions"]],
            camera=[CompiledCamera(**c) for c in s["camera"]],
            transition=s["transition"], camera_start=s.get("camera_start", "reset"), fingerprint=s.get("fingerprint", ""))
            for s in data["scenes"]]
        return cls(data["schema_version"], data["renderer_version"], data["seed"], data["style"], data["title"],
                   data["duration"], data["characters"], scenes, data.get("meta", {}))

    @classmethod
    def from_json(cls, text: str) -> "CompiledTimeline":
        return cls.from_dict(json.loads(text))

    def fingerprint(self) -> str:
        return hashlib.sha256(self.to_json().encode()).hexdigest()[:16]

    def scene_at(self, t: float) -> int:
        """Index of the scene that owns absolute time ``t``."""
        for i, scene in enumerate(self.scenes):
            if t < scene.t1:
                return i
        return len(self.scenes) - 1


def scene_fingerprint(scene: CompiledScene) -> str:
    payload = json.dumps({"s": asdict(scene) | {"fingerprint": ""}}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


__all__ = ["CompiledAction", "CompiledCamera", "CompiledEntity", "CompiledScene", "CompiledTimeline",
           "Segment", "SegmentIndex", "number_segments", "scene_fingerprint", "RENDERER_VERSION", "SCHEMA_VERSION"]
