"""Typed audio specification and output manifest schemas for game audio assets."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

AudioCategory = Literal["ambient", "sfx", "voice"]
GeneratorMode = Literal["music_gen", "read_aloud", "derive_sfx"]

DEFAULT_LUFS: dict[str, float] = {
    "ambient": -20.0,
    "sfx": -14.0,
    "voice": -16.0,
}


@dataclass(frozen=True)
class AudioAssetSpec:
    """Declarative specification for one mastered game audio asset."""

    id: str
    rel_path: str
    category: AudioCategory
    mode: GeneratorMode
    prompt: str = ""
    locale: str = ""
    character_id: str = ""
    entity_key: str = ""
    event: str = ""
    region_key: str = ""
    target_lufs: float | None = None
    channels: int | None = None
    target_duration_s: float | None = None
    min_duration_s: float = 0.20
    max_duration_s: float = 45.0
    slice_index: int = 0
    slice_count: int = 1
    source_cue_id: str = ""
    pitch_semitones: float = 0.0
    voice_preset: str = ""
    loop_crossfade_s: float = 2.5

    @property
    def resolved_lufs(self) -> float:
        return self.target_lufs if self.target_lufs is not None else DEFAULT_LUFS[self.category]

    @property
    def resolved_channels(self) -> int:
        if self.channels is not None:
            return self.channels
        return 2 if self.category == "ambient" else 1


@dataclass(frozen=True)
class AudioBundleSpec:
    """Complete game audio bundle spec loaded from JSON."""

    schema_version: int
    sample_rate: int
    assets: list[AudioAssetSpec]


@dataclass(frozen=True)
class AudioManifestEntry:
    """Validated metadata for one emitted OGG asset in `manifest.json`."""

    id: str
    path: str
    category: AudioCategory
    entity_key: str
    event: str
    locale: str
    character_id: str
    region_key: str
    duration_s: float
    sample_rate: int
    channels: int
    rms_db: float
    peak_db: float
    size_bytes: int
    sha256: str
    generator_mode: str


@dataclass(frozen=True)
class AudioManifest:
    """Complete output `manifest.json` shipped alongside `assets/audio/`."""

    schema_version: int = 1
    assets: list[AudioManifestEntry] = field(default_factory=list)


def load_spec(path: Path) -> AudioBundleSpec:
    """Load and validate a game audio specification JSON file."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("Audio spec root must be a JSON object")
    schema_version = int(raw.get("schema_version", 1))
    sample_rate = int(raw.get("sample_rate", 48000))
    if sample_rate <= 0:
        raise ValueError(f"Invalid sample_rate {sample_rate}")
    items = raw.get("assets")
    if not isinstance(items, list) or not items:
        raise ValueError("Audio spec must declare a non-empty 'assets' array")

    seen_ids: set[str] = set()
    seen_paths: set[str] = set()
    specs: list[AudioAssetSpec] = []
    for entry in items:
        spec = _parse_asset(entry)
        if spec.id in seen_ids:
            raise ValueError(f"Duplicate audio asset id {spec.id!r}")
        if spec.rel_path in seen_paths:
            raise ValueError(f"Duplicate rel_path {spec.rel_path!r}")
        seen_ids.add(spec.id)
        seen_paths.add(spec.rel_path)
        specs.append(spec)

    id_set = {s.id for s in specs}
    for spec in specs:
        if spec.mode == "derive_sfx" and spec.source_cue_id not in id_set:
            raise ValueError(
                f"Asset {spec.id!r} references missing source_cue_id {spec.source_cue_id!r}"
            )
    return AudioBundleSpec(schema_version=schema_version, sample_rate=sample_rate, assets=specs)


def _parse_asset(entry: Any) -> AudioAssetSpec:
    if not isinstance(entry, dict):
        raise ValueError("Each asset entry must be a JSON object")
    asset_id = str(entry["id"]).strip()
    rel_path = str(entry["rel_path"]).strip()
    category = entry["category"]
    mode = entry["mode"]
    if not asset_id or not rel_path:
        raise ValueError("Asset 'id' and 'rel_path' must be non-empty")
    if category not in ("ambient", "sfx", "voice"):
        raise ValueError(f"Unsupported category {category!r} for {asset_id!r}")
    if mode not in ("music_gen", "read_aloud", "derive_sfx"):
        raise ValueError(f"Unsupported mode {mode!r} for {asset_id!r}")
    if mode in ("music_gen", "read_aloud") and not str(entry.get("prompt", "")).strip():
        raise ValueError(f"Asset {asset_id!r} with mode {mode!r} requires a non-empty prompt")
    if mode == "read_aloud" and not str(entry.get("locale", "")).strip():
        raise ValueError(f"Voice asset {asset_id!r} requires 'locale'")
    return AudioAssetSpec(
        id=asset_id,
        rel_path=rel_path,
        category=category,
        mode=mode,
        prompt=str(entry.get("prompt", "")),
        locale=str(entry.get("locale", "")),
        character_id=str(entry.get("character_id", "")),
        entity_key=str(entry.get("entity_key", "")),
        event=str(entry.get("event", "")),
        region_key=str(entry.get("region_key", "")),
        target_lufs=float(entry["target_lufs"]) if entry.get("target_lufs") is not None else None,
        channels=int(entry["channels"]) if entry.get("channels") is not None else None,
        target_duration_s=(
            float(entry["target_duration_s"]) if entry.get("target_duration_s") is not None else None
        ),
        min_duration_s=float(entry.get("min_duration_s", 0.20)),
        max_duration_s=float(entry.get("max_duration_s", 45.0)),
        slice_index=int(entry.get("slice_index", 0)),
        slice_count=int(entry.get("slice_count", 1)),
        source_cue_id=str(entry.get("source_cue_id", "")),
        pitch_semitones=float(entry.get("pitch_semitones", 0.0)),
        voice_preset=str(entry.get("voice_preset", "")),
        loop_crossfade_s=float(entry.get("loop_crossfade_s", 2.5)),
    )


def file_sha256(path: Path) -> str:
    """Compute hex SHA-256 of a file cleanly."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_manifest(path: Path, entries: list[AudioManifestEntry]) -> Path:
    """Write canonical sorted `manifest.json` alongside emitted `.ogg` files."""
    ordered = sorted(entries, key=lambda e: e.id)
    payload = {
        "schema_version": 1,
        "assets": [
            {
                "id": e.id,
                "path": e.path,
                "category": e.category,
                "entity_key": e.entity_key,
                "event": e.event,
                "locale": e.locale,
                "character_id": e.character_id,
                "region_key": e.region_key,
                "duration_s": round(e.duration_s, 3),
                "sample_rate": e.sample_rate,
                "channels": e.channels,
                "rms_db": round(e.rms_db, 2),
                "peak_db": round(e.peak_db, 2),
                "size_bytes": e.size_bytes,
                "sha256": e.sha256,
                "generator_mode": e.generator_mode,
            }
            for e in ordered
        ],
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path
