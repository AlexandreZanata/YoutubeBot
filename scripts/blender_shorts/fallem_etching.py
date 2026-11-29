"""Fallem Prince scratchboard: an original fable about spending the present."""

from __future__ import annotations

import math
import random
from contextlib import contextmanager
from dataclasses import dataclass

import bpy
from mathutils import Vector


SHOTS = {
    "the_market_opens": "The hour market opens under a deep engraved arch.",
    "first_hour": "A hand slides a silver hour across the pawn counter.",
    "hours_on_the_shelf": "Rows of pawned hours fill the keeper's shelves.",
    "the_child_in_the_doorway": "An open doorway frames the girl who is waiting.",
    "tomorrow_runs_out": "A solitary grain falls into the bottom of a glass.",
    "a_chair_today": "The father sets a second chair in the doorway light.",
    "two_chairs": "The father and daughter sit in a common pool of light.",
}

ASSETS = {
    "silver_plate": "Layered graphite grain, irregular stipple, and crosscuts on dark ground.",
    "silver_filament": "Fine silver wire for an incised contour, ornament, or contour highlight.",
    "oxidized_amber": "Aged brass accents that carry narrative attention.",
    "blind_arch": "Nested Gothic masonry ribs and incised block joints.",
    "vaulted_lane": "Staged arches, flagstone scoring, and an inset point of light.",
    "pawn_counter": "Sectioned hardwood and metal counter with faceted joinery.",
    "hour_token": "Rimmed coin with a hand-incised twelve-tick dial.",
    "sandglass": "Gothic wire glass, brass caps, calibrated sand heap, and falling grains.",
    "glass_shelf": "Recessed timber display for multiple scales of sandglass.",
    "winter_traveler": "Sculpted coat, hands, and collar for standing or seated scenes.",
    "waiting_child": "Small traveler with a distinctive hood and warmer seams.",
    "second_chair": "Rounded bentwood frame, shaped back, and bolted cane seat.",
    "raking_light": "A hard silver key with optional warm contact fill.",
    "air_stipple": "Deterministically seeded points and flecks across a backlit depth range.",
}


INK = (0.009, 0.011, 0.016)
CHARCOAL = (0.06, 0.069, 0.077)
SILVER = (0.64, 0.66, 0.67)
PALE = (0.77, 0.76, 0.70)
AMBER = (0.47, 0.24, 0.084)


@dataclass(frozen=True)
class Framing:
    eye: tuple[float, float, float]
    aim: tuple[float, float, float]
    height: float
    light: tuple[float, float, float]
    warm: bool = False


FRAMING = {
    "the_market_opens": Framing((.68, -8.2, 2.85), (.15, .60, 1.98), 5.35, (2.95, 1.12, 4.4)),
    "first_hour": Framing((.54, -4.9, 4.15), (.06, -.79, 1.23), 2.27, (-2.1, -1.5, 3.25)),
    "hours_on_the_shelf": Framing((1.72, -5.0, 3.25), (.14, .48, 2.15), 4.95, (-1.70, -.75, 4.73)),
    "the_child_in_the_doorway": Framing((-.38, -7.1, 2.2), (.03, 1.2, 1.80), 4.50, (.50, 2.25, 3.40)),
    "tomorrow_runs_out": Framing((.66, -4.25, 2.34), (.03, -.75, 1.93), 2.63, (-1.85, -.13, 3.92)),
    "a_chair_today": Framing((-.92, -6.8, 2.27), (.14, .32, 1.44), 3.95, (1.5, .68, 3.45), True),
    "two_chairs": Framing((.17, -7.95, 2.94), (.13, .93, 1.92), 4.94, (.6, .83, 4.32), True),
}


def _scalar(nodes, links, operation, a, b):
    node = nodes.new("ShaderNodeMath")
    node.operation = operation
    for value, socket in ((a, node.inputs[0]), (b, node.inputs[1])):
        if isinstance(value, bpy.types.NodeSocket):
            links.new(value, socket)
        else:
            socket.default_value = value
    return node.outputs[0]


