"""Detailed technical illustrations for the undersea-cable procedural documentary."""

from __future__ import annotations

import math

from .registry import EnvContext, EnvLayer, Param, Sketch, register_environment, register_object


def _text(s: Sketch, x: float, y: float, value: str, size: float = 0.034, role: str = "ink", align: str = "center"):
    s.text(x, y, value, size, role=role, align=align, italic=False)


def _arrow(s: Sketch, x0: float, y0: float, x1: float, y1: float, *, role: str = "accent", width: float = 1.0):
    s.line(x0, y0, x1, y1, stroke=role, width=width)
    angle = math.atan2(y1 - y0, x1 - x0)
    for delta in (-0.55, 0.55):
        s.line(x1, y1, x1 - 0.06 * math.cos(angle + delta), y1 - 0.06 * math.sin(angle + delta),
               stroke=role, width=width)


def _waves(s: Sketch, y: float, left: float, right: float, *, role: str = "ink_soft", width: float = 0.8):
    x = left
    while x < right:
        s.line(x, y, x + 0.05, y - 0.018, stroke=role, width=width)
        s.line(x + 0.05, y - 0.018, x + 0.1, y, stroke=role, width=width)
        x += 0.1


def _hull(s: Sketch, left: float, right: float, y: float, *, fill: str = "paper"):
    s.polyline([(left, y + 0.16), (right - 0.08, y + 0.16), (right, y + 0.02),
                (right - 0.12, y - 0.06), (left + 0.12, y - 0.06), (left, y + 0.02)],
               closed=True, fill=fill, width=1.2)


@register_object("timeline_card", height=1.0, params={"progress": Param("float", 0.5, 0.0, 1.0)},
                  description="1858 to 1866 transatlantic telegraph timeline.")
def timeline_card(ctx):
    s = Sketch(bounds=(-0.68, 0.0, 0.68, 1.0))
    s.rect(-0.62, 0.12, 0.62, 0.88, fill="paper", width=1.1)
    s.line(-0.46, 0.50, 0.46, 0.50, stroke="ink_soft", width=1.0)
    progress = float(ctx.params["progress"])
    s.line(-0.46, 0.50, -0.46 + 0.92 * progress, 0.50, stroke="accent", width=1.6)
    for x, year in ((-0.46, "1858"), (0.46, "1866")):
        s.circle(x, 0.50, 0.055, fill="highlight" if (year == "1866" and progress > 0.7) else "accent", width=0.7)
        _text(s, x, 0.70, year, 0.085, "highlight")
    _text(s, 0.0, 0.26, "FIRST LINK  →  DURABLE LINK", 0.034, "accent")
    _text(s, 0.0, 0.02, "TRANSATLANTIC TELEGRAPH", 0.030, "ink_soft")
    return s


@register_object("network_globe", height=1.3, params={"flow": Param("float", 0.5, 0.0, 1.0)},
                  description="Globe with continents, network nodes and moving data packets.")
