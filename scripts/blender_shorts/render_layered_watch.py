"""Render the editable 2D Ember Watch layers to one seam-checked MP4 period."""

from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np

from encode_watch import h264_loop_options, verify_video
from layered_watch_light import IDENTITY, Light, light_strength, sky_light
from layered_watch_motion import Pose, copies, get_pose


def premultiply(sprite: np.ndarray) -> np.ndarray:
    result = sprite.copy()
    result[..., :3] = ((result[..., :3].astype(np.uint16) * result[..., 3:4] + 127) // 255).astype(np.uint8)
    return result


def place(surface: np.ndarray, sprite: np.ndarray, x: int, y: int, opacity: float = 1.0) -> None:
    rows, columns = surface.shape[:2]
    h, w = sprite.shape[:2]
    left, top, right, bottom = max(0, x), max(0, y), min(columns, x + w), min(rows, y + h)
    if left >= right or top >= bottom or opacity <= 0:
        return
    area = surface[top:bottom, left:right]
    pixels = sprite[top - y:bottom - y, left - x:right - x]
    if opacity < 1:
        pixels = cv2.convertScaleAbs(pixels, alpha=opacity)
    remain = (255 - pixels[..., 3:4]).astype(np.uint16)
    foreground = pixels[..., :area.shape[2]].astype(np.uint16)
    area[:] = (foreground + (area.astype(np.uint16) * remain + 127) // 255).astype(np.uint8)


class Layer:
    def __init__(self, details: dict, pixels: np.ndarray):
        self.details, self.pixels = details, pixels
        self.x, self.y = details["x"], details["y"]
        self.pivot = np.asarray(details["pivot"], dtype=np.float32)
        self.light_strength = light_strength(details)

    def lit_pixels(self, light: Light) -> np.ndarray:
        if self.light_strength == 0 or light == IDENTITY:
            return self.pixels
        tone = light.at_depth(self.light_strength)
        r, g, b = tone.gain
        ri, gi, bi = tone.lift
        # Premultiplied RGB requires the lift to be weighted by alpha as well.
        matrix = np.array([
            [b, 0, 0, bi], [0, g, 0, gi], [0, 0, r, ri], [0, 0, 0, 1],
        ], dtype=np.float32)
        result = cv2.transform(self.pixels, matrix)
        np.minimum(result[..., :3], result[..., 3:4], out=result[..., :3])
        return result

    def paint(self, surface: np.ndarray, pose: Pose, pixels: np.ndarray | None = None) -> None:
        if pose.opacity <= 0:
            return
        if pixels is None:
            pixels = self.pixels
        if pose == Pose():
            place(surface, pixels, self.x, self.y)
            return
        angle = math.radians(pose.angle)
        c, s = math.cos(angle), math.sin(angle)
        basis = np.array([
            [c * pose.scale_x, -s * pose.scale_y],
            [s * pose.scale_x, c * pose.scale_y],
        ], dtype=np.float32)
        offset = self.pivot + np.array([pose.x, pose.y]) + basis @ (
            np.array([self.x, self.y]) - self.pivot)
        h, w = pixels.shape[:2]
        bounds = np.array([[0,w,w,0], [0,0,h,h]])
        points = basis @ bounds + offset[:, None]
        lower = np.floor(points.min(axis=1)).astype(int)
        upper = np.ceil(points.max(axis=1)).astype(int)
        matrix = np.column_stack((basis, offset - lower))
        sprite = cv2.warpAffine(pixels, matrix, tuple(upper - lower), flags=cv2.INTER_LINEAR)
        place(surface, sprite, int(lower[0]), int(lower[1]), pose.opacity)


class Scene:
    def __init__(self, package: Path, collapse: bool = True):
        self.manifest = json.loads((package / "scene.json").read_text(encoding="utf-8"))
        self.width, self.height = self.manifest["width"], self.manifest["height"]
        self.day_night = any(layer.get("day_night") for layer in self.manifest["layers"])
        self.layers = []
        held = []
        for entry in self.manifest["layers"]:
            pixels = cv2.imread(str(package / entry["path"]), cv2.IMREAD_UNCHANGED)
            if pixels is None or pixels.shape != (entry["height"], entry["width"], 4):
                raise ValueError(f"invalid sprite: {entry['path']}")
            layer = Layer(entry, premultiply(pixels))
            if collapse and entry["motion"] == "hold":
                if held and held[-1].light_strength != layer.light_strength:
                    self.flush(held)
                held.append(layer)
            else:
                self.flush(held)
                self.layers.append(layer)
        self.flush(held)

    def flush(self, held: list[Layer]) -> None:
        if not held:
            return
        if len(held) == 1:
            self.layers.append(held.pop())
            return
        combined = np.zeros((self.height, self.width, 4), dtype=np.uint8)
        for layer in held:
            layer.paint(combined, Pose())
        x, y, w, h = cv2.boundingRect(combined[..., 3])
        layer = Layer({"x": x, "y": y, "pivot": [x, y], "motion": "hold"}, combined[y:y+h, x:x+w].copy())
        layer.light_strength = held[0].light_strength
        self.layers.append(layer)
        held.clear()

    def frame(self, phase: float) -> np.ndarray:
        canvas = np.zeros((self.height, self.width, 3), dtype=np.uint8)
        illumination = sky_light(phase) if self.day_night else IDENTITY
        for layer in self.layers:
            poses = [get_pose(layer.details, duplicate, phase) for duplicate in range(copies(layer.details["motion"]))]
            if not any(pose.opacity > 0 for pose in poses):
                continue
            pixels = layer.lit_pixels(illumination)
            for pose in poses:
                layer.paint(canvas, pose, pixels)
        return canvas


def encode(scene: Scene, destination: Path, seconds: int) -> dict:
    if destination.exists():
        raise FileExistsError(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    fps = scene.manifest["fps"]
    frames = fps * seconds
    with tempfile.TemporaryDirectory(prefix="layered-watch-", dir=destination.parent) as staging:
        temporary = Path(staging) / "loop.mp4"
        command = [
            "ffmpeg", "-nostdin", "-v", "error", "-n", "-f", "rawvideo", "-pixel_format", "bgr24",
            "-video_size", f"{scene.width}x{scene.height}", "-framerate", str(fps), "-i", "pipe:0",
            "-vf", "scale=1920:1080:flags=lanczos:out_color_matrix=bt709:out_range=tv,setsar=1,format=yuv420p",
            "-an", *h264_loop_options(frames, 17), str(temporary),
        ]
        with subprocess.Popen(command, stdin=subprocess.PIPE) as ffmpeg:
            try:
                assert ffmpeg.stdin is not None
                for tick in range(frames):
                    ffmpeg.stdin.write(scene.frame(tick / frames).tobytes())
                    if (tick + 1) % (fps * 10) == 0:
                        print(f"Rendered {(tick + 1) // fps}/{seconds} seconds", flush=True)
                ffmpeg.stdin.close()
                if ffmpeg.wait():
                    raise RuntimeError("could not encode the layer animation")
            except BaseException:
                ffmpeg.kill()
                ffmpeg.wait()
                raise
        result = verify_video(temporary, {"width": 1920, "height": 1080, "fps": fps, "frames": frames})
        os.link(temporary, destination)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scene", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seconds", type=int, default=120)
    args = parser.parse_args()
    if not 1 <= args.seconds <= 120:
        parser.error("use 1 to 120 seconds")
    cv2.setNumThreads(2)
    print(json.dumps(encode(Scene(args.scene), args.output, args.seconds), indent=2), flush=True)


if __name__ == "__main__":
    main()
