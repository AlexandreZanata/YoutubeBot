"""Render a Nine Dollar Popcorn storyboard: Receipt Noir scenes, music, effects and narration.

    python3 scripts/nine_dollar_popcorn/render_storyboard.py validate STORYBOARD.json [--facts FACTS.json]
    python3 scripts/nine_dollar_popcorn/render_storyboard.py frame STORYBOARD.json --at 3.2 --out frame.png
    python3 scripts/nine_dollar_popcorn/render_storyboard.py render STORYBOARD.json --out video.mp4 [--tall]
    python3 scripts/nine_dollar_popcorn/render_storyboard.py thumbnail --prop popcorn_plain --price '$9' \
        --words "WHY SO MUCH" --out thumbnail.png

The storyboard contract is docs/channels/nine-dollar-popcorn-storyboard.md. Text and numbers
are always drawn here by code, never by an image model. The narration is muxed with one static
gain: it is never time-stretched, compressed or otherwise processed.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import skia
from scipy.io import wavfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit import FONT_DIR, FONTS, LIBRARY, PALETTE  # noqa: E402

W, H = 1920, 1080
SR = 48000
RISE = 0.28           # house entrance: content rises and fades in
# Scenes that keep revealing items may run to 18 s when those items are cued; the rest stop at 12.
STEPPED_TYPES = {"price_split", "receipt", "flow", "compare", "bars", "timeline", "list", "hook_price"}
NUMBER_TYPES = {"hook_price", "price_split", "receipt", "compare", "big_number", "bars"}


def color(name: str, alpha: float = 1.0) -> int:
    value = PALETTE.get(name, name).lstrip("#")
    return skia.Color(int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16), int(255 * max(0, min(1, alpha))))


def clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


def ease_out(p: float) -> float:
    return 1 - (1 - clamp(p)) ** 3


def ease_back(p: float) -> float:
    p = clamp(p)
    return 1 + 2.70158 * (p - 1) ** 3 + 1.70158 * (p - 1) ** 2


def progress(t: float, start: float, length: float) -> float:
    return clamp((t - start) / length) if length > 0 else float(t >= start)


class Kit:
    def __init__(self) -> None:
        self.faces = {key: skia.Typeface.MakeFromFile(str(FONT_DIR / name)) for key, name in FONTS.items()}
        self.images: dict[str, skia.Image] = {}
        self.sampling = skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear)

    def font(self, key: str, size: float) -> skia.Font:
        font = skia.Font(self.faces[key], size)
        font.setSubpixel(True)
        return font

    def image(self, relative: str) -> skia.Image:
        if relative not in self.images:
            path = LIBRARY / relative
            if not path.is_file():
                raise FileNotFoundError(f"{path} is missing; run build_art.py first")
            self.images[relative] = skia.Image.open(str(path))
        return self.images[relative]

    def width(self, value: str, key: str, size: float) -> float:
        return self.font(key, size).measureText(value)

    def text(self, canvas, value: str, x: float, y: float, key: str, size: float, tone: str = "cream", *,
             anchor: str = "middle", alpha: float = 1.0, max_width: float | None = None) -> float:
        if max_width:
            size = min(size, size * max_width / max(1.0, self.width(value, key, size)))
        font = self.font(key, size)
        width = font.measureText(value)
        left = x - (width if anchor == "end" else width / 2 if anchor == "middle" else 0)
        canvas.drawString(value, left, y, font, skia.Paint(AntiAlias=True, Color=color(tone, alpha)))
        return width

    def wrap(self, value: str, key: str, size: float, max_width: float) -> list[str]:
        lines, current = [], ""
        for word in value.split():
            trial = f"{current} {word}".strip()
            if current and self.width(trial, key, size) > max_width:
                lines.append(current)
                current = word
            else:
                current = trial
        return lines + ([current] if current else [])

    def prop(self, canvas, name: str, cx: float, cy: float, size: float, *, alpha: float = 1.0,
             scale: float = 1.0, rotation: float = 0.0) -> None:
        self.picture(canvas, f"art/props/{name}.png", cx, cy, size, size, alpha=alpha, scale=scale,
                     rotation=rotation)

    def picture(self, canvas, relative: str, cx: float, cy: float, width: float, height: float, *,
                alpha: float = 1.0, scale: float = 1.0, rotation: float = 0.0) -> None:
        if alpha <= 0 or scale <= 0:
            return
        canvas.save()
        canvas.translate(cx, cy)
        canvas.rotate(rotation)
        canvas.scale(scale, scale)
        paint = skia.Paint(AntiAlias=True)
        paint.setAlphaf(clamp(alpha))
        canvas.drawImageRect(self.image(relative), skia.Rect.MakeXYWH(-width / 2, -height / 2, width, height),
                             self.sampling, paint)
        canvas.restore()

    def box(self, canvas, x: float, y: float, width: float, height: float, tone: str, radius: float = 0,
            alpha: float = 1.0) -> None:
        if width <= 0 or height <= 0:
            return
        canvas.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x, y, width, height), radius, radius),
                         skia.Paint(AntiAlias=True, Color=color(tone, alpha)))


def split_number(value: str) -> tuple[str, float, str, int, bool] | None:
    match = re.match(r"^(\D*?)(\d[\d,]*\.?\d*)(.*)$", value)
    if not match:
        return None
    digits = match.group(2)
    decimals = len(digits.split(".")[1]) if "." in digits else 0
    return match.group(1), float(digits.replace(",", "")), match.group(3), decimals, "," in digits


def counted(value: str, p: float) -> str:
    """'$9.00' at p=0.5 -> '$4.50'. Text without a number is returned unchanged."""
    parts = split_number(value)
    if parts is None or p >= 1:
        return value
    prefix, number, suffix, decimals, grouped = parts
    return f"{prefix}{number * ease_out(p):{',' if grouped else ''}.{decimals}f}{suffix}"


def float_y(t: float, phase: float = 0.0, amount: float = 7.0) -> float:
    return math.sin(t * 1.5 + phase) * amount


# --- Scene types. Each has draw(canvas, kit, scene, t, length) and sfx(scene, length). ----

def hook_times(scene):
    cued = scene.get("cue_times") or []
    tag = cued[0] - 0.45 if cued else 0.6
    return max(0.3, tag), (cued[1] if len(cued) > 1 else max(0.3, tag) + 1.3)


def draw_hook_price(canvas, kit, scene, t, length):
    tag_at, question_at = hook_times(scene)
    kit.text(canvas, scene.get("kicker", ""), 960, 170, "heavy", 104, alpha=ease_out(progress(t, 0.0, 0.3)),
             max_width=1700)
    pop = progress(t, 0.15, 0.4)
    kit.prop(canvas, scene["prop"], 590, 560 + float_y(t), 600, scale=ease_back(pop), alpha=clamp(pop * 3))
    slide = ease_out(progress(t, tag_at, 0.4))
    tag_x = 1330 + (1 - slide) * 700
    kit.picture(canvas, "art/cards/price_tag_blank.png", tag_x, 560 + float_y(t, 1.3), 760, 443, alpha=slide,
                rotation=-6)
    canvas.save()
    canvas.rotate(-6, tag_x, 560)
    kit.text(canvas, counted(scene["price"], progress(t, tag_at + 0.35, 0.8)), tag_x + 70, 628 + float_y(t, 1.3),
             "bold", 210, alpha=slide, max_width=470)
    canvas.restore()
    question = scene.get("question", "")
    shown = question[:int(len(question) * progress(t, question_at, max(0.4, len(question) * 0.035)))]
    kit.text(canvas, shown, 960, 985, "mono", 46, "butter", max_width=1700)


def sfx_hook_price(scene, length):
    tag_at, _ = hook_times(scene)
    return [(0.15, "pop_2"), (tag_at, "whoosh_short"), (tag_at + 1.15, "cash_register")]


def draw_prop_hero(canvas, kit, scene, t, length):
    pop = progress(t, 0.1, 0.4)
    kit.prop(canvas, scene["prop"], 960, 440 + float_y(t), 560, scale=ease_back(pop), alpha=clamp(pop * 3))
    rise = ease_out(progress(t, 0.5, 0.35))
    kit.text(canvas, scene.get("headline", ""), 960, 860 + (1 - rise) * 40, "heavy", 124, alpha=rise,
             max_width=1700)
    caption = ease_out(progress(t, 0.9, 0.35))
    kit.text(canvas, scene.get("caption", ""), 960, 950, "sans", 46, alpha=caption * 0.85, max_width=1600)


def sfx_prop_hero(scene, length):
    return [(0.1, "pop_1"), (0.5, "tick")]


def split_timing(scene, length):
    return item_times(scene, length, len(scene["parts"]), 0.6, 0.9)


def draw_price_split(canvas, kit, scene, t, length):
    kit.text(canvas, scene.get("title", ""), 960, 190, "heavy", 96, alpha=ease_out(progress(t, 0, 0.3)),
             max_width=1700)
    parts = scene["parts"]
    total = scene.get("total") or sum(part["value"] for part in parts)
    pattern = scene.get("format", "${:.2f}")
    times = split_timing(scene, length)
    step = (times[1] - times[0]) if len(times) > 1 else 0.9
    left, width, top, height = 210, 1500, 430, 150
    kit.box(canvas, left - 10, top - 10, width + 20, height + 20, "slate", 26, ease_out(progress(t, 0.2, 0.3)))
    cursor = left
    canvas.save()
    canvas.clipRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(left, top, width, height), 18, 18), True)
    spans = []
    for index, part in enumerate(parts):
        full = width * part["value"] / total
        grown = full * ease_out(progress(t, times[index], min(1.2, step * 0.85)))
        kit.box(canvas, cursor, top, grown, height, part.get("color", "butter"))
        spans.append((cursor, full))
        cursor += full
    canvas.restore()
    for index, (part, (x, full)) in enumerate(zip(parts, spans)):
        shown = ease_out(progress(t, times[index] + min(0.6, step * 0.5), 0.3))
        low = index % 2 == 1
        value_y = top - 34 if not low else top + height + 78
        label_y = top - 96 if not low else top + height + 132
        centre = max(left + 110, min(left + width - 110, x + full / 2))
        kit.box(canvas, x + full / 2 - 2, (top - 22) if not low else (top + height), 4, 22,
                part.get("color", "butter"), 2, shown)
        kit.text(canvas, pattern.format(part["value"]), centre, value_y, "mono_bold", 54,
                 part.get("color", "butter"), alpha=shown)
        kit.text(canvas, part["label"], centre, label_y, "sans", 36, alpha=shown * 0.9, max_width=420)
    done = ease_out(progress(t, times[-1] + min(1.4, step) + 0.1, 0.35))
    kit.text(canvas, scene.get("verdict", ""), 960, 900, "heavy", 78, "butter", alpha=done, max_width=1700)


def sfx_price_split(scene, length):
    times = split_timing(scene, length)
    step = (times[1] - times[0]) if len(times) > 1 else 0.9
    events = [(0.15, "paper_swish")] + [(at, f"note_{min(5, index + 1)}") for index, at in enumerate(times)]
    return events + [(times[-1] + min(1.4, step) + 0.1, "ding")]


def receipt_timing(scene, length):
    count = len(scene["rows"])
    step = min(0.55, max(0.22, (length - 2.4) / (count + 1)))
    return 0.75, step


def draw_receipt(canvas, kit, scene, t, length):
    drop = ease_out(progress(t, 0.1, 0.5))
    cx, cy = 610, 520 - (1 - drop) * 900
    kit.picture(canvas, "art/cards/receipt_blank.png", cx, cy, 644, 930, rotation=-2)
    canvas.save()
    canvas.rotate(-2, cx, cy)
    top = cy - 465
    gap = min(104, 520 / max(1, len(scene["rows"])))
    kit.text(canvas, scene.get("title", "RECEIPT"), cx, top + 106, "mono_bold", 36, "ink", max_width=520)
    start, step = receipt_timing(scene, length)
    for index, (label, price) in enumerate(scene["rows"]):
        shown = progress(t, start + index * step, 0.18)
        y = top + 210 + index * gap
        kit.text(canvas, label, cx - 256, y, "mono", 33, "slate", anchor="start", alpha=shown, max_width=370)
        kit.text(canvas, price, cx + 250, y, "mono_bold", 33, "ink", anchor="end", alpha=shown)
    total = scene.get("total")
    if total:
        shown = ease_back(progress(t, start + len(scene["rows"]) * step + 0.15, 0.3))
        y = top + 820
        kit.box(canvas, cx - 256, y - 62, 506, 4, "ink", 2, clamp(shown))
        kit.text(canvas, total[0], cx - 256, y, "mono_bold", 44, "red", anchor="start", alpha=clamp(shown))
        kit.text(canvas, total[1], cx + 250, y, "mono_bold", 52, "red", anchor="end", alpha=clamp(shown))
    canvas.restore()
    lines = kit.wrap(scene.get("headline", ""), "heavy", 110, 800)
    for index, row in enumerate(lines[:4]):
        shown = ease_out(progress(t, 0.5 + index * 0.18, 0.35))
        kit.text(canvas, row, 1050, 440 + index * 122 - (len(lines) - 1) * 40 + (1 - shown) * 30, "heavy", 110,
                 "butter" if index == len(lines) - 1 else "cream", anchor="start", alpha=shown)
    if scene.get("prop"):
        pop = progress(t, 1.0, 0.4)
        kit.prop(canvas, scene["prop"], 1620, 830 + float_y(t), 300, scale=ease_back(pop), alpha=clamp(pop * 3))


def sfx_receipt(scene, length):
    start, step = receipt_timing(scene, length)
    events = [(0.1, "receipt_print")] + [(start + index * step, "tick") for index in range(len(scene["rows"]))]
    return events + ([(start + len(scene["rows"]) * step + 0.15, "stamp")] if scene.get("total") else [])


def flow_times(scene, length):
    return item_times({**scene, "step": scene.get("step", 0.9)}, length, len(scene["nodes"]), 0.2, 0.9)


def draw_flow(canvas, kit, scene, t, length):
    kit.text(canvas, scene.get("title", ""), 960, 170, "heavy", 90, alpha=ease_out(progress(t, 0, 0.3)),
             max_width=1700)
    nodes = scene["nodes"]
    times = flow_times(scene, length)
    span = min(1320, 500 * len(nodes))
    gap = span / max(1, len(nodes) - 1) if len(nodes) > 1 else 0
    size = min(320, 1100 / len(nodes))
    for index, node in enumerate(nodes):
        x = 960 - span / 2 + index * gap if len(nodes) > 1 else 960
        pop = progress(t, times[index], 0.4)
        kit.prop(canvas, node["prop"], x, 520 + float_y(t, index), size, scale=ease_back(pop), alpha=clamp(pop * 3))
        kit.text(canvas, node.get("label", ""), x, 520 + size / 2 + 86, "heavy", 62, alpha=clamp(pop * 2),
                 max_width=min(gap * 0.88 if gap else 900, 2 * min(x, 1920 - x) - 130))
        if index == len(nodes) - 1:
            continue
        drawn = ease_out(progress(t, times[index + 1] - 0.5, 0.45))
        x1, x2 = x + size / 2 + 26, x + gap - size / 2 - 26
        tip = x1 + (x2 - x1) * drawn
        if drawn > 0:
            canvas.drawLine(x1, 520, tip, 520, skia.Paint(AntiAlias=True, Color=color("butter"), StrokeWidth=12,
                                                         StrokeCap=skia.Paint.kRound_Cap))
            head = skia.Path()
            head.moveTo(tip + 26, 520)
            head.lineTo(tip - 6, 496)
            head.lineTo(tip - 6, 544)
            head.close()
            canvas.drawPath(head, skia.Paint(AntiAlias=True, Color=color("butter")))
        amounts = scene.get("amounts", [])
        if index < len(amounts):
            kit.text(canvas, amounts[index], (x1 + x2) / 2 + 10, 470, "mono_bold", 42, "butter",
                     alpha=clamp((drawn - 0.5) * 2), max_width=(x2 - x1) * 1.5)
    verdict = ease_out(progress(t, times[-1] + 0.7, 0.35))
    kit.text(canvas, scene.get("verdict", ""), 960, 960, "sans", 50, alpha=verdict * 0.9, max_width=1700)


def sfx_flow(scene, length):
    times = flow_times(scene, length)
    events = []
    for index, at in enumerate(times):
        events.append((at, f"pop_{index % 3 + 1}"))
        if index:
            events += [(max(0.0, at - 0.5), "whoosh_short")]
    return events


def compare_times(scene):
    """(prop, value, note) times for the left and the right side. Cues are the moments the
    values are spoken: [left value, right value, left note, right note]."""
    cued = scene.get("cue_times") or []
    left_value = cued[0] if cued else 0.9
    right_value = cued[1] if len(cued) > 1 else left_value + 0.5
    left_pop = min(0.2, max(0.1, left_value - 0.7))
    right_pop = left_pop + 0.5 if scene.get("both_early") or len(cued) < 2 else max(0.3, right_value - 0.7)
    left_note = cued[2] if len(cued) > 2 else left_value + 0.8
    right_note = cued[3] if len(cued) > 3 else right_value + 0.8
    return (left_pop, left_value, left_note), (right_pop, right_value, right_note)


def draw_compare(canvas, kit, scene, t, length):
    kit.text(canvas, scene.get("title", ""), 960, 150, "heavy", 84, alpha=ease_out(progress(t, 0, 0.3)),
             max_width=1700)
    left, right = compare_times(scene)
    for side, x, (pop_at, value_at, note_at) in ((scene["left"], 520, left), (scene["right"], 1400, right)):
        pop = progress(t, pop_at, 0.4)
        kit.prop(canvas, side["prop"], x, 430 + float_y(t, x), 400, scale=ease_back(pop), alpha=clamp(pop * 3))
        kit.text(canvas, side.get("label", ""), x, 740, "heavy", 76, alpha=clamp(pop * 2), max_width=760)
        kit.text(canvas, counted(side.get("value", ""), progress(t, value_at, 0.9)), x, 880, "mono_bold", 104,
                 side.get("color", "butter"), alpha=progress(t, value_at - 0.05, 0.15), max_width=760)
        kit.text(canvas, side.get("note", ""), x, 950, "sans", 38, alpha=ease_out(progress(t, note_at, 0.3)) * 0.85,
                 max_width=760)
    versus = progress(t, right[0] + 0.25, 0.3)
    if versus > 0:
        canvas.save()
        canvas.translate(960, 430)
        canvas.scale(ease_back(versus), ease_back(versus))
        canvas.drawCircle(0, 0, 78, skia.Paint(AntiAlias=True, Color=color("butter")))
        kit.text(canvas, "VS", 0, 30, "heavy", 84, "ink")
        canvas.restore()


def sfx_compare(scene, length):
    left, right = compare_times(scene)
    return [(left[0], "pop_1"), (right[0], "pop_2"), (right[0] + 0.25, "stamp"), (left[1], "tick"), (right[1], "tick")]


def number_time(scene):
    cued = scene.get("cue_times") or []
    return max(0.2, cued[0] - 0.3) if cued else float(scene.get("count_at", 0.3))


def draw_big_number(canvas, kit, scene, t, length):
    at = number_time(scene)
    kit.text(canvas, scene.get("kicker", ""), 960, 230, "heavy", 80, alpha=ease_out(progress(t, 0, 0.3)),
             max_width=1700)
    grow = progress(t, at, 1.0)
    landed = progress(t, at + 1.0, 0.25)
    pulse = 1 + 0.06 * math.sin(landed * math.pi)
    canvas.save()
    canvas.translate(960, 560)
    canvas.scale(pulse, pulse)
    kit.text(canvas, counted(scene["value"], grow), 0, 120, "bold", 360, scene.get("color", "butter"),
             alpha=progress(t, at - 0.05, 0.15), max_width=1600)
    canvas.restore()
    caption = ease_out(progress(t, at + 1.1, 0.35))
    for index, row in enumerate(kit.wrap(scene.get("caption", ""), "sans", 54, 1500)[:2]):
        kit.text(canvas, row, 960, 850 + index * 68, "sans", 54, alpha=caption * 0.92)


def sfx_big_number(scene, length):
    at = number_time(scene)
    counting = split_number(scene["value"]) is not None
    return ([(at, "count_up_1s")] if counting else []) + [(at + 1.0, "boom" if scene.get("impact") else "stamp")]


def draw_chapter(canvas, kit, scene, t, length):
    number = scene.get("number")
    slide = ease_out(progress(t, 0.1, 0.4))
    if number is not None:
        kit.text(canvas, f"{int(number):02d}", 300 - (1 - slide) * 200, 620, "mono_bold", 230, "butter", alpha=slide)
    left = 520 if number is not None else 190
    lines = kit.wrap(scene["title"], "heavy", 150, 1920 - left - 150)[:3]
    for index, row in enumerate(lines):
        shown = ease_out(progress(t, 0.25 + index * 0.14, 0.35))
        kit.text(canvas, row, left + (1 - shown) * 60, 560 + index * 160 - (len(lines) - 1) * 80 + 50, "heavy", 150,
                 anchor="start", alpha=shown)
    kit.box(canvas, left, 560 + len(lines) * 80 + 40, 620 * ease_out(progress(t, 0.5, 0.5)), 14, "red", 7)


def sfx_chapter(scene, length):
    return [(0.05, "whoosh_long"), (0.5, "stamp")]


def statement_words(scene):
    """Words with their emphasis flag; *asterisks* may wrap one word or several."""
    words, inside = [], False
    for token in scene["text"].split():
        if token.startswith("*"):
            inside = True
        words.append((token.replace("*", ""), inside))
        if token.rstrip(".,!?;:").endswith("*"):
            inside = False
    return words


def draw_statement(canvas, kit, scene, t, length):
    words = statement_words(scene)
    size = scene.get("size", 128)
    lines, current, width = [], [], 0.0
    for index, (word, strong) in enumerate(words):
        advance = kit.width(word + " ", "heavy", size)
        if current and width + advance > 1560:
            lines.append(current)
            current, width = [], 0.0
        current.append((index, word, strong, advance))
        width += advance
    lines.append(current)
    reveal = scene.get("reveal", min(length * 0.55, len(words) * 0.22))
    top = 540 - (len(lines) - 1) * size * 0.58 + size * 0.35
    for row, items in enumerate(lines):
        x = 960 - sum(item[3] for item in items) / 2
        for index, word, strong, advance in items:
            shown = ease_back(progress(t, 0.15 + reveal * index / len(words), 0.22))
            canvas.save()
            canvas.translate(x, top + row * size * 1.16)
            canvas.scale(max(0.01, shown), max(0.01, shown))
            kit.text(canvas, word, 0, 0, "heavy", size, "butter" if strong else "cream", anchor="start",
                     alpha=clamp(shown * 2))
            canvas.restore()
            x += advance


def sfx_statement(scene, length):
    words = statement_words(scene)
    reveal = scene.get("reveal", min(length * 0.55, len(words) * 0.22))
    return [(0.15 + reveal * index / len(words), f"type_key_{index % 3 + 1}") for index in range(len(words))]


def draw_end_card(canvas, kit, scene, t, length):
    shown = 1.0 if scene.get("transition") == "cut" else ease_out(progress(t, 0, 0.5))
    kit.picture(canvas, "art/cards/end_card.png", 960, 540, 1920, 1080, alpha=shown)


def sfx_end_card(scene, length):
    return [(0.0, "whoosh_long")]


def item_times(scene, length, count, default_first=0.6, ceiling=0.8):
    """When each item of a scene appears. `cue` pins items to spoken words (resolved into
    cue_times from the narration timeline); otherwise first_at/step or an even spread."""
    cued = scene.get("cue_times") or []
    if len(cued) >= count:
        return [max(0.0, value) for value in cued[:count]]
    step = float(scene.get("step", min(ceiling, max(0.3, (length - 2.0) / max(1, count)))))
    first = float(scene.get("first_at", default_first))
    return [first + index * step for index in range(count)]


def draw_quote(canvas, kit, scene, t, length):
    slide = ease_out(progress(t, 0.05, 0.45))
    cx, cy = 960, 520 + (1 - slide) * 80
    size = 66
    lines = kit.wrap(scene["text"], "sans", size, 1260)
    while len(lines) > 5 and size > 40:
        size -= 4
        lines = kit.wrap(scene["text"], "sans", size, 1260)
    canvas.save()
    canvas.rotate(-1.2, cx, cy)
    kit.box(canvas, cx - 760, cy - 310, 1520, 620, "paper", 18, slide)
    kit.box(canvas, cx - 760, cy - 310, 18, 620, "red", 9, slide)
    kit.text(canvas, "\u201c", cx - 700, cy - 110, "heavy", 240, "red", anchor="start", alpha=slide)
    leading = size * 1.32
    first = cy - (len(lines) - 1) * leading / 2 + 10
    for index, row in enumerate(lines):
        shown = ease_out(progress(t, 0.35 + index * 0.2, 0.3))
        kit.text(canvas, row, cx - 560, first + index * leading, "sans", size, "ink", anchor="start", alpha=shown)
    signed = ease_out(progress(t, 0.5 + len(lines) * 0.2, 0.3))
    kit.text(canvas, scene.get("attribution", ""), cx + 700, cy + 262, "mono_bold", 32, "red_deep", anchor="end",
             alpha=signed, max_width=1300)
    canvas.restore()


def sfx_quote(scene, length):
    return [(0.05, "paper_swish"), (1.5, "stamp")]


def draw_bars(canvas, kit, scene, t, length):
    kit.text(canvas, scene.get("title", ""), 960, 180, "heavy", 90, alpha=ease_out(progress(t, 0, 0.3)),
             max_width=1700)
    rows = scene["rows"]
    largest = float(scene.get("max") or max(row["value"] for row in rows))
    times = item_times(scene, length, len(rows))
    pitch = min(230, 640 / len(rows))
    thick = pitch * 0.5
    label_size, value_size = (50, 76) if len(rows) <= 3 else (42, 58)
    top = 560 - pitch * len(rows) / 2 + 40
    for index, row in enumerate(rows):
        grown = ease_out(progress(t, times[index], 0.8))
        y = top + index * pitch
        tone = row.get("color", "butter")
        kit.text(canvas, row["label"], 640, y + thick * 0.5 + label_size * 0.34, "sans", label_size, anchor="end",
                 alpha=progress(t, times[index] - 0.25, 0.2), max_width=500)
        kit.box(canvas, 670, y, 820, thick, "slate", 14, 0.55 * progress(t, 0.2, 0.3))
        width = 820 * row["value"] / largest * grown
        kit.box(canvas, 670, y, width, thick, tone, 14)
        kit.text(canvas, counted(row.get("display", str(row["value"])), grown), 696 + width,
                 y + thick * 0.5 + value_size * 0.34, "mono_bold", value_size, tone, anchor="start",
                 alpha=clamp(grown * 4))
    verdict = ease_out(progress(t, times[-1] + 1.0, 0.35))
    kit.text(canvas, scene.get("verdict", ""), 960, 960, "sans", 48, alpha=verdict * 0.9, max_width=1700)


def sfx_bars(scene, length):
    times = item_times(scene, length, len(scene["rows"]))
    return [(0.15, "paper_swish")] + [(at, f"note_{min(5, index + 1)}") for index, at in enumerate(times)]


def draw_timeline(canvas, kit, scene, t, length):
    kit.text(canvas, scene.get("title", ""), 960, 170, "heavy", 90, alpha=ease_out(progress(t, 0, 0.3)),
             max_width=1700)
    points = scene["points"]
    times = item_times(scene, length, len(points), 0.5, 1.2)
    gap = 1400 / max(1, len(points) - 1)
    reach = ease_out(progress(t, 0.3, max(0.6, times[-1] - 0.1)))
    canvas.drawLine(260, 600, 260 + 1400 * reach, 600, skia.Paint(
        AntiAlias=True, Color=color("slate"), StrokeWidth=10, StrokeCap=skia.Paint.kRound_Cap))
    for index, point in enumerate(points):
        x = 260 + index * gap if len(points) > 1 else 960
        pop = progress(t, times[index], 0.35)
        if pop <= 0:
            continue
        if point.get("prop"):
            kit.prop(canvas, point["prop"], x, 360 + float_y(t, index), 210, scale=ease_back(pop),
                     alpha=clamp(pop * 3))
        canvas.drawCircle(x, 600, 24 * ease_back(pop), skia.Paint(AntiAlias=True, Color=color("butter")))
        kit.text(canvas, point["label"], x, 520, "mono_bold", 62, "butter", alpha=clamp(pop * 2))
        for row, line in enumerate(kit.wrap(point.get("text", ""), "sans", 36, gap * 0.9 if len(points) > 1
                                            else 900)[:4]):
            kit.text(canvas, line, x, 690 + row * 48, "sans", 36, alpha=clamp(pop * 2) * 0.92)


def sfx_timeline(scene, length):
    times = item_times(scene, length, len(scene["points"]), 0.5, 1.2)
    return [(at, f"pop_{index % 3 + 1}") for index, at in enumerate(times)]


def draw_list(canvas, kit, scene, t, length):
    has_prop = bool(scene.get("prop"))
    kit.text(canvas, scene.get("title", ""), 190, 220, "heavy", 96, anchor="start",
             alpha=ease_out(progress(t, 0, 0.3)), max_width=1100 if has_prop else 1540)
    items = scene["items"]
    times = item_times(scene, length, len(items))
    pitch = min(140, 640 / len(items))
    for index, item in enumerate(items):
        shown = ease_out(progress(t, times[index], 0.3))
        y = 380 + index * pitch
        offset = (1 - shown) * 60
        canvas.drawCircle(236 + offset, y - 18, 38, skia.Paint(AntiAlias=True, Color=color("butter", shown)))
        kit.text(canvas, str(index + 1), 236 + offset, y, "mono_bold", 46, "ink", alpha=shown)
        kit.text(canvas, item, 310 + offset, y, "sans", 54, anchor="start", alpha=shown,
                 max_width=920 if has_prop else 1420)
    if has_prop:
        pop = progress(t, 0.2, 0.4)
        kit.prop(canvas, scene["prop"], 1500, 600 + float_y(t), 500, scale=ease_back(pop), alpha=clamp(pop * 3))


def sfx_list(scene, length):
    times = item_times(scene, length, len(scene["items"]))
    return [(at, f"note_{min(5, index + 1)}") for index, at in enumerate(times)]


SCENES = {
    "hook_price": (draw_hook_price, sfx_hook_price, ("prop", "price")),
    "prop_hero": (draw_prop_hero, sfx_prop_hero, ("prop",)),
    "price_split": (draw_price_split, sfx_price_split, ("parts",)),
    "receipt": (draw_receipt, sfx_receipt, ("rows",)),
    "flow": (draw_flow, sfx_flow, ("nodes",)),
    "compare": (draw_compare, sfx_compare, ("left", "right")),
    "big_number": (draw_big_number, sfx_big_number, ("value",)),
    "chapter": (draw_chapter, sfx_chapter, ("title",)),
    "statement": (draw_statement, sfx_statement, ("text",)),
    "end_card": (draw_end_card, sfx_end_card, ()),
    "quote": (draw_quote, sfx_quote, ("text",)),
    "bars": (draw_bars, sfx_bars, ("rows",)),
    "timeline": (draw_timeline, sfx_timeline, ("points",)),
    "list": (draw_list, sfx_list, ("items",)),
}
DEFAULT_BACKGROUND = {"hook_price": "spotlight", "price_split": "ledger", "receipt": "ledger", "chapter": "stripes",
                      "big_number": "stage", "end_card": "stage", "bars": "ledger", "list": "ledger"}


# --- Timing from the narration ---------------------------------------------------------

def resolve_timing(board: dict, base: Path) -> None:
    """Scenes may name the sentences they cover instead of start/end. Their times then come
    from timeline.json, written by narrate_gemini.py, so picture and voice cannot drift."""
    if not board.get("timeline"):
        return
    timeline = json.loads((base / board["timeline"]).read_text(encoding="utf-8"))
    spoken = {sentence["id"]: sentence for sentence in timeline["sentences"]}
    lead, tail = float(board.get("scene_lead", 0.25)), float(board.get("scene_tail", 0.4))
    scenes = board["scenes"]
    for scene in scenes:
        unknown = [name for name in scene.get("sentences", []) if name not in spoken]
        if unknown:
            raise SystemExit(f"scene {scene.get('id')}: sentences not in the timeline: {unknown}")

    def voiced_start(index: int) -> float | None:
        names = scenes[index].get("sentences")
        if not names:
            return None
        return 0.0 if index == 0 else max(0.0, spoken[names[0]]["start"] - lead)

    previous_end = 0.0
    for index, scene in enumerate(scenes):
        if "start" in scene and "end" in scene:
            previous_end = scene["end"]
            continue
        start = voiced_start(index)
        scene["start"] = round(previous_end if start is None else start, 3)
        following = voiced_start(index + 1) if index + 1 < len(scenes) else None
        if following is not None:
            scene["end"] = round(following, 3)
        elif scene.get("sentences"):
            scene["end"] = round(spoken[scene["sentences"][-1]]["end"] + tail, 3)
        else:
            scene["end"] = round(scene["start"] + float(scene.get("hold", 4.0)), 3)
        previous_end = scene["end"]
    # A cue pins an item to the voice: a sentence index, [index, seconds] or [index, "word"].
    for scene in scenes:
        if not scene.get("cue") or not scene.get("sentences"):
            continue
        resolved = []
        for cue in scene["cue"]:
            index, where = (cue, 0.0) if isinstance(cue, int) else cue
            sentence = spoken[scene["sentences"][index]]
            offset = where
            if isinstance(where, str):
                words = sentence["text"].lower().split()
                at = next((i for i, word in enumerate(words) if word.strip(".,!?:;\"'").startswith(where.lower())), 0)
                offset = (sentence["end"] - sentence["start"]) * at / max(1, len(words))
            lead = 0.3 if isinstance(where, str) else 0.0   # a beat before the word, never after it
            resolved.append(round(max(0.0, sentence["start"] + float(offset) - lead - scene["start"]), 3))
        scene["cue_times"] = resolved
    # Music cues may name scenes ("from"/"to") instead of seconds.
    span = {scene.get("id"): scene for scene in scenes}
    for cue in board.get("music", []):
        if "from" in cue:
            cue["start"] = span[cue["from"]]["start"]
        if "to" in cue:
            cue["end"] = span[cue["to"]]["end"]


# --- Validation ---------------------------------------------------------------------

def scene_props(scene) -> list[str]:
    names = [scene.get("prop")] + [node.get("prop") for node in scene.get("nodes", [])]
    names += [point.get("prop") for point in scene.get("points", [])]
    names += [scene.get(side, {}).get("prop") for side in ("left", "right")]
    return [name for name in names if name]


def validate(board: dict, facts: dict | None = None) -> list[str]:
    errors = []
    art = json.loads((LIBRARY / "art" / "manifest.json").read_text())
    audio = json.loads((LIBRARY / "audio" / "manifest.json").read_text())
    previous_end = 0.0
    if not board.get("scenes"):
        return ["storyboard has no scenes"]
    for index, scene in enumerate(board["scenes"]):
        label = f"scene {index} ({scene.get('id', scene.get('type'))})"
        kind = scene.get("type")
        if kind not in SCENES:
            errors.append(f"{label}: unknown type {kind!r}; use one of {sorted(SCENES)}")
            continue
        for key in SCENES[kind][2]:
            if key not in scene:
                errors.append(f"{label}: missing {key!r}")
        start, end = scene.get("start"), scene.get("end")
        if not isinstance(start, (int, float)) or not isinstance(end, (int, float)) or end <= start:
            errors.append(f"{label}: needs numeric start < end")
            continue
        if abs(start - previous_end) > 0.001:
            errors.append(f"{label}: starts at {start} but the previous scene ends at {previous_end}")
        previous_end = end
        limit = 18 if kind in STEPPED_TYPES and (scene.get("cue") or "step" in scene) else 12
        if end - start > limit:
            errors.append(f"{label}: {end - start:.1f}s on one scene; the limit is {limit}s (aim for 3 to 8)")
        for name in scene_props(scene):
            if name not in art["props"]:
                errors.append(f"{label}: unknown prop {name!r}")
        if scene.get("background", "stage") not in art["backgrounds"]:
            errors.append(f"{label}: unknown background {scene.get('background')!r}")
        for cue in scene.get("sfx", []):
            if cue.get("name") not in audio["sfx"]:
                errors.append(f"{label}: unknown sound {cue.get('name')!r}")
        if facts is not None and kind in NUMBER_TYPES:
            cited = scene.get("facts", [])
            if not cited:
                errors.append(f"{label}: shows numbers but cites no fact id")
            for fact in cited:
                entry = facts.get("facts", {}).get(fact)
                if not entry or not entry.get("source"):
                    errors.append(f"{label}: fact {fact!r} is missing from the ledger or has no source")
    for cue in board.get("music", []):
        if cue.get("bed") not in audio["music"]:
            errors.append(f"music: unknown bed {cue.get('bed')!r}")
    return errors


# --- Rendering ------------------------------------------------------------------------

def find_scene(board: dict, t: float) -> tuple[int, dict]:
    for index, scene in enumerate(board["scenes"]):
        if scene["start"] <= t < scene["end"]:
            return index, scene
    return len(board["scenes"]) - 1, board["scenes"][-1]


def background_of(scene: dict) -> str:
    return scene.get("background") or DEFAULT_BACKGROUND.get(scene["type"], "stage")


def draw_content(canvas, kit: Kit, board: dict, index: int, scene: dict, t: float) -> None:
    local, length = t - scene["start"], scene["end"] - scene["start"]
    entering = 1.0 if scene.get("transition") == "cut" or index == 0 else ease_out(progress(local, 0, RISE))
    leaving = 1.0 if index == len(board["scenes"]) - 1 else 1 - progress(local, length - 0.14, 0.14) ** 2
    push = 1 + 0.035 * local / length
    layer = canvas.saveLayerAlpha(None, int(255 * clamp(entering * leaving)))
    canvas.translate(960, 540 + (1 - entering) * 36)
    canvas.scale(push, push)
    canvas.translate(-960, -540)
    SCENES[scene["type"]][0](canvas, kit, scene, local, length)
    chapter = next((item for item in reversed(board["scenes"][:index]) if item["type"] == "chapter"), None)
    if chapter and scene["type"] not in ("chapter", "end_card"):
        tag = (f"{int(chapter['number']):02d}  " if chapter.get("number") is not None else "") + chapter["title"]
        kit.box(canvas, 56, 44, 8, 34, "red", 4)
        kit.text(canvas, tag, 80, 72, "mono_bold", 26, anchor="start", alpha=0.62)
    if scene.get("source"):
        kit.picture(canvas, "art/cards/source_bar.png", 960, 1048, 1920, 64)
        kit.text(canvas, scene["source"], 190, 1058, "mono", 24, anchor="start", alpha=0.9, max_width=1680)
    canvas.restoreToCount(layer)


def draw_frame(surface: skia.Surface, scratch: skia.Surface, kit: Kit, board: dict, t: float, tall: bool) -> None:
    canvas = surface.getCanvas()
    index, scene = find_scene(board, t)
    orientation = "tall" if tall else "wide"
    width, height = (1080, 1920) if tall else (W, H)
    name = background_of(scene)
    kit.picture(canvas, f"art/backgrounds/{name}_{orientation}.png", width / 2, height / 2, width, height)
    local = t - scene["start"]
    if index > 0 and local < RISE and background_of(board["scenes"][index - 1]) != name:
        previous = background_of(board["scenes"][index - 1])
        kit.picture(canvas, f"art/backgrounds/{previous}_{orientation}.png", width / 2, height / 2, width, height,
                    alpha=1 - progress(local, 0, RISE))
    if not tall:
        draw_content(canvas, kit, board, index, scene, t)
        return
    inner = scratch.getCanvas()
    inner.clear(skia.ColorTRANSPARENT)
    draw_content(inner, kit, board, index, scene, t)
    canvas.drawImageRect(scratch.makeImageSnapshot(), skia.Rect.MakeXYWH(0, 610, 1080, 607.5), kit.sampling)
    kit.prop(canvas, "popcorn", 540, 190, 190)
    for row, line in enumerate(kit.wrap(board.get("tall_title", board.get("title", "")).upper(), "heavy", 96, 960)[:2]):
        kit.text(canvas, line, 540, 400 + row * 104, "heavy", 96)


def mix_audio(board: dict, folder: Path, has_narration: bool) -> tuple[Path, Path]:
    total = board["scenes"][-1]["end"]
    size = int((total + 0.5) * SR)
    music, effects = np.zeros((size, 2)), np.zeros((size, 2))

    def load(relative: str) -> np.ndarray:
        rate, data = wavfile.read(LIBRARY / relative)
        assert rate == SR, relative
        return data.astype(np.float64) / 32768

    for cue in board.get("music", []):
        bed = load(f"audio/music/{cue['bed']}.wav")
        start, end = int(cue.get("start", 0) * SR), int(min(total, cue.get("end", total)) * SR)
        span = np.tile(bed, (-(-(end - start) // len(bed)), 1))[:end - start]
        fade_in, fade_out = int(0.5 * SR), int(min(1.5, (end - start) / SR / 3) * SR)
        span[:fade_in] *= np.linspace(0, 1, fade_in)[:, None]
        span[-fade_out:] *= np.linspace(1, 0, fade_out)[:, None]
        music[start:end] += span * 10 ** (cue.get("gain_db", -15 if has_narration else -3) / 20)
    for scene in board["scenes"]:
        quiet = -13 if has_narration else -9
        cues = [(cue["at"], cue["name"], cue.get("gain_db", quiet)) for cue in scene.get("sfx", [])]
        if scene.get("auto_sfx", True):
            cues += [(at, name, quiet) for at, name in SCENES[scene["type"]][1](scene, scene["end"] - scene["start"])]
        for at, name, gain in cues:
            sound = load(f"audio/sfx/{name}.wav") * 10 ** (gain / 20)
            start = int((scene["start"] + at) * SR)
            if start < size:
                effects[start:start + len(sound)] += sound[:size - start]
    paths = folder / "music.wav", folder / "effects.wav"
    for path, data in zip(paths, (music, effects)):
        wavfile.write(path, SR, (np.clip(data, -1, 1) * 32767).astype(np.int16))
    return paths


def narration_gain(path: Path, target: float = -16.0, ceiling: float = -1.5) -> float:
    """One static gain for the voice: toward the target loudness, never past the peak ceiling.
    The voice is never limited or compressed, so headroom wins over loudness."""
    report = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128,volumedetect",
                             "-f", "null", "-"], capture_output=True, text=True).stderr
    loudness = re.findall(r"I:\s+(-?[\d.]+) LUFS", report)
    peak = re.findall(r"max_volume:\s+(-?[\d.]+) dB", report)
    if not loudness or not peak:
        return 0.0
    return round(max(-12.0, min(target - float(loudness[-1]), ceiling - float(peak[-1]))), 2)


def audio_graph(gain: float, total: float) -> str:
    """Voice (input 3), music (1) and effects (2) on one track, the music ducked under the voice.

    The voice is padded with silence to the full length: the ducker ends with its key, so a voice
    that stops before the closing card used to take the music away with it.
    """
    return (f"[3:a]volume={gain}dB,apad=whole_dur={total:.3f},asplit[voice][key];"
            "[1:a][key]sidechaincompress=threshold=0.02:ratio=7:attack=15:release=380[bed];"
            "[bed][2:a][voice]amix=inputs=3:normalize=0,alimiter=limit=0.89[out]")


def render(board: dict, base: Path, out: Path, tall: bool) -> None:
    kit = Kit()
    fps = int(board.get("fps", 30))
    width, height = (1080, 1920) if tall else (W, H)
    total = board["scenes"][-1]["end"]
    narration = (base / board["narration"]) if board.get("narration") else None
    with tempfile.TemporaryDirectory() as temporary:
        music, effects = mix_audio(board, Path(temporary), narration is not None)
        command = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s",
                   f"{width}x{height}", "-r", str(fps), "-i", "-", "-i", str(music), "-i", str(effects)]
        if narration:
            gain = narration_gain(narration)
            command += ["-i", str(narration), "-filter_complex", audio_graph(gain, total)]
        else:
            command += ["-filter_complex", "[1:a][2:a]amix=inputs=2:normalize=0,alimiter=limit=0.89[out]"]
        command += ["-map", "0:v", "-map", "[out]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "17",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-t", f"{total:.3f}", "-movflags",
                    "+faststart", str(out)]
        encoder = subprocess.Popen(command, stdin=subprocess.PIPE)
        surface, scratch = skia.Surface(width, height), skia.Surface(W, H)
        frames = int(round(total * fps))
        for number in range(frames):
            draw_frame(surface, scratch, kit, board, number / fps, tall)
            encoder.stdin.write(surface.toarray().tobytes())
            if number % (fps * 10) == 0:
                print(f"frame {number}/{frames}", flush=True)
        encoder.stdin.close()
        if encoder.wait() != 0:
            raise SystemExit("ffmpeg failed")
    print(f"rendered {out} ({total:.1f}s, {width}x{height}, {fps} fps)")


def thumbnail(prop: str, price: str, words: str, out: Path, accent: str = "") -> None:
    """1280x720 thumbnail: one object, one price, at most three words. Nothing else.
    `accent` names the one word drawn in butter; the rest stay cream."""
    if len(words.split()) > 3:
        raise SystemExit("a thumbnail carries at most three words")
    kit = Kit()
    surface = skia.Surface(1280, 720)
    canvas = surface.getCanvas()
    kit.picture(canvas, "art/cards/thumbnail_base.png", 640, 360, 1280, 720)
    canvas.drawCircle(350, 372, 440, skia.Paint(AntiAlias=True, Shader=skia.GradientShader.MakeRadial(
        center=(350, 372), radius=440, colors=[color("butter", 0.34), color("butter", 0.0)])))
    lifted = skia.Paint(ImageFilter=skia.ImageFilters.DropShadow(0, 20, 20, 20, color("#000000", 0.7)))
    canvas.saveLayer(None, lifted)
    kit.prop(canvas, prop, 350, 372, 610, rotation=-5)
    canvas.restore()
    canvas.saveLayer(None, lifted)
    kit.picture(canvas, "art/cards/price_tag_blank.png", 905, 268, 720, 420, rotation=-6)
    canvas.rotate(-6, 905, 268)
    kit.text(canvas, price, 968, 338, "bold", 220, max_width=450)
    canvas.restore()
    canvas.saveLayer(None, lifted)
    tokens = words.upper().split()
    size = min(150, 150 * 600 / max(1.0, kit.width(" ".join(tokens), "heavy", 150)))
    cursor = 850 - kit.width(" ".join(tokens), "heavy", size) / 2
    for token in tokens:
        tone = "butter" if token.strip("?!.,") == accent.upper() else "cream"
        kit.text(canvas, token, cursor, 632, "heavy", size, tone, anchor="start")
        cursor += kit.width(token + " ", "heavy", size)
    canvas.restore()
    surface.makeImageSnapshot().save(str(out), skia.kPNG)
    print(f"thumbnail -> {out}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("command", choices=("validate", "frame", "render", "thumbnail"))
    parser.add_argument("storyboard", type=Path, nargs="?")
    parser.add_argument("--prop", help="thumbnail: prop name")
    parser.add_argument("--price", help="thumbnail: price text, for example $9")
    parser.add_argument("--words", default="", help="thumbnail: at most three words")
    parser.add_argument("--accent", default="", help="thumbnail: the one word drawn in butter")
    parser.add_argument("--facts", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--at", type=float, default=0.0)
    parser.add_argument("--tall", action="store_true", help="1080x1920 framed version for Shorts")
    options = parser.parse_args()
    if options.command == "thumbnail":
        if not (options.prop and options.price and options.out):
            raise SystemExit("thumbnail needs --prop, --price and --out")
        thumbnail(options.prop, options.price, options.words, options.out, options.accent)
        return
    if not options.storyboard:
        raise SystemExit("a storyboard file is required")
    board = json.loads(options.storyboard.read_text(encoding="utf-8"))
    facts = json.loads(options.facts.read_text(encoding="utf-8")) if options.facts else None
    resolve_timing(board, options.storyboard.parent)
    errors = validate(board, facts)
    if errors:
        raise SystemExit("storyboard rejected:\n- " + "\n- ".join(errors))
    if options.command == "validate":
        print(f"storyboard ok: {len(board['scenes'])} scenes, {board['scenes'][-1]['end']:.1f}s")
        return
    if not options.out:
        raise SystemExit("--out is required")
    if options.command == "frame":
        width, height = (1080, 1920) if options.tall else (W, H)
        surface = skia.Surface(width, height)
        draw_frame(surface, skia.Surface(W, H), Kit(), board, options.at, options.tall)
        surface.makeImageSnapshot().save(str(options.out), skia.kPNG)
        print(f"frame at {options.at}s -> {options.out}")
        return
    render(board, options.storyboard.parent, options.out, options.tall)


if __name__ == "__main__":
    main()