def silver_plate(name, low=INK, high=SILVER, scale=1.0):
    """Create an object-space silver-point scratchboard material."""
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    p = nodes.get("Principled BSDF")
    position = nodes.new("ShaderNodeTexCoord").outputs["Object"]
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 5.5 * scale
    noise.inputs["Detail"].default_value = 3
    links.new(position, noise.inputs["Vector"])
    cells = nodes.new("ShaderNodeTexVoronoi")
    cells.inputs["Scale"].default_value = 75 * scale
    links.new(position, cells.inputs["Vector"])
    stipple = _scalar(nodes, links, "LESS_THAN", cells.outputs["Distance"], .16)
    scratch = []
    for direction, frequency, threshold in (((.84, -.32, .36), 110, .93), ((-.41, .61, .90), 158, .975)):
        dot = nodes.new("ShaderNodeVectorMath")
        dot.operation = "DOT_PRODUCT"
        dot.inputs[1].default_value = direction
        links.new(position, dot.inputs[0])
        displacement = _scalar(nodes, links, "MULTIPLY", noise.outputs["Fac"], .065)
        warped = _scalar(nodes, links, "ADD", dot.outputs["Value"], displacement)
        pitch = _scalar(nodes, links, "MULTIPLY", warped, frequency * scale)
        bend = _scalar(nodes, links, "SINE", pitch, 0)
        scratch.append(_scalar(nodes, links, "GREATER_THAN", bend, threshold))
    breakage = nodes.new("ShaderNodeTexNoise")
    breakage.inputs["Scale"].default_value = 27 * scale
    breakage.inputs["Detail"].default_value = 2.2
    links.new(position, breakage.inputs["Vector"])
    skip = _scalar(nodes, links, "GREATER_THAN", breakage.outputs["Fac"], .43)
    crosscuts = _scalar(nodes, links, "MULTIPLY", _scalar(nodes, links, "MAXIMUM", *scratch), skip)
    flecks = _scalar(nodes, links, "MAXIMUM", crosscuts, stipple)
    fade = _scalar(nodes, links, "MULTIPLY", noise.outputs["Fac"], .27)
    modulation = _scalar(nodes, links, "ADD", _scalar(nodes, links, "MULTIPLY", flecks, .23), fade)
    colors = nodes.new("ShaderNodeValToRGB")
    colors.color_ramp.elements[0].color = (*low, 1)
    colors.color_ramp.elements[1].color = (*high, 1)
    links.new(modulation, colors.inputs[0])
    links.new(colors.outputs[0], p.inputs["Base Color"])
    links.new(colors.outputs[0], p.inputs["Emission Color"])
    p.inputs["Emission Strength"].default_value = .065
    p.inputs["Roughness"].default_value = .86
    p.inputs["Metallic"].default_value = .16
    material.diffuse_color = (*low, 1)
    return material


def _plain(name, color, lum=.08, metal=.15):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    p = mat.node_tree.nodes.get("Principled BSDF")
    mat.diffuse_color = (*color, 1)
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Emission Color"].default_value = (*color, 1)
    p.inputs["Emission Strength"].default_value = lum
    p.inputs["Metallic"].default_value = metal
    p.inputs["Roughness"].default_value = .67
    return mat


def _palette():
    return {
        "wall": silver_plate("Rock · irregular silver scratches", (.004, .005, .006), (.14, .15, .16)),
        "wood": silver_plate("Black walnut side grain", (.008, .009, .011), (.30, .29, .27), 1.18),
        "stone": silver_plate("Mortar · etched slate", (.016, .018, .022), (.28, .30, .32)),
        "cloth": silver_plate("Ink-stained diagonal twill", (.004, .005, .006), (.215, .224, .229), 1.24),
        "skin": silver_plate("Silver stippled relief", (.045, .037, .027), (.45, .42, .33), 1.5),
        "metal": silver_plate("Incident silver edge", (.065, .077, .090), (.73, .76, .77), 1.34),
        "brass": silver_plate("Oxidized brass", (.045, .016, .007), AMBER, 1.29),
        "thread": _plain("Silver filament", (.38, .44, .47), .16),
        "sparks": _plain("Amber sand", (.83, .41, .13), .36),
        "dull": _plain("Burnished engraved detail", (.085, .11, .135), .07),
        "light": _plain("Pale incision", (.80, .83, .78), .46),
        "glow": silver_plate("Diffuse silver glow through the doorway", (.018, .019, .019), (.29, .32, .35), .57),
    }


def _mesh(name, vertices, faces, material):
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], faces)
    data.update()
    ob = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(ob)
    ob.data.materials.append(material)
    return ob


def _line(name, paths, thickness, material):
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = thickness
    curve.bevel_resolution = 1
    for path in paths:
        spline = curve.splines.new("POLY")
        spline.points.add(len(path) - 1)
        for point, coordinate in zip(spline.points, path):
            point.co = (*coordinate, 1)
    obj = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(obj)
    curve.materials.append(material)
    return obj