def network_globe(ctx):
    s = Sketch(bounds=(-0.85, 0.0, 0.85, 1.3))
    cx, cy, r = 0.0, 0.67, 0.52
    s.circle(cx, cy, r, fill="paper", width=1.3)
    s.ellipse(cx, cy, r * 0.42, r, width=0.7, alpha=0.65)
    s.ellipse(cx, cy, r, r * 0.38, width=0.7, alpha=0.65)
    s.line(cx - r, cy, cx + r, cy, width=0.7, alpha=0.65)
    continents = [
        [(-0.34, 0.88), (-0.18, 1.02), (-0.04, 0.96), (-0.08, 0.80), (-0.22, 0.74), (-0.34, 0.82)],
        [(-0.02, 0.60), (0.12, 0.66), (0.16, 0.49), (0.06, 0.36), (-0.04, 0.43)],
        [(0.12, 0.94), (0.32, 0.98), (0.40, 0.82), (0.27, 0.70), (0.14, 0.76)],
        [(0.31, 0.46), (0.42, 0.43), (0.38, 0.31), (0.28, 0.34)],
    ]
    for points in continents:
        s.polyline(points, closed=True, fill="shade", width=0.6)
    nodes = [(-0.28, 0.84), (-0.02, 0.52), (0.27, 0.82), (0.35, 0.39)]
    for a, b in zip(nodes, nodes[1:] + nodes[:1]):
        s.line(*a, *b, stroke="accent", width=1.0, alpha=0.7, dash=(0.04, 0.025))
    flow = float(ctx.params["flow"])
    for index, (a, b) in enumerate(zip(nodes, nodes[1:] + nodes[:1])):
        u = (flow + index * 0.19) % 1.0
        x, y = a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u
        s.circle(x, y, 0.026, stroke=None, fill="highlight")
    for x, y in nodes:
        s.circle(x, y, 0.042, fill="accent", width=0.8)
    _text(s, 0.0, 1.27, "THE INTERNET IS PHYSICAL", 0.042, "highlight")
    _text(s, 0.0, 0.04, "CONTINENTS  •  ROUTERS  •  DATA", 0.03, "ink_soft")
    return s


@register_object("cable_cross_section", height=1.25,
                  params={"power": Param("float", 1.0, 0.0, 1.0), "light": Param("float", 1.0, 0.0, 1.0)},
                  description="Cutaway of an undersea cable: steel, insulation, copper power and glass fibers.")
def cable_cross_section(ctx):
    s = Sketch(bounds=(-0.78, 0.0, 0.78, 1.25))
    cx, cy = -0.05, 0.65
    s.circle(cx, cy, 0.50, fill="shade", width=1.4)
    s.circle(cx, cy, 0.42, fill="paper", width=1.0)
    s.circle(cx, cy, 0.28, fill="accent", alpha=0.25 + 0.45 * float(ctx.params["power"]), width=1.0)
    s.circle(cx, cy, 0.17, fill="shade", width=0.8)
    for dx, dy in ((-0.07, 0.04), (0.07, 0.04), (0.0, -0.07)):
        s.circle(cx + dx, cy + dy, 0.045, fill="highlight", alpha=0.45 + 0.55 * float(ctx.params["light"]), width=0.6)
    leaders = [
        ((cx - 0.35, cy + 0.35), (-0.64, 1.08), "STEEL + ARMOR"),
        ((cx + 0.22, cy + 0.17), (0.52, 1.05), "COPPER POWER"),
        ((cx + 0.07, cy + 0.02), (0.58, 0.42), "GLASS FIBERS"),
        ((cx - 0.30, cy - 0.28), (-0.62, 0.20), "INSULATION + TAPE"),
    ]
    for start, end, label in leaders:
        s.line(*start, *end, stroke="ink_soft", width=0.7)
        _text(s, end[0], end[1] + 0.035, label, 0.030, "ink", "left" if end[0] > 0 else "right")
    _text(s, 0.0, 0.02, "ONE CABLE  •  MANY LAYERS  •  TWO JOBS", 0.032, "accent")
    return s


@register_object("fiber_optic", height=0.95, params={"signal": Param("float", 0.5, 0.0, 1.0)},
                  description="Longitudinal fiber core with reflected light pulses.")
def fiber_optic(ctx):
    s = Sketch(bounds=(-0.92, 0.0, 0.92, 0.95))
    s.rect(-0.82, 0.36, 0.82, 0.66, fill="shade", width=1.0)
    s.line(-0.82, 0.51, 0.82, 0.51, stroke="highlight", width=1.2, alpha=0.8)
    points = [(-0.78, 0.51)]
    for index in range(1, 9):
        points.append((-0.78 + index * 0.195, 0.39 if index % 2 else 0.63))
    points.append((0.78, 0.51))
    s.polyline(points, stroke="accent", width=1.1)
    u = float(ctx.params["signal"])
    segment = min(len(points) - 2, int(u * (len(points) - 1)))
    local = u * (len(points) - 1) - segment
    a, b = points[segment], points[segment + 1]
    x, y = a[0] + (b[0] - a[0]) * local, a[1] + (b[1] - a[1]) * local
    s.circle(x, y, 0.055, stroke=None, fill="highlight", alpha=0.9)
    _arrow(s, -0.80, 0.76, 0.80, 0.76, role="ink_soft", width=0.8)
    _text(s, 0.0, 0.88, "LIGHT ENCODED AS DATA", 0.040, "highlight")
    _text(s, -0.80, 0.24, "GLASS CORE", 0.032, "ink", "left")
    _text(s, 0.80, 0.24, "TOTAL INTERNAL REFLECTION", 0.032, "ink", "right")
    _text(s, 0.0, 0.04, "THE SIGNAL BOUNCES INSTEAD OF ESCAPING", 0.030, "accent")
    return s


