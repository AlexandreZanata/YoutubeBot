"""Studio mastering pipeline for Gemini-generated ambient loops, SFX bursts, and voices."""

from __future__ import annotations

import json
import math
import subprocess
import tempfile
import wave
from dataclasses import dataclass
from pathlib import Path

import numpy as np


@dataclass(frozen=True)
class AudioMetrics:
    """Measured acoustic metrics of a mastered `.ogg` game audio asset."""

    duration_s: float
    sample_rate: int
    channels: int
    rms_db: float
    peak_db: float
    size_bytes: int


def _run(command: list[str], *, timeout: int = 180) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
    if result.returncode != 0:
        raise RuntimeError(
            f"Command failed ({command[0]}): {(result.stderr or result.stdout)[-300:]}"
        )
    return result


def decode_to_wav(
    source: Path,
    dest_wav: Path,
    *,
    sample_rate: int = 48000,
    channels: int = 1,
) -> Path:
    """Decode any browser/Gemini media file into PCM16 WAV at uniform sample rate."""
    dest_wav.parent.mkdir(parents=True, exist_ok=True)
    _run([
        "ffmpeg", "-y", "-v", "error", "-i", str(source),
        "-vn", "-ar", str(sample_rate), "-ac", str(channels),
        "-c:a", "pcm_s16le", str(dest_wav),
    ])
    return dest_wav


def read_wav_float(path: Path) -> tuple[int, np.ndarray]:
    """Read PCM16 WAV into float32 numpy array shaped `(frames, channels)` in `[-1.0, 1.0]`."""
    with wave.open(str(path), "rb") as wf:
        rate = wf.getframerate()
        channels = wf.getnchannels()
        raw = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16)
    samples = raw.astype(np.float32) / 32768.0
    if channels > 1:
        samples = samples.reshape(-1, channels)
    else:
        samples = samples.reshape(-1, 1)
    return rate, samples


def write_wav_float(path: Path, rate: int, samples: np.ndarray) -> Path:
    """Write float32 `(frames, channels)` samples cleanly as PCM16 WAV."""
    path.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(samples, -0.9999, 0.9999)
    pcm = (clipped * 32767.0).astype(np.int16)
    channels = 1 if pcm.ndim == 1 else pcm.shape[1]
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(pcm.tobytes())
    return path


def apply_micro_fades(samples: np.ndarray, rate: int, *, fade_in_ms: float = 8.0, fade_out_ms: float = 25.0) -> np.ndarray:
    """Apply smooth raised-cosine fade-in/fade-out edges to prevent zero-crossing clicks."""
    out = samples.copy()
    n_in = min(len(out) // 3, int(rate * fade_in_ms / 1000.0))
    n_out = min(len(out) // 3, int(rate * fade_out_ms / 1000.0))
    if n_in > 1:
        ramp = 0.5 * (1.0 - np.cos(np.linspace(0.0, math.pi, n_in, dtype=np.float32)))
        out[:n_in] *= ramp[:, None]
    if n_out > 1:
        ramp = 0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, n_out, dtype=np.float32)))
        out[-n_out:] *= ramp[:, None]
    return out


def trim_silence(
    source: Path,
    dest_wav: Path,
    *,
    sample_rate: int = 48000,
    channels: int = 1,
    max_duration_s: float | None = None,
) -> Path:
    """Trim leading and trailing silence (`-42 dB`) and optionally cap duration."""
    with tempfile.TemporaryDirectory() as tmp:
        raw_wav = Path(tmp) / "decoded.wav"
        decode_to_wav(source, raw_wav, sample_rate=sample_rate, channels=channels)
        rate, samples = read_wav_float(raw_wav)

    mono_env = np.max(np.abs(samples), axis=1)
    win = max(1, int(rate * 0.02))
    kernel = np.ones(win, dtype=np.float32) / win
    smooth = np.convolve(mono_env, kernel, mode="same")
    thresh = 10.0 ** (-42.0 / 20.0)
    active = np.flatnonzero(smooth >= thresh)
    if len(active) > 0:
        pad = int(rate * 0.06)
        start = max(0, int(active[0]) - pad)
        end = min(len(samples), int(active[-1]) + pad)
        trimmed = samples[start:end]
    else:
        trimmed = samples

    if max_duration_s is not None:
        max_frames = max(1, int(rate * max_duration_s))
        if len(trimmed) > max_frames:
            trimmed = trimmed[:max_frames]

    faded = apply_micro_fades(trimmed, rate, fade_in_ms=10.0, fade_out_ms=30.0)
    return write_wav_float(dest_wav, rate, faded)


