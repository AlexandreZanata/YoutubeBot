"""Edit Blender shots to verified narration and export a local portrait review film."""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import wave
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from src.engine.audio_mixer import get_audio_duration


FPS = 30
RATE = 48_000
WIDTH, HEIGHT = 1080, 1920
TRANSITIONS = {"cut", "fade", "fadeblack"}


@dataclass(frozen=True)
class Shot:
    name: str
    start: int
    transition: str
    overlap: int
    zoom: tuple[float, float]
    pan: tuple[float, float, float, float]
    native: bool


def read_edit(path: Path, total: int) -> tuple[str, list[Shot]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    sound = data["sound"]
    if sound not in {"elijah_ambience", "ruth_score", "dry"}:
        raise ValueError(f"Unknown original sound design: {sound}")
    shots = []
    for row in data["shots"]:
        name = row["name"]
        if not name.replace("_", "").isalnum():
            raise ValueError(f"Invalid shot ID: {name}")
        start = round(row["at"] * FPS)
        transition = row.get("transition", "cut")
        overlap = round(row.get("blend", 0) * FPS)
        zoom = tuple(row.get("zoom", (1.0, 1.06)))
        pan = tuple(row.get("pan", (.5, .5, .5, .5)))
        if transition not in TRANSITIONS or not 0 <= overlap <= FPS or (transition == "cut") != (overlap == 0):
            raise ValueError(f"Invalid transition for {name}")
        if len(zoom) != 2 or not all(1.0 <= value <= 1.30 for value in zoom):
            raise ValueError(f"Zoom outside the approved crop range for {name}")
        if len(pan) != 4 or not all(0.0 <= value <= 1.0 for value in pan):
            raise ValueError(f"Pan coordinates outside the frame for {name}")
        shots.append(Shot(name, start, transition, overlap, zoom, pan, bool(row.get("native"))))
    if not shots or shots[0].start != 0 or shots[0].overlap:
        raise ValueError("The first shot must start at zero with a cut")
    endings = [shot.start for shot in shots[1:]] + [total]
    if any(end - shot.start < max(shot.overlap, 2) for shot, end in zip(shots, endings)):
        raise ValueError("Shot timings must be in order, with room for each transition")
    return sound, shots


def _original_score(seconds: float) -> np.ndarray:
    """Compose a sparse, original felt-key texture from oscillators and envelopes."""
    output = np.zeros((round(seconds * RATE), 2), dtype=np.float32)
    cues = (
        (1.0, (50, 57, 64)), (9.4, (53, 60, 67)), (18.7, (50, 57, 65)),
        (28.2, (46, 57, 60, 65)), (40.1, (48, 55, 62, 64)), (49.7, (53, 60, 67, 69)),
        (58.1, (53, 60, 65, 72)),
    )
    for cue, notes in cues:
        for i, note in enumerate(notes):
            at = round((cue + 0.21 * i + 0.05 * (i % 2)) * RATE)
            count = min(round((5.25 + .3 * i) * RATE), len(output) - at)
            if count <= 0:
                continue
            t = np.arange(count, dtype=np.float64) / RATE
            phase = 2 * math.pi * 440 * 2 ** ((note - 69) / 12) * t
            tone = .76 * np.sin(phase) + .16 * np.sin(phase * 2.001) + .08 * np.sin(phase * 3.006)
            envelope = (1 - np.exp(-24 * t)) * np.exp(-t * (0.68 + .12 * i))
            envelope *= np.clip((count / RATE - t) / .75, 0, 1)
            sound = .017 * tone * envelope
            pan = .31 + .12 * i
            output[at:at + count, 0] += sound * math.sqrt(1 - pan)
            output[at:at + count, 1] += sound * math.sqrt(pan)
    return output


def _original_ambience(seconds: float, shots: list[Shot]) -> np.ndarray:
    """Sculpt wind, subterranean rumble and a few embers from seeded noise and oscillators."""
    count = round(seconds * RATE)
    times = np.arange(count, dtype=np.float64) / RATE
    cut = {shot.name: shot.start / FPS for shot in shots}
    wind = cut["windsplit_ridge"]
    quake = cut["shaking_stone"]
    fire = cut["fire_on_the_ridge"]
    quiet = cut["quiet_at_the_entrance"]
    rng = np.random.default_rng(1987)

    def noise(hz: int) -> np.ndarray:
        knots = np.arange(math.ceil(seconds * hz) + 2) / hz
        return np.interp(times, knots, rng.uniform(-1, 1, len(knots)))

    envelope = np.interp(times, (0, 1.5, 4.8, wind - .8, wind + 2.3, quake, fire, quiet - .05, quiet),
                         (.034, .045, .012, .010, .035, .013, .015, .008, 0.0), right=0.0)
    wind_tone = envelope * (.68 * noise(125) + .22 * noise(980)) * (.78 + .22 * np.sin(times * 2.96))
    bump = np.clip((times - quake) / .20, 0, 1) * np.exp(-np.clip(times - quake, 0, None) / 1.35)
    rumble = .019 * bump * (np.sin(2 * math.pi * 52 * times) + .34 * noise(180))
    ember_env = np.interp(times, (fire, fire + .55, quiet - .3, quiet), (0, .018, .014, 0), left=0, right=0)
    embers = ember_env * noise(3000) * (np.sin(41 * times) * .5 + .5) ** 4
    return np.column_stack((wind_tone + rumble + embers, .84 * wind_tone + rumble + .54 * embers))


def write_original_track(path: Path, style: str, seconds: float, shots: list[Shot]) -> None:
    signal = _original_score(seconds) if style == "ruth_score" else _original_ambience(seconds, shots)
    tail = min(len(signal), RATE)
    signal[-tail:] *= np.linspace(1, 0, tail)[:, None]
    with wave.open(str(path), "wb") as target:
        target.setparams((2, 2, RATE, 0, "NONE", "not compressed"))
        target.writeframes((np.clip(signal, -1, 1) * 32767).astype("<i2").tobytes())


def plate_filter(shot: Shot, length: int) -> str:
    position = f"(on/{length - 1})"
    ease = f"({position}*{position}*(3-2*{position}))"
    a, b = shot.zoom
    x, y, end_x, end_y = shot.pan
    return ("scale=2160:3840:flags=lanczos:out_color_matrix=bt709,format=yuv444p,"
            f"zoompan=z='{a}+({b - a})*{ease}':"
            f"x='(iw-iw/zoom)*({x}+({end_x - x})*{ease})':"
            f"y='(ih-ih/zoom)*({y}+({end_y - y})*{ease})':d={length}:s={WIDTH}x{HEIGHT}:fps={FPS},"
            f"setsar=1,settb=1/{FPS},setpts=N")


def build_video(plates: Path, shots: list[Shot], total: int) -> tuple[list[str], list[str], str]:
    inputs, filters = [], []
    ends = [shot.start + shot.overlap for shot in shots[1:]] + [total]
    for i, (shot, end) in enumerate(zip(shots, ends)):
        length = end - shot.start
        if shot.native:
            sequence = plates / "motion" / shot.name
            frame_count = len(list(sequence.glob("[0-9][0-9][0-9].png")))
            if frame_count < 12 or any(not (sequence / f"{n:03d}.png").is_file() for n in range(frame_count)):
                raise ValueError(f"Missing frames for native camera shot {shot.name}")
            inputs += ["-framerate", f"{(frame_count - 1) * FPS}/{length - 1}", "-i", str(sequence / "%03d.png")]
            base = (f"scale={WIDTH}:{HEIGHT}:flags=lanczos:out_color_matrix=bt709,format=yuv444p,"
                    f"framerate=fps={FPS}:scene=100,tpad=stop_mode=clone:stop_duration=1,"
                    f"trim=end_frame={length},setsar=1,settb=1/{FPS},setpts=N")
        else:
            image = plates / f"{shot.name}.png"
            if not image.is_file():
                raise FileNotFoundError(image)
            inputs += ["-i", str(image)]
            base = plate_filter(shot, length)
        filters.append(f"[{i}:v]{base}[shot{i}]")
    previous = "shot0"
    for i, shot in enumerate(shots[1:], 1):
        current = f"edit{i}"
        if shot.overlap:
            effect = (f"xfade=transition={shot.transition}:duration={shot.overlap / FPS:.8f}:"
                      f"offset={shot.start / FPS:.8f}")
        else:
            effect = "concat=n=2:v=1:a=0"
        filters.append(f"[{previous}][shot{i}]{effect},settb=1/{FPS},setpts=N[{current}]")
        previous = current
    filters.append(f"[{previous}]trim=end_frame={total},format=yuv420p[image]")
    return inputs, filters, "[image]"


def verify_output(path: Path, seconds: float, frames: int) -> dict:
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)],
                           check=True, capture_output=True, text=True)
    streams = json.loads(probe.stdout)["streams"]
    types = [stream["codec_type"] for stream in streams]
    if types != ["video", "audio"]:
        raise ValueError(f"Expected only video and audio streams, got {types}")
    video, audio = streams
    if (video["width"], video["height"], video["avg_frame_rate"]) != (WIDTH, HEIGHT, f"{FPS}/1"):
        raise ValueError("The review film did not encode at its target resolution and FPS")
    if int(video["nb_frames"]) != frames or audio["codec_name"] != "aac":
        raise ValueError("The review film has unexpected frame count or audio encoding")
    if abs(float(audio["duration"]) - seconds) > .035:
        raise ValueError("Encoded audio length changed from the source narration")
    return {"video_seconds": float(video["duration"]), "narration_seconds": seconds, "frames": frames}