@register_object("repeater", height=1.15, params={"powered": Param("float", 1.0, 0.0, 1.0)},
                  description="Undersea repeater with optical amplifiers and shore-fed power.")
def repeater(ctx):
    s = Sketch(bounds=(-0.78, 0.0, 0.78, 1.15))
    powered = float(ctx.params["powered"])
    s.rect(-0.62, 0.38, 0.62, 0.78, fill="paper", width=1.3)
    s.ellipse(-0.62, 0.58, 0.10, 0.20, fill="shade", width=1.0)
    s.ellipse(0.62, 0.58, 0.10, 0.20, fill="shade", width=1.0)
    for x in (-0.34, 0.0, 0.34):
        s.rect(x - 0.10, 0.46, x + 0.10, 0.70, fill="accent", alpha=0.18 + 0.55 * powered, width=0.8)
        s.circle(x, 0.58, 0.035, stroke=None, fill="highlight", alpha=powered)
    s.line(-0.86, 0.30, 0.86, 0.30, stroke="accent", width=1.4)
    s.line(-0.86, 0.86, 0.86, 0.86, stroke="ink_soft", width=1.0)
    for x in (-0.55, 0.55):
        _arrow(s, x, 0.95, x, 0.88, role="accent", width=0.8)
    _text(s, 0.0, 1.10, "UNDERSEA REPEATER", 0.042, "highlight")
    _text(s, -0.72, 0.14, "SHORE POWER", 0.030, "accent", "left")
    _text(s, 0.72, 0.14, "OPTICAL SIGNAL", 0.030, "ink", "right")
    _text(s, 0.0, 0.02, "EVERY 50–100 km", 0.032, "ink_soft")
    return s


@register_object("cable_ship", height=1.25, params={"payout": Param("float", 0.5, 0.0, 1.0)},
                  description="Cable-laying ship paying out cable from a tank to the seabed.")
def cable_ship(ctx):
    s = Sketch(bounds=(-1.05, 0.0, 1.05, 1.25))
    _waves(s, 0.30, -1.0, 1.0)
    _hull(s, -0.88, 0.86, 0.38)
    s.rect(-0.55, 0.52, -0.05, 0.84, fill="paper", width=1.0)
    s.rect(-0.48, 0.72, -0.12, 0.80, fill="shade", width=0.6)
    s.circle(0.30, 0.64, 0.24, fill="shade", width=1.1)
    s.circle(0.30, 0.64, 0.15, fill="paper", width=0.7)
    s.line(0.70, 0.50, 0.70, 0.98, stroke="ink", width=1.2)
    s.line(0.70, 0.98, 0.90, 0.98, stroke="ink", width=1.2)
    payout = float(ctx.params["payout"])
    points = [(0.70, 0.52), (0.78, 0.34), (0.64, 0.18), (0.42, 0.10), (0.12, 0.08)]
    count = max(2, int(2 + payout * (len(points) - 1)))
    s.polyline(points[:count], stroke="accent", width=1.5)
    s.circle(0.70, 0.52, 0.05, fill="accent")
    _text(s, -0.28, 0.96, "CABLE SHIP", 0.040, "highlight")
    _text(s, 0.30, 0.96, "CABLE TANK", 0.030, "ink")
    _text(s, 0.76, 1.10, "STERN GEAR", 0.028, "ink_soft")
    _text(s, -0.90, 0.04, "CONTROLLED SPEED + TENSION", 0.030, "accent", "left")
    return s


