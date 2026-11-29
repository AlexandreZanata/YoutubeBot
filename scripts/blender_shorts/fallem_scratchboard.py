"""Sets and articulated story props for ten original silver scratchboard mini-films."""

from __future__ import annotations

import math
import random
from contextlib import contextmanager
from dataclasses import dataclass

import bpy
from mathutils import Vector

from fallem_etching import (
    Framing, _box, _ellipsoid, _group, _hand, _line, _member, _mesh, _palette,
    _plain, _sleeve, air_stipple, raking_light, second_chair, silver_plate, winter_traveler,
)


@dataclass(frozen=True)
class SetProfile:
    name: str
    landmark: str
    accent: tuple[float, float, float]
    focus: float
    extent: float


PROFILES = (
    SetProfile("bell-tower", "Bell and tower yoke", (.43, .245, .105), 2.13, 1.84),
    SetProfile("clock-workshop", "Cutaway mantle clock", (.33, .24, .10), 1.49, 1.57),
    SetProfile("river-map", "Hinged vellum river chart", (.38, .095, .074), 1.38, 1.85),
    SetProfile("tailor-shop", "Hemmed winter coat and button", (.215, .111, .258), 1.79, 1.74),
    SetProfile("vine-garden", "Vine trellis and living cutting", (.174, .289, .128), 1.55, 1.89),
    SetProfile("forge-mirror", "Turning mirror and star engraving", (.436, .222, .107), 1.77, 1.61),
    SetProfile("ferry-landing", "Lit ferry lantern and bench", (.49, .25, .071), 1.16, 1.63),
    SetProfile("lock-workshop", "Hand-cut two-notch gate key", (.318, .233, .117), 1.18, 1.56),
    SetProfile("potter-wheel", "Asymmetric clay bowl and kick wheel", (.354, .151, .103), 1.19, 1.63),
    SetProfile("observatory", "Counterweighted observatory shutter", (.109, .289, .201), 2.04, 2.05),
)

SHOTS = ("hook", "setting", "evidence", "choice", "result", "last_light")
NATIVE_SHOTS = ("choice", "result")


@contextmanager
def collection(name: str, showcase: bool = False):
    target = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(target)
    previous = set(bpy.context.collection.objects)
    yield
    for obj in sorted(set(bpy.context.collection.objects) - previous, key=lambda item: item.name):
        target.objects.link(obj)
        bpy.context.collection.objects.unlink(obj)
    if showcase:
        target.asset_mark()
        target.asset_data.description = f"Original hand-built geometry for {name.lower()} in the Silver Scratchboard series."
        target.asset_data.author = "Fallem Prince"


def _accent(story):
    palette = _palette()
    ink = tuple(channel * .15 for channel in story.accent)
    palette["accent"] = silver_plate("Engraved story accent", ink, story.accent, 1.12)
    palette["light_accent"] = _plain("Light through the incisions", tuple(min(1, x * 1.72) for x in story.accent), .66)
    palette["paper"] = silver_plate("Engraved vellum", (.042, .043, .038), (.52, .51, .43), 1.1)
    palette["water"] = silver_plate("Dark water currents", (.002, .006, .012), (.078, .135, .153), .88)
    return palette


def _ring(center, radius, *, count=64, axis="z"):
    x, y, z = center
    if axis == "y":
        return [(x + radius * math.cos(a), y, z + radius * math.sin(a))
                for a in (i * math.tau / count for i in range(count + 1))]
    return [(x + radius * math.cos(a), y + radius * math.sin(a), z)
            for a in (i * math.tau / count for i in range(count + 1))]


def _lathe(name, profile, mat, count=72, ripple=0.0):
    vertices = []
    for ring, (r, z) in enumerate(profile):
        for i in range(count):
            angle = math.tau * i / count
            radius = r * (1 + ripple * math.sin(3 * angle + .29 * ring))
            vertices.append((radius * math.cos(angle), radius * math.sin(angle), z))
    faces = [(a * count + b, a * count + (b + 1) % count,
              (a + 1) * count + (b + 1) % count, (a + 1) * count + b)
             for a in range(len(profile) - 1) for b in range(count)]
    body = _mesh(name, vertices, faces, mat)
    for poly in body.data.polygons:
        poly.use_smooth = True
    return body


def _floor(p, wood=False, depth=8):
    _box("Set floor", (0, -.7, -.15), (9, depth, .30), p["wood" if wood else "wall"])
    lines = []
    rng = random.Random(92 if wood else 56)
    for row in range(-8, 8):
        y = row * .43
        lines.append([(-4.4, y, .003), (4.35, y + .036, .004)])
        for column in range(-4, 5):
            x = column * 1.09 + rng.uniform(-.15, .15) + .49 * (row % 2)
            lines.append([(x, y, .005), (x + .02, y + .43, .005)])
    _line("Scored floor joints", lines, .0055, p["dull"])


def _room(p, wall, detail, *, width=5.6, y=2.2):
    _box("Dark back wall", (0, y + .09, 2.6), (width, .18, 5.2), p[wall])
    rng = random.Random(38 + len(detail))
    if detail == "stone":
        joints = []
        for row in range(15):
            z = .03 + row * .31
            joints.append([(-width / 2, y - .008, z), (width / 2, y - .011, z)])
            for col in range(-4, 5):
                x = col * .75 + .32 * (row % 2) + rng.uniform(-.12, .12)
                joints.append([(x, y - .012, z), (x + .035, y - .014, z + .31)])
        _line("Stone masonry incisions", joints, .0065, p["dull"])
    elif detail == "wood":
        for x in (-2.4, -1.6, -.8, 0, .8, 1.6, 2.4):
            _box("Beveled wall panel", (x, y - .065, 2.2), (.67, .14, 4.4), p["wood"])
            _line("Board scratches", [[(x + d, y - .144, z), (x + d - .021, y - .144, z + h)]
                  for d, z, h in [(rng.uniform(-.31, .31), rng.uniform(.1, 4.2), rng.uniform(.12, .66))
                                  for _ in range(6)]], .0034, p["dull"])
    elif detail == "ribs":
        for x in (-2.65, -1.65, 0, 1.65, 2.65):
            _box("Ribbed gable pier", (x, y - .19, 2.2), (.16, .36, 4.42), p["stone"])
            _line("Pier outer silver edge", [[(x - .082, y - .384, .03), (x - .082, y - .384, 4.5)]],
                  .007, p["thread"])


