"""The multiplane camera: turns each shot's Blender layers (or native Blender animation) into film frames.

Blender renders every shot once as a stack of flat layers ("plates"). This module moves a virtual camera
over that stack: layers slide by their depth (parallax), blur by their distance from the focus, stars
twinkle, fires flicker, sprites walk, and shots are joined by cuts, dissolves and dips to black. Native
shots (rendered frame by frame in Blender) pass through unchanged apart from transitions and the film's
grain and vignette. Runs on the GPU when there is one and on the CPU otherwise.
"""

import json
import math
import subprocess

import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image

from .direction import FPS

LENS_FACTOR = 45.0 / 36.0       # the 45 mm lens of the stage on a 36 mm long side
DEV = "cuda" if torch.cuda.is_available() else "cpu"
HALF = torch.float16 if DEV == "cuda" else torch.float32
OVERLAYS = ("rain", "snow", "motes", "embers")


def smooth(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def wobble(seconds, seed=0.0, speed=1.0):
    s = seconds * speed
    return math.sin(s * 1.7 + seed * 12.9) * 0.5 + math.sin(s * 3.1 + seed * 7.3) * 0.3 + math.sin(s * 5.3 + seed * 3.7) * 0.2


def flicker(seconds, seed=0.0):
    return 1.0 + 0.16 * wobble(seconds, seed, 5.0) + 0.08 * math.sin(seconds * 23.0 + seed * 5.0)


def span(value, u, default):
    """A number, [from, to] across the shot, or {"ramp": [u0, u1]}: 0 before u0, 1 after u1, eased in between."""
    if value is None:
        return default
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, dict):
        u0, u1 = value["ramp"]
        return smooth((u - u0) / (u1 - u0))
    return value[0] + (value[1] - value[0]) * u


def load_plate(path, kind):
    image = np.asarray(Image.open(path).convert("RGBA"), dtype=np.uint8)
    tensor = torch.from_numpy(image.copy()).to(DEV).permute(2, 0, 1).float() / 255.0
    rgb = tensor[:3]
    if kind == "add":
        return torch.cat([rgb, torch.zeros_like(rgb[:1])]).to(HALF)
    alpha = tensor[3:4]
    return torch.cat([rgb * alpha, alpha]).to(HALF)


def blur(plate, sigma):
    if sigma < 0.6:
        return plate
    radius = int(math.ceil(sigma * 2.5))
    xs = torch.arange(-radius, radius + 1, device=DEV, dtype=torch.float32)
    kernel = torch.exp(-xs ** 2 / (2 * sigma ** 2))
    kernel = (kernel / kernel.sum()).to(plate.dtype)
    x = plate[None]
    channels = x.shape[1]
    x = F.conv2d(F.pad(x, (radius, radius, 0, 0), mode="replicate"), kernel.view(1, 1, 1, -1).repeat(channels, 1, 1, 1), groups=channels)
    x = F.conv2d(F.pad(x, (0, 0, radius, radius), mode="replicate"), kernel.view(1, 1, -1, 1).repeat(channels, 1, 1, 1), groups=channels)
    return x[0]