@register_object("seabed_route", height=0.95, params={"survey": Param("float", 1.0, 0.0, 1.0)},
                  description="Surveyed seabed profile with canyon avoidance and a planned cable route.")
def seabed_route(ctx):
    s = Sketch(bounds=(-1.0, 0.0, 1.0, 0.95))
    terrain = [(-1.0, 0.18), (-0.72, 0.25), (-0.48, 0.22), (-0.28, 0.08), (-0.05, 0.12),
               (0.18, 0.34), (0.46, 0.26), (0.72, 0.30), (1.0, 0.20)]
    s.polyline(terrain + [(1.0, 0.0), (-1.0, 0.0)], closed=True, fill="shade", width=1.0)
    s.polyline([(-0.95, 0.80), (-0.60, 0.74), (-0.25, 0.78), (0.10, 0.70), (0.48, 0.76), (0.95, 0.68)],
               stroke="ink_soft", width=0.8, dash=(0.04, 0.03))
    route = [(-0.94, 0.34), (-0.70, 0.38), (-0.45, 0.36), (-0.20, 0.30), (0.05, 0.43),
             (0.30, 0.48), (0.58, 0.43), (0.94, 0.38)]
    survey = float(ctx.params["survey"])
    count = min(len(route), max(2, int(2 + survey * (len(route) - 1))))
    s.polyline(route[:count], stroke="accent", width=1.5)
    s.circle(route[count - 1][0], route[count - 1][1], 0.035, fill="highlight")
    s.line(-0.12, 0.12, -0.12, 0.68, stroke="ink_soft", width=0.7, dash=(0.02, 0.02))
    _text(s, -0.12, 0.73, "CANYON", 0.030, "ink_soft")
    _text(s, 0.0, 0.91, "SONAR ROUTE SURVEY", 0.042, "highlight")
    _text(s, -0.96, 0.03, "SHORTEST IS NOT ALWAYS SAFEST", 0.030, "accent", "left")
    return s


@register_object("burial_rov", height=0.95, params={"burial": Param("float", 0.5, 0.0, 1.0)},
                  description="Remotely operated burial vehicle cutting a protective trench near shore.")
def burial_rov(ctx):
    s = Sketch(bounds=(-0.95, 0.0, 0.95, 0.95))
    terrain = [(-0.95, 0.16), (-0.55, 0.20), (-0.20, 0.18), (0.15, 0.22), (0.55, 0.16), (0.95, 0.20)]
    s.polyline(terrain + [(0.95, 0.0), (-0.95, 0.0)], closed=True, fill="shade", width=1.0)
    burial = float(ctx.params["burial"])
    depth = 0.05 + 0.16 * burial
    s.polyline([(-0.35, 0.20), (-0.15, 0.20 - depth), (0.18, 0.20 - depth), (0.38, 0.20)],
               stroke="accent", width=1.3)
    s.rect(-0.42, 0.40, 0.12, 0.66, fill="paper", width=1.1)
    s.circle(-0.20, 0.54, 0.09, fill="shade", width=0.8)
    for x in (-0.46, 0.16):
        s.circle(x, 0.36, 0.09, fill="shade", width=0.9)
        s.line(x - 0.05, 0.36, x + 0.05, 0.36, stroke="ink", width=0.6)
    s.line(0.10, 0.42, 0.38, 0.20 - depth, stroke="ink", width=1.0)
    _arrow(s, -0.20, 0.80, -0.20, 0.68, role="accent", width=0.8)
    _text(s, 0.0, 0.91, "BURIAL ROV", 0.042, "highlight")
    _text(s, 0.72, 0.56, "THRUSTERS", 0.028, "ink_soft")
    _text(s, -0.90, 0.03, "PROTECT THE CABLE NEAR SHORE", 0.030, "accent", "left")
    return s