def _table(p, name, *, z=.95, width=2.6, depth=1.4):
    _box(f"{name} top", (0, .02, z - .083), (width, depth, .166), p["wood"], .028)
    for side in (-1, 1):
        for y in (-depth * .38, depth * .38):
            _box(f"{name} leg", (side * width * .41, y, z / 2 - .08), (.17, .16, z - .14), p["wood"])
    _line("Incised table edge", [[(-width / 2, -depth / 2, z - .016),
                                 (width / 2, -depth / 2, z - .016)]], .008, p["thread"])


def _panorama(p, mountains=3, water=True):
    rng = random.Random(132)
    sky = _plain("Charcoal sky traced with sparse cold light", (.034, .046, .060), .11, 0)
    _box("Deep exterior sky", (0, 16.7, 4), (32, .07, 14), sky)
    for row in range(mountains):
        y = 5.7 + row * 2.7
        ridge = [(-14, y, .02), (14, y, .02)]
        peaks = [(x, y + rng.uniform(-.18, .18), .65 + row * .81 + rng.uniform(0, .97))
                 for x in range(14, -15, -1)]
        vertices = ridge + peaks
        _mesh("Incised distant ridge", vertices, [tuple(range(len(vertices)))], p["wall" if row % 2 else "stone"])
        _line("Broken distant snow", [peaks[::2]], .009 + .004 * row, p["dull"])
    if water:
        _box("River ground plane", (0, 0, -.09), (16, 18, .17), p["water"], .001)
        currents = []
        for _ in range(180):
            x, y = rng.uniform(-8, 8), rng.uniform(-5, 6)
            length = rng.uniform(.04, .34)
            currents.append([(x, y, .002), (x + length * .5, y + .011, .003), (x + length, y + .006, .002)])
        _line("Fine chiselled water crests", currents, .0038, p["dull"])


def _shelf(p, height, kinds, y=1.89):
    for z in height:
        _box("Propped timber shelf", (0, y, z), (4.68, .56, .106), p["wood"])
        for index in range(-4, 5):
            x = index * .48 + .025 * (index % 3)
            radius = .134 + .022 * (index % 3)
            _member(f"Storehouse {kinds}", (x, y - .005, z + .052), (x, y - .005, z + .28),
                    radius, radius * .44, p["stone" if index % 3 else "metal"], 17)


def _bell(p):
    with _group("Bell pivot", (0, 0, 2.82)):
        profile = [(.08, -.025), (.22, -.09), (.28, -.22), (.33, -.41), (.42, -.64),
                   (.51, -.76), (.53, -.83), (.46, -.856), (.445, -.744), (.35, -.62), (.24, -.245)]
        _lathe("Hammered bell wall", profile, p["accent"])
        _line("Silver inscriptions around bell", [_ring((0, 0, -.78), .517),
              _ring((0, 0, -.677), .458), _ring((0, 0, -.32), .31)], .009, p["metal"])
        _member("Clapper spindle", (0, 0, -.30), (0, 0, -.90), .025, .028, p["metal"])
        _ellipsoid("Cast clapper weight", (0, 0, -.88), (.084, .083, .090), p["metal"])
        _line("Rope to the floor", [[(.37, .072, -.25), (.49, .077, -.51),
              (.63, .081, -.92), (.66, .09, -1.67)]], .025, p["paper"])
        for braid in range(3):
            coords = []
            for i in range(98):
                u = i / 97
                angle = braid * math.tau / 3 + u * math.tau * 29
                coords.append((.630 + .031 * u + .025 * math.cos(angle),
                               .081 + .009 * u + .025 * math.sin(angle), -.92 - .75 * u))
            _line("Braided rope fiber", [coords], .0027, p["dull"])
    _box("Bell crossbeam", (0, .26, 2.98), (2.48, .34, .24), p["wood"])
    for x in (-1.16, 1.16):
        _box("Pegged bell post", (x, .33, 1.47), (.25, .29, 2.94), p["wood"])
        _box("Bronze mounting plate", (x, .151, 2.924), (.29, .044, .29), p["metal"])
    return "Bell pivot", "swing"


def _gear(p, name, z, radius, y, x=0, teeth=20):
    with _group(name, (x, y, z)):
        for index in range(teeth):
            a = index * math.tau / teeth
            tooth = _box("Cut metal tooth", (radius * math.cos(a), 0, radius * math.sin(a)),
                         (.13 * radius / .46, .074, .082 * radius / .46), p["metal"])
            tooth.rotation_euler.y = -a
        for r in (radius * .79, radius * .62):
            _line("Wheel rim", [_ring((0, -.014, 0), r, axis="y")], radius * .06, p["accent"])
        for index in range(5):
            a = index * math.tau / 5
            _member("Burred silver spoke", (0, 0, 0), (radius * .72 * math.cos(a), 0, radius * .72 * math.sin(a)),
                    radius * .092, radius * .056, p["metal"])
        _member("Wheel hub", (0, -.071, 0), (0, .064, 0), radius * .21, radius * .21, p["accent"], 32)