class Layer:
    def __init__(self, entry, folder, sigma, camera):
        self.name, self.depth, self.kind = entry["name"], entry["depth"], entry["kind"]
        self.camera = camera
        size = (camera["width"], camera["height"])
        self.phases = None
        if entry.get("phases"):
            x0, _x1, _y0, y1 = entry["box"]          # cropped flame renders: paste each phase into an empty full plate
            width, height = size
            self.phases = []
            for name in entry["phases"]:
                crop = load_plate(folder / name, self.kind)
                full = torch.zeros((4, height, width), device=DEV, dtype=HALF)
                left, top = int(round(x0 * width)), int(round((1 - y1) * height))
                h, w = min(crop.shape[1], height - top), min(crop.shape[2], width - left)
                full[:, top:top + h, left:left + w] = crop[:, :h, :w]
                self.phases.append(blur(full, sigma))
            self.a, self.b = self.phases[0], None
        else:
            self.a = blur(load_plate(folder / entry["file"], self.kind), sigma)
            self.b = blur(load_plate(folder / entry["file_b"], self.kind), sigma) if entry.get("file_b") else None
        self.twinkle = None
        if self.name == "sky":
            height, width = self.a.shape[1:]
            cells = (math.ceil(height / 12), math.ceil(width / 12))
            generator = torch.Generator(device="cpu").manual_seed(5)
            phase = torch.rand(cells, generator=generator) * math.tau
            speed = 0.8 + torch.rand(cells, generator=generator) * 1.9
            grow = lambda grid: F.interpolate(grid[None, None], scale_factor=12, mode="nearest")[0, 0, :height, :width]
            self.twinkle = (grow(phase).to(DEV), grow(speed).to(DEV))
            self.star_mask = self._stars(self.a)
            self.star_mask_b = self._stars(self.b) if self.b is not None else None

    @staticmethod
    def _stars(plate):
        """Small points much brighter than the sky around them."""
        value = plate[:3].max(dim=0, keepdim=True).values.float()[None]
        around = F.avg_pool2d(F.pad(value, (12, 12, 12, 12), mode="replicate"), 25, stride=1)
        mask = ((value - around - 0.10) / 0.18).clamp(0, 1)
        return F.max_pool2d(mask, 5, stride=1, padding=2)[0].to(HALF)

    def image(self, seconds, mix):
        if self.phases:
            position = seconds * 8.5
            first = int(position) % len(self.phases)
            return torch.lerp(self.phases[first], self.phases[(first + 1) % len(self.phases)], smooth(position - int(position)))
        plate = self.a
        if self.b is not None and mix > 0:
            plate = torch.lerp(self.a, self.b, min(1.0, mix))
        if self.twinkle is not None:           # stars are the only bright points of the sky sheet: each one breathes alone
            phase, speed = self.twinkle
            mask = self.star_mask
            if self.star_mask_b is not None and mix > 0:
                mask = torch.lerp(mask, self.star_mask_b, min(1.0, mix))
            plate = plate * (1.0 - mask.float() * (0.24 - 0.24 * torch.sin(phase + speed * seconds))).to(plate.dtype)
        return plate