@register_object("landing_station", height=1.25, params={"connected": Param("float", 1.0, 0.0, 1.0)},
                  description="Coastal landing station joining the undersea cable to power and terrestrial networks.")
def landing_station(ctx):
    s = Sketch(bounds=(-0.95, 0.0, 0.95, 1.25))
    connected = float(ctx.params["connected"])
    s.rect(-0.72, 0.18, 0.72, 0.86, fill="paper", width=1.2)
    s.polyline([(-0.82, 0.86), (-0.45, 1.06), (0.45, 1.06), (0.82, 0.86)], closed=True, fill="shade", width=1.0)
    for x in (-0.52, -0.18, 0.16, 0.50):
        s.rect(x, 0.32, x + 0.20, 0.72, fill="shade", width=0.7)
        for y in (0.40, 0.50, 0.60):
            s.circle(x + 0.10, y, 0.018, stroke=None, fill="accent", alpha=connected)
    s.line(-0.95, 0.10, -0.72, 0.10, stroke="accent", width=1.4)
    s.line(0.72, 0.10, 0.95, 0.10, stroke="accent", width=1.4)
    _arrow(s, -0.90, 0.10, -0.74, 0.10, role="accent", width=0.9)
    _arrow(s, 0.74, 0.10, 0.90, 0.10, role="accent", width=0.9)
    _text(s, 0.0, 1.18, "LANDING STATION", 0.044, "highlight")
    _text(s, -0.90, 0.20, "SEA CABLE", 0.028, "ink_soft", "left")
    _text(s, 0.90, 0.20, "LAND NETWORK", 0.028, "ink_soft", "right")
    _text(s, 0.0, 0.02, "POWER + OPTICAL TERMINALS", 0.030, "accent")
    return s


@register_object("packet_network", height=1.05, params={"flow": Param("float", 0.5, 0.0, 1.0)},
                  description="Routers and data packets moving across primary and alternate paths.")
def packet_network(ctx):
    s = Sketch(bounds=(-1.0, 0.0, 1.0, 1.05))
    nodes = [(-0.82, 0.50), (-0.38, 0.72), (0.05, 0.48), (0.45, 0.76), (0.84, 0.52), (0.20, 0.20)]
    links = [(0, 1), (1, 2), (2, 3), (3, 4), (1, 5), (5, 3), (0, 5), (5, 4)]
    for a, b in links:
        s.line(*nodes[a], *nodes[b], stroke="ink_soft", width=0.8, alpha=0.6)
    flow = float(ctx.params["flow"])
    for index, (a, b) in enumerate(links):
        u = (flow + index * 0.13) % 1.0
        x = nodes[a][0] + (nodes[b][0] - nodes[a][0]) * u
        y = nodes[a][1] + (nodes[b][1] - nodes[a][1]) * u
        s.rect(x - 0.028, y - 0.020, x + 0.028, y + 0.020, fill="accent", stroke=None)
    for x, y in nodes:
        s.circle(x, y, 0.075, fill="paper", width=1.0)
        s.circle(x, y, 0.025, stroke=None, fill="highlight")
    _text(s, 0.0, 1.00, "DATA TRAVELS IN PACKETS", 0.042, "highlight")
    _text(s, -0.96, 0.04, "ROUTERS CHOOSE THE PATH", 0.030, "accent", "left")
    return s


@register_object("redundancy_map", height=1.05, params={"backup": Param("float", 1.0, 0.0, 1.0)},
                  description="Two physically diverse undersea routes and separate landing stations.")