def _box(name, position, size, material, bevel=.025):
    coords = tuple(tuple(a * b / 2 for a, b in zip(sign, size)) for sign in (
        (-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1),
        (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1),
    ))
    obj = _mesh(name, coords, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
                              (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], material)
    obj.location = position
    if bevel:
        rounded = obj.modifiers.new("Cut edge", "BEVEL")
        rounded.width = bevel
        rounded.segments = 2
    return obj


def _ellipsoid(name, pos, scale, material):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, location=pos)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    obj.data.materials.append(material)
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return obj


def _member(name, start, end, low, high, material, sides=16):
    delta = Vector(end) - Vector(start)
    bpy.ops.mesh.primitive_cone_add(vertices=sides, radius1=low, radius2=high, depth=delta.length,
                                    location=(Vector(start) + Vector(end)) / 2)
    obj = bpy.context.object
    obj.name = name
    obj.rotation_euler = delta.to_track_quat("Z", "Y").to_euler()
    obj.data.materials.append(material)
    for polygon in obj.data.polygons:
        polygon.use_smooth = len(polygon.vertices) <= 4
    return obj


def _sleeve(name, shoulder, elbow, wrist, radii, material):
    path = []
    for index in range(11):
        t = index / 10
        point = (1 - t) ** 2 * Vector(shoulder) + 2 * (1 - t) * t * Vector(elbow) + t * t * Vector(wrist)
        derivative = (1 - t) * (Vector(elbow) - Vector(shoulder)) + t * (Vector(wrist) - Vector(elbow))
        lateral, depth = derivative.cross(Vector((0, 1, 0))).normalized(), derivative.normalized()
        radius = radii[0] * (1 - t) ** 2 + radii[1] * 2 * t * (1 - t) + radii[2] * t ** 2
        path.append([point + radius * (lateral * math.cos(angle) + lateral.cross(depth) * math.sin(angle))
                     for angle in (step * math.tau / 16 for step in range(16))])
    faces = [tuple(range(16))]
    for ring in range(len(path) - 1):
        for side in range(16):
            after = (side + 1) % 16
            faces.append((ring * 16 + side, (ring + 1) * 16 + side, (ring + 1) * 16 + after, ring * 16 + after))
    faces.append(tuple(reversed(range((len(path) - 1) * 16, len(path) * 16))))
    obj = _mesh(name, [vertex for ring in path for vertex in ring], faces, material)
    for face in obj.data.polygons:
        face.use_smooth = len(face.vertices) == 4
    return obj


@contextmanager
def _group(name, coordinates, angle=0, size=1):
    existing = set(bpy.context.collection.objects)
    yield
    objects = set(bpy.context.collection.objects) - existing
    parent = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(parent)
    for obj in sorted(objects, key=lambda child: child.name):
        if obj.parent is None:
            obj.parent = parent
    parent.location = coordinates
    parent.rotation_euler.z = angle
    parent.scale = (size,) * 3
    parent["origin_x"] = coordinates[0]
    parent["origin_y"] = coordinates[1]
    parent["origin_z"] = coordinates[2]
    parent["origin_angle"] = angle


def _arch_path(width, spring, base, depth, offset=0):
    """Rounded, steeply pointed arch facing the negative Y axis."""
    frames = [(-width + offset, depth, base), (-width + offset, depth, spring)]
    for index in range(1, 24):
        angle = math.pi * (1 - index / 24)
        frames.append((width * math.cos(angle) + offset, depth,
                       spring + width * math.sin(angle) ** 1.44 * 1.25))
    frames.extend(((width + offset, depth, spring), (width + offset, depth, base)))
    return frames


def blind_arch(materials, x, y, scale=1.0):
    """Build three incised ribs at the mouth of a masonry opening."""
    for index, offset in enumerate((0, .12, .20)):
        path = _arch_path((.86 + offset) * scale, 1.68 * scale, .04,
                          y - .015 * index, x)
        _line(f"Vault rib {index}", [path], (.072 - .012 * index) * scale, materials["stone"])
        fine = [(px, py - .071 * scale, z) for px, py, z in path]
        _line("Filed vault edge", [fine], .0065 * scale, materials["dull"])
    joints = []
    for sign in (-1, 1):
        for mark in range(7):
            z = (.29 + .22 * mark) * scale
            joints.append([(x + sign * .81 * scale, y - .070 * scale, z),
                           (x + sign * 1.12 * scale, y - .070 * scale, z + .017)])
    _line("Rib block joints", joints, .0064 * scale, materials["dull"])