class Shot:
    """Loaded layers of one shot and the per-frame multiplane render."""

    def __init__(self, spec, project):
        self.spec, self.project = spec, project
        self.width, self.height = project.size
        self.native = None
        self.layers = []
        self.sequence_index, self.sequence_frame = -1, None
        if spec.get("native"):
            return
        folder = project.work / "plates" / spec.get("plates", spec["id"])
        self.meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
        camera = self.meta["camera"]
        dof = spec.get("dof")
        closest = min(spec["cam"][0][2], spec["cam"][1][2])
        hidden = set(spec.get("hide", ()))
        if "hide" not in spec and spec["set"][0] == "hill":
            # grass and rocks that frame the wide view are dropped once the camera moves in close
            hidden |= {"near"} if closest < 9.5 else set()
            hidden |= {"front"} if closest < 5.2 else set()
        long_out = max(self.width, self.height)
        for entry in self.meta["layers"]:
            if entry["name"].split(".")[0] in hidden:
                continue
            own = entry.get("camera") or camera        # each layer may have been rendered by its own camera
            sigma = 0.0
            if dof:
                # blur is set by where this shot's camera stands, not by the camera that rendered the (shared) layer
                focus, strength = dof
                sigma = min(12.0, strength * 30.0 * abs(entry["depth"] - focus) / max(1.0, closest + entry["depth"]))
                sigma *= max(own["width"], own["height"]) / (long_out * own["margin"]) * max(1.0, closest + entry["depth"]) \
                    / max(1.0, own["dist"] + entry["depth"])
                if entry["name"] == "sky":
                    sigma = min(sigma, 0.7)
                if entry["kind"] == "add":
                    sigma = 0.0
            self.layers.append(Layer(entry, folder, sigma, own))

    # -- native sequences ------------------------------------------------------------------
    def _native_frame(self, index):
        size = self.width * self.height * 3
        if self.native is None or index < self.sequence_index:
            self.close()
            path = self.project.work / "native" / f"{self.spec['id']}.mkv"
            if not path.is_file():
                raise FileNotFoundError(f"native shot {self.spec['id']} is not rendered yet ({path})")
            self.native = subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                                           stdout=subprocess.PIPE)
            self.sequence_index = -1
        while self.sequence_index < index:
            raw = self.native.stdout.read(size)
            if len(raw) < size:
                break                              # hold the last frame
            self.sequence_frame = raw
            self.sequence_index += 1
        frame = torch.frombuffer(bytearray(self.sequence_frame), dtype=torch.uint8).to(DEV)
        return frame.view(self.height, self.width, 3).permute(2, 0, 1).float() / 255.0

    def close(self):
        if self.native is not None:
            self.native.kill()
            self.native = None

    # -- camera ----------------------------------------------------------------------------
    def camera(self, u):
        (x0, z0, d0), (x1, z1, d1) = self.spec["cam"]
        ease = self.spec.get("ease", "linear")
        u = min(1.0, max(0.0, u))
        if ease == "smooth":
            u = smooth(u)
        elif ease == "out":
            u = 1 - (1 - u) ** 2
        elif ease == "in":
            u = u ** 2
        return x0 + (x1 - x0) * u, z0 + (z1 - z0) * u, d0 * (d1 / d0) ** u

    def _local(self, name, u, seconds, duration):
        """Own motion of a sprite layer: (dx, dz, angle, pivot x, pivot z)."""
        move = (self.spec.get("move") or {}).get(name)
        if not move:
            return None
        pivot = move.get("pivot", (0.0, 3.0))
        if move.get("kind") == "walk":
            step = seconds * move.get("pace", 6.0) + move.get("phase", 0.0)
            return (move.get("speed", 0.2) * seconds, move.get("climb", 0.0) * seconds + move.get("bob", 0.02) * abs(math.sin(step)),
                    move.get("rock", 0.03) * math.sin(step), pivot[0], pivot[1])
        return (move.get("dx", 0.0) * u, move.get("dz", 0.0) * u,
                move.get("sway", 0.0) * math.sin(seconds * math.tau / move.get("period", 4.0)), pivot[0], pivot[1])

    def _theta(self, layer, camera, local=None):
        plate = layer.camera
        height, width = (layer.phases[0] if layer.phases else layer.a).shape[1:]
        x, z, dist = camera
        depth = layer.depth
        out_w, out_h = self.width, self.height
        f_out = LENS_FACTOR * max(out_w, out_h)
        f_plate = LENS_FACTOR * max(width, height) / plate["margin"]
        a = (f_out / f_plate) * (plate["dist"] + depth) / (dist + depth)
        b = out_w / 2 - a * width / 2 + f_out * (plate["x"] - x) / (dist + depth)
        c = out_h / 2 - a * height / 2 - f_out * (plate["z"] - z) / (dist + depth)
        to_out = np.array([[a, 0, b], [0, a, c], [0, 0, 1]], dtype=np.float64)      # plate pixels -> output pixels
        if local is not None:
            dx, dz, angle, pivot_x, pivot_z = local
            grow = (depth + 20.0) / 20.0
            per_unit = f_plate * grow / (plate["dist"] + depth)
            px = width / 2 + f_plate * (pivot_x * grow - plate["x"]) / (plate["dist"] + depth)
            pz = height / 2 - f_plate * (4.5 + (pivot_z - 4.5) * grow - plate["z"]) / (plate["dist"] + depth)
            cos, sin = math.cos(angle), math.sin(angle)
            to_out = to_out @ np.array([[cos, sin, px - cos * px - sin * pz + dx * per_unit],
                                        [-sin, cos, pz + sin * px - cos * pz - dz * per_unit], [0, 0, 1]])
        inverse = np.linalg.inv(to_out)
        norm_out = np.array([[out_w / 2, 0, out_w / 2], [0, out_h / 2, out_h / 2], [0, 0, 1]])
        norm_plate = np.array([[2 / width, 0, -1], [0, 2 / height, -1], [0, 0, 1]])
        theta = (norm_plate @ inverse @ norm_out)[:2]
        return torch.tensor(theta, dtype=torch.float32, device=DEV)[None], a

    def frame(self, local_seconds, duration):
        spec = self.spec
        if spec.get("native"):
            return self._native_frame(int(round(local_seconds * FPS)))
        u = local_seconds / max(1e-6, duration)
        camera = self.camera(u)
        mix = span(spec.get("mix"), u, 0.0)
        fire = spec.get("fire_flicker", False)
        glow_now = flicker(local_seconds, 0.5)
        if fire:
            mix = min(0.85, max(0.0, (1.14 - glow_now) / 0.42))
        canvas = torch.zeros((3, self.height, self.width), device=DEV, dtype=torch.float32)
        gains = spec.get("gain") or {}
        for layer in self.layers:
            if camera[2] + layer.depth < 1.0:
                continue                           # this sheet is at (or behind) the lens for the current camera
            gain = span(gains.get(layer.name), u, 1.0)
            if layer.kind == "add" and fire and "field" in layer.name:
                gain *= glow_now
            if gain <= 0.001:
                continue
            base = layer.name.split(".")[1] if layer.name.startswith("sprite.") else layer.name
            theta, scale = self._theta(layer, camera, self._local(base, u, local_seconds, duration))
            plate = layer.image(local_seconds, mix)[None].float()
            if scale < 0.55:
                plate = F.avg_pool2d(plate, 2)
            grid = F.affine_grid(theta, (1, plate.shape[1], self.height, self.width), align_corners=False)
            sampled = F.grid_sample(plate, grid, mode="bilinear", padding_mode="border" if layer.name == "sky" else "zeros",
                                    align_corners=False)[0]
            if layer.kind == "add":
                rgb = (sampled[:3] * gain).clamp(0, 1)
                canvas = canvas + rgb - canvas * rgb
            else:
                canvas = sampled[:3] * gain + canvas * (1 - sampled[3:4] * gain)
        return (canvas * span(spec.get("level"), u, 1.0)).clamp(0, 1)