def redundancy_map(ctx):
    s = Sketch(bounds=(-1.0, 0.0, 1.0, 1.05))
    left, right = (-0.82, 0.50), (0.82, 0.50)
    for x, y in (left, right):
        s.rect(x - 0.10, y - 0.16, x + 0.10, y + 0.16, fill="paper", width=1.0)
        s.circle(x, y, 0.035, stroke=None, fill="accent")
    north = [left, (-0.50, 0.84), (0.0, 0.90), (0.50, 0.84), right]
    south = [left, (-0.48, 0.18), (0.0, 0.10), (0.48, 0.18), right]
    s.polyline(north, stroke="accent", width=1.5)
    s.polyline(south, stroke="highlight", width=1.5, alpha=0.25 + 0.75 * float(ctx.params["backup"]))
    for x, y in north[1:-1] + south[1:-1]:
        s.circle(x, y, 0.035, fill="shade", width=0.8)
    _text(s, 0.0, 1.00, "PHYSICAL REDUNDANCY", 0.042, "highlight")
    _text(s, 0.0, 0.70, "ROUTE A", 0.030, "accent")
    _text(s, 0.0, 0.26, "ROUTE B", 0.030, "highlight")
    _text(s, 0.0, 0.02, "DIFFERENT SEABED PATHS + LANDINGS", 0.030, "ink_soft")
    return s


@register_object("fishing_hazard", height=1.05, params={"damage": Param("float", 0.0, 0.0, 1.0)},
                  description="Fishing trawler, net and anchor threatening a seabed cable.")
def fishing_hazard(ctx):
    s = Sketch(bounds=(-1.0, 0.0, 1.0, 1.05))
    _waves(s, 0.45, -1.0, 1.0)
    _hull(s, -0.70, 0.55, 0.54)
    s.rect(-0.40, 0.70, 0.10, 0.90, fill="paper", width=0.9)
    s.line(0.30, 0.68, 0.30, 1.00, stroke="ink", width=1.0)
    s.line(0.30, 1.00, 0.55, 0.76, stroke="ink", width=0.9)
    net = [(0.55, 0.76), (0.70, 0.48), (0.60, 0.20), (0.35, 0.16), (0.42, 0.48)]
    s.polyline(net, stroke="ink_soft", width=0.8)
    for i in range(1, 5):
        u = i / 5
        s.line(0.55 + 0.15 * u, 0.76 - 0.60 * u, 0.35 + 0.07 * u, 0.16 + 0.60 * u,
               stroke="ink_soft", width=0.45, alpha=0.55)
    s.line(-0.95, 0.12, 0.95, 0.12, stroke="accent", width=1.4)
    damage = float(ctx.params["damage"])
    if damage > 0.2:
        s.line(-0.02, 0.12, 0.05, 0.18, stroke="highlight", width=1.6)
        s.line(0.05, 0.18, 0.12, 0.10, stroke="highlight", width=1.6)
    s.circle(-0.60, 0.16, 0.09, fill="shade", width=1.0)
    s.line(-0.60, 0.25, -0.60, 0.44, stroke="ink", width=0.9)
    _text(s, 0.0, 1.00, "FISHING GEAR + ANCHORS", 0.040, "highlight")
    _text(s, 0.72, 0.34, "NET", 0.028, "ink_soft")
    _text(s, -0.90, 0.02, "MOST BREAKS ARE NOT DRAMATIC", 0.030, "accent", "left")
    return s


@register_object("landslide", height=1.0, params={"slip": Param("float", 0.5, 0.0, 1.0)},
                  description="Underwater landslide displacing and snapping a cable.")
def landslide(ctx):
    s = Sketch(bounds=(-1.0, 0.0, 1.0, 1.0))
    slip = float(ctx.params["slip"])
    s.polyline([(-1.0, 0.18), (-0.65, 0.30), (-0.25, 0.62), (0.15, 0.72), (0.55, 0.42), (1.0, 0.20)],
               stroke="ink_soft", width=1.1)
    blocks = [(-0.42, 0.28), (-0.10, 0.22), (0.20, 0.18), (0.48, 0.20)]
    for index, (x, y) in enumerate(blocks):
        dx = slip * (index - 1.5) * 0.08
        s.rect(x + dx - 0.08, y, x + dx + 0.08, y + 0.12, fill="shade", width=0.8)
    s.line(-0.95, 0.18, -0.18 + slip * 0.12, 0.18, stroke="accent", width=1.4)
    s.line(0.10 + slip * 0.12, 0.18, 0.95, 0.18, stroke="accent", width=1.4)
    s.line(-0.16 + slip * 0.12, 0.18, -0.04 + slip * 0.12, 0.28, stroke="highlight", width=1.4)
    s.line(0.08 + slip * 0.12, 0.18, 0.16 + slip * 0.12, 0.10, stroke="highlight", width=1.4)
    _arrow(s, -0.05, 0.84, 0.38, 0.58, role="accent", width=1.0)
    _text(s, 0.0, 0.96, "UNDERWATER LANDSLIDE", 0.042, "highlight")
    _text(s, -0.92, 0.02, "SEABED MOVEMENT CAN SNAP A LINE", 0.030, "accent", "left")
    return s


