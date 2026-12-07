"""Everything the renderer draws by code: fonts, tracked labels, scene overlays and the finish layer."""

from __future__ import annotations

from functools import cache, lru_cache
from pathlib import Path

import numpy as np
import skia
from common import BRANDING, GOLD, INK, VELLUM
from PIL import Image, ImageFilter
from shots import smoothstep

W, H = 1920, 1080
FONTS = Path("/usr/share/fonts/opentype/urw-base35")
STACK_ALPHA = [1.0, 0.55, 0.36, 0.24, 0.14, 0.0]
LINE_GAP = 36
LINE_HEIGHT = 80
LABEL_CLEAR = 100          # prayer lines above this y are gone: the "A PRAYER" label sits at y 52 to 98


def colour(rgb, alpha=1.0):
    return skia.Color4f(rgb[0] / 255, rgb[1] / 255, rgb[2] / 255, alpha)


@cache
def typeface(name: str):
    return skia.Typeface.MakeFromFile(str(FONTS / name))


@cache
def font(size: float, bold: bool = False):
    f = skia.Font(typeface("P052-Bold.otf" if bold else "P052-Roman.otf"), size)
    f.setSubpixel(True)
    f.setEdging(skia.Font.Edging.kSubpixelAntiAlias)
    f.setHinting(skia.FontHinting.kNone)
    return f


def text_width(f, text: str, tracking: float = 0.0) -> float:
    if not tracking:
        return f.measureText(text)
    return sum(f.measureText(ch) + tracking for ch in text) - tracking


def draw_text(canvas, text, x, y, f, rgb, alpha=1.0, tracking=0.0, align="left", shadow=0.55):
    """One line of text at a baseline. `align` is left, center or right of x; tracking spaces letters."""
    if alpha <= 0.002 or not text:
        return
    width = text_width(f, text, tracking)
    x0 = x - width / 2 if align == "center" else x - width if align == "right" else x
    for blur_pass in ((True, False) if shadow else (False,)):
        paint = skia.Paint(AntiAlias=True)
        if blur_pass:
            paint.setColor4f(colour((0, 0, 0), alpha * shadow))
            paint.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, max(2.0, f.getSize() * 0.06)))
            dy = f.getSize() * 0.04
        else:
            paint.setColor4f(colour(rgb, alpha))
            dy = 0
        if tracking:
            cursor = x0
            for ch in text:
                canvas.drawString(ch, cursor, y + dy, f, paint)
                cursor += f.measureText(ch) + tracking
        else:
            canvas.drawString(text, x0, y + dy, f, paint)


def wrap(text: str, size: float, max_width: float, max_lines: int = 2, bold: bool = False):
    """(size, lines): shrinks the type until the text fits in `max_lines` lines of `max_width`."""
    while True:
        f = font(size, bold)
        lines, current = [], ""
        for word in text.split():
            trial = f"{current} {word}".strip()
            if current and f.measureText(trial) > max_width:
                lines.append(current)
                current = word
            else:
                current = trial
        lines.append(current)
        if len(lines) <= max_lines or size <= 36:
            return size, lines
        size -= 4


@lru_cache(maxsize=1)
def emblem():
    path = BRANDING / "mark.png"
    if not path.is_file():
        return None
    image = Image.open(path).convert("RGBA")
    return skia.Image.fromarray(np.asarray(image), colorType=skia.kRGBA_8888_ColorType,
                                alphaType=skia.kUnpremul_AlphaType), image.size


def draw_emblem(canvas, x, y, height, alpha=1.0, align="left"):
    """Draw the emblem with its top-left at (x, y); returns its width (0 when the file is missing)."""
    found = emblem()
    if not found:
        return 0.0
    image, (w, h) = found
    width = height * w / h
    left = x - width / 2 if align == "center" else x
    paint = skia.Paint(AntiAlias=True, Alphaf=alpha)
    canvas.drawImageRect(image, skia.Rect.MakeXYWH(left, y, width, height),
                         skia.SamplingOptions(skia.CubicResampler.Mitchell()), paint)
    return width