def _clock(p):
    for x in (-.69, .69):
        _box("Mantle-clock stile", (x, .2, 1.58), (.18, .49, 1.27), p["wood"])
    for z in (1.00, 2.14):
        _box("Chamfered clock rail", (0, .2, z), (1.51, .54, .17), p["wood"])
    _box("Recess back", (0, .43, 1.55), (1.29, .11, 1.07), p["wall"])
    _gear(p, "Clock gear", 1.59, .46, .079)
    _gear(p, "Small pinion", 1.26, .17, .067, x=.43, teeth=12)
    with _group("Clock door", (-.69, -.04, 1.03)):
        for x in (.02, 1.37):
            _box("Narrow beveled door stile", (x, 0, .55), (.061, .047, 1.10), p["metal"])
        for z in (.033, 1.06):
            _box("Clock door rail", (.69, 0, z), (1.32, .049, .077), p["metal"])
        _box("Dark linen clock cover", (.69, .007, .55), (1.25, .040, .97), p["wood"])
        _member("Elapsed time dial plate", (.69, -.019, .57), (.69, -.047, .57), .390, .386, p["wall"], 60)
        _line("Cast ring around the dial", [_ring((.69, -.049, .57), .379, axis="y")], .015, p["accent"])
        ticks = []
        for i in range(60):
            angle = i * math.tau / 60
            push = .294 if i % 5 == 0 else .336
            ticks.append([(.69 + r * math.cos(angle), -.053, .57 + r * math.sin(angle))
                          for r in (push, .359)])
        _line("Incised dial minute graduations", ticks, .005, p["thread"])
        _line("Etched clock hands", [[(.69, -.056, .57), (.604, -.057, .784)],
              [(.69, -.057, .57), (.883, -.056, .771)]], .015, p["metal"])
        _ellipsoid("Clock hand cap", (.69, -.064, .57), (.038, .015, .038), p["accent"])
    return "Clock door", "hinge"


def _map(p):
    _box("Map cartographer's slate board", (0, 0, .99), (1.72, 1.13, .076), p["stone"])
    for side in (-1, 1):
        name = "Map fold" if side == 1 else "Left leaf"
        with _group(name, (0, 0, 1.046)):
            dx = .39 * side
            _box("Vellum river chart leaf", (dx, 0, 0), (.78, .99, .021), p["paper"], .011)
            for index in range(7):
                rows = []
                for i in range(15):
                    x = side * (.025 + i * .051)
                    y = -.40 + .125 * index + .029 * math.sin(9 * x + index * .41)
                    rows.append((x, y, .013))
                _line("Engraved contour and water rule", [rows], .0041, p["wood"])
            _line("Proposed crossing in red ink", [[(0, .14, .023), (side * .72, -.26 if side == 1 else .52, .023)]],
                  .011, p["accent"])
            if side == 1:
                progress = [(0.02 + j * .049, .17 + .11 * math.sin(.72 * j) + .022 * j, -.017)
                            for j in range(15)]
                _line("Contour-following route on the back", [progress], .012, p["light"])
    return "Map fold", "fold"


def _coat(p):
    _member("Coat stand pole", (0, .31, .01), (0, .31, 2.51), .057, .036, p["wood"])
    torso = [(-.48, -.01, .96), (-.38, -.026, 1.27), (-.38, -.03, 2.16), (-.18, -.024, 2.33),
             (.18, -.024, 2.33), (.39, -.03, 2.12), (.40, -.026, 1.26), (.51, -.012, .94)]
    with _group("Hanging coat", (0, .10, .02)):
        coat = _mesh("Pattern-cut wool coat", torso, [tuple(range(len(torso)))], p["cloth"])
        solid = coat.modifiers.new("Felt lining", "SOLIDIFY")
        solid.thickness = .08
        seam = [(-.17, -.125, 2.31), (-.19, -.13, 2.16), (.012, -.15, 1.94),
                (.009, -.151, 1.20), (.055, -.14, .98)]
        _line("Irregular hand sewn seam", [seam], .013, p["accent"])
        for side in (-1, 1):
            _sleeve("Patterned coat sleeve", (side * .33, -.04, 2.15),
                    (side * .55, -.09, 1.82), (side * .51, -.10, 1.40), (.137, .104, .074), p["cloth"])
        for z in (1.30, 1.52, 1.74):
            _member("Oxidized pewter button", (.07, -.096, z), (.07, -.143, z), .041, .043, p["metal"])
    with _group("Last button", (.035, -.30, 1.94)):
        _member("Pale fourth button", (0, .013, 0), (0, -.038, 0), .052, .051, p["accent"])
        _line("Loose thread loop", [[(.014, -.061, -.004), (.02, -.077, -.187), (.11, -.08, -.31)]],
              .008, p["light"])
    return "Last button", "sew"


def _vine(p):
    for x in (-.73, .73):
        _member("Forked garden stake", (x, .37, 0), (x + .075, .37, 2.53), .077, .051, p["wood"])
    _line("Cross-stake and jute cord", [[(-.77, .316, 1.31), (.79, .329, 1.38)]], .033, p["paper"])
    for growth in range(4):
        x0 = -.60 + growth * .37
        stem = [(x0 + .10 * math.sin(z * 6.2 + growth), .245, z)
                for z in (i * .053 for i in range(42))]
        _line("Silver vine strand", [stem], .021, p["accent"])
        for index in range(7, 41, 6):
            x, y, z = stem[index]
            sign = 1 if (index + growth) % 2 else -1
            leaf = _ellipsoid("Serrated vine leaf", (x + sign * .095, y - .06, z + .055),
                              (.124, .024, .062), p["accent"])
            leaf.rotation_euler.y = -sign * .64
    with _group("Live cutting", (0.15, -.12, 1.38)):
        _line("Cut shoot stem", [[(-.08, 0, -.24), (-.015, .017, 0), (.08, .023, .28)]], .025, p["accent"])
        for x, z, a in ((-.12, .13, .61), (.20, .23, -.59)):
            leaf = _ellipsoid("Two veined new leaves", (x, -.042, z), (.16, .023, .075), p["accent"])
            leaf.rotation_euler.y = a
    with _group("Small fired garden pot", (.77, -.41, .10)):
        _lathe("Garden pot", [(.15, 0), (.20, .26), (.215, .29), (.19, .31), (.168, .27)], p["stone"], 42)
        _member("Loose soil", (0, 0, .19), (0, 0, .25), .169, .168, p["wall"])
    return "Live cutting", "plant"


