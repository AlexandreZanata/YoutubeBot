"""Built-in procedural objects (body units, origin at the bottom centre, y up).

A standing character is 1.0 tall. Heavy anchors such as ``seat`` are shared with the character
system, so a sitting figure lands on a chair or bench without any special case in the engine.
"""

from __future__ import annotations

import math

from .registry import ObjectContext, Param, Sketch, register_object

SEAT_HEIGHT = 0.27  # equals the stickman's lower-leg length so ground-solving seats it correctly


def _sketch(bounds):
    return Sketch(bounds=bounds)


@register_object("chair", height=0.56, anchors={"seat": (0.0, SEAT_HEIGHT)},
                 description="Side-view chair; the back is on the left (mirror with facing).")
def chair(ctx: ObjectContext) -> Sketch:
    s = _sketch((-0.14, 0.0, 0.14, 0.56))
    s.line(-0.11, SEAT_HEIGHT, 0.11, SEAT_HEIGHT, width=1.2)
    s.line(-0.11, SEAT_HEIGHT, -0.11, 0.56, width=1.2)
    s.line(-0.10, SEAT_HEIGHT, -0.10, 0.0)
    s.line(0.10, SEAT_HEIGHT, 0.10, 0.0)
    return s


@register_object("bench", height=0.30, anchors={"seat": (0.0, SEAT_HEIGHT)},
                 description="Backless bench seen from the side; sit on it with the seat anchor.")
def bench(ctx: ObjectContext) -> Sketch:
    s = _sketch((-0.34, 0.0, 0.34, 0.30))
    s.rect(-0.32, SEAT_HEIGHT - 0.035, 0.32, SEAT_HEIGHT, fill="paper", width=1.1)
    s.line(-0.26, SEAT_HEIGHT - 0.035, -0.26, 0.0)
    s.line(0.26, SEAT_HEIGHT - 0.035, 0.26, 0.0)
    return s


@register_object("table", height=0.42, anchors={"top": (0.0, 0.40)},
                 description="Plain table seen from the side.")
def table(ctx: ObjectContext) -> Sketch:
    s = _sketch((-0.42, 0.0, 0.42, 0.42))
    s.rect(-0.40, 0.375, 0.40, 0.40, fill="paper", width=1.1)
    s.line(-0.34, 0.375, -0.34, 0.0)
    s.line(0.34, 0.375, 0.34, 0.0)
    return s


@register_object("door", height=1.16, params={"open": Param("float", 0.0, 0.0, 1.0, help="0 closed, 1 wide open")},
                 description="Door in a frame. `open` swings the leaf and reveals a dark interior.")
def door(ctx: ObjectContext) -> Sketch:
    w, h = 0.28, 1.12
    s = _sketch((-0.34, 0.0, 0.34, 1.18))
    s.rect(-w - 0.02, 0.0, w + 0.02, h + 0.04, fill="paper", width=1.2)
    s.rect(-w, 0.0, w, h, fill="shade", stroke=None)
    open_ = ctx.params["open"]
    if open_ <= 0.01:
        s.rect(-w + 0.04, 0.05, w - 0.04, h - 0.05, fill="highlight", width=0.7)
        s.rect(-w + 0.09, 0.14, w - 0.09, 0.50, width=0.6)
        s.rect(-w + 0.09, 0.60, w - 0.09, h - 0.14, width=0.6)
        s.circle(w - 0.07, 0.56, 0.018, fill="ink")
    else:
        s.rect(-w, 0.0, w, h, fill="ink", stroke=None, alpha=0.85)
        leaf = w * (1.0 - open_ * 0.85)
        s.polyline([(-w, 0.0), (-w + leaf, 0.06 * open_), (-w + leaf, h - 0.06 * open_), (-w, h)],
                   closed=True, fill="highlight", width=0.9)
    return s


@register_object("window", height=0.78,
                 params={"elevation": Param("float", 0.3, 0.0, 1.5, help="height of the sill above the floor")},
                 description="Wall window with a cross; hangs at `elevation` above the floor.")
