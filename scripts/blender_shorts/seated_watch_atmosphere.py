"""Render the moving valley mist and fire sparks over the seated watch engraving."""

from __future__ import annotations

import argparse
import math
import os
import random
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np


SECONDS = 120
FIRE_TOP = (0.472, 0.786)


@dataclass(frozen=True)
class Veil:
    """A wind field constrained to the path of one hollow in the engraving."""

    start: float
    fade: float
    centerline: tuple[tuple[float, float], ...]
    width: float
    opacity: float
    drift: float
    cycles: int
    phase_offset: float


VEILS = (
    Veil(.515, .105, ((.515, .462), (.61, .481), (.70, .468), (.80, .432),
                      (.88, .414), (1.02, .431)), .024, .150, 3.7, 3, .52),
    Veil(.565, .100, ((.565, .518), (.665, .588), (.755, .608), (.823, .566),
                      (.91, .534), (1.02, .491)), .038, .227, 3.0, 4, 2.37),
    Veil(.654, .140, ((.654, .632), (.756, .699), (.83, .763), (.91, .730),
                      (.975, .660), (1.02, .653)), .043, .249, 2.3, 3, 1.07),
)


def _ease(value):
    t = np.clip(value, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _phasors(value):
    return np.sin(value), np.cos(value)


def _moving(field, angle):
    sine, cosine = field
    return sine * math.cos(angle) - cosine * math.sin(angle)


class Mist:
    def __init__(self, x, y, veil: Veil):
        knots, heights = zip(*veil.centerline)
        self.veil = veil
        self.distance = y - np.interp(x, knots, heights).astype(np.float32)
        self.edge = (_ease((x - veil.start) / veil.fade)
                     * _ease((.801 - y) / .035) * _ease((y - .365) / .032))
        p = veil.phase_offset
        self.center_ripple = _phasors(math.tau * (1.74 * x) + p)
        self.stream = _phasors(math.tau * (veil.drift * x - .90 * y) + p)
        self.wakes = _phasors(math.tau * ((veil.drift * 1.9) * x + 3.6 * y) - 1.4 * p)
        self.tendrils = _phasors(math.tau * ((veil.drift * 3.3) * x - 8.7 * y) + 2.6 * p)

    def alpha(self, phase):
        veil = self.veil
        clock = math.tau * phase
        ripple = _moving(self.center_ripple, clock * (veil.cycles - 1))
        broad = _moving(self.stream, clock * veil.cycles)
        wakes = _moving(self.wakes, clock * (veil.cycles * 2 - 1))
        tendrils = _moving(self.tendrils, clock * (veil.cycles * 3 + 1))
        air = np.clip(.53 + .30 * broad + .16 * wakes + .065 * tendrils, .02, 1.0)
        distance = (self.distance + .0063 * ripple - .0048 * broad) / veil.width
        cross_section = np.exp(-distance * distance * (.79 + .13 * wakes))
        return self.edge * air * cross_section * veil.opacity


@dataclass(frozen=True)
class Ember:
    cycles: int
    offset: float
    lifetime: float
    radius: float
    origin: float
    rise: float
    breeze: float
    glint: float


def _sparks():
    rng = random.Random(41272)
    return tuple(Ember(rng.randint(15, 39), (i * .382 + rng.random() * .19) % 1,
                       rng.uniform(.95, 2.55), rng.uniform(.39, .72), rng.uniform(-.013, .013),
                       rng.uniform(.032, .118), rng.uniform(.007, .032), rng.uniform(.62, .94))
                 for i in range(15))


class Atmosphere:
    """Produce straight-alpha RGBA numpy frames in the engraving's coordinates."""

    def __init__(self, width: int, height: int, veils: tuple[Veil, ...] = VEILS):
        self.width, self.height = width, height
        self.left = int(.506 * width)
        self.top = int(.36 * height)
        self.bottom = math.ceil(.802 * height)
        x = ((np.arange(self.left, width, dtype=np.float32) + .5) / width)[None, :]
        y = ((np.arange(self.top, self.bottom, dtype=np.float32) + .5) / height)[:, None]
        self.veils = tuple(Mist(x, y, veil) for veil in veils)
        self.fog_rgb = np.empty((self.bottom - self.top, width - self.left, 3), dtype=np.uint8)
        # An anchored, delicate grain keeps the moving vapor in the paper's texture.
        bright = np.random.default_rng(407).integers(-8, 9, self.fog_rgb.shape[:2])
        base = 208.0 - 9.0 * _ease((y - .48) / .26) + bright
        for channel, bias in enumerate((0, 1, 2)):
            self.fog_rgb[..., channel] = base + bias
        self.embers = _sparks()

    def _mist(self, rgba, phase):
        patch = rgba[self.top:self.bottom, self.left:]
        light = np.ones(patch.shape[:2], dtype=np.float32)
        for layer in self.veils:
            light *= 1.0 - layer.alpha(phase)
        patch[..., :3] = self.fog_rgb
        patch[..., 3] = np.rint((1.0 - light) * 255.0).astype(np.uint8)

    def _embers(self, rgba, phase):
        for i, spark in enumerate(self.embers):
            cycle = (phase * spark.cycles + spark.offset) % 1.0
            life = cycle / (spark.lifetime * spark.cycles / SECONDS)
            if life >= 1.0:
                continue
            onset = min(life * 8.0, 1.0)
            glow = spark.glint * onset * (1.0 - life) ** 1.7
            steer = .005 * math.sin(math.pi * 2 * life + i) * life
            nx = FIRE_TOP[0] + spark.origin + spark.breeze * life ** 1.35 + steer
            ny = FIRE_TOP[1] - spark.rise * life ** .76
            px, py = nx * self.width - .5, ny * self.height - .5
            radius = max(.31, spark.radius * self.height / 360.0) * (1.0 - .33 * life)
            extent = math.ceil(radius * 3.9)
            x0, y0 = max(0, math.floor(px - extent)), max(0, math.floor(py - extent))
            x1, y1 = min(self.width, math.ceil(px + extent + 1)), min(self.height, math.ceil(py + extent + 1))
            dx = (np.arange(x0, x1) - px)[None, :] / radius
            dy = (np.arange(y0, y1) - py)[:, None] / radius
            distance = dx * dx + dy * dy * .63
            core = np.exp(-distance * .80)
            halo = np.exp(-distance * .21)
            alpha = np.rint(np.clip(glow * (core * .85 + halo * .15), 0, 1) * 255).astype(np.uint8)
            patch = rgba[y0:y1, x0:x1]
            visible = alpha > patch[..., 3]
            patch[..., 0][visible] = 255
            patch[..., 1][visible] = (135 + 94 * core[visible]).astype(np.uint8)
            patch[..., 2][visible] = (68 + 104 * core[visible]).astype(np.uint8)
            patch[..., 3][visible] = alpha[visible]

    def frame(self, phase: float, layer: str = "both"):
        """Evaluate the phase in [0, 1); phase 1 is the exact opening phase."""
        phase %= 1.0
        rgba = np.zeros((self.height, self.width, 4), dtype=np.uint8)
        if layer in {"mist", "both"}:
            self._mist(rgba, phase)
        if layer in {"embers", "both"}:
            self._embers(rgba, phase)
        return rgba


def render(destination: Path, width: int, height: int, fps: int, layer: str) -> None:
    """Stream the overlay into a lossless Matroska without replacing any file."""
    target = destination.expanduser().resolve()
    if target.exists():
        raise FileExistsError(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    atmosphere = Atmosphere(width, height)
    with tempfile.TemporaryDirectory(prefix=".atmosphere-", dir=target.parent) as temp:
        staging = Path(temp) / "overlay.mkv"
        command = [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-f", "rawvideo",
            "-pixel_format", "rgba", "-video_size", f"{width}x{height}", "-framerate", str(fps),
            "-i", "pipe:0", "-an", "-c:v", "ffv1", "-pix_fmt", "bgra", "-level", "3",
            "-coder", "1", "-g", "1", "-slices", "4", "-slicecrc", "1", str(staging),
        ]
        frames = SECONDS * fps
        with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
            try:
                assert encoder.stdin is not None
                for frame in range(frames):
                    encoder.stdin.write(atmosphere.frame(frame / frames, layer).tobytes())
                encoder.stdin.close()
                if encoder.wait() != 0:
                    raise RuntimeError("FFmpeg could not encode the atmosphere")
            except BaseException:
                encoder.kill()
                encoder.wait()
                raise
        os.link(staging, target)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--width", type=int, default=640)
    parser.add_argument("--height", type=int, default=360)
    parser.add_argument("--fps", type=int, default=15)
    parser.add_argument("--layer", choices=("both", "mist", "embers"), default="both")
    args = parser.parse_args()
    if min(args.width, args.height) < 32 or args.width * 9 != args.height * 16 or min(args.width, args.height) % 2:
        parser.error("use positive, even 16:9 dimensions of at least 32 pixels per side")
    if not 1 <= args.fps <= 60:
        parser.error("--fps must be between 1 and 60")
    if args.output.suffix.lower() != ".mkv":
        parser.error("--output must be a Matroska .mkv file")
    render(args.output, args.width, args.height, args.fps, args.layer)


if __name__ == "__main__":
    main()