class Weather:
    """Rain, snow, dust motes and embers drawn over a shot. Textures wrap around, so they scroll forever."""

    def __init__(self, width, height):
        self.width, self.height = width, height
        generator = torch.Generator(device="cpu").manual_seed(31)
        dots = lambda chance: (torch.rand((1, 1, height, width), generator=generator) < chance).float()
        streak = torch.ones((1, 1, 46, 1)) / 12.0
        self.rain = [F.conv2d(F.pad(dots(chance), (0, 0, 23, 22), mode="circular"), streak)[0].clamp(0, 1).to(DEV) for chance in (0.0016, 0.0009)]
        soft = torch.tensor([[1, 2, 1], [2, 4, 2], [1, 2, 1]], dtype=torch.float32)[None, None] / 4.0
        self.flakes = [F.conv2d(F.pad(dots(chance), (1, 1, 1, 1), mode="circular"), soft)[0].clamp(0, 1).to(DEV) for chance in (0.0009, 0.0005)]

    def apply(self, image, kind, seconds, amount=1.0):
        if kind == "rain":
            for index, sheet in enumerate(self.rain):
                fall = int(seconds * (2100 - 500 * index)) % self.height
                slide = int(seconds * (190 - 60 * index)) % self.width
                image = image + torch.roll(sheet, (fall, slide), (1, 2)) * (0.30 - 0.10 * index) * amount * torch.tensor([0.75, 0.82, 0.95], device=DEV)[:, None, None]
            return image.clamp(0, 1)
        tint = {"snow": (0.95, 0.96, 1.0), "motes": (1.0, 0.92, 0.72), "embers": (1.0, 0.55, 0.2)}[kind]
        direction = {"snow": 1, "motes": -1, "embers": -1}[kind]
        speed = {"snow": 120, "motes": 26, "embers": 150}[kind]
        for index, sheet in enumerate(self.flakes):
            fall = int(direction * seconds * speed * (1.0 - 0.35 * index)) % self.height
            slide = int(18 * math.sin(seconds * (0.5 + 0.2 * index) + index)) % self.width
            image = image + torch.roll(sheet, (fall, slide), (1, 2)) * (0.75 - 0.25 * index) * amount * torch.tensor(tint, device=DEV)[:, None, None]
        return image.clamp(0, 1)