def _lit_recess(materials, x, y, scale=1.0):
    path = _arch_path(.84 * scale, 1.68 * scale, .04, y, x)
    _mesh("Door aperture plate", path, [tuple(range(len(path)))], materials["glow"])
    # A second, softer arch appears beyond the jamb as a thin line of reflected light.
    inner_rail = _arch_path(.61 * scale, 1.66 * scale, .22, y - .009, x)
    _line("Distant threshold glint", [inner_rail], .005, materials["dull"])
    for i in range(1, 5):
        _box("Step riser", (x, y - .24 * i, .11 * (5 - i) / 2),
             (1.62 * scale, .26, .11 * (5 - i)), materials["stone"], .013)


def vaulted_lane(materials, depth=2.1, opening=0, lit=True):
    """Build a scored stone floor and a receding chamber."""
    _box("Stone floor", (0, -1.5, -.15), (22, 19, .3), materials["wall"])
    _box("High back wall", (0, depth + .30, 3.22), (22, .27, 6.45), materials["wall"])
    for x in (-3.58, -1.9, 1.9, 3.58):
        blind_arch(materials, x + opening, depth - .035, .86)
    blind_arch(materials, opening, depth - .35, 1.16)
    if lit:
        _lit_recess(materials, opening, depth - .15, 1.15)
    seams = []
    for row in range(16):
        y = depth - row * .52
        seams.append([(-7, y, .003), (7, y, .003)])
        for column in range(-9, 10):
            x = column * .71 + (row % 2) * .33
            seams.append([(x, y, .003), (x + .027, y - .52, .003)])
    _line("Silver flagstone joints", seams, .004, materials["dull"])


def pawn_counter(materials, x=0, y=-.74):
    """Make the heavy scored oak pawn counter with ornamental inlay."""
    _box("Thickness of pawn counter", (x, y, .59), (3.77, .78, 1.12), materials["wood"])
    _box("Chamfered pawn counter surface", (x, y, 1.15), (4.02, .95, .11), materials["wood"])
    _box("Oxidized edge of the counter", (x, y - .478, 1.12), (4.03, .027, .046), materials["brass"], .009)
    for panel in range(-2, 3):
        u = x + .70 * panel
        inset = [(u - .30, y - .398, .13), (u - .30, y - .398, 1),
                 (u + .30, y - .398, 1), (u + .30, y - .398, .13), (u - .30, y - .398, .13)]
        _line("Filed counter joinery", [inset], .009, materials["metal"])
        diamond = [(u, y - .402, .69), (u + .13, y - .402, .53), (u, y - .402, .37),
                   (u - .13, y - .402, .53), (u, y - .402, .69)]
        _line("Inlaid counter diamond", [diamond], .012, materials["brass"])
    rng = random.Random(611)
    scratches = []
    for index in range(145):
        px = rng.uniform(-1.9, 1.9) + x
        py = rng.uniform(-.40, .40) + y
        scratches.append([(px, py, 1.206), (px + rng.uniform(.027, .13), py + .012, 1.206)])
    _line("Cut wear on the wood surface", scratches, .0017, materials["dull"])


def _circle(cx, cy, z, radius, points=64):
    return [(cx + radius * math.cos(i * math.tau / points),
             cy + radius * math.sin(i * math.tau / points), z) for i in range(points + 1)]


def hour_token(materials, coordinates, name="Hour token", size=1.0):
    """Make a double-rimmed silver time token with radial incisions."""
    with _group(name, coordinates, size=size):
        _member("Hour token blank", (0, 0, 0), (0, 0, .048), .231, .224, materials["metal"], 48)
        _line("Outer and inner engraved rims", [_circle(0, 0, .050, .205), _circle(0, 0, .051, .167)],
              .0036, materials["light"])
        ticks = []
        for i in range(12):
            angle = i * math.tau / 12
            dot = (math.cos(angle), math.sin(angle))
            ticks.append([(r * dot[0], r * dot[1], .053) for r in (.131 if i % 3 else .118, .151)])
        ticks.extend([[(0, 0, .053), (-.059, .079, .053)], [(0, 0, .053), (.014, .111, .053)]])
        _line("Hour marks and dial hands", ticks, .0048, materials["dull"])


def _glass_profile(z):
    return .035 + .26 * math.sin(math.pi * (abs(z) / 1.34) ** .98) ** .78