def _mirror(p):
    with _group("Mirror carriage", (0, .02, 1.77)):
        o = _ellipsoid("Hammered and polished mirror", (0, .035, 0), (.49, .051, .64), p["metal"])
        o.rotation_euler.z = .021
        outline = [(r * math.cos(a), -.009, .64 * math.sin(a))
                   for a in (i * math.tau / 88 for i in range(89)) for r in (.508 + .026 * math.cos(a * 2 + .3),)]
        _line("Dented incised mirror rim", [outline], .027, p["accent"])
        for i in range(7):
            a = .37 + i * .44
            x, z = .405 * math.cos(a), .542 * math.sin(a)
            r = .022 + (i % 3) * .006
            points = [(x + r * (.32 if s % 2 else 1) * math.cos(s * math.tau / 8), -.025,
                       z + r * (.32 if s % 2 else 1) * math.sin(s * math.tau / 8)) for s in range(9)]
            _line("Hand engraved star", [points], .0046, p["light_accent"])
        _member("Shaped iron handle", (0, .017, -.65), (-.11, .039, -.98), .055, .037, p["metal"])
    _member("Overhead forged hook", (0, .03, 2.43), (0, .04, 2.90), .027, .028, p["metal"])
    return "Mirror carriage", "turn"


def _lantern(p):
    with _group("Ferry lantern", (0, -.18, .92)):
        _lathe("Pierced lantern cup", [(.17, 0), (.19, .04), (.175, .09), (.12, .103)], p["metal"], 42)
        _lathe("Faceted penny roof", [(.193, .49), (.15, .56), (.09, .62), (.041, .63)], p["accent"], 12)
        for i in range(8):
            a = i * math.tau / 8
            x, y = .154 * math.cos(a), .154 * math.sin(a)
            _member("Lantern window mullion", (x, y, .071), (x * .97, y * .97, .52), .013, .012, p["metal"])
        _line("Bent handle", [[(.153 * math.cos(a), -.006, .620 + .185 * math.sin(a))
                              for a in (i * math.pi / 20 for i in range(21))]], .018, p["metal"])
        _ellipsoid("Wick glow", (0, 0, .23), (.086, .083, .134), p["light_accent"])
        data = bpy.data.lights.new("Lantern point light", "POINT")
        data.color = (1.0, .56, .257)
        data.energy = 0
        data.shadow_soft_size = .17
        lamp = bpy.data.objects.new("Lantern point light", data)
        bpy.context.collection.objects.link(lamp)
        lamp.location.z = .23
    _box("Weathered ferry bench", (0, .03, .72), (1.68, .49, .14), p["wood"])
    return "Ferry lantern", "raise"


def _key(p):
    with _group("Gate key", (0, -.18, 1.04)):
        _line("Heavy ovoid bow", [[(.469 * math.cos(a) - .49, .17 * math.sin(a), 0)
                                  for a in (i * math.tau / 48 for i in range(49))]], .037, p["accent"])
        _member("Burred broad shank", (-.03, 0, 0), (.67, 0, .019), .043, .044, p["metal"])
        for x, y, length in ((.59, .071, .16), (.48, .064, .15), (.38, .046, .104)):
            _box("Hand filed tooth", (x, y, .017), (.057, length, .088), p["metal"], .014)
        _line("Pair of separately filed tactile notches", [
              [(-.29, -.151, .029), (-.29, -.121, .042)], [(-.35, -.161, .028), (-.35, -.128, .041)]],
              .008, p["light"])
    with _group("Tapered steel file", (-.30, -.24, 1.27)):
        file = _box("Etched file blade", (0, 0, 0), (.64, .08, .061), p["metal"], .020)
        file.rotation_euler.y = .26
        _member("Ash file handle", (.19, 0, -.05), (.53, 0, -.133), .061, .042, p["wood"])
        _line("Cross-file notches", [[(i * .028, -.043, .041 - i * .006),
                                    (i * .028 + .017, .041, .042 - i * .006)] for i in range(-8, 5)],
              .0037, p["dull"])
    return "Tapered steel file", "file"


def _bowl(p):
    _member("Kick wheel shaft", (0, 0, .10), (0, 0, 1.03), .071, .056, p["wood"])
    _member("Scored wooden turntable", (0, 0, .91), (0, 0, 1.005), .73, .71, p["wood"], 64)
    with _group("Potter's bowl", (0, 0, 1.016)):
        profile = [(.0, .016), (.15, .016), (.18, .075), (.24, .10), (.37, .22), (.44, .36),
                   (.48, .48), (.46, .49), (.410, .383), (.34, .258), (.21, .128), (.08, .083), (.0, .083)]
        shape = _lathe("Thrown asymmetrical clay bowl", profile, p["accent"], 96, .044)
        for vertex in shape.data.vertices:
            vertex.co.z += .050 * vertex.co.x * (1 + vertex.co.z)
        _line("Turning ridges", [_ring((0, 0, .16), .312), _ring((0, 0, .23), .377),
              _ring((0, 0, .31), .412)], .0032, p["metal"])
    return "Potter's bowl", "pour"


