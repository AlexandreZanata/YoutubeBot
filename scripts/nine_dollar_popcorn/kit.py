"""Shared drawing kit for the Nine Dollar Popcorn "Receipt Noir" library.

Every prop, template and brand graphic is built from these helpers so the palette,
corner radii and typography stay identical across the channel. Text is always turned
into outlines: a rendered asset never depends on which fonts a machine has matched.
"""

from __future__ import annotations

from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[2]
LIBRARY = ROOT / ".local" / "ytbot" / "library" / "nine-dollar-popcorn"
FONT_DIR = Path("/usr/share/fonts/opentype/fira")

# --- Palette (meanings: docs/channels/nine-dollar-popcorn-storyboard.md) ---
INK = "#0F1113"
SOFT = "#1C2026"
SLATE = "#2B313A"
STEEL = "#8A93A0"
STEEL_L = "#B9C0CA"
CREAM = "#F3E9D2"
PAPER = "#FBF6EA"
PAPER_D = "#E2D6BC"
BUTTER = "#F5C542"
BUTTER_L = "#FBE08A"
BUTTER_D = "#C98F1E"
RED = "#C8322B"
RED_D = "#9E241F"
ROSE = "#E58A82"
GREEN = "#2FA36B"
GREEN_D = "#1F7A4E"
BLUE = "#4A8FC7"
BLUE_D = "#2F6796"
BLUE_L = "#A9D0EC"
KRAFT = "#D2A869"
KRAFT_D = "#A87E45"
GLINT = "#FFF6D6"

PALETTE = {
    "ink": INK, "soft": SOFT, "slate": SLATE, "steel": STEEL, "steel_light": STEEL_L,
    "cream": CREAM, "paper": PAPER, "paper_shade": PAPER_D, "butter": BUTTER,
    "butter_light": BUTTER_L, "butter_deep": BUTTER_D, "red": RED, "red_deep": RED_D,
    "rose": ROSE, "green": GREEN, "green_deep": GREEN_D, "blue": BLUE, "blue_deep": BLUE_D,
    "blue_light": BLUE_L, "kraft": KRAFT, "kraft_deep": KRAFT_D, "glint": GLINT,
}

FONTS = {
    "heavy": "FiraSansCompressed-Heavy.otf",   # headlines, always capitals
    "bold": "FiraSans-Heavy.otf",              # badges and single glyphs
    "sans": "FiraSans-Medium.otf",             # body copy
    "mono": "FiraMono-Medium.otf",             # prices, receipts, sources
    "mono_bold": "FiraMono-Bold.otf",
}

_faces: dict[str, TTFont] = {}


def face(name: str) -> TTFont:
    if name not in _faces:
        _faces[name] = TTFont(FONT_DIR / FONTS[name])
    return _faces[name]


def _attrs(extra: dict) -> str:
    return "".join(f' {key.replace("_", "-")}="{value}"' for key, value in extra.items())


def rect(x, y, w, h, fill, r=0, **extra) -> str:
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}"{_attrs(extra)}/>'


def circ(cx, cy, r, fill, **extra) -> str:
    return f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill}"{_attrs(extra)}/>'


def ell(cx, cy, rx, ry, fill, **extra) -> str:
    return f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="{fill}"{_attrs(extra)}/>'


def poly(points, fill, **extra) -> str:
    text = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    return f'<polygon points="{text}" fill="{fill}"{_attrs(extra)}/>'


def path(d, fill="none", **extra) -> str:
    return f'<path d="{d}" fill="{fill}"{_attrs(extra)}/>'


def line(x1, y1, x2, y2, stroke, width=10, **extra) -> str:
    extra.setdefault("stroke_linecap", "round")
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{stroke}" '
            f'stroke-width="{width}"{_attrs(extra)}/>')


def group(body: str, transform: str | None = None, **extra) -> str:
    head = f' transform="{transform}"' if transform else ""
    return f"<g{head}{_attrs(extra)}>{body}</g>"


def text_width(font: str, value: str, size: float, spacing: float = 0.0) -> float:
    current = face(font)
    scale = size / current["head"].unitsPerEm
    cmap, metrics = current.getBestCmap(), current["hmtx"]
    return sum(metrics[cmap[ord(c)]][0] * scale + spacing for c in value) - spacing


def cap_height(font: str, size: float) -> float:
    current = face(font)
    return size * current["OS/2"].sCapHeight / current["head"].unitsPerEm


def text(value: str, size: float, x: float, y: float, fill: str, *, font: str = "heavy",
         anchor: str = "middle", spacing: float = 0.0, **extra) -> str:
    """Outlined text. `y` is the baseline; `anchor` is start, middle or end."""
    current = face(font)
    scale = size / current["head"].unitsPerEm
    cmap, glyphs, metrics = current.getBestCmap(), current.getGlyphSet(), current["hmtx"]
    width = text_width(font, value, size, spacing)
    cursor = x - (width if anchor == "end" else width / 2 if anchor == "middle" else 0)
    parts = []
    for char in value:
        glyph = cmap[ord(char)]
        pen = SVGPathPen(glyphs)
        glyphs[glyph].draw(TransformPen(pen, (scale, 0, 0, -scale, cursor, y)))
        parts.append(pen.getCommands())
        cursor += metrics[glyph][0] * scale + spacing
    return f'<path d="{" ".join(parts)}" fill="{fill}"{_attrs(extra)}/>'


def svg(body: str, width: int = 512, height: int = 512, defs: str = "") -> str:
    head = f"<defs>{defs}</defs>" if defs else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
            f'width="{width}" height="{height}">{head}{body}</svg>\n')