def sandglass(materials, coordinates, scale=1.0, remaining=.38, hero=False, name="Pawned sandglass"):
    """Make a stacked brass and silver sandglass with editable sand and moving grains."""
    with _group(name, coordinates, size=scale):
        for z in (0, 1.39):
            _member("Chamfered glass bezel", (0, 0, z), (0, 0, z + .068),
                    .376, .358, materials["brass"], 36)
            _line("Silver bezel incisions", [_circle(0, 0, z + h, .357) for h in (.013, .052)],
                  .0056, materials["thread"])
        for angle in (.44, 2.54, 4.62):
            x, y = .341 * math.cos(angle), .341 * math.sin(angle)
            _member("Bezel column", (x, y, .059), (x, y, 1.45), .022, .020, materials["wood"])
            thread = [(x * factor, y * factor, .09 + 1.30 * i / 34)
                      for i in range(35) for factor in (1 + .038 * math.sin(i / 34 * math.tau * 4),)]
            _line("Incised column highlight", [thread], .0042, materials["thread"])
        paths = []
        for i in range(20 if hero else 12):
            angle = math.tau * i / (20 if hero else 12)
            line = []
            for sample in range(51):
                z = (sample / 50 - .5) * 1.29
                r = _glass_profile(z)
                line.append((r * math.cos(angle + .11 * z), r * math.sin(angle + .11 * z), .73 + z))
            paths.append(line)
        _line("Engraved bulb veins", paths, .0022 if hero else .0030, materials["dull"])
        for angle in (.08, 3.14, 3.71, 5.93):
            highlight = []
            for sample in range(61):
                z = (sample / 60 - .5) * 1.29
                r = _glass_profile(z) + .0027
                highlight.append((r * math.cos(angle), r * math.sin(angle), .73 + z))
            _line("Glass edge reflected in silver", [highlight], .0055, materials["thread"])
        bed = .115 + (1 - remaining) * .18
        _member("Amber heap", (0, 0, .095), (0.021, .012, bed), .286, .015, materials["brass"], 32)
        if remaining > .04:
            _member("Hour yet unspent", (0, 0, .80), (0, 0, .80 + remaining * .52),
                    .021, .11 + remaining * .29, materials["brass"], 32)
        rng = random.Random(31)
        bed_grains = []
        for index in range(143 if hero else 33):
            angle = rng.uniform(0, math.tau)
            radius = .274 * math.sqrt(rng.random())
            z = .097 + (bed - .087) * (1 - radius / .283)
            px, py = radius * math.cos(angle), radius * math.sin(angle)
            bed_grains.append([(px, py, z), (px + .0021, py + .003, z + rng.uniform(.004, .012))])
        _line("Flecks of amber sand", bed_grains, .0038 if hero else .0045, materials["sparks"])
        if hero:
            for i in range(7):
                z = .32 + .058 * i
                _ellipsoid(f"Falling grain {i}", (.004 * math.sin(i), -.03, z),
                           (.0046, .005, .014), materials["sparks"])


def glass_shelf(materials):
    """Arrange multiple sandglass proportions in three deep recessed shelves."""
    _box("Glass cabinet back", (0, 1.3, 2.10), (4.84, .38, 4.21), materials["wood"])
    for x in (-2.47, 2.47):
        _box("Cabinet side stile", (x, .95, 2.12), (.21, .79, 4.24), materials["wood"])
    rng = random.Random(115)
    for row in range(3):
        z = row * 1.31 + .37
        _box("Shelf deck", (0, .89, z - .06), (4.98, .90, .12), materials["wood"])
        _line("Silver shelf edge", [[(-2.57, .429, z + .002), (2.57, .429, z + .002)]],
              .007, materials["thread"])
        for column in range(-3, 4):
            scale = rng.uniform(.47, .81)
            sandglass(materials, (column * .66 + rng.uniform(-.06, .06), .83 + rng.uniform(-.13, .13), z),
                      scale, rng.uniform(.04, .66), name=f"Cabinet sandglass {row + 1}.{column + 4}")