def _shutter(p):
    for x in (-.88, .88):
        _box("Observatory jamb", (x, .11, 2.03), (.17, .36, 2.19), p["stone"])
    for z in (1.0, 3.12):
        _box("Observatory lintel", (0, .13, z), (1.94, .38, .148), p["stone"])
    _box("Midnight behind window", (0, .72, 2.04), (1.77, .07, 2.05), p["wall"])
    for i in range(25):
        bands = [(x, .665, 2.06 + .018 * i + .146 * math.sin(2.96 * x + .057 * i))
                 for x in (-.79 + .042 * index for index in range(38))]
        _line("Fine aurora filament", [bands], .0048, p["light_accent"] if i % 3 == 1 else p["accent"])
    rng = random.Random(20)
    stars = []
    for _ in range(100):
        x, z = rng.uniform(-.79, .79), rng.uniform(1.17, 2.98)
        stars.append([(x, .669, z), (x + rng.uniform(.002, .013), .666, z + .003)])
    _line("Midnight star incisions", stars, .0042, p["thread"])
    for side in (-1, 1):
        with _group(f"Shutter {side}", (.78 * side, -.13, 1.05)):
            for index in range(4):
                x = side * (-.093 - .191 * index)
                _box("Dovetailed shutter slat", (x, 0, 1), (.174, .062, 2.01), p["wood"], .019)
                _line("Incised shutter grain", [[(x -.068, -.037, .026), (x - .052, -.037, 1.98)]], .0048, p["dull"])
            for z in (.28, 1.59):
                _box("Square hinge strap", (-side * .391, -.058, z), (.765, .031, .088), p["metal"], .008)
    return "Shutter 1", "open"


HERO_BUILDERS = (_bell, _clock, _map, _coat, _vine, _mirror, _lantern, _key, _bowl, _shutter)


def _house_lights(p, count=11):
    rng = random.Random(136)
    for i in range(count):
        x = (i - count / 2) * .83 + rng.uniform(-.20, .20)
        y = 4.69 + rng.uniform(-.5, 1.1)
        z = .34 + rng.random() * .26
        _box("Mill village roof shadow", (x, y + .075, z - .02), (.42, .26, .58), p["wall"])
        _box("Distant supper window", (x, y - .067, z + .04), (.060, .014, .09), p["light_accent"], .006)


def _point(name, position, color, energy, radius):
    data = bpy.data.lights.new(name, "POINT")
    data.color = color
    data.energy = energy
    data.shadow_soft_size = radius
    light = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(light)
    light.location = position
    return light