@register_object("repair_ship", height=1.2, params={"repair": Param("float", 0.5, 0.0, 1.0)},
                  description="Repair ship, grapnel and precision fiber splice.")
def repair_ship(ctx):
    s = Sketch(bounds=(-1.05, 0.0, 1.05, 1.2))
    _waves(s, 0.28, -1.0, 1.0)
    _hull(s, -0.90, 0.75, 0.36)
    s.rect(-0.50, 0.52, 0.02, 0.82, fill="paper", width=1.0)
    s.line(0.20, 0.50, 0.20, 1.08, stroke="ink", width=1.3)
    s.line(0.20, 1.08, 0.68, 1.08, stroke="ink", width=1.3)
    repair = float(ctx.params["repair"])
    hook_y = 0.92 - repair * 0.58
    s.line(0.68, 1.08, 0.68, hook_y, stroke="ink_soft", width=0.9)
    s.line(0.68, hook_y, 0.56, hook_y - 0.08, stroke="accent", width=1.2)
    s.line(0.56, hook_y - 0.08, 0.64, hook_y - 0.14, stroke="accent", width=1.2)
    s.line(-0.95, 0.10, 0.55, 0.10, stroke="accent", width=1.4)
    s.circle(0.18, 0.10, 0.07, fill="highlight", alpha=0.4 + 0.6 * repair, width=0.8)
    _text(s, -0.24, 0.96, "REPAIR SHIP", 0.040, "highlight")
    _text(s, 0.70, 1.14, "GRAPNEL", 0.028, "ink_soft")
    _text(s, 0.18, 0.22, "FIBER SPLICE", 0.028, "accent")
    _text(s, -0.96, 0.01, "RECOVER  •  CUT  •  JOIN  •  TEST", 0.030, "ink", "left")
    return s


@register_object("security", height=1.05, params={"secure": Param("float", 1.0, 0.0, 1.0)},
                  description="Landing station security and encrypted packet flow.")