def _hand(materials, center, reaching):
    spread = (.42, .46, .425, .34)
    _ellipsoid("Signet palm", center, (.19, .113, .057), materials["skin"])
    for i, length in enumerate(spread):
        start = (center[0] + reaching * .097, center[1] - .078 + i * .052, center[2])
        end = (start[0] + reaching * length, start[1] + (i - 1.5) * .018, start[2] - .048)
        middle = (start[0] + reaching * length * .57, (start[1] + end[1]) * .50, start[2] + .012)
        _member("Finger upper phalanx", start, middle, .034, .029, materials["skin"])
        _member("Finger lower phalanx", middle, end, .029, .022, materials["skin"])
        _ellipsoid("Fingertip", end, (.022, .023, .023), materials["skin"])
    _member("Thumb", (center[0], center[1] + .09, center[2]),
            (center[0] + reaching * .22, center[1] + .125, center[2] -.033), .045, .029, materials["skin"])


def _tailored_coat(materials, seated, child):
    z = 1.13 if seated else 1.76
    shoulder = .248 if child else .369
    cloth = materials["wood"] if child else materials["cloth"]
    _ellipsoid("Tailored upper coat", (0, .018, z), (shoulder, .190, .56), cloth)
    _member("Coat skirt", (0, .049, z - .70), (0, .035, z + .05), shoulder * .87, shoulder * .82, cloth)
    for sign in (-1, 1):
        shoulder_pos = (sign * shoulder * .8, .005, z + .19)
        elbow = (sign * .43, -.03, z - .40) if seated else (sign * .46, -.029, z - .198)
        wrist = (sign * .18, -.51, z - .46) if seated else (sign * .35, -.023, z - .56)
        _sleeve("Tailored sleeve and cuff", shoulder_pos, elbow, wrist, (.126, .095, .072), cloth)
        _ellipsoid("Hand below cuff", (wrist[0], wrist[1] - .01, wrist[2] - .068),
                   (.066, .057, .09), materials["skin"])
        if seated:
            thigh = (sign * .125, -.03, z - .51)
            knee = (sign * .18, -.48, .62)
        else:
            thigh = (sign * .16, .055, z - .60)
            knee = (sign * .17, -.03, .55)
        ankle = (sign * .18, knee[1] + .072, .11)
        _member("Thigh crease", knee, thigh, .111, .149, cloth)
        _member("Trouser leg", ankle, knee, .077, .113, cloth)
        _ellipsoid("Leather shoe", (ankle[0], ankle[1] - .076, .072), (.103, .203, .07), materials["wood"])
        lapel = [(sign * .165, -.15, z + .40), (sign * .24, -.167, z + .24),
                 (sign * .119, -.19, z + .18), (sign * .038, -.178, z - .19)]
        _line("Incised coat lapel", [lapel], .0065, materials["brass"] if child else materials["dull"])
    _member("Stand collar", (0, 0, z + .37), (0, -.005, z + .49), .130, .101, cloth)
    _ellipsoid("Portrait relief", (.006, -.026, z + .636), (.158, .162, .227), materials["skin"])
    _ellipsoid("Profile nose", (.007, -.185, z + .620), (.047, .065, .069), materials["skin"])
    hair = materials["wood"] if child else materials["cloth"]
    _ellipsoid("Hood or brushed-back hair", (0, .039, z + .757), (.169, .157, .134), hair)
    for sign in (-1, 1):
        _ellipsoid("Ear", (sign * .156, -.002, z + .626), (.033, .048, .064), materials["skin"])
        _line("Eye and brow incision", [[(sign * .036, -.184, z + .660), (sign * .090, -.182, z + .667),
                                        (sign * .115, -.171, z + .654)]], .0043, materials["dull"])
    _line("Mouth incision", [[(-.054, -.175, z + .555), (0, -.184, z + .548), (.054, -.175, z + .555)]],
          .0035, materials["dull"])
    if child:
        _ellipsoid("Loose hood rim", (0, .096, z + .618), (.198, .167, .235), hair)


def winter_traveler(materials, coordinates, angle=0, seated=False, child=False, name="Winter traveler"):
    """Build a posed illustrated figure with a heavy tailored coat."""
    with _group(name, coordinates, angle, .66 if child else 1.0):
        _tailored_coat(materials, seated, child)


