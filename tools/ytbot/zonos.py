"""Local ZONOS3-Mini narration (GGML/CUDA server) replacing web Read-aloud capture.

Owner-approved voices (2026-12-09 listening test, samples in ~/Downloads/ZONOS3-Mini-Resultados):
- 01_pt_documentario_cientifico_M: Thiago (pt-BR) authoritative/clear, speaking_rate 12
- 03_pt_agro_tecnico_M:            Thiago (pt-BR) conversational delivery
- 05_en_documentario_historico_M:  Thaddeus (en-US) authoritative, speaking_rate 12

Mapping: Zaflas (the only pt-BR channel) uses Thiago — documentary profile for long
videos, conversational agro profile for Shorts. Sepia Atlas and Bathylora use the
English documentary profile. Every other English channel uses Thaddeus with the
neutral delivery. ChatGPT/Gemini web remain for scripts and images only; audio is
generated exclusively here, locally and offline once the server is running.

Server: ~/zonos3-mini-lab/start-server.sh (override with $ZONOS3_BASE_URL).
Output is narration.aac (AAC encode of the 44.1 kHz WAV segments), matching the
existing render/transcribe expectations. No post-speedup is ever applied here;
channel-mandated slowdowns (documentary 0.9x) stay in their own render step.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
import wave
from pathlib import Path

from . import channels as channel_profiles

BASE_URL = os.environ.get("ZONOS3_BASE_URL", "http://127.0.0.1:1919")
CHUNK_CHARS = 600
SEED = 42

THIAGO_PT_M = "default_4562e98e005b69cc"    # gguf/voices/Portuguese/Thiago_pt_M_1
THADDEUS_EN_M = "default_3c00e421e684f949"  # gguf/voices/English/Thaddeus_en-announcervoice_M_1

DOCUMENTARY_CHANNELS = ("sepia-atlas", "bathylora")


class ZonosUnavailable(RuntimeError):
    """The local ZONOS3 server is not reachable; web-audio fallback is not allowed."""


def profile_for_channel(slug: str | None, *, kind: str = "long") -> dict:
    """Approved voice/profile for a channel. Zaflas is the only pt-BR channel."""
    channel = channel_profiles.CHANNELS.get(slug) if slug else None
    language = channel.language if channel else "en"
    if language == "pt-BR":
        if kind == "short":
            return {"voice_id": THIAGO_PT_M, "language": "pt_br", "kind": kind,
                    "controls": {"delivery.conversational": 1.0}, "condition_values": None,
                    "sample": "03_pt_agro_tecnico_M"}
        return {"voice_id": THIAGO_PT_M, "language": "pt_br", "kind": kind,
                "controls": {"texture.authoritative": 1.5, "mood.clarity": 1.0},
                "condition_values": {"speaking_rate": 12}, "sample": "01_pt_documentario_cientifico_M"}
    if slug in DOCUMENTARY_CHANNELS:
        return {"voice_id": THADDEUS_EN_M, "language": "en_us", "kind": kind,
                "controls": {"texture.authoritative": 1.5},
                "condition_values": {"speaking_rate": 12}, "sample": "05_en_documentario_historico_M"}
    return {"voice_id": THADDEUS_EN_M, "language": "en_us", "kind": kind,
            "controls": None, "condition_values": None, "sample": "05_en_documentario_historico_M (voz, entrega neutra)"}


def chunk_text(text: str, max_chars: int = CHUNK_CHARS) -> list[str]:
    """Split on paragraph/sentence boundaries so long scripts keep one voice throughout."""
    sentences: list[str] = []
    for paragraph in re.split(r"\n\s*\n", text):
        paragraph = re.sub(r"\s+", " ", paragraph).strip()
        if paragraph:
            sentences += [s.strip() for s in re.split(r"(?<=[.!?…])\s+(?=[\"'(\[]?[A-ZÀ-Þ0-9])", paragraph) if s.strip()]
    chunks: list[str] = []
    current = ""
    for sentence in sentences:
        if len(sentence) > max_chars:  # oversized sentence: split on clause punctuation
            pieces = [p for p in re.split(r"(?<=[,;:])\s+", sentence) if p.strip()]
            for piece in pieces:
                if current and len(current) + 1 + len(piece) > max_chars:
                    chunks.append(current)
                    current = piece
                else:
                    current = f"{current} {piece}".strip()
            continue
        if current and len(current) + 1 + len(sentence) > max_chars:
            chunks.append(current)
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
    if current:
        chunks.append(current)
    return chunks


# Seconds to wait before each new attempt after the server stops answering. A supervised restart
# (systemd Restart=on-failure, see docs/ZONOS-NARRATION.md) is back within about 15 s; the CUDA abort of
# 2026-12-10 otherwise failed every narration in flight.
RETRY_WAITS = (10, 20, 40, 60, 90)


def _http_post_wav(base_url: str, payload: dict) -> bytes:
    for wait in (*RETRY_WAITS, None):
        request = urllib.request.Request(base_url.rstrip("/") + "/v2/generate",
                                         data=json.dumps(payload).encode("utf-8"),
                                         headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=3600) as response:
                return response.read()
        except urllib.error.HTTPError as error:  # the server answered: not a crash, never retried
            detail = error.read().decode("utf-8", "replace")[:500]
            raise RuntimeError(f"ZONOS3 /v2/generate failed ({error.code}): {detail}") from error
        except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
            if wait is None:
                raise ZonosUnavailable(
                    f"ZONOS3 server unreachable at {base_url} ({error}); start it with "
                    "~/zonos3-mini-lab/start-server.sh or set ZONOS3_BASE_URL") from error
            print(f"[zonos] server not answering ({error}); retrying in {wait}s", flush=True)
            time.sleep(wait)


def _check_server(base_url: str) -> None:
    for wait in (*RETRY_WAITS, None):
        try:
            with urllib.request.urlopen(base_url.rstrip("/") + "/v2/health", timeout=10) as response:
                if response.status != 200:
                    raise ZonosUnavailable(f"ZONOS3 health check at {base_url} returned {response.status}")
                return
        except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
            if wait is None:
                raise ZonosUnavailable(
                    f"ZONOS3 server unreachable at {base_url} ({error}); start it with "
                    "~/zonos3-mini-lab/start-server.sh or set ZONOS3_BASE_URL") from error
            print(f"[zonos] server not answering ({error}); retrying in {wait}s", flush=True)
            time.sleep(wait)


def narrate(text: str, destination: Path, *, channel_slug: str | None = None,
            language: str | None = None, kind: str = "long", seed: int = SEED,
            generate_wav=None, base_url: str | None = None) -> Path:
    """Generate destination (AAC) from text with the channel's approved ZONOS voice."""
    if not text or not text.strip():
        raise ValueError("narration text is empty")
    profile = profile_for_channel(channel_slug, kind=kind)
    if language:
        profile = {**profile, "language": "pt_br" if language == "pt-BR" else language}
    chunks = chunk_text(text)
    if not chunks:
        raise ValueError("narration text produced no speakable chunks")
    base = base_url or BASE_URL
    post = generate_wav or _http_post_wav
    if generate_wav is None:
        _check_server(base)
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix=".zonos-") as tmp:
        segments = []
        for index, chunk in enumerate(chunks):
            payload = {"text": chunk, "language": profile["language"], "stream": False,
                       "format": "wav", "seed": seed + index,
                       "speaker_embedding_id": profile["voice_id"], "speaker_mode": "embedding"}
            if profile["controls"]:
                payload["controls"] = profile["controls"]
            if profile["condition_values"]:
                payload["condition_values"] = profile["condition_values"]
            data = post(base, payload) if generate_wav is None else generate_wav(payload)
            segment = Path(tmp) / f"seg_{index:04d}.wav"
            segment.write_bytes(data)
            segments.append(segment)
        concat_list = Path(tmp) / "concat.txt"
        concat_list.write_text("".join(f"file '{s.resolve()}'\n" for s in segments), encoding="utf-8")
        raw_wav = Path(tmp) / "narration.wav"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
                        "-i", str(concat_list), "-c", "copy", str(raw_wav)], check=True)
        tmp_aac = destination.parent / (destination.name + ".zonos-tmp.aac")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(raw_wav),
                        "-c:a", "aac", "-b:a", "160k", str(tmp_aac)], check=True)
        tmp_aac.replace(destination)
    record = {"engine": "zonos3-mini-ggml", "profile": profile, "chunks": len(chunks),
              "seed": seed, "base_url": base}
    destination.with_name(destination.stem + "-zonos.json").write_text(
        json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
    return destination
