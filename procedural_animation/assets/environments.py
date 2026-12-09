"""Built-in procedural environments (frame pixels, y down).

An environment is a list of :class:`EnvLayer`; each layer has a parallax factor so camera pans
reveal depth. Sizes derive from the character ``unit`` rather than the frame width, so the same
environment composes correctly in 16:9 and 9:16. Layers cover x in [-2W, 3W] so long camera follows and pans never reveal an edge.
"""

from __future__ import annotations

import math

from .registry import EnvContext, EnvLayer, Param, Sketch, register_environment

HORIZON = Param("float", 0.5, 0.3, 0.7, help="horizon height in stage coordinates (0 top, 1 bottom)")


def _ground(ctx: EnvContext, horizon_stage: float, role: str = "ground") -> tuple[Sketch, float]:
    s = Sketch(space="px")
    y = ctx.sy(horizon_stage)
    s.rect(ctx.x_min, y, ctx.x_max, ctx.height * 1.6, fill=role, stroke=None)
    s.line(ctx.x_min, y, ctx.x_max, y, width=0.9)
    return s, y


def _tufts(s: Sketch, ctx: EnvContext, y0: float, count: int, spread: float) -> None:
    rng, u = ctx.rng, ctx.unit
    for _ in range(count):
        x = rng.uniform(ctx.x_min, ctx.x_max)
        y = y0 + rng.uniform(0.04, spread) * (ctx.height - y0)
        h = rng.uniform(0.03, 0.06) * u
        for dx in (-0.35, 0.0, 0.35):
            s.line(x + dx * h, y, x + dx * h * 1.6, y - h, width=0.55, alpha=0.75)


def _hills(ctx: EnvContext, y_base: float, amp: float, seed_shift: float, role: str) -> Sketch:
    rng, u = ctx.rng, ctx.unit
    s = Sketch(space="px")
    step = 0.9 * u
    xs = [ctx.x_min + k * step for k in range(int((ctx.x_max - ctx.x_min) / step) + 2)]
    pts = [(x, y_base - amp * u * (0.5 + 0.5 * math.sin(x / (3.1 * u) + seed_shift)) * rng.uniform(0.7, 1.15)) for x in xs]
    cmds = [("M", xs[0], y_base + 4 * u)]
    cmds += [("L", *p) for p in pts]
    cmds += [("L", xs[-1], y_base + 4 * u), ("Z",)]
    s.add(cmds, fill=role, stroke="ink_soft", width=0.8)
    return s


@register_environment("minimal", description="Plain paper with a single faint ground line. Safest default.",
                      params={"ground": Param("bool", True), "horizon": HORIZON})
def minimal(ctx: EnvContext) -> list[EnvLayer]:
    s = Sketch(space="px")
    if ctx.params["ground"]:
        y = ctx.sy(ctx.params["horizon"] + 0.2)
        s.line(ctx.x_min, y, ctx.x_max, y, width=0.8, alpha=0.5)
    return [EnvLayer(s.build(), 1.0)]


@register_environment("empty_landscape", description="Open ground, a thin horizon, far hills and sparse grass tufts.",
                      params={"horizon": HORIZON})
def empty_landscape(ctx: EnvContext) -> list[EnvLayer]:
    horizon = ctx.params["horizon"]
    far = _hills(ctx, ctx.sy(horizon), 0.55, 0.7, "shade")
    ground, y = _ground(ctx, horizon)
    _tufts(ground, ctx, y, 78, 0.9)
    return [EnvLayer(far.build(), 0.35), EnvLayer(ground.build(), 1.0)]


@register_environment("room", description="Interior wall, floor, baseboard, window and a framed picture.",
                      params={"horizon": Param("float", 0.52, 0.35, 0.7)})
def room(ctx: EnvContext) -> list[EnvLayer]:
    u = ctx.unit
    horizon = ctx.params["horizon"]
    s, y = _ground(ctx, horizon, role="ground")
    s.line(ctx.x_min, y - 0.05 * u, ctx.x_max, y - 0.05 * u, width=0.7, alpha=0.7)
    cx = ctx.sx(0.5)
    wx0, wx1 = cx - 0.62 * u, cx - 0.1 * u
    wy1, wy0 = y - 0.35 * u, y - 1.2 * u
    s.rect(wx0, wy0, wx1, wy1, fill="shade", width=1.1)
    s.line((wx0 + wx1) / 2, wy0, (wx0 + wx1) / 2, wy1, width=0.8)
    s.line(wx0, (wy0 + wy1) / 2, wx1, (wy0 + wy1) / 2, width=0.8)
    s.polyline([(wx0, wy1), (wx1, wy1), (wx1 + 0.45 * u, y + 0.5 * u), (wx0 + 0.15 * u, y + 0.5 * u)],
               closed=True, stroke=None, fill="highlight", alpha=0.35)
    px0, px1 = cx + 0.35 * u, cx + 0.8 * u
    s.rect(px0, wy0 + 0.1 * u, px1, wy0 + 0.55 * u, fill="paper", width=1.0)
    s.line(px0 + 0.07 * u, wy0 + 0.46 * u, px0 + 0.2 * u, wy0 + 0.3 * u, width=0.6)
    s.line(px0 + 0.2 * u, wy0 + 0.3 * u, px0 + 0.3 * u, wy0 + 0.4 * u, width=0.6)
    s.line(px0 + 0.3 * u, wy0 + 0.4 * u, px1 - 0.08 * u, wy0 + 0.2 * u, width=0.6)
    return [EnvLayer(s.build(), 1.0)]