def second_chair(materials, coordinates, angle=0, scale=1.0, name="Second chair"):
    """Shape a high-back bentwood chair for a recurring visual motif."""
    with _group(name, coordinates, angle, scale):
        _box("Hemmed cane seat", (0, 0, .61), (.66, .69, .092), materials["wood"], .071)
        for sign in (-1, 1):
            _line("Chair bentwood rear rail", [[(sign * .38, .33, .015), (sign * .27, .245, .61),
                                               (sign * .28, .29, 1.19), (sign * .255, .34, 1.39)]],
                  .031, materials["wood"])
            _line("Chair front stile", [[(sign * .34, -.31, .012), (sign * .243, -.246, .61)]],
                  .029, materials["wood"])
            _line("Thin incised chair contours", [[(sign * .37, .30, .025), (sign * .263, .219, .61),
                                                 (sign * .273, .263, 1.17), (sign * .248, .31, 1.38)]],
                  .0046, materials["thread"])
        _line("Bent crest rail", [[(-.26, .34, 1.37), (-.16, .353, 1.43), (0, .36, 1.477),
                                   (.16, .353, 1.43), (.26, .34, 1.37)]], .031, materials["metal"])
        for x in (-.14, 0, .14):
            _line("Crest spindle", [[(x, .246, .67), (x * .76, .29, 1.07), (x, .348, 1.405)]],
                  .015, materials["wood"])
        hatch = [[(-.225, .026 * index, .657), (.225, .026 * index + .035, .657)] for index in range(-9, 9)]
        _line("Chair seat weave", hatch, .0035, materials["brass"])


def air_stipple(materials, limits, seed=314, count=245):
    """Scatter near- and far-volume highlights as irregular silver flecks."""
    rng = random.Random(seed)
    paths = []
    for _ in range(count):
        x, y, z = [rng.uniform(*bounds) for bounds in limits]
        size = rng.uniform(.001, .019) ** 1.28
        paths.append([(x, y, z), (x + size * .54, y, z + size)])
    _line("Suspended silver-point flecks", paths, .0038, materials["dull"])


def raking_light(framing):
    """Aim a cold key down the incisions and add a little late amber fill."""
    scene = bpy.context.scene
    scene.world = bpy.data.worlds.new("Ink and air")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes.get("Background").inputs[0].default_value = (.07, .095, .13, 1)
    scene.world.node_tree.nodes.get("Background").inputs[1].default_value = .24
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    values = (
        ("Silver raking key", framing.light, framing.aim, (1.0, .93, .82) if framing.warm else (.93, .96, 1.0), 390, 1.28),
        ("Scratched front fill", (-2.72, -4.31, 4.26), framing.aim, (.94, .965, 1.0), 212, 2.2),
        ("Door aperture wash", (.2, 1.83, 3.73), (.0, -.45, .35), (1, .72, .47) if framing.warm else (.87, .93, 1), 257, 1.55),
    )
    for name, position, target, color, power, size in values:
        data = bpy.data.lights.new(name, "AREA")
        data.energy, data.size, data.shape = power, size, "DISK"
        data.color = color
        obj = bpy.data.objects.new(name, data)
        bpy.context.collection.objects.link(obj)
        obj.location = position
        obj.rotation_euler = (Vector(target) - Vector(position)).to_track_quat("-Z", "Y").to_euler()


def _camera(framing):
    data = bpy.data.cameras.new("Vertical silver-point camera")
    data.type, data.sensor_fit, data.ortho_scale = "ORTHO", "VERTICAL", framing.height
    camera = bpy.data.objects.new("Vertical silver-point camera", data)
    bpy.context.collection.objects.link(camera)
    camera.location = framing.eye
    look = Vector(framing.aim) - Vector(framing.eye)
    camera.rotation_euler = look.to_track_quat("-Z", "Y").to_euler()
    camera["review_focus_distance"] = look.length
    bpy.context.scene.camera = camera


