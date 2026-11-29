"""Stage the editable watch scene's dawn, daylight, twilight, and night sprites."""

from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter


PLATE_SIZE = (1672, 941)
SKY_PIVOT = (836, 145)
HORIZON_PIVOT = (836, 354)
HEARTH_PIVOT = (785, 775)
NEW_LAYERS = {"sun", "moon", "stars", "horizon-glow", "fire-glow"}


def _ease(value):
    t = np.clip(value, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _coordinates(width, height, center):
    x, y = center
    return (np.arange(width, dtype=np.float32)[None, :] + .5 - x,
            np.arange(height, dtype=np.float32)[:, None] + .5 - y)


def _sprite(color, alpha):
    shape = (*alpha.shape, 3)
    pixels = np.empty((*alpha.shape, 4), dtype=np.uint8)
    pixels[..., :3] = np.rint(np.clip(np.broadcast_to(color, shape), 0.0, 255.0)).astype(np.uint8)
    pixels[..., 3] = np.rint(np.clip(alpha, 0.0, 1.0) * 255).astype(np.uint8)
    return Image.fromarray(pixels)


def _grain(engraving, size, detail):
    """Raise the high-frequency marks in a quiet patch of the actual sky."""
    pigment = engraving.crop((647, 37, 957, 212)).convert("L")
    a = np.asarray(pigment, dtype=np.float32)
    b = np.asarray(pigment.filter(ImageFilter.GaussianBlur(2.2)), dtype=np.float32)
    ink = np.clip((a - b) / 23, -1.0, 1.0)
    if detail:
        ink = np.flip(ink, axis=detail % 2)
    w, h = size
    return np.tile(ink, (math.ceil(h / ink.shape[0]), math.ceil(w / ink.shape[1])))[:h, :w]


def solar_disk(engraving):
    size = (248, 248)
    center = (124, 124)
    x, y = _coordinates(*size, center)
    r = np.sqrt(x * x + y * y)
    grain = _grain(engraving, size, 0)
    body = _ease((29.2 - r + grain * .19) / 1.45)
    air = .22 * np.exp(-(r / 35) ** 1.51) + .077 * np.exp(-(r / 77) ** 2)
    air *= _ease((121 - r) / 28)
    halo = air * (1.0 + .075 * grain)
    alpha = halo + body * (1.0 - halo) * .97
    lit = _ease((34 - r) / 18)
    warm = np.stack((247 + 7 * lit + 2.2 * grain, 180 + 60 * lit + 2.5 * grain,
                     122 + 95 * lit + 3.0 * grain), axis=-1)
    return _sprite(warm, alpha), center


def lunar_disk(engraving):
    size = (140, 140)
    center = (70, 70)
    x, y = _coordinates(*size, center)
    x, y = x / 28.5, y / 28.5
    r = np.sqrt(x * x + y * y)
    surface = np.sqrt(np.maximum(1.0 - r * r, 0.0))
    light = np.clip(.86 * surface - .46 * x - .20 * y, 0.0, 1.0)
    grain = _grain(engraving, size, 1)
    wash = np.zeros_like(r)
    # Soft low-albedo maria and incised rims retain the texture of a printed moon.
    for cx, cy, width, height, tone in ((-.41, -.21, .38, .24, -.24), (.14, .21, .25, .33, -.19),
                                       (-.38, .44, .42, .18, -.17), (.24, -.55, .29, .21, -.18),
                                       (-.10, -.22, .17, .13, -.09), (.54, .03, .23, .22, -.18)):
        d = ((x - cx) / width) ** 2 + ((y - cy) / height) ** 2
        wash += tone * np.exp(-d * 1.36)
    for cx, cy, radius in ((-.61, -.01, .087), (-.19, .49, .115), (.11, -.50, .069),
                           (.02, .46, .049), (.29, -.23, .055), (-.43, -.56, .090)):
        d = np.sqrt(((x - cx) / radius) ** 2 + ((y - cy) / radius) ** 2)
        wash += -.045 * np.exp(-d * d * 2.3) + .054 * np.exp(-((d - .91) / .21) ** 2)
    reflected_light = _ease((light - .028) / .24)
    ink = 105 + 108 * light + wash * 97 + grain * 7.0
    silver = np.stack((ink * .96, ink * .993 + 1.3, ink * 1.028 + 2.8), axis=-1)
    globe = _ease((1.021 - r + grain * .003) / .036)
    pale_scatter = .075 * np.exp(-(r / 1.11) ** 2) * _ease((2.40 - r) / .74)
    alpha = pale_scatter + globe * (1 - pale_scatter) * (.11 + .89 * reflected_light)
    return _sprite(silver, alpha), center


def star_field():
    width, height = PLATE_SIZE[0], 376
    center = (width / 2, height / 2)
    rgba = np.zeros((height, width, 4), dtype=np.uint8)
    rng = np.random.default_rng(18644)
    points = 176
    for i in range(points):
        x, y = rng.uniform((22, 11), (width - 22, height - 11))
        bright = i < 11
        radius = rng.uniform(.46, .76) if bright else rng.uniform(.29, .58)
        level = rng.uniform(.62, .89) if bright else rng.uniform(.18, .59)
        level *= .48 + .52 * (1.0 - (y / height) ** 1.7)
        patch_x, patch_y = int(x) - 4, int(y) - 4
        xx, yy = _coordinates(9, 9, (x - patch_x, y - patch_y))
        distance = xx * xx + yy * yy
        core = np.exp(-distance / (radius * radius * .90))
        halo = np.exp(-distance / (radius * radius * 7.6))
        luminosity = np.rint(np.clip(level * (core + halo * .15), 0, 1) * 255).astype(np.uint8)
        patch = rgba[patch_y:patch_y + 9, patch_x:patch_x + 9]
        stronger = luminosity > patch[..., 3]
        shade = rng.uniform(0, 14)
        patch[..., 0][stronger] = 239 - shade
        patch[..., 1][stronger] = 238 - shade * .62
        patch[..., 2][stronger] = 233 + shade * .24
        patch[..., 3][stronger] = luminosity[stronger]
    return Image.fromarray(rgba), center


def horizon_light(engraving):
    size = (1616, 486)
    center = (808, 249)
    x, y = _coordinates(*size, center)
    grain = _grain(engraving, size, 2)
    tilt = 12 * np.sin(x / 369.0) + 7 * np.cos(x / 161.0)
    bright = np.exp(-((x + 83) / 568.0) ** 2 - ((y - tilt + 15) / 83.0) ** 2)
    broad = np.exp(-((x - 29) / 663.0) ** 2 - ((y - tilt + 11) / 143.0) ** 2)
    far = np.exp(-((x + 254) / 721.0) ** 2 - ((y - tilt + 52) / 211.0) ** 2)
    border = _ease((806 - abs(x)) / 157.0) * _ease((235 - abs(y + 2)) / 91.0)
    alpha = (.32 * bright + .18 * broad + .063 * far) * border * (1.0 + .14 * grain)
    tint = np.stack((220 + bright * 24 + grain * 3.0, 121 + bright * 51 + grain * 3.5,
                     85 + bright * 47 + grain * 4.0), axis=-1)
    return _sprite(tint, alpha), center


def hearth_light(engraving):
    size = (320, 244)
    center = (160, 145)
    x, y = _coordinates(*size, center)
    grain = _grain(engraving, size, 3)
    pale = np.exp(-((x + y * .11) / 34.0) ** 2 - ((y + 19) / 55.0) ** 2)
    ground = np.exp(-(x / 102.0) ** 2 - ((y - 15) / 45.0) ** 2)
    air = np.exp(-((x + y * .15) / 64.0) ** 2 - ((y + 49) / 71.0) ** 2)
    borders = (_ease((160 - abs(x)) / 44.0) * _ease((145 + y) / 32.0) * _ease((99 - y) / 31.0))
    alpha = borders * (pale * .20 + ground * .205 + air * .084) * (1.0 + .22 * grain)
    tint = np.stack((220 + pale * 31 + grain * 3.9, 109 + pale * 64 + grain * 4.8,
                     47 + pale * 51 + grain * 4.8), axis=-1)
    return _sprite(tint, alpha), center


def _save_layer(bundle, name, sprite, anchor):
    asset, center = sprite
    path = Path("layers") / f"{name}.png"
    asset.save(bundle / path, optimize=True)
    return {"id": name, "path": path.as_posix(), "motion": name,
            "x": int(round(anchor[0] - center[0])), "y": int(round(anchor[1] - center[1])),
            "width": asset.width, "height": asset.height, "pivot": list(anchor), "day_night": True}


def _isolate_clouds(bundle: Path, entry: dict) -> list[dict]:
    """Keep ink along the mountain and spire edges on the stationary sky pass."""
    source = bundle / entry["path"]
    with Image.open(source) as image:
        pixels = np.asarray(image.convert("RGBA")).copy()
    alpha = pixels[..., 3].astype(np.float32)
    x = np.arange(entry["width"], dtype=np.float32)[None, :] + entry["x"]
    y = np.arange(entry["height"], dtype=np.float32)[:, None] + entry["y"]
    weight = _ease((x - 545.0) / 161.0) * (1.0 - _ease((y - 162.0) / 76.0))
    fixed = np.rint(alpha * (1.0 - weight))
    drifting = np.rint((alpha - fixed) * 255.0 / np.maximum(1.0, 255.0 - fixed))
    sprites = []
    for layer, values in (
        (dict(entry, id=entry["id"] + "-horizon", motion="hold"), fixed),
        (entry, drifting),
    ):
        layer = dict(layer)
        pixels[..., 3] = np.clip(values, 0, 255).astype(np.uint8)
        drawing = Image.fromarray(pixels)
        bounds = drawing.getchannel("A").getbbox()
        if bounds is None:
            raise ValueError(f"empty cloud pass: {layer['id']}")
        left, top, right, bottom = bounds
        bounds = (max(0, left - 2), max(0, top - 2), min(drawing.width, right + 2), min(drawing.height, bottom + 2))
        drawing = drawing.crop(bounds)
        layer["path"] = f"layers/{layer['id']}.png"
        drawing.save(bundle / layer["path"], optimize=True)
        layer.update(x=entry["x"] + bounds[0], y=entry["y"] + bounds[1],
                     width=drawing.width, height=drawing.height, day_night=True)
        sprites.append(layer)
    return sprites


def _refine_cape_edge(bundle: Path, cape_entry: dict, sky_entry: dict) -> None:
    """Recover the original cloth coverage where the bright sky was caught in its matte."""
    path = bundle / cape_entry["path"]
    with Image.open(path) as image:
        cape = np.asarray(image.convert("RGBA")).copy()
    with Image.open(bundle / sky_entry["path"]) as image:
        sky = np.asarray(image.convert("RGB"))
    x, y = cape_entry["x"], cape_entry["y"]
    dx, dy = x - sky_entry["x"], y - sky_entry["y"]
    height, width = cape.shape[:2]
    sky_ink = sky[dy:dy + height, dx:dx + width].mean(axis=2)
    if sky_ink.shape != (height, width):
        raise ValueError("the stationary sky must cover the cape matte")
    ink = cape[..., :3].mean(axis=2)
    original_alpha = cape[..., 3].copy()

    def refine_span(ys: np.ndarray, xs: np.ndarray) -> None:
        solid = np.flatnonzero(original_alpha[ys, xs] == 255)
        if not solid.size:
            return
        start = solid[0]
        edge = slice(start, start + 11)
        cloth = np.flatnonzero(ink[ys[edge], xs[edge]] < 148)
        if not cloth.size or cloth[0] == 0:
            return
        stop = start + cloth[0]
        ys_edge, xs_edge = ys[start:stop], xs[start:stop]
        foreground = cape[ys[stop], xs[stop], :3]
        background = sky_ink[ys_edge, xs_edge]
        opacity = (background - ink[ys_edge, xs_edge]) / np.maximum(1., background - foreground.mean())
        cape[ys_edge, xs_edge, :3] = foreground
        cape[ys_edge, xs_edge, 3] = np.rint(255 * np.clip(opacity, 0., 1.)).astype(np.uint8)

    # Trace only the two contaminated exterior arcs of the registered engraving.
    columns = np.arange(max(0, 95 - x), min(width, 179 - x))
    for row in range(max(0, 338 - y), min(height, 445 - y)):
        refine_span(np.full_like(columns, row), columns)
    rows = np.arange(max(0, 245 - y), min(height, 276 - y))
    for column in range(max(0, 251 - x), min(width, 315 - x)):
        refine_span(rows, np.full_like(rows, column))

    Image.fromarray(cape).save(path, optimize=True)


def build(scene: Path, output: Path) -> None:
    """Copy the registered source files and write the five new unassociated-alpha PNGs."""
    source = scene.resolve()
    output = output.resolve()
    if output.exists():
        raise FileExistsError(output)
    if output.is_relative_to(source):
        raise ValueError("output must be outside the source bundle")
    manifest = json.loads((source / "scene.json").read_text(encoding="utf-8"))
    if (manifest["width"], manifest["height"]) != PLATE_SIZE:
        raise ValueError("use the registered 1672×941 engraving bundle")
    original = manifest["layers"]
    ids = [entry["id"] for entry in original]
    if not {"sky-base", "grass", "cape", "knight"}.issubset(ids) or NEW_LAYERS.intersection(ids):
        raise ValueError("source must be the original scene before the cycle layers")
    if len(set(ids)) != len(ids):
        raise ValueError("scene layer IDs must be unique")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".watch-stage-", dir=output.parent) as temporary:
        staged = Path(temporary) / "bundle"
        (staged / "layers").mkdir(parents=True)
        for entry in original:
            relative = Path(entry["path"])
            if relative.parent != Path("layers") or relative.suffix.lower() != ".png":
                raise ValueError(f"invalid relative layer path: {relative}")
            layer_source = (source / relative).resolve()
            if not layer_source.is_relative_to(source):
                raise ValueError(f"layer outside scene bundle: {relative}")
            shutil.copy2(layer_source, staged / relative)
        reference = staged / "reference.png"
        shutil.copy2(source / "reference.png", reference)
        by_id = {entry["id"]: entry for entry in original}
        _refine_cape_edge(staged, by_id["cape"], by_id["sky-base"])
        with Image.open(reference) as engraving:
            if engraving.size != PLATE_SIZE:
                raise ValueError("reference size differs from the registered scene")
            sky = [
                _save_layer(staged, "stars", star_field(), (PLATE_SIZE[0] // 2, 188)),
                _save_layer(staged, "sun", solar_disk(engraving), SKY_PIVOT),
                _save_layer(staged, "moon", lunar_disk(engraving), SKY_PIVOT),
                _save_layer(staged, "horizon-glow", horizon_light(engraving), HORIZON_PIVOT),
            ]
            glow = _save_layer(staged, "fire-glow", hearth_light(engraving), HEARTH_PIVOT)
        layers = []
        for entry in original:
            if entry["motion"] == "cloud":
                layers.extend(_isolate_clouds(staged, entry))
            else:
                layers.append({**entry, "day_night": True})
            if entry["id"] == "sky-base":
                layers.extend(sky)
            elif entry["id"] == "grass":
                layers.append(glow)
        manifest["layers"] = layers
        (staged / "scene.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        os.rename(staged, output)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scene", type=Path, required=True, help="Original directory containing scene.json")
    parser.add_argument("--output", type=Path, required=True, help="Destination for the new scene bundle")
    args = parser.parse_args()
    build(args.scene, args.output)


if __name__ == "__main__":
    main()
