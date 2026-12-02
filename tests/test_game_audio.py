"""Unit and mastering round-trip tests for tools.game_audio (offline synthetic audio)."""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest

from tools.game_audio import mastering
from tools.game_audio.cli import generate_bundle, validate_manifest
from tools.game_audio.manifest import load_spec


def _sine_wav(path: Path, *, duration_s: float = 1.5, freq_hz: float = 220.0, pad_silence_s: float = 0.0, channels: int = 1) -> Path:
    rate = 48000
    t = np.linspace(0.0, duration_s, int(rate * duration_s), endpoint=False, dtype=np.float32)
    tone = (0.35 * np.sin(2.0 * math.pi * freq_hz * t)).astype(np.float32)
    if pad_silence_s > 0:
        pad = np.zeros(int(rate * pad_silence_s), dtype=np.float32)
        tone = np.concatenate([pad, tone, pad])
    samples = np.column_stack([tone] * channels) if channels > 1 else tone[:, None]
    return mastering.write_wav_float(path, rate, samples)


def test_load_spec_rejects_missing_derive_source(tmp_path: Path) -> None:
    spec_path = tmp_path / "bad.json"
    spec_path.write_text(
        json.dumps({
            "schema_version": 1,
            "sample_rate": 48000,
            "assets": [{
                "id": "child",
                "rel_path": "sfx/child.ogg",
                "category": "sfx",
                "mode": "derive_sfx",
                "source_cue_id": "nonexistent",
            }],
        }),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="missing source_cue_id"):
        load_spec(spec_path)


def test_mastering_trim_loop_burst_and_validate(tmp_path: Path) -> None:
    raw_voice = _sine_wav(tmp_path / "voice.wav", duration_s=1.2, freq_hz=190.0, pad_silence_s=0.6)
    trimmed = mastering.trim_silence(raw_voice, tmp_path / "trimmed.wav")
    rate, samples = mastering.read_wav_float(trimmed)
    assert rate == 48000
    assert 1.1 <= len(samples) / rate <= 1.5

    raw_amb = _sine_wav(tmp_path / "amb.wav", duration_s=5.0, freq_hz=110.0, channels=2)
    loop_wav = mastering.make_seamless_loop(raw_amb, tmp_path / "loop.wav", target_duration_s=3.5, crossfade_s=0.6, channels=2)
    loop_ogg = tmp_path / "loop.ogg"
    metrics = mastering.encode_ogg(loop_wav, loop_ogg, channels=2, target_lufs=-20.0)
    assert metrics.channels == 2
    assert 3.4 <= metrics.duration_s <= 3.6
    assert metrics.rms_db > -35.0
    assert metrics.peak_db <= 0.0

    # Derive 2 distinct SFX bursts from a multi-burst synthetic cue.
    burst0 = mastering.extract_sfx_burst(raw_amb, tmp_path / "b0.wav", slice_index=0, slice_count=2, target_duration_s=0.65, pitch_semitones=-2.0)
    burst1 = mastering.extract_sfx_burst(raw_amb, tmp_path / "b1.wav", slice_index=1, slice_count=2, target_duration_s=0.65, pitch_semitones=3.0)
    m0 = mastering.encode_ogg(burst0, tmp_path / "b0.ogg", channels=1, target_lufs=-14.0)
    m1 = mastering.encode_ogg(burst1, tmp_path / "b1.ogg", channels=1, target_lufs=-14.0)
    assert 0.45 <= m0.duration_s <= 0.90
    assert 0.40 <= m1.duration_s <= 0.80


def test_generate_bundle_resumable_cache_and_manifest_validation(tmp_path: Path) -> None:
    cache_dir = tmp_path / "cache"
    cache_dir.mkdir()
    _sine_wav(cache_dir / "base_cue.mp3.wav", duration_s=4.0, freq_hz=160.0)
    # Create exact cached files matching what driver saves.
    (cache_dir / "base_cue.mp3").write_bytes((cache_dir / "base_cue.mp3.wav").read_bytes())
    _sine_wav(cache_dir / "bark_pt.audio", duration_s=1.4, freq_hz=210.0)

    spec_path = tmp_path / "spec.json"
    spec_path.write_text(
        json.dumps({
            "schema_version": 1,
            "sample_rate": 48000,
            "assets": [
                {
                    "id": "base_cue",
                    "rel_path": "sfx/creatures/test_attack.ogg",
                    "category": "sfx",
                    "mode": "music_gen",
                    "prompt": "synthetic cue",
                    "entity_key": "toxodon",
                    "event": "attack",
                    "target_duration_s": 0.7,
                    "min_duration_s": 0.3,
                    "max_duration_s": 1.2,
                },
                {
                    "id": "derived_death",
                    "rel_path": "sfx/creatures/test_death.ogg",
                    "category": "sfx",
                    "mode": "derive_sfx",
                    "source_cue_id": "base_cue",
                    "slice_index": 1,
                    "slice_count": 2,
                    "pitch_semitones": -3.0,
                    "entity_key": "toxodon",
                    "event": "death",
                    "target_duration_s": 0.9,
                    "min_duration_s": 0.3,
                    "max_duration_s": 1.5,
                },
                {
                    "id": "bark_pt",
                    "rel_path": "voices/explorer_default/pt_br/idle_01.ogg",
                    "category": "voice",
                    "mode": "read_aloud",
                    "prompt": "A mata respira em silêncio.",
                    "locale": "pt-BR",
                    "character_id": "explorer_default",
                    "event": "idle",
                    "voice_preset": "explorer_default",
                    "min_duration_s": 0.3,
                    "max_duration_s": 4.0,
                },
            ],
        }),
        encoding="utf-8",
    )

    class _NeverCallDriver:
        def generate_music(self, *_args, **_kwargs):
            raise AssertionError("cached raw file should not invoke Gemini")

        def generate_read_aloud(self, *_args, **_kwargs):
            raise AssertionError("cached raw file should not invoke Gemini")

    out_dir = tmp_path / "out"
    manifest_path = generate_bundle(load_spec(spec_path), out_dir, cache_dir=cache_dir, driver=_NeverCallDriver())  # type: ignore[arg-type]
    count, total_bytes = validate_manifest(manifest_path, max_total_mb=2.0)
    assert count == 3
    assert total_bytes > 4096