def assemble(plates: Path, edit: Path, narration: Path, output: Path, base_voice: float, *,
             voice_gain: float | None = None) -> None:
    seconds = get_audio_duration(narration)
    if seconds <= 0:
        raise ValueError("Narration is missing or has no decodable audio")
    total = math.ceil(seconds * FPS - 1e-6)
    sound, shots = read_edit(edit, total)
    inputs, filters, image = build_video(plates, shots, total)
    inputs += ["-i", str(narration)]
    gain = base_voice * 1.10 if voice_gain is None else voice_gain
    if not math.isfinite(gain) or gain <= 0:
        raise ValueError("Voice gain must be finite and positive")
    voice = f"[{len(shots)}:a]aresample={RATE},aformat=channel_layouts=stereo,volume={gain:.5g}"
    if sound == "dry":
        filters.append(voice + ",aresample=192000,alimiter=limit=.78:level=false:latency=1,"
                       f"aresample={RATE}[sound]")
    else:
        track = output.parent / "original-sound.wav"
        write_original_track(track, sound, seconds, shots)
        inputs += ["-i", str(track)]
        filters.append(voice + "[voice]")
        filters.append(f"[voice][{len(shots) + 1}:a]amix=inputs=2:duration=first:normalize=0,"
                       "alimiter=limit=.90:level=false:latency=1[sound]")
    script = output.parent / "edit.ffmpeg"
    script.write_text(";\n".join(filters), encoding="utf-8")
    temporary = output.with_suffix(".part.mp4")
    command = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "warning", "-y", *inputs,
               "-filter_complex_threads", "4", "-filter_complex_script", str(script), "-map", image, "-map", "[sound]",
               "-c:v", "libx264", "-threads:v", "6", "-preset", "medium", "-crf", "16", "-profile:v", "high",
               "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
               "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", str(temporary)]
    subprocess.run(command, check=True)
    manifest = verify_output(temporary, seconds, total)
    temporary.replace(output)
    print(json.dumps(manifest | {"voice_multiplier": gain, "sound": sound, "path": str(output)}, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plates", type=Path, required=True)
    parser.add_argument("--edit", type=Path, required=True)
    parser.add_argument("--audio", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    gains = parser.add_mutually_exclusive_group()
    gains.add_argument("--base-voice", type=float, default=2.0, help="Previous narration multiplier, before the 10%% boost")
    gains.add_argument("--voice-gain", type=float, help="Apply this narration multiplier directly")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("the output already exists; choose a new file for this export")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    assemble(args.plates, args.edit, args.audio, args.output, args.base_voice, voice_gain=args.voice_gain)


if __name__ == "__main__":
    main()