def finish_overlay() -> skia.Image:
    """Soft vignette plus a faint static paper grain, as one premultiplied RGBA image."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) / 1.414
    vignette = 0.42 * np.clip((r - 0.45) / 0.55, 0, 1) ** 1.6
    noise = np.random.default_rng(7).normal(0, 1, (H, W)).astype(np.float32)
    noise = np.asarray(Image.fromarray(((noise * 40) + 128).clip(0, 255).astype(np.uint8))
                       .filter(ImageFilter.GaussianBlur(0.6)), dtype=np.float32) - 128
    noise /= max(noise.std(), 1e-3)
    grain_a = np.clip(np.abs(noise) * 0.022, 0, 0.07)
    light = (noise > 0).astype(np.float32) * 255
    alpha = grain_a + vignette * (1 - grain_a)
    rgba = np.zeros((H, W, 4), np.uint8)
    rgba[..., :3] = (light * grain_a)[..., None].round().astype(np.uint8)
    rgba[..., 3] = (alpha * 255).round().astype(np.uint8)
    return skia.Image.fromarray(rgba, colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kPremul_AlphaType)


def vertical_band(canvas, top, bottom, alpha):
    """A soft dark band: transparent at both edges, deepest in the middle."""
    colors = [colour(INK, 0).toColor(), colour(INK, alpha).toColor(), colour(INK, alpha).toColor(),
              colour(INK, 0).toColor()]
    shader = skia.GradientShader.MakeLinear([(0, top), (0, bottom)], colors, [0, 0.3, 0.7, 1.0])
    canvas.drawRect(skia.Rect.MakeLTRB(0, top, W, bottom), skia.Paint(Shader=shader))


def draw_title_card(canvas, episode: dict, local: float):
    alpha = smoothstep(local / 0.5) * (1 - smoothstep((local - 3.8) / 0.7))
    if alpha <= 0:
        return
    season = episode["season"]
    vertical_band(canvas, 250, 830, 0.74 * alpha)
    label = f"{season['name'].upper()}  ·  DAY {season['day']} OF {season['days']}"
    draw_text(canvas, label, W / 2, 470, font(30), GOLD, alpha, tracking=8, align="center")
    paint = skia.Paint(AntiAlias=True, Alphaf=alpha * 0.9, Color4f=colour(GOLD, alpha * 0.9))
    canvas.drawRect(skia.Rect.MakeXYWH(W / 2 - 150, 506, 300, 2), paint)
    name = episode["person"]
    size = 168
    while text_width(font(size), name) > 1500 and size > 60:
        size -= 6
    draw_text(canvas, name, W / 2, 506 + 40 + size * 0.74, font(size), VELLUM, alpha, align="center", shadow=0.7)


def draw_scripture_label(canvas, reference: str, local: float, remaining: float):
    alpha = smoothstep((local - 0.5) / 0.7) * smoothstep(remaining / 0.7)
    draw_text(canvas, reference.upper(), 112, 972, font(30), GOLD, alpha, tracking=7, shadow=0.8)


def _block_positions(heights, current):
    """Block centres when `current` is the line in the middle (-1: none yet, the next waits below)."""
    cy = 655.0
    centres = {}
    if current >= 0:
        centres[current] = cy
    below = cy + (heights[current] / 2 if current >= 0 else 0)
    for j in range(current + 1, len(heights)):
        below += LINE_GAP + heights[j] / 2
        centres[j] = below
        below += heights[j] / 2
    above = cy - (heights[current] / 2 if current >= 0 else 0)
    for j in range(current - 1, -1, -1):
        above -= LINE_GAP + heights[j] / 2
        centres[j] = above
        above -= heights[j] / 2
    return centres


def _age_alpha(age: int) -> float:
    return 0.0 if age < 0 else STACK_ALPHA[min(age, len(STACK_ALPHA) - 1)]


def draw_prayer(canvas, lines: list[str], starts: list[float], t: float):
    """The prayer: a label with the emblem, the current line centred, earlier lines fading above."""
    label_font = font(26)
    label_width = text_width(label_font, "A PRAYER", 8)
    found = emblem()
    mark = 46 * found[1][0] / found[1][1] if found else 0
    left = W / 2 - (mark + (22 if mark else 0) + label_width) / 2
    draw_emblem(canvas, left, 52, 46)
    draw_text(canvas, "A PRAYER", left + (mark + 22 if mark else 0), 90, label_font, GOLD, 0.95, tracking=8)
    current = -1
    for index, start in enumerate(starts):
        if t >= start - 0.15:
            current = index
    if current < 0:
        return
    blocks = [wrap(text, 62, 1400) for text in lines]
    heights = [len(block[1]) * LINE_HEIGHT for block in blocks]
    glide = smoothstep((t - (starts[current] - 0.15)) / 0.5)
    before = _block_positions(heights, current - 1)
    now = _block_positions(heights, current)
    for j in range(max(0, current - 5), current + 1):
        alpha = _age_alpha(current - 1 - j) * (1 - glide) + _age_alpha(current - j) * glide
        if alpha <= 0.01:
            continue
        centre = before[j] * (1 - glide) + now[j] * glide
        size, rows = blocks[j]
        top = centre - heights[j] / 2
        for row, text in enumerate(rows):
            row_top = top + row * LINE_HEIGHT
            clear = smoothstep((row_top - LABEL_CLEAR) / 50)     # an old line fades out before it reaches the label
            draw_text(canvas, text, W / 2, row_top + size * 0.8 + 6, font(size), VELLUM,
                      alpha * clear, align="center", shadow=0.6)


def draw_end_card(canvas, episode: dict):
    mark = 96
    width = draw_emblem(canvas, W / 2, 46, mark, align="center")
    top = 46 + (mark if width else 0)
    draw_text(canvas, "Story & Prayer", W / 2, top + 98, font(96), VELLUM, align="center", shadow=0.7)
    draw_text(canvas, "A STORY FROM SCRIPTURE  ·  A PRAYER FOR TODAY", W / 2, top + 150, font(26), GOLD,
              tracking=7, align="center")
    draw_text(canvas, str(episode.get("site", "storyandprayer.com")).upper(), W / 2, top + 202, font(28), GOLD,
              tracking=8, align="center")


def blurred_dark(path: Path, radius: float = 20, level: float = 0.42) -> tuple:
    image = Image.open(path).convert("RGB")
    image = image.resize((W, round(W * image.height / image.width)), Image.Resampling.LANCZOS)
    image = image.filter(ImageFilter.GaussianBlur(radius))
    data = (np.asarray(image, dtype=np.float32) * level).astype(np.uint8)
    rgba = np.dstack([data, np.full(data.shape[:2], 255, np.uint8)])
    return (skia.Image.fromarray(rgba, colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kOpaque_AlphaType),
            (image.width, image.height), np.ascontiguousarray(rgba))


def thumbnail(art: Path, words: str, accent: str, out: Path) -> None:
    """1280x720: the art, a soft dark gradient on the left and the words drawn by code."""
    tw, th = 1280, 720
    source = Image.open(art).convert("RGB")
    scale = max(tw / source.width, th / source.height)
    source = source.resize((round(source.width * scale), round(source.height * scale)), Image.Resampling.LANCZOS)
    left, top = (source.width - tw) // 2, (source.height - th) // 2
    source = source.crop((left, top, left + tw, top + th))
    base = skia.Image.fromarray(np.dstack([np.asarray(source), np.full((th, tw), 255, np.uint8)]),
                                colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kOpaque_AlphaType)
    surface = skia.Surface(tw, th)
    canvas = surface.getCanvas()
    canvas.drawImage(base, 0, 0)
    shader = skia.GradientShader.MakeLinear(
        [(0, 0), (tw * 0.62, 0)], [colour(INK, 0.86).toColor(), colour(INK, 0.55).toColor(), colour(INK, 0).toColor()],
        [0, 0.55, 1.0])
    canvas.drawRect(skia.Rect.MakeWH(tw, th), skia.Paint(Shader=shader))
    tokens = words.upper().split()
    rows = []
    for token in tokens:  # one word per line; a short word joins the next one
        if rows and len(rows[-1][-1]) <= 2:
            rows[-1].append(token)
        else:
            rows.append([token])
    lines = [" ".join(row) for row in rows]
    box = 392
    size = 150
    while size > 56 and max(text_width(font(size, True), line) for line in lines) > box:
        size -= 4
    step = size * 1.02
    y = (th - step * (len(lines) - 1)) / 2 + size * 0.34
    accent_word = accent.upper()
    for line in lines:
        pieces = line.split(" ")
        cursor = 52.0
        for piece in pieces:
            rgb = GOLD if piece == accent_word else VELLUM
            draw_text(canvas, piece, cursor, y, font(size, True), rgb, 1.0, shadow=0.85)
            cursor += text_width(font(size, True), piece + " ")
        y += step
    draw_emblem(canvas, tw - 36 - 60 * 1.225, 30, 60, 0.95)
    out.parent.mkdir(parents=True, exist_ok=True)
    surface.makeImageSnapshot().save(str(out), skia.kPNG)
