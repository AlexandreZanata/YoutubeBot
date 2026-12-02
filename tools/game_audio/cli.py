"""CLI for generating and validating game audio assets from Gemini sessions."""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

from . import mastering
from .gemini_driver import GeminiAudioDriver
from .manifest import (
    AudioAssetSpec,
    AudioBundleSpec,
    AudioManifestEntry,
    file_sha256,
    load_spec,
    write_manifest,
)


def _master_spec(
    spec: AudioAssetSpec,
    raw_source: Path,
    dest_ogg: Path,
    sample_rate: int,
) -> mastering.AudioMetrics:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        work_wav = tmp_dir / "work.wav"
        if spec.category == "ambient":
            target_dur = spec.target_duration_s or 28.0
            mastering.make_seamless_loop(
                raw_source,
                work_wav,
                target_duration_s=target_dur,
                crossfade_s=spec.loop_crossfade_s,
                sample_rate=sample_rate,
                channels=spec.resolved_channels,
            )
        elif spec.category == "sfx":
            target_dur = spec.target_duration_s or 0.85
            mastering.extract_sfx_burst(
                raw_source,
                work_wav,
                slice_index=spec.slice_index,
                slice_count=spec.slice_count,
                target_duration_s=target_dur,
                pitch_semitones=spec.pitch_semitones,
                sample_rate=sample_rate,
            )
        else:
            trimmed_wav = tmp_dir / "trimmed.wav"
            mastering.trim_silence(
                raw_source,
                trimmed_wav,
                sample_rate=sample_rate,
                channels=1,
                max_duration_s=spec.target_duration_s,
            )
            mastering.apply_voice_preset(trimmed_wav, work_wav, spec.voice_preset)

        return mastering.encode_ogg(
            work_wav,
            dest_ogg,
            channels=spec.resolved_channels,
            target_lufs=spec.resolved_lufs,
            sample_rate=sample_rate,
        )


def _raw_ext_for(mode: str) -> str:
    return ".mp3" if mode == "music_gen" else ".audio"


def generate_bundle(
    bundle: AudioBundleSpec,
    out_dir: Path,
    *,
    cache_dir: Path,
    driver: GeminiAudioDriver,
    only_ids: set[str] | None = None,
    force: bool = False,
) -> Path:
    """Generate and master all requested assets, updating `<out_dir>/manifest.json`."""
    out_dir.mkdir(parents=True, exist_ok=True)
    cache_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = out_dir / "manifest.json"

    existing: dict[str, AudioManifestEntry] = {}
    if manifest_path.is_file():
        prev = json.loads(manifest_path.read_text(encoding="utf-8"))
        for item in prev.get("assets", []):
            existing[item["id"]] = AudioManifestEntry(
                id=item["id"],
                path=item["path"],
                category=item["category"],
                entity_key=item.get("entity_key", ""),
                event=item.get("event", ""),
                locale=item.get("locale", ""),
                character_id=item.get("character_id", ""),
                region_key=item.get("region_key", ""),
                duration_s=float(item["duration_s"]),
                sample_rate=int(item["sample_rate"]),
                channels=int(item["channels"]),
                rms_db=float(item["rms_db"]),
                peak_db=float(item["peak_db"]),
                size_bytes=int(item["size_bytes"]),
                sha256=item["sha256"],
                generator_mode=item.get("generator_mode", ""),
            )

    raw_paths: dict[str, Path] = {}
    spec_by_id = {s.id: s for s in bundle.assets}

    # First ensure every base Gemini asset is cached on disk (skipping completed assets unless --force).
    for spec in bundle.assets:
        dest_ogg = out_dir / spec.rel_path
        if spec.mode in ("music_gen", "read_aloud"):
            raw_path = cache_dir / f"{spec.id}{_raw_ext_for(spec.mode)}"
            raw_paths[spec.id] = raw_path
            need_gen = force or not raw_path.is_file() or raw_path.stat().st_size < 1024
            if only_ids is not None and spec.id not in only_ids:
                # Still generate if a selected derive_sfx depends on this base cue and raw cache is absent.
                dep_selected = any(
                    s.mode == "derive_sfx" and s.source_cue_id == spec.id and s.id in only_ids
                    for s in bundle.assets
                )
                if not dep_selected:
                    continue
            if need_gen:
                print(f"[game_audio] Generating {spec.id} ({spec.mode})...", flush=True)
                if spec.mode == "music_gen":
                    driver.generate_music(spec.prompt, raw_path)
                else:
                    driver.generate_read_aloud(spec.prompt, spec.locale, raw_path)

    for spec in bundle.assets:
        if only_ids is not None and spec.id not in only_ids:
            continue
        dest_ogg = out_dir / spec.rel_path
        if not force and dest_ogg.is_file() and spec.id in existing and dest_ogg.stat().st_size > 512:
            print(f"[game_audio] Cached skip {spec.id} -> {spec.rel_path}", flush=True)
            continue

        if spec.mode == "derive_sfx":
            src_spec = spec_by_id[spec.source_cue_id]
            raw_source = raw_paths.get(src_spec.id) or (cache_dir / f"{src_spec.id}{_raw_ext_for(src_spec.mode)}")
            gen_tag = f"gemini:{src_spec.mode}:derived"
        else:
            raw_source = raw_paths[spec.id]
            gen_tag = f"gemini:{spec.mode}"

        metrics = _master_spec(spec, raw_source, dest_ogg, bundle.sample_rate)
        if metrics.duration_s < spec.min_duration_s or metrics.duration_s > spec.max_duration_s:
            raise RuntimeError(
                f"Mastered duration {metrics.duration_s:.2f}s for {spec.id} outside [{spec.min_duration_s}, {spec.max_duration_s}]"
            )
        if metrics.rms_db < -48.0:
            raise RuntimeError(f"Mastered audio {spec.id} appears near-silent ({metrics.rms_db:.1f} dB)")

        existing[spec.id] = AudioManifestEntry(
            id=spec.id,
            path=spec.rel_path,
            category=spec.category,
            entity_key=spec.entity_key,
            event=spec.event,
            locale=spec.locale,
            character_id=spec.character_id,
            region_key=spec.region_key,
            duration_s=metrics.duration_s,
            sample_rate=metrics.sample_rate,
            channels=metrics.channels,
            rms_db=metrics.rms_db,
            peak_db=metrics.peak_db,
            size_bytes=metrics.size_bytes,
            sha256=file_sha256(dest_ogg),
            generator_mode=gen_tag,
        )
        # Persist incremental manifest progress after each asset.
        write_manifest(manifest_path, list(existing.values()))
        print(
            f"[game_audio] Mastered {spec.id} -> {spec.rel_path} ({metrics.duration_s:.2f}s, "
            f"{metrics.rms_db:.1f} dBFS, {metrics.size_bytes} B)",
            flush=True,
        )

    return write_manifest(manifest_path, list(existing.values()))


