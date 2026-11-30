"""Build the Receipt Noir art library: props, backgrounds, cards and contact sheets.

    python3 scripts/nine_dollar_popcorn/build_art.py

Output goes to .local/ytbot/library/nine-dollar-popcorn/art/ (private, reproducible).
Add a prop by writing one decorated function in props_*.py and running this again.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import props_everyday  # noqa: E402,F401  (registers props)
import props_money  # noqa: E402,F401
from kit import (BUTTER, CREAM, FONTS, INK, LIBRARY, PALETTE, PAPER, PAPER_D, RED, RED_D, SLATE,  # noqa: E402
                 SOFT, STEEL, circ, group, line, path, rect, svg, text)
from registry import CATEGORIES, PROPS  # noqa: E402

ART = LIBRARY / "art"
SIZES = {"wide": (1920, 1080), "tall": (1080, 1920)}


def glow(width: int, height: int, cy: float = 0.46) -> tuple[str, str]:
    defs = (f'<radialGradient id="glow" cx="50%" cy="{cy * 100:.0f}%" r="70%">'
            f'<stop offset="0" stop-color="{SOFT}"/><stop offset="1" stop-color="{INK}"/></radialGradient>')
    return defs, rect(0, 0, width, height, "url(#glow)")


def background(kind: str, width: int, height: int) -> str:
    defs, base = glow(width, height)
    if kind == "stage":
        return svg(base, width, height, defs)
    if kind == "ledger":
        rules = "".join(line(0, y, width, y, SLATE, 2, opacity=0.55) for y in range(90, height, 90))
        margin = line(width * 0.085, 0, width * 0.085, height, RED_D, 3, opacity=0.55)
        return svg(base + rules + margin, width, height, defs)
    if kind == "stripes":
        count = 12 if width > height else 8
        step = width / count
        bars = "".join(rect(i * step, 0, step + 1, height, RED, opacity=0.34 if i % 2 == 0 else 0.15)
                       for i in range(count))
        return svg(rect(0, 0, width, height, INK) + bars, width, height)
    if kind == "paper":
        rules = "".join(line(0, y, width, y, PAPER_D, 2, opacity=0.6) for y in range(120, height, 120))
        shade = (f'<radialGradient id="glow" cx="50%" cy="45%" r="75%"><stop offset="0" stop-color="{PAPER}"/>'
                 f'<stop offset="1" stop-color="{PAPER_D}"/></radialGradient>')
        return svg(rect(0, 0, width, height, "url(#glow)") + rules, width, height, shade)
    if kind == "spotlight":
        cone = (f'<linearGradient id="cone" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{CREAM}" '
                f'stop-opacity="0.16"/><stop offset="1" stop-color="{CREAM}" stop-opacity="0"/></linearGradient>')
        beam = path(f"M{width * 0.42},0 H{width * 0.58} L{width * 0.80},{height * 0.84} H{width * 0.20} Z",
                    "url(#cone)")
        floor = (f'<ellipse cx="{width / 2}" cy="{height * 0.84}" rx="{width * 0.30}" ry="{height * 0.045}" '
                 f'fill="{CREAM}" fill-opacity="0.10"/>')
        return svg(rect(0, 0, width, height, INK) + beam + floor, width, height, cone)
    raise ValueError(kind)


def card_price_tag() -> str:
    """Blank red tag, 1200x700. Code draws the price inside the box x 330-1120, y 110-590."""
    body = (path("M330,60 H1110 Q1160,60 1160,110 V590 Q1160,640 1110,640 H330 L60,350 Z", RED_D)
            + path("M330,60 H1110 Q1160,60 1160,110 V566 Q1160,616 1110,616 H330 L74,340 Z", RED)
            + circ(250, 340, 44, INK) + circ(250, 340, 44, "none", stroke=CREAM, stroke_width=12))
    return svg(body, 1200, 700)


def card_receipt() -> str:
    """Blank receipt, 900x1300. Code draws rows inside x 90-810, y 220-1120."""
    teeth = "".join(f"L{900 - 30 - i * 60},{1270 if i % 2 == 0 else 1230} " for i in range(14))
    body = (path(f"M30,30 H870 V1230 {teeth}L30,1230 Z", PAPER) + rect(820, 30, 50, 1200, PAPER_D, opacity=0.6)
            + rect(90, 90, 720, 12, INK, 6) + rect(90, 170, 720, 4, STEEL, 2))
    return svg(body, 900, 1300)


def card_lower_third() -> str:
    """Lower third, 1100x170. Title baseline y=74, subtitle baseline y=128, text starts x=56."""
    return svg(rect(0, 0, 1100, 170, INK, 18, opacity=0.92) + rect(0, 0, 16, 170, RED, 8)
               + rect(40, 150, 1020, 4, BUTTER, 2, opacity=0.7), 1100, 170)


def card_source() -> str:
    """Source footnote bar, 1920x64, placed at the bottom edge. Text baseline y=42, x=48."""
    return svg(rect(0, 0, 1920, 64, INK, opacity=0.82) + rect(0, 0, 1920, 3, SLATE)
               + text("SOURCE", 22, 48, 41, BUTTER, font="mono_bold", anchor="start", spacing=3), 1920, 64)


def card_end() -> str:
    """End card, 1920x1080: two 16:9 video slots and a subscribe circle, matching Studio's layout."""
    defs, base = glow(1920, 1080)
    slots = (rect(150, 330, 700, 394, SLATE, 22) + rect(150, 330, 700, 394, "none", 22, stroke=BUTTER,
                                                         stroke_width=6)
             + rect(1070, 330, 700, 394, SLATE, 22) + rect(1070, 330, 700, 394, "none", 22, stroke=BUTTER,
                                                           stroke_width=6))
    mark = group(props_everyday.brand_mark(), "translate(960 520) scale(0.30) translate(-400 -404)")
    return svg(base + slots + circ(960, 520, 140, SOFT) + circ(960, 520, 140, "none", stroke=RED,
                                                                 stroke_width=8)
               + mark + text("WATCH NEXT", 96, 960, 200, CREAM, spacing=4)
               + text("EVERYTHING HAS A PRICE. HERE'S WHO SETS IT.", 30, 960, 930, CREAM, font="mono",
                      spacing=4, opacity=0.8), 1920, 1080, defs)