def window(ctx: ObjectContext) -> Sketch:
    e = ctx.params["elevation"]
    s = _sketch((-0.26, e, 0.26, e + 0.62))
    s.rect(-0.24, e, 0.24, e + 0.60, fill="shade", width=1.1)
    s.line(0.0, e, 0.0, e + 0.60, width=0.8)
    s.line(-0.24, e + 0.30, 0.24, e + 0.30, width=0.8)
    s.line(-0.17, e + 0.07, -0.10, e + 0.16, alpha=0.5, width=0.6)
    s.line(-0.14, e + 0.04, -0.04, e + 0.17, alpha=0.5, width=0.6)
    return s


@register_object("book", height=0.12, anchors={"top": (0.0, 0.05)},
                 params={"open": Param("bool", False)},
                 description="A book lying flat; `open` shows two pages.")
def book(ctx: ObjectContext) -> Sketch:
    s = _sketch((-0.14, 0.0, 0.14, 0.12))
    if ctx.params["open"]:
        s.polyline([(-0.13, 0.0), (0.0, 0.012), (0.13, 0.0), (0.13, 0.07), (0.0, 0.085), (-0.13, 0.07)],
                   closed=True, fill="highlight", width=1.0)
        s.line(0.0, 0.012, 0.0, 0.085, width=0.7)
        for k in range(3):
            y = 0.03 + k * 0.016
            s.line(-0.10, y, -0.02, y + 0.008, alpha=0.5, width=0.5)
            s.line(0.02, y + 0.008, 0.10, y, alpha=0.5, width=0.5)
    else:
        s.rect(-0.10, 0.0, 0.10, 0.05, fill="accent", width=1.0)
        s.line(-0.10, 0.012, 0.10, 0.012, width=0.5, alpha=0.7)
        s.line(-0.10, 0.038, 0.10, 0.038, width=0.5, alpha=0.7)
    return s


@register_object("clock", height=0.30,
                 params={"time": Param("float", 10.1, 0.0, 24.0, help="hour.minute-fraction shown on the dial"),
                         "elevation": Param("float", 0.0, 0.0, 2.0)},
                 description="Round clock; hands follow `time` (e.g. 10.5 = 10:30).")
def clock(ctx: ObjectContext) -> Sketch:
    e = ctx.params["elevation"] + 0.14
    s = _sketch((-0.16, e - 0.16, 0.16, e + 0.16))
    s.circle(0.0, e, 0.14, fill="paper", width=1.2)
    for k in range(12):
        a = math.radians(k * 30)
        s.line(0.115 * math.sin(a), e + 0.115 * math.cos(a), 0.13 * math.sin(a), e + 0.13 * math.cos(a), width=0.6)
    hours = ctx.params["time"] % 12.0
    ha = math.radians(hours * 30.0)
    ma = math.radians((hours % 1.0) * 360.0)
    s.line(0.0, e, 0.07 * math.sin(ha), e + 0.07 * math.cos(ha), width=1.2)
    s.line(0.0, e, 0.105 * math.sin(ma), e + 0.105 * math.cos(ma), width=0.8)
    s.circle(0.0, e, 0.008, fill="ink")
    return s


@register_object("stone", height=0.16, anchors={"top": (0.0, 0.12)}, weight=1.0,
                 params={"size": Param("float", 1.0, 0.3, 3.0), "tone": Param("str", "shade", choices=("shade", "paper", "accent"))},
                 description="Irregular stone, a metaphor for burdens. `label` writes a word on it. Weight 1.")
def stone(ctx: ObjectContext) -> Sketch:
    rng = ctx.rng
    w, h = 0.085, 0.062
    pts = []
    for k in range(9):
        a = 2 * math.pi * k / 9
        r = 1.0 + rng.uniform(-0.12, 0.12)
        pts.append((math.cos(a) * w * r, 0.066 + math.sin(a) * h * r))
    s = _sketch((-0.11, 0.0, 0.11, 0.14))
    s.blob(pts, fill=ctx.params["tone"], width=1.15)
    s.line(-0.045, 0.085, -0.012, 0.062, width=0.55, alpha=0.7)
    s.line(0.02, 0.118, 0.052, 0.095, width=0.55, alpha=0.7)
    if ctx.label:
        s.text(0.0, 0.052, ctx.label[:14], 0.036, role="ink")
    return s