def make_seamless_loop(
    source: Path,
    dest_wav: Path,
    *,
    target_duration_s: float = 28.0,
    crossfade_s: float = 2.5,
    sample_rate: int = 48000,
    channels: int = 2,
) -> Path:
    """Produce a click-free seamless stereo ambient loop using an equal-power crossfade."""
    with tempfile.TemporaryDirectory() as tmp:
        clean_wav = Path(tmp) / "clean.wav"
        trim_silence(source, clean_wav, sample_rate=sample_rate, channels=channels)
        rate, samples = read_wav_float(clean_wav)

    fade_frames = max(int(rate * 0.2), int(rate * crossfade_s))
    target_frames = max(fade_frames * 2 + 1, int(rate * target_duration_s))
    needed = target_frames + fade_frames

    # Tile with slight crossfade overlap if source is shorter than needed + crossfade.
    while len(samples) < needed:
        ov = min(fade_frames, len(samples) // 3)
        if ov < 16:
            samples = np.concatenate([samples, samples], axis=0)
            continue
        t = np.linspace(0.0, math.pi * 0.5, ov, dtype=np.float32)[:, None]
        blended = samples[-ov:] * np.cos(t) + samples[:ov] * np.sin(t)
        samples = np.concatenate([samples[:-ov], blended, samples[ov:]], axis=0)

    head = samples[:target_frames].copy()
    tail = samples[target_frames : target_frames + fade_frames]
    t = np.linspace(0.0, math.pi * 0.5, fade_frames, dtype=np.float32)[:, None]
    head[:fade_frames] = head[:fade_frames] * np.sin(t) + tail * np.cos(t)
    return write_wav_float(dest_wav, rate, head)


def extract_sfx_burst(
    source: Path,
    dest_wav: Path,
    *,
    slice_index: int = 0,
    slice_count: int = 1,
    target_duration_s: float = 0.85,
    pitch_semitones: float = 0.0,
    sample_rate: int = 48000,
) -> Path:
    """Extract one distinct punchy SFX burst from a Gemini audio track and optionally pitch-shape."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        raw_wav = tmp_dir / "src.wav"
        decode_to_wav(source, raw_wav, sample_rate=sample_rate, channels=1)
        rate, samples = read_wav_float(raw_wav)

        n = len(samples)
        count = max(1, slice_count)
        idx = max(0, min(slice_index, count - 1))
        seg_len = max(1, n // count)
        seg_start = idx * seg_len
        seg_end = n if idx == count - 1 else (idx + 1) * seg_len
        seg = samples[seg_start:seg_end]

        win = max(1, int(rate * 0.04))
        hop = max(1, int(rate * 0.01))
        target_frames = max(int(rate * 0.25), int(rate * target_duration_s))

        if len(seg) > target_frames:
            # Find highest-energy window of length `target_frames` inside this segment.
            energy = np.convolve(np.abs(seg[:, 0]) ** 2, np.ones(target_frames, dtype=np.float32), mode="valid")
            if len(energy) > 0:
                best_start = int(np.argmax(energy))
            else:
                best_start = 0
            # Back up slightly so sharp attack transients aren't clipped.
            onset_search_start = max(0, best_start - int(rate * 0.08))
            thresh = float(np.max(np.abs(seg[best_start : best_start + win, 0]))) * 0.18
            onset = onset_search_start
            for p in range(onset_search_start, best_start + hop, max(1, hop // 2)):
                if p < len(seg) and abs(float(seg[p, 0])) >= thresh:
                    onset = max(0, p - int(rate * 0.015))
                    break
            end = min(len(seg), onset + target_frames)
            burst = seg[onset:end]
        else:
            burst = seg

        faded = apply_micro_fades(burst, rate, fade_in_ms=6.0, fade_out_ms=45.0)
        burst_wav = tmp_dir / "burst.wav"
        write_wav_float(burst_wav, rate, faded)

        if abs(pitch_semitones) > 0.05:
            ratio = 2.0 ** (pitch_semitones / 12.0)
            shifted_rate = max(8000, int(round(rate * ratio)))
            _run([
                "ffmpeg", "-y", "-v", "error", "-i", str(burst_wav),
                "-af", f"asetrate={shifted_rate},aresample={rate}",
                "-ar", str(rate), "-ac", "1", "-c:a", "pcm_s16le", str(dest_wav),
            ])
        else:
            dest_wav.parent.mkdir(parents=True, exist_ok=True)
            write_wav_float(dest_wav, rate, faded)
    return dest_wav


def apply_voice_preset(in_wav: Path, out_wav: Path, preset: str) -> Path:
    """Apply subtle studio EQ + compression voice shaping per character profile."""
    if not preset:
        if in_wav != out_wav:
            out_wav.parent.mkdir(parents=True, exist_ok=True)
            out_wav.write_bytes(in_wav.read_bytes())
        return out_wav
    filters = {
        "explorer_default": "highpass=f=85,equalizer=f=3200:t=q:w=1.2:g=2.0,acompressor=threshold=-18dB:ratio=2.5:attack=10:release=120",
        "explorer_deep": "highpass=f=75,equalizer=f=180:t=q:w=1.0:g=2.5,equalizer=f=2800:t=q:w=1.2:g=1.5,acompressor=threshold=-18dB:ratio=2.5:attack=10:release=120",
    }
    af = filters.get(preset, filters["explorer_default"])
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    _run([
        "ffmpeg", "-y", "-v", "error", "-i", str(in_wav),
        "-af", af, "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(out_wav),
    ])
    return out_wav


def encode_ogg(
    in_wav: Path,
    out_ogg: Path,
    *,
    channels: int = 1,
    target_lufs: float = -16.0,
    sample_rate: int = 48000,
    vorbis_quality: int = 4,
) -> AudioMetrics:
    """Normalize loudness cleanly (EBU R128 + limiter) and encode OGG Vorbis."""
    out_ogg.parent.mkdir(parents=True, exist_ok=True)
    _run([
        "ffmpeg", "-y", "-v", "error", "-i", str(in_wav),
        "-af", f"loudnorm=I={target_lufs:.1f}:TP=-1.5:LRA=11",
        "-ar", str(sample_rate), "-ac", str(channels),
        "-c:a", "libvorbis", "-q:a", str(vorbis_quality),
        str(out_ogg),
    ])
    return probe_audio(out_ogg)


def probe_audio(path: Path) -> AudioMetrics:
    """Verify OGG stream properties, duration, RMS, and true peak using ffprobe/ffmpeg."""
    info_raw = _run([
        "ffprobe", "-v", "error", "-show_entries", "stream=sample_rate,channels:format=duration,size",
        "-of", "json", str(path),
    ]).stdout
    info = json.loads(info_raw)
    stream = info["streams"][0]
    fmt = info["format"]

    vol_proc = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(path), "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True, text=True, timeout=60,
    )
    rms_db = -90.0
    peak_db = -90.0
    for line in vol_proc.stderr.splitlines():
        if "mean_volume:" in line:
            rms_db = float(line.split("mean_volume:", 1)[1].split(" dB", 1)[0].strip())
        elif "max_volume:" in line:
            peak_db = float(line.split("max_volume:", 1)[1].split(" dB", 1)[0].strip())

    return AudioMetrics(
        duration_s=float(fmt["duration"]),
        sample_rate=int(stream["sample_rate"]),
        channels=int(stream["channels"]),
        rms_db=rms_db,
        peak_db=peak_db,
        size_bytes=int(fmt["size"]),
    )