@register_environment("office", description="Office wall with a shelf of books, a wall clock and blinds.",
                      params={"horizon": Param("float", 0.52, 0.35, 0.7)})
def office(ctx: EnvContext) -> list[EnvLayer]:
    u, rng = ctx.unit, ctx.rng
    s, y = _ground(ctx, ctx.params["horizon"], role="ground")
    cx = ctx.sx(0.5)
    sy1 = y - 0.9 * u
    s.line(cx - 0.9 * u, sy1, cx - 0.2 * u, sy1, width=1.2)
    x = cx - 0.88 * u
    while x < cx - 0.28 * u:
        w, h = rng.uniform(0.035, 0.06) * u, rng.uniform(0.22, 0.34) * u
        s.rect(x, sy1 - h, x + w, sy1, fill="paper" if rng.random() < 0.6 else "shade", width=0.7)
        x += w + 0.004 * u
    s.circle(cx + 0.55 * u, y - 1.55 * u, 0.2 * u, fill="paper", width=1.1)
    s.line(cx + 0.55 * u, y - 1.55 * u, cx + 0.55 * u, y - 1.67 * u, width=0.9)
    s.line(cx + 0.55 * u, y - 1.55 * u, cx + 0.62 * u, y - 1.53 * u, width=0.9)
    bx0, bx1, by0 = cx + 0.1 * u, cx + 1.0 * u, y - 1.2 * u
    s.rect(bx0, by0 - 0.5 * u, bx1, by0, fill="shade", width=0.9, alpha=0.0)
    for k in range(5):
        s.line(bx0 + 0.1 * u, by0 + k * 0.07 * u, bx1 - 0.1 * u, by0 + k * 0.07 * u, width=0.6, alpha=0.6)
    return [EnvLayer(s.build(), 1.0)]


def _tree_layer(ctx: EnvContext, y: float, size: float, spacing: float, parallax: float, role: str) -> EnvLayer:
    rng, u = ctx.rng, ctx.unit
    s = Sketch(space="px")
    x = ctx.x_min
    while x < ctx.x_max:
        x += spacing * u * rng.uniform(0.7, 1.4)
        h = size * u * rng.uniform(0.85, 1.2)
        s.polyline([(x - 0.022 * h, y), (x - 0.014 * h, y - 0.42 * h), (x + 0.014 * h, y - 0.42 * h), (x + 0.022 * h, y)],
                   closed=True, fill="shade", width=0.85)
        pts = [(x + math.cos(a) * 0.19 * h * r, y - 0.62 * h + math.sin(a) * 0.24 * h * r)
               for a, r in ((2 * math.pi * i / 9, rng.uniform(0.86, 1.14)) for i in range(9))]
        s.blob(pts, fill=role, width=0.85)
        for _ in range(3):
            lx, ly = x + rng.uniform(-0.1, 0.1) * h, y - 0.62 * h + rng.uniform(-0.12, 0.12) * h
            s.line(lx, ly, lx + 0.05 * h, ly + 0.03 * h, width=0.5, alpha=0.6)
    return EnvLayer(s.build(), parallax)


@register_environment("forest", description="Layered trees with parallax depth over open ground.",
                      params={"horizon": HORIZON})
def forest(ctx: EnvContext) -> list[EnvLayer]:
    horizon = ctx.params["horizon"]
    y = ctx.sy(horizon)
    far = _tree_layer(ctx, y, 0.75, 0.5, 0.4, "shade")
    near = _tree_layer(ctx, y + 0.02 * ctx.height, 1.15, 1.25, 0.75, "paper")
    ground, _ = _ground(ctx, horizon)
    _tufts(ground, ctx, y, 70, 0.9)
    return [far, near, EnvLayer(ground.build(), 1.0)]


@register_environment("road", description="A road with dashed centre line, shoulders and distant utility poles.",
                      params={"horizon": HORIZON})