class Film:
    def __init__(self, project):
        self.project = project
        self.width, self.height = project.size
        self.shots = project.shots()
        self.line = project.line
        self.total = self.line.frames
        self.cache = {}
        self.weather = None
        self.signature = project.cut_signature()
        tall = self.height > self.width
        self.fade_in = float(project.film.get("fade_in", 0.5 if tall else 1.6))
        self.fade_out = float(project.film.get("fade_out", 1.0 if tall else 4.0))
        yy, xx = torch.meshgrid(torch.linspace(-1, 1, self.height, device=DEV), torch.linspace(-1, 1, self.width, device=DEV), indexing="ij")
        radius = xx ** 2 * 0.80 + yy ** 2 * 0.90
        self.vignette = (1.0 - 0.20 * radius.clamp(0, 1.6) ** 1.5)[None]
        generator = torch.Generator(device="cpu").manual_seed(11)
        grain = torch.randn((1, self.height // 2, self.width // 2), generator=generator)
        self.grain = (1.0 + 0.012 * F.interpolate(grain[None], size=(self.height, self.width), mode="bilinear")[0]).to(DEV)

    def shot(self, index):
        spec = self.shots[index]
        if spec["id"] not in self.cache:
            keep = {self.shots[i]["id"] for i in (index - 1, index, index + 1) if 0 <= i < len(self.shots)}
            for key in [k for k in self.cache if k not in keep]:
                self.cache.pop(key).close()
            if DEV == "cuda":
                torch.cuda.empty_cache()
            self.cache[spec["id"]] = Shot(spec, self.project)
        return self.cache[spec["id"]]

    def index_at(self, seconds):
        index = 0
        for i, spec in enumerate(self.shots):
            if spec["start"] <= seconds + 1e-6:
                index = i
        return index

    def _shot_image(self, index, seconds):
        spec = self.shots[index]
        image = self.shot(index).frame(seconds - spec["start"], spec["length"])
        if spec.get("overlay"):
            if self.weather is None:
                self.weather = Weather(self.width, self.height)
            kind = spec["overlay"] if isinstance(spec["overlay"], str) else spec["overlay"]["kind"]
            amount = 1.0 if isinstance(spec["overlay"], str) else spec["overlay"].get("amount", 1.0)
            image = self.weather.apply(image, kind, seconds, amount)
        return image

    def frame(self, number):
        seconds = number / FPS
        index = self.index_at(seconds)
        spec = self.shots[index]
        end = self.shots[index + 1]["start"] if index + 1 < len(self.shots) else self.line.duration
        image = self._shot_image(index, seconds)
        kind, length = spec.get("trans", ("cut", 0.0))
        since = seconds - spec["start"]
        if kind == "dissolve" and since < length and index > 0:
            image = torch.lerp(self._shot_image(index - 1, seconds), image, smooth(since / length))
        elif kind == "dip" and since < length / 2:
            image = image * smooth(since / (length / 2))
        if index + 1 < len(self.shots):
            next_kind, next_length = self.shots[index + 1].get("trans", ("cut", 0.0))
            if next_kind == "dip" and end - seconds < next_length / 2:
                image = image * smooth((end - seconds) / (next_length / 2))
        if self.fade_in > 0 and seconds < self.fade_in:
            image = image * smooth(seconds / self.fade_in)
        remaining = self.line.duration - seconds
        if self.fade_out > 0 and remaining < self.fade_out:
            image = image * smooth(remaining / self.fade_out)
        return (image * self.vignette * self.grain).clamp(0, 1)

    def to_bytes(self, image):
        return (image * 255.0 + 0.5).clamp(0, 255).to(torch.uint8).permute(1, 2, 0).contiguous().cpu().numpy().tobytes()

    def render_chunk(self, chunk, seconds=30.0):
        folder = self.project.work / "chunks"
        folder.mkdir(parents=True, exist_ok=True)
        first = int(round(chunk * seconds * FPS))
        last = min(self.total, int(round((chunk + 1) * seconds * FPS)))
        # MP4 keeps exact 1/30 s frame times (Matroska rounds them to milliseconds), so joined chunks stay frame-accurate
        target, temporary = folder / f"{chunk:03d}.mp4", folder / f"{chunk:03d}.part.mp4"
        # the chunk is encoded once, at delivery quality: the export only joins chunks, it never encodes them again
        encoder = subprocess.Popen(
            ["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{self.width}x{self.height}",
             "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", str(self.project.film.get("preset", "medium")),
             "-crf", str(self.project.film.get("crf", 17)), "-profile:v", "high", "-level", "4.2", "-pix_fmt", "yuv420p",
             "-g", "60", "-bf", "2", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
             "-video_track_timescale", "15360", str(temporary)],
            stdin=subprocess.PIPE)
        with torch.no_grad():
            for number in range(first, last):
                encoder.stdin.write(self.to_bytes(self.frame(number)))
        encoder.stdin.close()
        if encoder.wait() != 0:
            raise RuntimeError("the video encoder failed")
        temporary.replace(target)
        (folder / f"{chunk:03d}.json").write_text(json.dumps({"first": first, "last": last, "final": True, "cut": self.signature,
                                                              "file": target.name}))
        return target

    def chunk_count(self, seconds=30.0):
        return math.ceil(self.total / (seconds * FPS))

    def close(self):
        for shot in self.cache.values():
            shot.close()
        self.cache.clear()


def render(project, force=False, only=None, log=print):
    """Render every missing chunk of the film. Returns the list of chunks that could not be made."""
    film = Film(project)
    failed = []
    for chunk in range(film.chunk_count()):
        if only is not None and chunk not in only:
            continue
        note = project.work / "chunks" / f"{chunk:03d}.json"
        saved = json.loads(note.read_text()) if note.is_file() else {}
        if not force and saved.get("cut") == film.signature and saved.get("file") \
                and (project.work / "chunks" / saved["file"]).is_file():
            continue                      # same cut, same renders: this chunk is still right
        try:
            log(f"chunk {chunk + 1}/{film.chunk_count()} -> {film.render_chunk(chunk)}")
        except Exception as error:      # usually a shot whose layers are not rendered yet: report and go on
            log(f"FAILED chunk {chunk}: {type(error).__name__}: {error}")
            failed.append(chunk)
            film.close()
    film.close()
    return failed


def still(project, ident, u, out):
    """One finished frame of shot ``ident`` (u = 0..1 through the shot) saved as an image."""
    film = Film(project)
    index = next(k for k, spec in enumerate(film.shots) if spec["id"] == ident)
    spec = film.shots[index]
    number = min(film.total - 1, int(round((spec["start"] + u * spec["length"]) * FPS)))
    with torch.no_grad():
        image = film.frame(number)
    array = np.frombuffer(film.to_bytes(image), dtype=np.uint8).reshape(film.height, film.width, 3)
    Image.fromarray(array).save(out)
    film.close()
    return number