def security(ctx):
    s = Sketch(bounds=(-0.95, 0.0, 0.95, 1.05))
    secure = float(ctx.params["secure"])
    s.rect(-0.62, 0.18, -0.10, 0.72, fill="paper", width=1.0)
    s.polyline([(-0.36, 0.78), (-0.02, 0.94), (0.32, 0.78), (0.28, 0.42), (-0.02, 0.20), (-0.32, 0.42)],
               closed=True, fill="shade", width=1.2)
    s.rect(-0.10, 0.44, 0.06, 0.60, fill="accent", alpha=secure, width=0.8)
    s.circle(-0.02, 0.57, 0.075, stroke="accent", width=1.0, alpha=secure)
    for index in range(4):
        x = 0.42 + (index % 2) * 0.20
        y = 0.34 + (index // 2) * 0.22
        s.rect(x, y, x + 0.14, y + 0.12, fill="accent", alpha=0.25 + 0.55 * secure, width=0.7)
        s.line(x + 0.03, y + 0.06, x + 0.11, y + 0.06, stroke="highlight", width=0.6)
    _text(s, 0.0, 1.00, "SECURITY IS LAYERED", 0.042, "highlight")
    _text(s, -0.36, 0.08, "LANDING STATION", 0.028, "ink_soft")
    _text(s, 0.55, 0.18, "ENCRYPTED PACKETS", 0.028, "accent")
    return s


@register_object("satellite_compare", height=1.15, params={"balance": Param("float", 0.5, 0.0, 1.0)},
                  description="Satellite and undersea cable shown as complementary systems.")
def satellite_compare(ctx):
    s = Sketch(bounds=(-1.05, 0.0, 1.05, 1.15))
    balance = float(ctx.params["balance"])
    s.circle(-0.55, 0.86, 0.09, fill="paper", width=1.0)
    s.rect(-0.82, 0.79, -0.67, 0.93, fill="accent", alpha=0.35 + 0.4 * balance, width=0.8)
    s.rect(-0.43, 0.79, -0.28, 0.93, fill="accent", alpha=0.35 + 0.4 * balance, width=0.8)
    for radius in (0.18, 0.30):
        s.ellipse(-0.55, 0.86, radius, radius * 0.55, stroke="ink_soft", width=0.7, alpha=0.7)
    _waves(s, 0.40, -0.05, 1.0)
    s.polyline([(-0.05, 0.18), (0.20, 0.24), (0.45, 0.16), (0.72, 0.22), (1.0, 0.16)],
               stroke="ink_soft", width=0.9)
    s.polyline([(-0.02, 0.31), (0.30, 0.28), (0.58, 0.32), (0.98, 0.27)], stroke="accent", width=1.5)
    _text(s, -0.55, 1.10, "SATELLITE", 0.036, "highlight")
    _text(s, 0.50, 0.60, "UNDERSEA CABLE", 0.036, "highlight")
    _text(s, 0.0, 0.04, "COMPLEMENTARY  •  NOT RIVALS", 0.032, "accent")
    return s


@register_environment("ocean_technical", description="Layered ocean cutaway with depth marks and a technical grid.",
                      params={"horizon": Param("float", 0.48, 0.3, 0.7)})
def ocean_technical(ctx: EnvContext):
    surface = ctx.sy(float(ctx.params["horizon"]))
    u = ctx.unit
    water = Sketch(space="px")
    water.rect(ctx.x_min, surface, ctx.x_max, ctx.height * 1.6, fill="ground", stroke=None)
    water.line(ctx.x_min, surface, ctx.x_max, surface, stroke="ink_soft", width=0.9, alpha=0.8)
    for index in range(1, 5):
        y = surface + (ctx.height - surface) * index / 5
        water.line(ctx.x_min, y, ctx.x_max, y, stroke="ink_soft", width=0.45, alpha=0.18, dash=(6, 10))
        water.text(ctx.x0 + 0.02 * ctx.width, y - 0.02 * u, f"{index * 200} m", 0.032 * u,
                   role="ink_soft", align="left", italic=False, alpha=0.65)
    water.text(ctx.x0 + 0.02 * ctx.width, surface - 0.10 * u, "OCEAN SURFACE", 0.038 * u,
               role="ink", align="left", italic=False, alpha=0.8)
    grid = Sketch(space="px")
    for x in range(int(ctx.x_min), int(ctx.x_max), max(40, int(u * 0.4))):
        grid.line(x, surface, x, ctx.height * 1.2, stroke="ink_soft", width=0.35, alpha=0.08)
    return [EnvLayer(grid.build(), 0.25), EnvLayer(water.build(), 0.65)]


@register_environment("network_grid", description="Dark technical grid for network and security diagrams.")
def network_grid(ctx: EnvContext):
    grid = Sketch(space="px")
    step = max(36, int(ctx.unit * 0.35))
    for x in range(int(ctx.x_min), int(ctx.x_max), step):
        grid.line(x, ctx.y0, x, ctx.y1, stroke="ink_soft", width=0.35, alpha=0.10)
    for y in range(int(ctx.y0), int(ctx.y1), step):
        grid.line(ctx.x_min, y, ctx.x_max, y, stroke="ink_soft", width=0.35, alpha=0.10)
    return [EnvLayer(grid.build(), 0.4)]