def road(ctx: EnvContext) -> list[EnvLayer]:
    u = ctx.unit
    horizon = ctx.params["horizon"]
    hills = _hills(ctx, ctx.sy(horizon), 0.4, 2.1, "shade")
    poles = Sketch(space="px")
    y = ctx.sy(horizon)
    x = ctx.x_min
    while x < ctx.x_max:
        poles.line(x, y, x, y - 0.9 * u, width=0.8)
        poles.line(x - 0.1 * u, y - 0.82 * u, x + 0.1 * u, y - 0.82 * u, width=0.7)
        x += 2.4 * u
    ground, _ = _ground(ctx, horizon)
    y0, y1 = ctx.sy(horizon + 0.16), ctx.sy(horizon + 0.30)
    ground.rect(ctx.x_min, y0, ctx.x_max, y1, fill="shade", stroke=None)
    ground.line(ctx.x_min, y0, ctx.x_max, y0, width=0.9)
    ground.line(ctx.x_min, y1, ctx.x_max, y1, width=0.9)
    ground.line(ctx.x_min, (y0 + y1) / 2, ctx.x_max, (y0 + y1) / 2, width=0.9, dash=(0.45 * u, 0.4 * u))
    return [EnvLayer(hills.build(), 0.3), EnvLayer(poles.build(), 0.55), EnvLayer(ground.build(), 1.0)]


def _ridge(ctx: EnvContext, y: float, height: float, role: str, phase: float) -> Sketch:
    """A ridgeline from two sine waves plus random spikes, filled down to the horizon."""
    rng, u = ctx.rng, ctx.unit
    s = Sketch(space="px")
    step = 0.10 * u
    xs = [ctx.x_min + k * step for k in range(int((ctx.x_max - ctx.x_min) / step) + 2)]
    bumps = [(int(rng.uniform(0, len(xs))), rng.uniform(0.12, 0.3), rng.uniform(5, 10)) for _ in range(len(xs) // 18)]
    pts = []
    for k, x in enumerate(xs):
        wave = (0.55 + 0.45 * math.sin(x / (2.2 * u) + phase)) * (0.7 + 0.3 * math.sin(x / (0.8 * u) + phase * 2.1))
        peak = sum(a * max(0.0, 1.0 - abs(k - c) / w) for c, a, w in bumps)   # soft triangular summits
        pts.append((x, y - height * u * (wave * 0.6 + peak)))
    s.add([("M", xs[0], y)] + [("L", *p) for p in pts] + [("L", xs[-1], y), ("Z",)], fill=role, stroke="ink", width=0.8)
    return s


@register_environment("mountains", description="Three ridgelines with parallax and a pale sun.",
                      params={"horizon": HORIZON})
def mountains(ctx: EnvContext) -> list[EnvLayer]:
    rng = ctx.rng
    horizon = ctx.params["horizon"]
    y = ctx.sy(horizon)
    sun = Sketch(space="px")
    sun.circle(ctx.sx(0.74), ctx.sy(horizon - 0.34), 0.22 * ctx.unit, fill="highlight", width=0.9)
    layers = [EnvLayer(sun.build(), 0.1)]
    for parallax, height, role in ((0.2, 1.5, "shade"), (0.4, 1.05, "paper"), (0.65, 0.6, "ground")):
        layers.append(EnvLayer(_ridge(ctx, y, height, role, rng.uniform(0, 6)).build(), parallax))
    ground, _ = _ground(ctx, horizon)
    layers.append(EnvLayer(ground.build(), 1.0))
    return layers


@register_environment("city", description="Simplified skyline with lit windows over a street.",
                      params={"horizon": HORIZON})
def city(ctx: EnvContext) -> list[EnvLayer]:
    rng, u = ctx.rng, ctx.unit
    horizon = ctx.params["horizon"]
    y = ctx.sy(horizon)
    layers = []
    for parallax, scale, role in ((0.35, 1.4, "shade"), (0.7, 1.0, "paper")):
        s = Sketch(space="px")
        x = ctx.x_min
        while x < ctx.x_max:
            w = rng.uniform(0.35, 0.75) * u * scale
            h = rng.uniform(0.9, 2.5) * u * scale
            s.rect(x, y - h, x + w, y, fill=role, width=0.9)
            for wy in range(1, int(h / (0.22 * u))):
                for wx in range(1, int(w / (0.16 * u))):
                    if rng.random() < 0.35:
                        px, py = x + wx * 0.16 * u, y - wy * 0.22 * u
                        s.rect(px, py, px + 0.05 * u, py + 0.08 * u, fill="highlight", stroke=None, alpha=0.9)
            x += w + rng.uniform(0.02, 0.12) * u
        layers.append(EnvLayer(s.build(), parallax))
    ground, _ = _ground(ctx, horizon)
    layers.append(EnvLayer(ground.build(), 1.0))
    return layers