def build_shot(shot):
    materials = _palette()
    frame = FRAMING[shot]
    _camera(frame)
    raking_light(frame)
    at_market = shot in {"the_market_opens", "first_hour", "hours_on_the_shelf", "tomorrow_runs_out"}
    vaulted_lane(materials, 2.75 if at_market else 2.08, .47 if shot == "the_child_in_the_doorway" else 0,
                 lit=shot not in {"hours_on_the_shelf", "first_hour", "tomorrow_runs_out"})
    if shot == "the_market_opens":
        pawn_counter(materials)
        winter_traveler(materials, (-.61, .27, 0), -.16, name="Pawn keeper")
        winter_traveler(materials, (.90, -1.76, 0), -2.59, name="Man borrowing tomorrow")
        sandglass(materials, (.28, -.80, 1.206), .70, name="The hour offered")
        hour_token(materials, (.54, -1.04, 1.206), size=.72)
    elif shot == "first_hour":
        pawn_counter(materials)
        for x, y, size in ((-.79, -.62, .78), (-.53, -.98, .65), (-.98, -.93, .48)):
            hour_token(materials, (x, y, 1.206), size=size)
        with _group("Sliding hand", (.70, -.875, 1.37)):
            _member("Forearm coming out of the dark", (.01, .009, -.006), (1.40, .71, .38),
                    .128, .259, materials["cloth"])
            _member("Worn cuff", (.035, .002, .002), (.18, .08, .062), .123, .132, materials["wood"])
            _hand(materials, (-.114, -.010, -.009), -1)
        hour_token(materials, (.27, -1.031, 1.207), "Sliding hour", 1.0)
    elif shot == "hours_on_the_shelf":
        glass_shelf(materials)
        pawn_counter(materials, x=-1.2, y=-1.74)
        sandglass(materials, (-.37, -1.68, 1.208), .79, .11, name="Last opened glass")
    elif shot == "the_child_in_the_doorway":
        winter_traveler(materials, (.448, 1.23, .22), -.09, child=True, name="Waiting daughter")
        winter_traveler(materials, (-1.22, -2.4, 0), -2.72, name="Father passing in foreground")
    elif shot == "tomorrow_runs_out":
        pawn_counter(materials)
        sandglass(materials, (.025, -.77, 1.21), 1.06, .025, hero=True, name="Tomorrow has run out")
        hour_token(materials, (-.49, -1.03, 1.207), size=.56)
    elif shot == "a_chair_today":
        winter_traveler(materials, (-.46, .28, 0), -.82, name="Father setting the chair")
        winter_traveler(materials, (.87, 1.19, .12), .32, child=True, name="Daughter in warm light")
        second_chair(materials, (.36, -.16, 0), -.36, name="Chair sliding into the light")
        second_chair(materials, (-.91, .52, 0), -.82)
    else:
        second_chair(materials, (-.49, .20, 0), .59, name="Father's chair")
        second_chair(materials, (.59, .26, 0), -.62, .76, "Daughter's chair")
        winter_traveler(materials, (-.49, .20, 0), .59, seated=True, name="Father with his daughter")
        winter_traveler(materials, (.59, .26, 0), -.62, seated=True, child=True, name="Daughter with her father")
    air_stipple(materials, ((-2.3, 2.3), (-1.07, .90), (.2, 4.12)), seed=172 + list(SHOTS).index(shot))


def animate_shot(scene, shot, phase):
    """Sample the practical movements on the counter and by the doorway."""
    eased = phase * phase * (3 - 2 * phase)
    if shot == "first_hour":
        for name in ("Sliding hand", "Sliding hour"):
            obj = scene.objects[name]
            obj.location.x = obj["origin_x"] + .39 * (.52 - eased)
        scene.objects["Sliding hour"].rotation_euler.z = .22 * eased
    elif shot == "tomorrow_runs_out":
        glass = scene.objects["Tomorrow has run out"]
        turn = max(0.0, (phase - .63) / .37)
        turn = turn * turn * (3 - 2 * turn)
        glass.rotation_euler.y = -1.43 * turn
        glass.location.x = glass["origin_x"] + .50 * turn
        glass.location.z = glass["origin_z"] + .32 * turn
        for i in range(7):
            grain = scene.objects[f"Falling grain {i}"]
            fall = (.97 * phase + .149 * i) % 1
            grain.location.z = .688 - .379 * fall ** 1.55
            grain.scale.x = .0037 * (1 - .52 * max(0.0, (fall - .85) / .15))
            grain.hide_render = phase >= .63
    elif shot == "a_chair_today":
        chair = scene.objects["Chair sliding into the light"]
        chair.location.x = chair["origin_x"] + .44 * (eased - .50)
        chair.location.y = chair["origin_y"] + .15 * (eased - .50)
        chair.rotation_euler.z = chair["origin_angle"] + .18 * (.48 - eased)


ASSET_FACTORIES = {
    "blind_arch": lambda: blind_arch(_palette(), 0, 0),
    "pawn_counter": lambda: pawn_counter(_palette(), y=0),
    "hour_token": lambda: hour_token(_palette(), (0, 0, 0)),
    "sandglass": lambda: sandglass(_palette(), (0, 0, 0), hero=True),
    "glass_shelf": lambda: glass_shelf(_palette()),
    "winter_traveler": lambda: winter_traveler(_palette(), (0, 0, 0)),
    "waiting_child": lambda: winter_traveler(_palette(), (0, 0, 0), child=True, name="Waiting child"),
    "second_chair": lambda: second_chair(_palette(), (0, 0, 0)),
}