@register_object("box", height=0.18, anchors={"top": (0.0, 0.16)}, weight=0.6,
                 description="Cardboard box with a tape strip. Weight 0.6.")
def box(ctx: ObjectContext) -> Sketch:
    s = _sketch((-0.12, 0.0, 0.12, 0.18))
    s.rect(-0.10, 0.0, 0.10, 0.16, fill="shade", width=1.1)
    s.line(-0.10, 0.12, 0.10, 0.12, width=0.7)
    s.rect(-0.018, 0.12, 0.018, 0.16, fill="paper", width=0.6)
    if ctx.label:
        s.text(0.0, 0.04, ctx.label[:10], 0.03)
    return s


@register_object("heart", height=0.16, weight=0.05, params={"filled": Param("bool", True)},
                 description="Heart symbol; `filled` uses the accent color.")
def heart(ctx: ObjectContext) -> Sketch:
    s = _sketch((-0.11, 0.0, 0.11, 0.15))
    cmds = (("M", 0.0, 0.0),
            ("C", -0.03, 0.03, -0.09, 0.06, -0.09, 0.105),
            ("C", -0.09, 0.145, -0.035, 0.155, 0.0, 0.115),
            ("C", 0.035, 0.155, 0.09, 0.145, 0.09, 0.105),
            ("C", 0.09, 0.06, 0.03, 0.03, 0.0, 0.0), ("Z",))
    s.add(cmds, fill="accent" if ctx.params["filled"] else None, width=1.2)
    return s


@register_object("tree", height=1.9,
                 params={"bare": Param("bool", False, help="leafless winter tree")},
                 description="Hand-drawn tree with a scribbled canopy (or bare branches).")
def tree(ctx: ObjectContext) -> Sketch:
    rng = ctx.rng
    s = _sketch((-0.55, 0.0, 0.55, 1.95))
    s.polyline([(-0.05, 0.0), (-0.035, 0.7), (0.035, 0.7), (0.05, 0.0)], closed=True, fill="paper", width=1.1)
    if ctx.params["bare"]:
        for dx, dy in ((-0.30, 0.55), (0.28, 0.6), (-0.12, 0.8), (0.14, 0.85)):
            s.line(0.0, 0.62, dx, 0.62 + dy, width=0.9)
            s.line(dx, 0.62 + dy, dx * 1.35, 0.62 + dy + 0.16, width=0.6)
    else:
        pts = []
        for k in range(10):
            a = 2 * math.pi * k / 10
            r = 1.0 + rng.uniform(-0.14, 0.14)
            pts.append((math.cos(a) * 0.40 * r, 1.30 + math.sin(a) * 0.50 * r))
        s.blob(pts, fill="shade", width=1.1)
        for _ in range(7):
            x, y = rng.uniform(-0.25, 0.25), rng.uniform(1.05, 1.55)
            s.line(x, y, x + 0.09, y + 0.06, width=0.5, alpha=0.7)
    return s


@register_object("lamp", height=1.1, params={"lit": Param("float", 1.0, 0.0, 1.0, help="0 off, 1 fully lit", accept_bool=True)},
                 description="Standing lamp; `lit` adds a soft glow and rays (a metaphor for an idea).")
def lamp(ctx: ObjectContext) -> Sketch:
    s = _sketch((-0.30, 0.0, 0.30, 1.2))
    s.line(-0.07, 0.0, 0.07, 0.0, width=1.3)
    s.line(0.0, 0.0, 0.0, 0.82, width=1.0)
    s.polyline([(-0.10, 0.82), (0.10, 0.82), (0.065, 0.98), (-0.065, 0.98)], closed=True, fill="highlight", width=1.1)
    level = float(ctx.params["lit"])
    if level > 0.0:
        s.circle(0.0, 0.84, 0.20, stroke=None, fill="accent", alpha=0.16 * level)
        for k in range(5):
            a = math.radians(-60 + k * 30)
            s.line(0.13 * math.sin(a), 0.82 - 0.13 * math.cos(a), 0.22 * math.sin(a), 0.82 - 0.22 * math.cos(a),
                   width=0.55, alpha=0.7 * level)
    return s