def card_thumbnail() -> str:
    """Thumbnail base, 1280x720: stage glow and red rails. Code adds object, price and words.
    The bottom-right corner stays empty: YouTube covers it with the duration badge."""
    defs, base = glow(1280, 720, 0.5)
    return svg(base + rect(0, 0, 1280, 14, RED) + rect(0, 706, 1280, 14, RED), 1280, 720, defs)


CARDS = {
    "price_tag_blank": (card_price_tag, "Blank red price tag (1200x700). Price text is drawn by code."),
    "receipt_blank": (card_receipt, "Blank receipt paper (900x1300). Line items are drawn by code."),
    "lower_third": (card_lower_third, "Lower third plate (1100x170) for names and labels."),
    "source_bar": (card_source, "Bottom source bar (1920x64). Every sourced number shows it."),
    "end_card": (card_end, "End card (1920x1080) with two video slots and the subscribe circle."),
    "thumbnail_base": (card_thumbnail, "Thumbnail base (1280x720). Add one object, one price, <=3 words."),
}
BACKGROUNDS = {
    "stage": "Default dark stage with a soft centre glow. Use for most scenes.",
    "ledger": "Stage with ledger rules and a red margin. Use for numbers, lists and breakdowns.",
    "stripes": "Dimmed bucket stripes. Use for the cold open, chapter cards and brand moments.",
    "paper": "Cream receipt paper. Use sparingly as a pattern interrupt or for a quoted document.",
    "spotlight": "Spotlight cone and floor. Use to present one object as the suspect.",
}


def contact_sheet(names: list[str], title: str) -> str:
    columns, cell = 8, 240
    rows = -(-len(names) // columns)
    width, height = columns * cell, rows * (cell + 40) + 90
    body = rect(0, 0, width, height, INK) + text(title, 44, 30, 60, CREAM, anchor="start", spacing=2)
    for index, name in enumerate(names):
        x, y = (index % columns) * cell, 90 + (index // columns) * (cell + 40)
        body += group(PROPS[name].draw(), f"translate({x + 20} {y}) scale({200 / 512:.4f})")
        body += text(name, 17, x + cell / 2, y + 226, STEEL, font="mono")
    return svg(body, width, height)


def export(paths: list[Path], width: int | None = None) -> None:
    for start in range(0, len(paths), 30):
        command = ["inkscape", "--export-type=png"]
        if width:
            command.append(f"--export-width={width}")
        subprocess.run(command + [str(p) for p in paths[start:start + 30]], check=True, capture_output=True)


def main() -> None:
    for folder in ("props", "backgrounds", "cards", "sheets"):
        (ART / folder).mkdir(parents=True, exist_ok=True)
    manifest = {"style": "Receipt Noir", "palette": PALETTE, "fonts": FONTS, "props": {}, "backgrounds": {},
                "cards": {}}
    prop_files = []
    for name, item in sorted(PROPS.items()):
        target = ART / "props" / f"{name}.svg"
        target.write_text(svg(item.draw()), encoding="utf-8")
        prop_files.append(target)
        manifest["props"][name] = {"category": item.category, "meaning": item.meaning,
                                   "svg": f"art/props/{name}.svg", "png": f"art/props/{name}.png"}
    export(prop_files, 1024)
    for extra in sorted((ART / "props").glob("*.png")):  # props added from outside the vector kit
        if extra.stem not in PROPS:
            note = extra.with_suffix(".txt")
            manifest["props"][extra.stem] = {
                "category": "extra", "meaning": note.read_text(encoding="utf-8").strip() if note.is_file() else "",
                "png": f"art/props/{extra.name}"}

    plain = []
    for kind, meaning in BACKGROUNDS.items():
        for orientation, (width, height) in SIZES.items():
            target = ART / "backgrounds" / f"{kind}_{orientation}.svg"
            target.write_text(background(kind, width, height), encoding="utf-8")
            plain.append(target)
        manifest["backgrounds"][kind] = {"meaning": meaning, "wide": f"art/backgrounds/{kind}_wide.png",
                                         "tall": f"art/backgrounds/{kind}_tall.png"}
    for name, (draw, meaning) in CARDS.items():
        target = ART / "cards" / f"{name}.svg"
        target.write_text(draw(), encoding="utf-8")
        plain.append(target)
        manifest["cards"][name] = {"meaning": meaning, "png": f"art/cards/{name}.png",
                                   "layout": (draw.__doc__ or "").strip()}
    for category in CATEGORIES:
        names = sorted(n for n, item in PROPS.items() if item.category == category)
        if names:
            target = ART / "sheets" / f"sheet_{category}.svg"
            target.write_text(contact_sheet(names, f"RECEIPT NOIR / {category.upper()}"), encoding="utf-8")
            plain.append(target)
    export(plain)
    (ART / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"{len(PROPS)} props, {len(BACKGROUNDS) * 2} backgrounds, {len(CARDS)} cards -> {ART}")


if __name__ == "__main__":
    main()