def validate_manifest(manifest_path: Path, *, max_total_mb: float = 5.0) -> tuple[int, int]:
    """Validate every emitted asset on disk against ffprobe, acoustic bounds, and size cap."""
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    assets = data.get("assets", [])
    if not assets:
        raise ValueError("manifest contains no assets")
    base_dir = manifest_path.parent
    total_bytes = 0
    for item in assets:
        file_path = base_dir / item["path"]
        if not file_path.is_file():
            raise FileNotFoundError(f"Missing audio file: {file_path}")
        metrics = mastering.probe_audio(file_path)
        if metrics.sample_rate != 48000:
            raise ValueError(f"{item['id']}: sample_rate {metrics.sample_rate} != 48000")
        if metrics.rms_db < -48.0:
            raise ValueError(f"{item['id']}: near-silent RMS {metrics.rms_db:.1f} dB")
        if metrics.peak_db > 0.0:
            raise ValueError(f"{item['id']}: clipping peak {metrics.peak_db:.2f} dB")
        actual_sha = file_sha256(file_path)
        if actual_sha != item["sha256"]:
            raise ValueError(f"{item['id']}: sha256 mismatch")
        total_bytes += metrics.size_bytes
    if total_bytes > max_total_mb * 1024 * 1024:
        raise ValueError(
            f"Total audio bundle size {total_bytes / (1024 * 1024):.2f} MB exceeds {max_total_mb:.2f} MB"
        )
    return len(assets), total_bytes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tools.game_audio", description="Gemini game audio pipeline")
    sub = parser.add_subparsers(dest="command", required=True)

    gen = sub.add_parser("generate", help="Generate and master assets from spec JSON")
    gen.add_argument("--spec", type=Path, required=True)
    gen.add_argument("--out", type=Path, required=True)
    gen.add_argument("--cache-dir", type=Path, default=Path("/tmp/tbg-gemini-audio-cache"))
    gen.add_argument("--cdp-en", type=str, default="9306,9307,9308")
    gen.add_argument("--cdp-pt", type=str, default="9345")
    gen.add_argument("--only", type=str, default="")
    gen.add_argument("--force", action="store_true")

    val = sub.add_parser("validate", help="Validate emitted OGG bundle and manifest.json")
    val.add_argument("--manifest", type=Path, required=True)
    val.add_argument("--max-total-mb", type=float, default=5.0)

    args = parser.parse_args(argv)
    if args.command == "generate":
        bundle = load_spec(args.spec)
        only = {s.strip() for s in args.only.split(",") if s.strip()} if args.only else None
        en_ports = [int(p.strip()) for p in args.cdp_en.split(",") if p.strip()]
        pt_ports = [int(p.strip()) for p in args.cdp_pt.split(",") if p.strip()]
        driver = GeminiAudioDriver(cdp_en=en_ports, cdp_pt=pt_ports)
        manifest = generate_bundle(bundle, args.out, cache_dir=args.cache_dir, driver=driver, only_ids=only, force=args.force)
        print(f"Manifest written: {manifest}")
        return 0
    if args.command == "validate":
        count, size = validate_manifest(args.manifest, max_total_mb=args.max_total_mb)
        print(f"Validated {count} audio assets ({size / 1024:.1f} KB total).")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
