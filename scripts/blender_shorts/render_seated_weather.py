"""Render layered weather over the fixed seated-knight engraving."""

from __future__ import annotations

import argparse
from dataclasses import replace
import json
import math
import os
import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np

from compose_seated_watch import FIRE_H, FIRE_W, FIRE_X, FIRE_Y, FPS, HEIGHT, WIDTH
from encode_watch import h264_loop_options, verify_video
from seated_watch_atmosphere import Atmosphere, VEILS
from seated_weather_forest import ForestWind
from seated_weather_sky import SkyMotion


def ease(value: np.ndarray) -> np.ndarray:
    eased = np.clip(value, 0.0, 1.0)
    return eased * eased * (3.0 - 2.0 * eased)


class FireInWind:
    """Flex the painted flame above its fixed contact with the twig and coals."""

    def __init__(self, plate: np.ndarray):
        self.rows = slice(FIRE_Y, FIRE_Y + FIRE_H)
        self.columns = slice(FIRE_X, FIRE_X + FIRE_W)
        self.plate = plate[self.rows, self.columns].copy()
        self.x, self.y = np.meshgrid(
            np.arange(FIRE_W, dtype=np.float32), np.arange(FIRE_H, dtype=np.float32)
        )
        self.height_factor = ease((120.0 - self.y) / 100.0)
        self.opacity = (
            np.exp(-((self.x - 68.0) / 34.0) ** 2)
            * ease((self.x - 8.0) / 24.0)
            * ease((136.0 - self.x) / 20.0)
            * ease((self.y - 4.0) / 14.0)
            * ease((123.0 - self.y) / 41.0)
        )[..., None]

    def apply(self, frame: np.ndarray, phase: float) -> None:
        clock = math.tau * phase
        gust = .63 * math.sin(3.0 * clock + .9) + .37 * math.sin(5.0 * clock - .7)
        sway = (5.2 + 4.4 * gust + 3.2 * math.sin(39.0 * clock)) * self.height_factor
        flicker = 3.1 * math.sin(47.0 * clock + .8) * self.height_factor
        moving = cv2.remap(
            self.plate, self.x - sway, self.y + flicker, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101
        )
        fixed = frame[self.rows, self.columns]
        fixed[:] = np.rint(fixed + (moving.astype(np.float32) - fixed) * self.opacity).astype(np.uint8)


class Weather:
    def __init__(self, plate: np.ndarray):
        self.plate = plate
        self.sky = SkyMotion(plate)
        self.forest = ForestWind(plate)
        self.fire = FireInWind(plate)
        self.scale = 3
        self.atmosphere = Atmosphere(WIDTH // self.scale, HEIGHT // self.scale, tuple(
            replace(veil, opacity=veil.opacity * gain, cycles=cycles)
            for veil, gain, cycles in zip(VEILS, (1.30, 1.38, 1.43), (3, 5, 4))
        ))
        self.left, self.top, self.bottom = 280, 126, 294

    def frame(self, phase: float) -> np.ndarray:
        phase %= 1.0
        frame = self.plate.copy()
        self.sky.apply(frame, phase)
        self.forest.apply(frame, phase)
        self.fire.apply(frame, phase)
        # Keep the atmosphere on the valley and fire side of the picture.
        small = self.atmosphere.frame(phase)[self.top:self.bottom, self.left:]
        region = frame[self.top * self.scale:self.bottom * self.scale, self.left * self.scale:]
        overlay = cv2.resize(small, (region.shape[1], region.shape[0]), interpolation=cv2.INTER_LINEAR)
        rgb = overlay[..., 2::-1].astype(np.int16)
        base = region.astype(np.int16)
        alpha = overlay[..., 3:4].astype(np.int32)
        region[:] = (base + ((rgb - base) * alpha + 127) // 255).astype(np.uint8)
        return frame


def encode(art: Path, output: Path, seconds: int, crf: int) -> dict:
    if output.exists():
        raise FileExistsError(output)
    art_pixels = cv2.imread(str(art), cv2.IMREAD_COLOR)
    if art_pixels is None:
        raise ValueError(f"unable to open engraving: {art}")
    plate = cv2.resize(art_pixels, (WIDTH, HEIGHT), interpolation=cv2.INTER_LANCZOS4)
    weather = Weather(plate)
    frames = seconds * FPS
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="seated-weather-", dir=output.parent) as directory:
        scratch = Path(directory) / "loop.mp4"
        command = [
            "ffmpeg", "-nostdin", "-v", "error", "-n",
            "-f", "rawvideo", "-pixel_format", "bgr24", "-video_size", f"{WIDTH}x{HEIGHT}",
            "-framerate", str(FPS), "-i", "pipe:0",
            "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
            "-an", *h264_loop_options(frames, crf), str(scratch),
        ]
        with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
            try:
                assert encoder.stdin is not None
                for tick in range(frames):
                    encoder.stdin.write(weather.frame(tick / frames).tobytes())
                    if (tick + 1) % (FPS * 10) == 0:
                        print(f"Rendered {(tick + 1) // FPS}/{seconds} seconds", flush=True)
                encoder.stdin.close()
                if encoder.wait() != 0:
                    raise RuntimeError("FFmpeg could not encode the weather loop")
            except BaseException:
                encoder.kill()
                encoder.wait()
                raise
        details = verify_video(scratch, {"width": WIDTH, "height": HEIGHT, "fps": FPS, "frames": frames})
        os.link(scratch, output)
    return details


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--art", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seconds", type=int, default=120, help="Use a shorter cycle for a review pass")
    parser.add_argument("--crf", type=int, default=17)
    args = parser.parse_args()
    if not 1 <= args.seconds <= 120 or not 0 <= args.crf <= 30:
        parser.error("use 1 to 120 seconds and a CRF between zero and 30")
    cv2.setNumThreads(2)
    print(json.dumps(encode(args.art, args.output, args.seconds, args.crf), indent=2), flush=True)


if __name__ == "__main__":
    main()