def _world(p, index):
    if index == 0:
        _panorama(p)
        _house_lights(p)
        _box("Stone tower landing", (0, -.07, -.11), (3.65, 3.42, .22), p["stone"])
        for x in (-1.77, 1.77):
            _box("Incised angled tower wall", (x, .76, 2.49), (.30, 2.23, 4.98), p["wall"])
            _box("Tower sill coping", (x, -.51, .74), (.43, .66, .113), p["stone"])
        for j in range(5):
            _box("Tower step tread", (-.93, 1.22 + j * .27, .034 + .096 * j),
                 (1.43, .29, .077 + j * .19), p["stone"])
        beam = _box("New timber mill brace", (.16, .19, .92), (2.66, .159, .184), p["wood"], .033)
        beam.rotation_euler.y = -.16
        for k in range(7):
            _line("Incised brace wood grain", [[(-1.13, .085, .72 + k * .018),
                  (-.21, .082, .86 + k * .018), (1.41, .092, 1.139 + k * .018)]], .0031, p["dull"])
        _point("Warm village tower lamp", (-1.31, -.22, 1.13), (1.0, .44, .18), 27, .24)
    elif index == 1:
        _floor(p, wood=True)
        _room(p, "wood", "wood")
        _table(p, "Clockmaker's bench", z=.976)
        _shelf(p, (1.2, 2.21, 3.07), "clock-weight")
        for side in (-1, 1):
            x = side * 1.58
            _gear(p, f"Display wheel {side}", 2.54, .27, 1.52, x)
    elif index == 2:
        _panorama(p)
        _box("Rock edge above the frozen river", (0, -.40, -.12), (4.66, 2.08, .24), p["stone"])
        _table(p, "Open-air chart desk", z=.95, width=1.86, depth=1.27)
        split = [(-3, 1.16, .017), (-.68, 1.28, .019), (.15, 1.74, .018), (2.6, 2.05, .019)]
        _line("Hairline crack across dark ice", [split, [(.15, 1.74, .018), (.82, 1.25, .019)]], .018, p["metal"])
        for x in (-1.8, 1.3):
            _ellipsoid("Ice-lapped shoreline stone", (x, .37, .15), (.68, .40, .29), p["stone"])
    elif index == 3:
        _floor(p, wood=True)
        _room(p, "cloth", "ribs")
        _table(p, "Side board for tailoring", z=.62, width=1.68, depth=.9)
        for i in range(7):
            x = -1.74 + i * .56
            ledger = _box("Upright roll of dyed felt", (x, 1.80, .46), (.26, .31, .91), p["cloth"], .047)
            ledger.rotation_euler.y = .073 * (-1 if i % 2 else 1)
            _line("Binder around cloth", [_ring((x, 1.80, .59), .153, count=28)], .008, p["paper"])
        _member("Sewing candle", (-1.17, .06, .66), (-1.17, .06, 1.03), .077, .058, p["paper"])
        _ellipsoid("Candle point", (-1.17, .06, 1.085), (.031, .028, .078), p["light_accent"])
        _point("Tailor's small candle", (-1.15, .04, 1.095), (1.0, .50, .25), 15, .10)
    elif index == 4:
        _panorama(p, mountains=2, water=False)
        _floor(p)
        for side in (-1, 1):
            for row in range(4):
                _box("Gate garden slat", (side * (1.18 + row * .27), 1.40, .81),
                     (.19, .16, 1.62 + (row % 2) * .18), p["wood"])
        for z in (.35, 1.20):
            _box("Stone gate-latch rail", (0, 1.49, z), (4.13, .17, .15), p["stone"])
        for j in range(38):
            ar = .40 * j
            x, y = 2.56 * math.cos(ar), .37 + 1.42 * math.sin(ar)
            _line("Dry garden stem", [[(x, y, 0), (x + .05, y, .29 + .10 * math.cos(j))]],
                  .0052, p["dull"])
            _ellipsoid("Pale seed head", (x + .05, y, .31 + .10 * math.cos(j)),
                       (.015, .017, .034), p["paper"])
    elif index == 5:
        _floor(p)
        _room(p, "wall", "stone")
        _box("Hand-cut anvil", (0, .29, .84), (1.36, .54, .23), p["metal"], .084)
        _member("Forger's anvil pedestal", (0, .32, .015), (0, .32, .75), .41, .32, p["wood"], 8)
        _box("Forge lip", (-1.22, 1.49, .52), (1.07, .62, .16), p["stone"], .07)
        for i in range(13):
            x = -1.64 + i % 7 * .13
            _ellipsoid("Sooty charcoal cinders", (x, 1.36 + (i // 7) * .2, .638),
                       (.091, .080, .055), p["accent" if i % 3 else "light_accent"])
        _point("Forge bed reflected glow", (-1.21, 1.28, .79), (1.0, .38, .13), 55, .40)
        with _group("Seven forge reflections", (0, 2.194, 1.64)):
            for i in range(7):
                x, z = -.63 + .21 * i, .16 * math.sin(i * .63) + .025 * i
                _line("Moving star reflection", [[(x - .015, 0, z), (x + .012, 0, z + .008)],
                       [(x, -.001, z - .016), (x - .004, -.002, z + .018)]], .0054, p["light_accent"])
    elif index == 6:
        _panorama(p, mountains=2)
        hull = [(-.87, -2.42, .15), (-1.17, -1.06, .24), (-.91, 1.86, .21),
                (0, 2.93, .41), (.91, 1.86, .21), (1.17, -1.06, .24), (.87, -2.42, .15)]
        _mesh("Tapered ferry planked deck", hull, [tuple(range(len(hull)))], p["wood"])
        rim = [(x, y, z + .33) for x, y, z in hull]
        _line("Boat gunwale silver cut", [rim + rim[:1]], .058, p["wood"])
        _line("Rubbed gunwale lip", [[(x, y, z + .038) for x, y, z in rim]], .008, p["thread"])
        for y in (-1.54, -1.03, -.43, .29, .89, 1.44):
            _line("Ferry planking seam", [[(-.92, y, .27), (.92, y + .012, .28)]], .005, p["metal"])
        _member("Faded landing post", (1.25, 2.2, .001), (1.24, 2.21, 1.44), .10, .081, p["wood"])
        foot = _ellipsoid("Lost leather child's shoe", (.86, 1.47, .34), (.116, .182, .062), p["wood"])
        foot.rotation_euler.z = -.35
        _line("Pale shoelace", [[(.80, 1.47, .38), (.94, 1.44, .402), (.95, 1.51, .405),
              (.82, 1.54, .38)]], .0061, p["paper"])
    elif index == 7:
        _floor(p)
        _room(p, "wall", "stone")
        _table(p, "Locksmith's low workbench", z=1.01, width=2.25)
        for i in range(9):
            x = -1.68 + .42 * i
            _member("Wrought gate spike", (x, 1.47, .15), (x, 1.47, 3.07), .034, .029, p["metal"])
            _member("Forged spike finial", (x, 1.47, 3.04), (x, 1.47, 3.28), .075, .006, p["metal"], 4)
        for z in (.34, 1.27, 2.56):
            _box("Gate cross brace", (0, 1.49, z), (3.51, .115, .10), p["metal"])
    elif index == 8:
        _floor(p)
        _room(p, "wall", "ribs")
        _shelf(p, (.80, 1.55, 2.27, 3.0), "clay cruet")
        for row, x in enumerate((-1.30, 1.18)):
            with _group("Fired pottery jar", (x, .62, 0), size=1 + row * .35):
                _lathe("Wheel-thrown pot", [(.13, 0), (.27, .14), (.29, .43), (.19, .61),
                       (.128, .70), (.13, .77), (.163, .80)], p["stone"], 42, .021)
        with _group("Apprentice's rebuilt cup", (.49, -.22, 1.01), size=.70):
            _lathe("Cup with a leaning rim", [(.12, .01), (.15, .28), (.147, .31), (.13, .32),
                   (.111, .29), (.087, .05)], p["stone"], 40, .021)
            _line("Cup loop handle", [_ring((.167, -.01, .16), .096, count=35, axis="y")], .019, p["accent"])
    else:
        _floor(p)
        _room(p, "wall", "stone")
        for side in (-1, 1):
            second_chair(p, (side * .64, .49, 0), angle=side * .36, name="Observatory bent chair")
        _member("Telescope wooden column", (-.94, -.34, .04), (-.94, -.34, 1.49), .083, .074, p["wood"])
        _member("Long brass telescope", (-.96, -.71, 1.41), (-.42, .29, 1.96), .065, .113, p["accent"], 32)
        _member("Telescope eyepiece", (-1.08, -.91, 1.29), (-.95, -.70, 1.41), .04, .052, p["metal"])


# Adjust the figures' facing, altitude, scale and placement to the actual world geometry.
BLOCKING = (
    ((-.79, .07, 0, -.30, False, .94), (.90, .88, .25, .62, True, .91)),
    ((-.81, .43, 0, .46, False, 1.00), (.92, .26, 0, -.53, True, 1.00)),
    ((-.89, .16, 0, .48, False, .93), (.87, .49, 0, -.36, True, .98)),
    ((-.84, .21, 0, .55, False, .94), (1.00, .56, 0, -.24, False, .91)),
    ((-.93, .12, 0, .56, False, .92), (.92, .36, 0, -.44, True, .91)),
    ((-.88, .21, 0, .40, False, .95), (1.09, .71, 0, -.68, False, .91)),
    ((-.84, .21, .26, .42, False, .93), (.68, .97, .28, -.57, True, .99)),
    ((-.83, .48, 0, .41, False, .98), (.90, .40, 0, -.48, False, .84)),
    ((-.89, .41, 0, .43, False, .91), (.99, .42, 0, -.64, True, 1.07)),
    ((-.86, .17, 0, .67, False, .94), (.95, .59, 0, -.53, True, 1.10)),
)

# The palm and sleeve terminate close to the relevant control, never at the frame centre by default.
HAND_CENTERS = (
    (.928, -.069, 1.24), (1.107, -.294, 1.40), (1.037, -.22, 1.10),
    (.407, -.35, 1.946), (.519, -.219, 1.644), (.228, -.127, 1.168),
    (.353, -.243, 1.685), (.414, -.34, 1.22), (.663, -.121, 1.309),
    (.292, -.212, 1.56),
)


def _figures(p, index):
    for n, (x, y, z, angle, child, size) in enumerate(BLOCKING[index]):
        name = ("Protagonist", "Second figure")[n]
        winter_traveler(p, (x, y, z), angle, child=child, name=name)
        actor = bpy.data.objects[name]
        actor.scale *= size
        actor.scale.x *= (1.10, .92, .96, .88, .94, 1.13, .96, .89, 1.02, .86)[index]
        if not child:
            panels = {
                0: ("Long storm collar", "cloth", 1.99, .49, -.12),
                1: ("Clockmaker's pocketed apron", "wood", 1.36, .37, -.17),
                2: ("Surveyor's folded shoulder scarf", "paper", 2.07, .35, -.16),
                3: ("Tailor's narrow waistband", "accent", 1.44, .36, -.17),
                4: ("Gardener's tied waist wrap", "wood", 1.47, .35, -.17),
                5: ("Smith's high broad leather strap", "wood", 1.81, .44, -.20),
                6: ("Ferryman's storm scarf", "wood", 2.09, .34, -.17),
                7: ("Locksmith's tall narrow waistcoat", "wall", 1.70, .30, -.16),
                8: ("Potter's stained broad apron", "wood", 1.38, .42, -.17),
                9: ("Astronomer's fur neck collar", "paper", 2.12, .29, -.15),
            }
            label, material, height, width, depth = panels[index]
            panel = _ellipsoid(label, (0, depth, height), (width, .069, .105 if index in {0, 2, 3, 6, 9} else .34), p[material])
            panel.parent = actor
        if (index + n) % 4 == 0:
            height = 2.56 * (.66 if child else 1.0) * size
            _ellipsoid("Character-specific worn cap brim", (x, y - .05, z + height), (.21, .17, .037), p["wood"])
            _ellipsoid("Character-specific cap crown", (x, y, z + height + .045), (.17, .16, .083), p["cloth"])


def _arm(p, index):
    cx, cy, cz = HAND_CENTERS[index]
    with _group("Action hand", (cx, cy, cz), size=.62):
        _sleeve("Foreground sleeve folds", (.99, -.13, -.062), (.56, -.017, -.016), (.13, .011, -.015),
                (.219, .173, .095), p["cloth"])
        _hand(p, (0, 0, 0), -1)


def _framing(index, shot, phase):
    story = PROFILES[index]
    top = 0.82 if index in {2, 7, 8} else 0.20
    x_shift = .09 * math.sin(index * 3.3)
    tilt = .28 * math.sin(index * 1.33)
    z = story.focus
    span = story.extent
    cameras = {
        "hook": ((.64 + tilt, -5.2, z + .84 + top), (.013, -.09, z), span * 1.10),
        "setting": ((-.77 + tilt, -7.20, 3.01), (.03, .15, 1.63), 4.60),
        "evidence": ((-.88 + tilt, -5.15, z + .72 + top), (-.045, -.04, z - .07), span * .83),
        "choice": ((.56 + tilt, -5.2, z + .62 + top), (.055, -.035, z - .06), span * 1.21),
        "result": ((-.43 + tilt, -6.32, 2.71 + top * .28), (.09, .07, 1.58), 3.98),
        "last_light": ((.43 + tilt, -6.8, 2.66 + top * .25), (-.08, .12, 1.50), 3.68),
    }
    endings = (
        ((-1.93, -5.72, 1.61), (-.48, .38, 1.41), 3.65),
        ((1.63, -5.28, 2.29), (.35, .16, 1.46), 3.08),
        ((-2.08, -5.2, 3.63), (-.14, .29, 1.31), 3.25),
        ((1.38, -5.16, 2.70), (.36, .15, 1.70), 3.27),
        ((-1.56, -4.73, 1.36), (.48, -.16, .89), 2.59),
        ((1.89, -5.03, 2.54), (.43, .29, 1.68), 3.75),
        ((-1.57, -5.22, 2.29), (.42, .78, 1.17), 3.79),
        ((1.99, -5.23, 3.61), (.32, .03, 1.31), 3.1),
        ((1.25, -4.65, 2.58), (.37, -.07, 1.07), 2.37),
        ((1.57, -6.40, 2.47), (.30, .50, 1.82), 3.85),
    )
    cameras["last_light"] = endings[index]
    if index == 0:
        cameras["choice"] = ((.55, -5.4, 2.36), (.28, -.03, 1.90), 2.42)
    if index == 2:
        cameras["evidence"] = ((-.79, -3.81, 4.16), (-.035, .01, 1.03), 1.77)
    if index == 6:
        cameras["setting"] = ((1.32, -7.03, 4.07), (.11, .57, 1.45), 4.87)
    eye, aim, scale = cameras[shot]
    shift = (phase - .5) * (0.40 if shot in NATIVE_SHOTS else .0)
    eye = (eye[0] + shift + x_shift, eye[1] + .14 * shift, eye[2] - .22 * shift)
    return Framing(eye, aim, scale * (1 - .03 * (phase if shot in NATIVE_SHOTS else .0)),
                   (2.21 + tilt, -.98, 4.21), warm=index in {0, 3, 5, 6, 8})


class Set:
    def __init__(self, index):
        self.index = index
        story = PROFILES[index]
        self.materials = p = _accent(story)
        with collection(f"Location — {story.name.replace('-', ' ').title()}"):
            _world(p, index)
        with collection(story.landmark, showcase=True):
            self.control, self.action = HERO_BUILDERS[index](p)
        with collection("Scene blocking and practical gesture"):
            _figures(p, index)
            _arm(p, index)
        with collection("Suspended incision points"):
            air_stipple(p, ((-3, 3), (-3.4, 3.7), (0.1, 4.0)), seed=221 + index, count=190)
        raking_light(_framing(index, "choice", .3))
        data = bpy.data.cameras.new("Silver scratchboard portrait camera")
        self.camera = bpy.data.objects.new("Silver scratchboard portrait camera", data)
        bpy.context.scene.collection.objects.link(self.camera)
        bpy.context.scene.camera = self.camera
        data.type = "ORTHO"
        data.sensor_fit = "VERTICAL"
        self.start = {name: (obj.location.copy(), obj.rotation_euler.copy(), obj.scale.copy())
                      for name in (self.control, "Action hand", "Small pinion", "Clock gear", "Shutter -1",
                                   "Seven forge reflections")
                      if (obj := bpy.data.objects.get(name))}
        self.hand_meshes = tuple(bpy.data.objects["Action hand"].children_recursive)

    def pose(self, shot, phase):
        frame = _framing(self.index, shot, phase)
        self.camera.location = frame.eye
        self.camera.rotation_euler = (Vector(frame.aim) - self.camera.location).to_track_quat("-Z", "Y").to_euler()
        self.camera.data.ortho_scale = frame.height
        for name, (location, rotation, scale) in self.start.items():
            obj = bpy.data.objects[name]
            obj.location = location
            obj.rotation_euler = rotation
            obj.scale = scale
        progress = {"hook": .03, "setting": .02, "evidence": .08,
                    "choice": phase, "result": .78 + .22 * phase, "last_light": 1.0}[shot]
        t = progress * progress * (3 - 2 * progress)
        prop = bpy.data.objects[self.control]
        hand = bpy.data.objects["Action hand"]
        for ob in self.hand_meshes:
            ob.hide_render = shot not in {"choice", "evidence"}
            ob.hide_viewport = ob.hide_render
        hand.location.x += .11 * math.cos(progress * math.pi)
        if self.action == "swing":
            prop.rotation_euler.y += .227 * math.sin(progress * math.pi * 3) * (1.0 - progress * .65)
            hand.location.z -= .21 * t
        elif self.action == "hinge":
            prop.rotation_euler.z -= 1.71 * t
            bpy.data.objects["Clock gear"].rotation_euler.y += 1.6 * t
            bpy.data.objects["Small pinion"].rotation_euler.y -= 4.3 * t
            hand.location.y -= .32 * t
        elif self.action == "fold":
            prop.rotation_euler.y -= 2.77 * t
            hand.location.z += .52 * math.sin(math.pi * t)
            hand.location.x -= .51 * t
        elif self.action == "sew":
            prop.location.y += .13 * t
            prop.rotation_euler.x = .18 * math.sin(t * math.pi)
            hand.location.y += .13 * t
        elif self.action == "plant":
            prop.location.x += .62 * t
            prop.location.y -= .23 * t
            prop.location.z -= 1.01 * t
            prop.rotation_euler.y = .14 * math.sin(t * math.pi)
            hand.location.z -= .53 * t
            hand.location.x += .23 * t
        elif self.action == "turn":
            prop.rotation_euler.z = -.79 + 1.11 * t
            prop.rotation_euler.y = -.13 + .29 * t
            hand.location.y -= .16 * t
            reflections = bpy.data.objects["Seven forge reflections"]
            reflections.location.x -= 1.84 * (1.0 - t)
            reflections.location.z += .28 * math.sin(t * math.pi)
        elif self.action == "raise":
            prop.location.z += .49 * t
            prop.location.x += .25 * t
            prop.rotation_euler.y = .102 * math.sin(math.pi * t)
            hand.location.z += .49 * t
            hand.location.x += .25 * t
            bpy.data.objects["Wick glow"].hide_render = progress < .16
            bpy.data.lights["Lantern point light"].energy = 39 * max(0, (t - .08) / .92)
        elif self.action == "file":
            prop.location.x += .20 * math.sin(progress * math.tau * 4.5) * (1 - .5 * t)
            prop.location.z -= .08 * t
            hand.location.x += .18 * math.sin(progress * math.tau * 4.5)
        elif self.action == "pour":
            prop.rotation_euler.x = -.64 * t
            prop.rotation_euler.z += 1.58 * t
            prop.location.z += .25 * t
            hand.location.z += .22 * t
        else:
            prop.rotation_euler.z = -1.68 * t
            bpy.data.objects["Shutter -1"].rotation_euler.z = 1.64 * t
            hand.location.x += .45 * t

    def save_asset(self, path):
        scene = bpy.context.scene
        scene.frame_start, scene.frame_end, scene.render.fps = 1, 121, 30
        lamp = bpy.data.lights.get("Lantern point light")
        wick = bpy.data.objects.get("Wick glow")
        for tick in range(1, 122, 5):
            self.pose("choice", (tick - 1) / 120)
            for name in self.start:
                ob = bpy.data.objects[name]
                for attribute in ("location", "rotation_euler", "scale"):
                    ob.keyframe_insert(data_path=attribute, frame=tick)
            self.camera.keyframe_insert(data_path="location", frame=tick)
            self.camera.keyframe_insert(data_path="rotation_euler", frame=tick)
            self.camera.data.keyframe_insert(data_path="ortho_scale", frame=tick)
            if lamp and wick:
                lamp.keyframe_insert(data_path="energy", frame=tick)
                wick.keyframe_insert(data_path="hide_render", frame=tick)
        scene.timeline_markers.new("Contact", frame=1)
        scene.timeline_markers.new("Change", frame=61)
        scene.timeline_markers.new("Result", frame=121)
        scene.frame_set(1)
        bpy.ops.wm.save_as_mainfile(filepath=str(path), compress=True)
        for name in self.start:
            bpy.data.objects[name].animation_data_clear()
        self.camera.animation_data_clear()
        self.camera.data.animation_data_clear()
        if lamp and wick:
            lamp.animation_data_clear()
            wick.animation_data_clear()
