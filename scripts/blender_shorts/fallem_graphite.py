"""Sculptural graphite city assets and plates for The City That Measured Every Footstep."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from functools import partial

import bpy
from mathutils import Vector


ASSETS = {
    "stair_flight": "Modular concrete risers with a two-rail brass measurement lane",
    "pressure_tread": "Inset brass plate with slip grooves and rivets",
    "masonry_arch": "Segmented wedge arch with pilasters and chamfered weathered edges",
    "counting_tower": "Stone housing, tick marks, fasteners, and a moving counter hand",
    "rain_rail": "Rain-worn iron handrail with enamel drip lines",
    "walker": "Articulated graphite traveler in a wrapped coat",
    "child": "Small sculpted figure with separate arm and scarf elements",
    "sculpted_hand": "Five-finger hand with coat cuff and visible joints",
    "cloth_kite": "Four cloth panels, raised cross spars, ribbon tail, and moving rig",
}


@dataclass(frozen=True)
class Plate:
    eye: tuple[float, float, float]
    aim: tuple[float, float, float]
    lens: float
    stop: float


SHOTS = {
    "city_of_steps": Plate((3.4, -11.5, 5.1), (.05, 4.8, 4.4), 49, 5.6),
    "brass_tread": Plate((1.83, -2.7, 1.29), (-.18, .02, .33), 72, 2.5),
    "counting_tower": Plate((2.3, -8, 3.26), (.05, .9, 4.1), 55, 4.5),
    "caught_kite": Plate((2.95, -7.2, 2.3), (-.1, .78, 3.24), 53, 4.0),
    "child_with_string": Plate((-1.98, -2.04, .48), (.55, -.08, .87), 81, 2.8),
    "outstretched_hand": Plate((2.8, -5.6, 3.9), (.40, .8, 2.64), 57, 3.2),
    "over_the_line": Plate((2.88, -3.75, 1.1), (.12, .05, .38), 69, 2.4),
    "open_rain": Plate((5.4, -11.8, 4.95), (.1, 3.2, 3.14), 53, 5.6),
}


def _rgba(hex_code):
    def linear(index):
        value = int(hex_code[index:index + 2], 16) / 255
        return value / 12.92 if value < .04045 else ((value + .055) / 1.055) ** 2.4

    return linear(0), linear(2), linear(4), 1.0


def graphite_material(finish):
    name = f"Graphite | {finish}"
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing
    palette = {
        "stone": ("222A2C", "687279", .40, .06),
        "wet": ("141A1C", "535D61", .25, .15),
        "edge": ("2E3336", "7D8284", .29, .26),
        "iron": ("10171B", "465257", .28, .45),
        "luminous": ("405158", "8D9FA3", .36, .20),
        "brass": ("2B2620", "74614A", .33, .68),
        "oxide": ("191C17", "566255", .42, .58),
        "coat": ("0E1318", "3B4145", .53, .09),
        "cloth": ("252829", "777B73", .66, .0),
        "skin": ("3A3C3B", "8E9692", .61, .0),
        "hair": ("151C21", "4E4D4C", .52, .03),
        "kite": ("2D0A0E", "8E3126", .54, .02),
        "kite_light": ("48151B", "B7432E", .51, .03),
        "thread": ("384141", "9B9E90", .52, .07),
        "rain": ("425053", "788E8D", .20, .35),
    }
    dark, light, roughness, metalness = palette[finish]
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    material.diffuse_color = _rgba(light)
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    shader = nodes.get("Principled BSDF")
    position = nodes.new("ShaderNodeNewGeometry").outputs["Position"]

    mottles = nodes.new("ShaderNodeTexNoise")
    mottles.inputs["Scale"].default_value = 3.8
    mottles.inputs["Detail"].default_value = 4
    mottles.inputs["Roughness"].default_value = .76
    links.new(position, mottles.inputs["Vector"])
    pencil = nodes.new("ShaderNodeVectorMath")
    pencil.operation = "MULTIPLY"
    pencil.inputs[1].default_value = (35, 7.0, 89)
    links.new(position, pencil.inputs[0])
    grain = nodes.new("ShaderNodeTexNoise")
    grain.inputs["Scale"].default_value = 1.0
    grain.inputs["Detail"].default_value = 2.5
    links.new(pencil.outputs["Vector"], grain.inputs["Vector"])

    tone = nodes.new("ShaderNodeMixRGB")
    tone.blend_type = "MULTIPLY"
    tone.inputs[0].default_value = .45
    links.new(mottles.outputs["Fac"], tone.inputs[1])
    links.new(grain.outputs["Fac"], tone.inputs[2])
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = .16
    ramp.color_ramp.elements[0].color = _rgba(dark)
    ramp.color_ramp.elements[1].position = .64
    ramp.color_ramp.elements[1].color = _rgba(light)
    links.new(tone.outputs[0], ramp.inputs[0])
    links.new(ramp.outputs[0], shader.inputs["Base Color"])
    links.new(ramp.outputs[0], shader.inputs["Emission Color"])
    shader.inputs["Emission Strength"].default_value = .21 if finish == "rain" else .08
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metalness
    shader.inputs["Coat Weight"].default_value = {
        "wet": .43, "stone": .21, "iron": .26, "brass": .20,
    }.get(finish, .04)
    shader.inputs["Coat Roughness"].default_value = .23
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = .27
    bump.inputs["Distance"].default_value = .047 if finish in ("stone", "wet") else .016
    links.new(tone.outputs[0], bump.inputs["Height"])
    links.new(bump.outputs[0], shader.inputs["Normal"])
    return material


def _put(obj, finish, parent=None):
    obj.data.materials.append(graphite_material(finish))
    obj.parent = parent
    return obj


def _empty(name, point=(0, 0, 0), parent=None):
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    obj.parent = parent
    obj.location = point
    return obj


def _mesh(name, vertices, faces, finish, bevel=0, parent=None):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    if bevel:
        modifier = obj.modifiers.new("Rounded and rubbed edges", "BEVEL")
        modifier.segments = 3
        modifier.width = bevel
        normal = obj.modifiers.new("Weighted cast normals", "WEIGHTED_NORMAL")
        normal.keep_sharp = True
    return _put(obj, finish, parent)


def _block(name, point, size, finish="stone", bevel=.045, parent=None):
    x, y, z = (dimension / 2 for dimension in size)
    vertices = [(-x, -y, -z), (x, -y, -z), (x, y, -z), (-x, y, -z),
                (-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)]
    faces = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4),
             (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    obj = _mesh(name, vertices, faces, finish, bevel, parent)
    obj.location = point
    return obj


def _ellipse(name, point, scale, finish, parent=None):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=18, ring_count=12, location=point)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return _put(obj, finish, parent)


def _spindle(name, point, rings, finish, parent=None, count=16):
    vertices = [(dx + rx * math.cos(2 * math.pi * i / count),
                 dy + ry * math.sin(2 * math.pi * i / count), z)
                for z, rx, ry, dx, dy in rings for i in range(count)]
    faces = [tuple(reversed(range(count)))]
    for k in range(len(rings) - 1):
        for i in range(count):
            base, nxt = k * count, (k + 1) * count
            j = (i + 1) % count
            faces.append((base + i, base + j, nxt + j, nxt + i))
    faces.append(tuple(range(len(vertices) - count, len(vertices))))
    obj = _mesh(name, vertices, faces, finish, parent=parent)
    obj.location = point
    for polygon in obj.data.polygons:
        polygon.use_smooth = len(polygon.vertices) == 4
    return obj


def _rod(name, a, b, radius, finish, parent=None, radius_top=None, sides=12):
    a, b = Vector(a), Vector(b)
    length = (b - a).length
    obj = _spindle(name, a,
                   [(0, radius, radius, 0, 0),
                    (length, radius_top or radius, radius_top or radius, 0, 0)],
                   finish, parent, count=sides)
    obj.rotation_euler = (b - a).to_track_quat("Z", "Y").to_euler()
    return obj


def _cord(name, paths, radius, finish, parent=None):
    data = bpy.data.curves.new(name, "CURVE")
    data.dimensions = "3D"
    data.resolution_u = 1
    data.bevel_depth = radius
    data.bevel_resolution = 1
    for path in paths:
        spline = data.splines.new("POLY")
        spline.points.add(len(path) - 1)
        for point, xyz in zip(spline.points, path):
            point.co = (*xyz, 1)
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    return _put(obj, finish, parent)


def paving(origin, width, depth, step=1.25, seed=35):
    x, y, z = origin
    rng = random.Random(seed)
    _block("Rain soaked subfloor", (x, y, z - .19), (width, depth, .30), "wet")
    columns, rows = round(width / step), round(depth / step)
    w, d = width / columns, depth / rows
    for row in range(rows):
        for col in range(columns):
            _block("Beveled paving slab", (x + (col + .5 - columns / 2) * w,
                    y + (row + .5 - rows / 2) * d, z - .09 + rng.uniform(-.014, .006)),
                   (w - .025, d - .022, .16), rng.choice(("wet", "wet", "stone")), .024)


def pressure_tread(point, width=.94, depth=.56, parent=None):
    plate = _empty("Pressure tread", point, parent)
    _block("Recess", (0, 0, 0), (width * 1.07, depth * 1.13, .057), "iron", .013, plate)
    _block("Brass pressure plate", (0, 0, .035), (width, depth, .047), "brass", .013, plate)
    for groove in range(-3, 4):
        _block("Tread slip groove", (0, groove * depth * .113, .060),
               (width * .66, .013, .008), "oxide", .003, plate)
    for side in (-1, 1):
        for end in (-1, 1):
            _rod("Flush tread rivet", (side * width * .425, end * depth * .39, .058),
                 (side * width * .425, end * depth * .39, .068), .031, "edge", plate)
    return plate


def stair_flight(origin, steps=9, width=5.9, rise=.33, run=.78, measured=True):
    x, y, z = origin
    for index in range(steps):
        height = (index + 1) * rise
        tread_y = y + index * run
        top = z + height
        _block("Chiseled riser", (x, tread_y, z + height / 2), (width, run + .026, height), "stone")
        _block("Wet stair nosing", (x, tread_y - run * .405, top - .019),
               (width + .055, run * .22, .072), "wet", .024)
        if measured:
            pressure_tread((x, tread_y + .024, top))
            for side in (-1, 1):
                _block("Brass alignment stripe", (x + side * .77, tread_y, top + .002),
                       (.043, run - .033, .028), "brass", .009)
    return z + steps * rise


def masonry_arch(point, span=3.25, spring=2.0, depth=1.3):
    x, y, z = point
    radius = span / 2
    outer = radius + .43
    for side in (-1, 1):
        pier = x + side * (radius + .23)
        _block("Arch limestone plinth", (pier, y, z + .15), (.75, depth + .28, .30), "wet")
        for index in range(round(spring / .33)):
            h = spring / round(spring / .33)
            _block("Arch pilaster course", (pier, y, z + (index + .5) * h),
                   (.53, depth, h - .011), "stone", .025)
        _block("Arch cornice", (pier, y, z + spring), (.69, depth + .17, .13), "wet", .028)
    for i in range(13):
        start = math.pi * i / 13 + .004
        end = math.pi * (i + 1) / 13 - .004
        vertices = [(x + r * math.cos(angle), y + offset, z + spring + r * math.sin(angle))
                    for offset in (-depth / 2, depth / 2)
                    for r, angle in ((radius, start), (outer, start), (outer, end), (radius, end))]
        _mesh("Cut arch voussoir", vertices,
              [(0, 1, 2, 3), (7, 6, 5, 4), (4, 5, 1, 0),
               (5, 6, 2, 1), (6, 7, 3, 2), (7, 4, 0, 3)],
              "edge" if i == 6 else "stone", .026)


def rain_rail(x, start_y, finish_y, start_z, finish_z, posts=5):
    start = (x, start_y, start_z)
    finish = (x, finish_y, finish_z)
    _rod("Wet guardrail", start, finish, .065, "iron")
    _rod("Lower drip rail", (x, start_y, start_z - .26),
         (x, finish_y, finish_z - .26), .031, "iron")
    for index in range(posts):
        t = index / (posts - 1)
        y = start_y + (finish_y - start_y) * t
        z = start_z + (finish_z - start_z) * t
        _rod("Iron baluster", (x, y, z - .86), (x, y, z), .046, "iron")
        _ellipse("Baluster rivet", (x, y, z - .21), (.064, .064, .063), "brass")


def counting_tower(point, scale=1.0):
    x, y, z = point
    rig = _empty("Counter tower", point)
    rig.scale = (scale,) * 3
    _block("Counting tower column", (0, .53, -1.45), (2.02, 1.55, 3.58), "wet", .10, rig)
    _block("Counter housing", (0, .25, 0), (2.68, 1.13, 2.63), "stone", .14, rig)
    _block("Counter gable", (0, .25, 1.22), (2.92, 1.44, .28), "wet", .07, rig)
    for radius, y0, y1, finish in (
        (1.04, -.36, -.24, "brass"), (.94, -.388, -.35, "iron"),
        (.87, -.402, -.387, "wet"),
    ):
        _rod("Machined dial rim", (0, y0, 0), (0, y1, 0), radius, finish, rig, sides=64)
    for index in range(28):
        angle = 2 * math.pi * index / 28
        tick = _block("Dial graduation", (.75 * math.sin(angle), -.415, .75 * math.cos(angle)),
                      (.027, .024, .139 if index % 7 == 0 else .065), "brass", .007, rig)
        tick.rotation_euler.y = angle
    needle = _empty("Animated meter hand", (0, -.449, 0), rig)
    needle.rotation_euler.y = -.95
    _mesh("Tapered brass pointer", [(0, 0, .69), (.044, 0, -.19),
           (-.044, 0, -.19), (0, -.034, 0)], [(0, 1, 3), (0, 3, 2), (1, 2, 3)],
          "brass", parent=needle)
    _rod("Pointer axle", (0, -.472, 0), (0, -.425, 0), .085, "oxide", rig)
    for side in (-1, 1):
        for sign in (-1, 1):
            _rod("Housing pin", (.975 * side, -.339, .91 * sign),
                 (.975 * side, -.302, .91 * sign), .06, "iron", rig)
    return rig


def laced_boot(name, point, parent=None):
    boot = _empty(name, point, parent)
    _spindle("Worn rubber welt", (0, -.08, 0),
             [(.018, .127, .230, 0, 0), (.032, .139, .245, 0, 0),
              (.079, .142, .253, 0, 0), (.103, .139, .243, 0, 0),
              (.116, .128, .228, 0, 0)], "iron", boot, count=24)
    _ellipse("Heavy leather toe", (0, -.135, .149), (.129, .200, .107), "coat", boot)
    _spindle("Leather ankle upper", (0, .022, 0),
             [(.10, .109, .135, 0, 0), (.21, .125, .122, 0, 0),
              (.36, .105, .112, 0, 0), (.48, .109, .113, 0, 0)],
             "coat", boot)
    for index in range(4):
        z = .22 + .042 * index
        _cord("Crossed woven laces",
              [[(-.071, -.112, z), (0, -.126, z + .008), (.071, -.108, z + .023)],
               [(.071, -.109, z), (0, -.129, z + .009), (-.071, -.11, z + .021)]],
              .008, "cloth", boot)
    return boot


def sculpted_hand(name, wrist, reach, scale=1, parent=None):
    hand = _empty(name, wrist, parent)
    hand.scale = (scale,) * 3
    hand.rotation_euler = Vector(reach).to_track_quat("Z", "Y").to_euler()
    _ellipse("Palm", (0, .003, .105), (.091, .044, .115), "skin", hand)
    for x, length in ((-.065, .093), (-.025, .135), (.018, .145), (.058, .107)):
        _rod("Finger root", (x * .91, .007, .162), (x, -.005, .20 + length * .42),
             .022, "skin", hand, radius_top=.017)
        _ellipse("Finger pad", (x * 1.12, -.019, .19 + length * .55),
                 (.017, .017, length * .44), "skin", hand)
    _rod("Thumb", (-.059, .005, .084), (-.123, -.024, .132), .026, "skin", hand, radius_top=.022)
    return hand


def _figure(name, point, scale, facing, reaching, smaller=False, gripping=False):
    figure = _empty(name, point)
    figure.scale = (scale,) * 3
    figure.rotation_euler.z = facing
    for side, y in ((-1, .07), (1, -.18)):
        laced_boot("Walking boot", (.152 * side, y, 0), figure)
        _rod("Trouser leg", (.142 * side, y, .27), (.139 * side, .024, .94),
             .104, "cloth", figure, radius_top=.12)
    _spindle("Heavy carved coat", (0, 0, 0),
             [(.72, .305, .202, 0, 0), (.88, .283, .194, -.018, .024),
              (1.04, .245, .175, 0, .023), (1.29, .258, .157, 0, .008),
              (1.46, .294, .167, 0, .014), (1.56, .218, .137, 0, .012),
              (1.62, .126, .109, 0, .024)],
             "cloth" if smaller else "coat", figure, count=20)
    for side in (-1, 1):
        _cord("Hem embroidery", [[(.23 * side, -.112, .785), (.20 * side, -.137, .98),
                                   (.18 * side, -.14, 1.13), (.18 * side, -.14, 1.39)]],
              .010, "edge", figure)
    _ellipse("Neck of carved model", (0, .006, 1.623), (.092, .074, .103), "skin", figure)
    _ellipse("Tucked scarf", (0, .004, 1.579), (.163, .126, .080), "cloth", figure)
    _ellipse("Weighted cloth fold", (.13, -.108, 1.40), (.081, .039, .205), "cloth", figure)
    head_z = 1.635 if gripping else 0
    head = figure
    if gripping:
        head = _empty("Child looking up into the rain", (0, 0, head_z), figure)
        head.rotation_euler.x = -.39
        head.rotation_euler.z = -.17
    _ellipse("Sculpted graphite face", (0, -.006, 1.78 - head_z), (.128, .122, .181), "skin", head)
    _ellipse("Hair silhouette", (0, .029, 1.87 - head_z), (.137, .122, .109), "hair", head)
    _ellipse("Nose and brow", (0, -.11, 1.766 - head_z), (.043, .054, .054), "skin", head)
    for side in (-1, 1):
        _ellipse("Carved cheek", (.064 * side, -.09, 1.746 - head_z), (.054, .044, .052), "skin", head)
        _ellipse("Closed rain shadow around eyes", (.053 * side, -.117, 1.797 - head_z),
                 (.035, .012, .014), "iron", head)
        shoulder = Vector((side * .237, .012, 1.456))
        elbow = Vector((side * .305, -.045, 1.179))
        cuff = Vector((side * .322, -.071, .954))
        if side == 1 and reaching:
            elbow = Vector((.425, -.19, 1.46))
            cuff = Vector((.573, -.382, 1.61))
        if side == -1 and gripping:
            elbow = Vector((-.095, -.297, 1.28))
            cuff = Vector((.324, -.332, 1.45))
        _rod("Upper coat sleeve", shoulder, elbow, .101, "cloth" if smaller else "coat", figure,
             radius_top=.089)
        _ellipse("Rounded sleeve elbow", elbow, (.091, .091, .091), "coat", figure)
        _rod("Coat forearm", elbow, cuff, .084, "cloth" if smaller else "coat", figure,
             radius_top=.065)
        name = f"{figure.name} / raised hand" if side == 1 and reaching else "Carved figure hand"
        if side == -1 and gripping:
            name = f"{figure.name} / lower grip"
        sculpted_hand(name, cuff, cuff - elbow, .50, figure)
    return figure


def walker(point, facing=0, scale=1.0, reaching=False):
    return _figure("Graphite traveler", point, scale, facing, reaching)


def child(point, facing=0, scale=.69, reaching=False, gripping=False):
    return _figure("Child with rain scarf", point, scale, facing, reaching, smaller=True, gripping=gripping)


def _string_grip(figure, name="raised hand"):
    hand = bpy.data.objects.get(f"{figure.name} / {name}")
    bpy.context.view_layer.update()
    return hand.matrix_world @ Vector((0, -.006, .255))


def cloth_kite(point, scale=1.0, angle=.16):
    kite = _empty("Animated cloth kite", point)
    kite.scale = (scale,) * 3
    kite.rotation_euler.y = angle
    top, right, bottom, left = (0, 0, .65), (.46, 0, .16), (0, 0, -.69), (-.46, 0, .16)
    center = (0, -.084, .125)
    for index, (a, b) in enumerate(((top, right), (right, bottom), (bottom, left), (left, top))):
        cloth = _mesh("Convex cotton sail", [center, a, b], [(0, 1, 2)],
                      "kite_light" if index in (0, 2) else "kite", parent=kite)
        thick = cloth.modifiers.new("Cloth thickness", "SOLIDIFY")
        thick.thickness = .008
    _cord("Raised kite seams", [[top, center, bottom], [left, center, right], [top, right, bottom, left, top]],
          .012, "thread", kite)
    path = [(math.sin(i / 6) * .21, math.sin(i / 8) * .17, -.69 - i * .046) for i in range(31)]
    _cord("Curved kite tail", [path], .010, "thread", kite)
    for index in (6, 12, 18, 24, 29):
        x, y, z = path[index]
        _mesh("Tied ribbon", [(x, y, z), (x - .115, y, z + .04), (x - .12, y - .037, z - .051),
               (x + .093, y - .05, z - .021), (x + .101, y + .016, z + .058)],
              [(0, 1, 2), (0, 3, 4)], "kite", parent=kite)
    return kite


def _string_shape(a, b, slack):
    a, b = Vector(a), Vector(b)
    path = []
    for index in range(25):
        progress = index / 24
        point = a.lerp(b, progress)
        point.z -= slack * math.sin(math.pi * progress)
        path.append(point)
    return path


def kite_string(a, b, slack=.22):
    cord = _cord("Fine drifting kite string", [_string_shape(a, b, slack)], .010, "thread")
    cord["held_end"] = tuple(b)
    cord["sag"] = slack
    return cord


def rain_pass(width, near_y, far_y, ceiling, seed, count=495, floor=0):
    rng = random.Random(seed)
    streaks = []
    for _ in range(count):
        x, y = rng.uniform(-width / 2, width / 2), rng.uniform(near_y, far_y)
        z, length = rng.uniform(floor, ceiling + 2.7), rng.uniform(.085, .31)
        streaks.append([(x, y, z), (x - length * .115, y + .03, z - length)])
    return _cord("Animated slanting rain", streaks, .0039, "rain")


ASSET_FACTORIES = {
    "stair_flight": partial(stair_flight, (0, 0, 0), steps=5),
    "pressure_tread": partial(pressure_tread, (0, 0, 0)),
    "masonry_arch": partial(masonry_arch, (0, 0, 0)),
    "counting_tower": partial(counting_tower, (0, 0, 3.23)),
    "rain_rail": partial(rain_rail, 0, -2, 2, .86, .86),
    "walker": partial(walker, (0, 0, 0)),
    "child": partial(child, (0, 0, 0)),
    "sculpted_hand": partial(sculpted_hand, "Sculpted graphite hand", (0, 0, 0), (0, 0, 1)),
    "cloth_kite": partial(cloth_kite, (0, 0, 0)),
}


def _area(name, at, aim, color, power, size):
    lamp = bpy.data.lights.new(name, "AREA")
    lamp.shape = "DISK"
    lamp.color = color
    lamp.energy, lamp.size = power, size
    obj = bpy.data.objects.new(name, lamp)
    bpy.context.collection.objects.link(obj)
    obj.location = at
    obj.rotation_euler = (Vector(aim) - Vector(at)).to_track_quat("-Z", "Y").to_euler()


def _atmosphere():
    world = bpy.data.worlds.new("Graphite overcast")
    bpy.context.scene.world = world
    world.use_nodes = True
    nodes, links = world.node_tree.nodes, world.node_tree.links
    background = nodes.get("Background")
    direction = nodes.new("ShaderNodeTexCoord").outputs["Normal"]
    altitude = nodes.new("ShaderNodeSeparateXYZ")
    links.new(direction, altitude.inputs[0])
    mist = nodes.new("ShaderNodeTexNoise")
    mist.inputs["Scale"].default_value = 3.7
    mist.inputs["Detail"].default_value = 3.1
    mist.inputs["Roughness"].default_value = .66
    links.new(direction, mist.inputs["Vector"])
    strata = nodes.new("ShaderNodeMath")
    strata.operation = "MULTIPLY_ADD"
    links.new(mist.outputs["Fac"], strata.inputs[0])
    strata.inputs[1].default_value = .26
    links.new(altitude.outputs["Z"], strata.inputs[2])
    altitude_range = nodes.new("ShaderNodeMapRange")
    links.new(strata.outputs[0], altitude_range.inputs["Value"])
    altitude_range.inputs["From Min"].default_value = -.28
    altitude_range.inputs["From Max"].default_value = .50
    sky = nodes.new("ShaderNodeValToRGB")
    sky.color_ramp.elements[0].color = _rgba("7B9194")
    sky.color_ramp.elements[1].color = _rgba("26343A")
    links.new(altitude_range.outputs[0], sky.inputs[0])
    links.new(sky.outputs[0], background.inputs["Color"])
    background.inputs["Strength"].default_value = 1.10
    scene = bpy.context.scene
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = .37


def _camera(plate):
    scene = bpy.context.scene
    data = bpy.data.cameras.new("Graphite portrait lens")
    camera = bpy.data.objects.new("Graphite portrait lens", data)
    bpy.context.collection.objects.link(camera)
    camera.location = plate.eye
    aim = Vector(plate.aim)
    camera.rotation_euler = (aim - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera["review_focus_distance"] = (aim - camera.location).length
    data.sensor_fit = "VERTICAL"
    data.sensor_height = 36
    data.lens = plate.lens
    data.clip_end = 160
    data.dof.use_dof = True
    data.dof.focus_distance = camera["review_focus_distance"]
    data.dof.aperture_fstop = plate.stop
    data.dof.aperture_blades = 8
    scene.camera = camera


def _city_shell(roofline=False):
    rng = random.Random(729)
    for side in (-1, 1):
        for index, y in enumerate((1.6, 5.5, 9.85, 15.0, 21.5, 29.5)):
            x = side * (4.25 + (.35 if index > 2 else 0))
            z = 1.20 + index * .34
            height = 3.1 + index * .81 + rng.uniform(-.55, .29)
            if roofline:
                x += side * 3.5
                height *= .57
            _block("Graphite city tower", (x, y, z + .23), (2.0, 2.65, height), "stone", .10)
            _block("Rain-worn stone ledge", (x, y, z + .24 + height / 2), (2.23, 2.91, .23), "wet")
            for level in range(3):
                for sill in (-.48, .48):
                    _block("Deep narrow city window", (x + sill, y - 1.329, z + .2 * level),
                           (.18, .042, .52), "iron", .024)
            if index % 2 == 0:
                _block("Roof lantern cap", (x, y, z + height / 2 + .38), (.78, 1.2, .58), "edge")
    for i in range(9):
        x, y = -10.5 + 2.6 * i, 35 + rng.uniform(-2, 5)
        h = rng.uniform(2.3, 7)
        _block("Distant roof silhouette", (x, y, h / 2 - .62), (2.0, 3.9, h), "luminous", .10)


def _lighting(shot):
    if shot in ("brass_tread", "over_the_line"):
        _area("Raked engraving highlight", (-2, .72, 3), (0, 0, .21), (.72, .86, 1), 350, 2.9)
        _area("Dim soft key", (3, -4, 3.5), (0, 0, .25), (1, .9, .77), 140, 3)
        return
    _area("Gray daylight over the district", (2, 14, 12), (0, 0, 2.7), (.82, .91, 1), 6250, 9)
    _area("Long soft reflection", (-4, 2, 7), (2, 2, 2.1), (.85, .92, 1), 1800, 6.5)
    _area("Barely warm reflected front fill", (4, -6, 5), (0, 3.8, 3.1), (1, .92, .81), 780, 6)


def _wide_city():
    paving((0, -3.4, -.13), 11, 8.5)
    top = stair_flight((0, .21, -.09), steps=12)
    _block("Landing behind stair flight", (0, 15.3, top - .51), (7.5, 12.5, 1.02), "wet")
    stair_flight((0, 13.3, top - .02), steps=11, width=4.1, rise=.28, run=.66)
    rain_rail(-2.64, .0, 8.51, 1.15, 4.77, posts=12)
    rain_rail(2.64, .0, 8.51, 1.15, 4.77, posts=12)
    _city_shell()
    masonry_arch((0, 8.9, top), span=3.37, spring=1.45)
    masonry_arch((0, 17.5, 5.0), span=2.1, spring=1.53)
    walker((-.73, 1.88, .89), facing=math.pi, scale=1.03)
    child((1.37, 6.13, 2.57), facing=math.pi * .92)
    rain_pass(10, -8, 24, 10, 41, count=550)


def _boot_set(stepping_off=False):
    paving((0, .7, -.12), 7.5, 8.5, step=.85)
    for y in (-1.35, -.53, .29, 1.11, 1.93, 2.75, 3.57):
        pressure_tread((-.41, y, -.008), width=.85, depth=.65)
        for x in (-1.0, .19):
            _block("Guide line beside the tread", (x, y, -.005), (.064, .81, .021), "brass", .006)
    x = .39 if stepping_off else -.31
    boot = laced_boot("Animated traveler boot", (x, .01, .033))
    boot.rotation_euler.z = -.51 if stepping_off else .09
    _spindle("Bunched trouser fabric", (0, 0, 0),
             [(.30, .075, .080, 0, 0), (.42, .096, .098, -.004, .005),
              (.48, .112, .111, -.012, .018),
              (.56, .133, .131, -.07, .033), (.72, .158, .136, -.12, .06),
              (1.85, .17, .15, -.28, .45)],
             "cloth", boot)
    _spindle("Coat trailing from the boot", (.09, .19, 0),
             [(.58, .28, .191, 0, 0), (.65, .31, .203, -.04, .025),
              (1.8, .28, .22, -.19, .225)],
             "coat", boot)
    if stepping_off:
        backup = laced_boot("Rooted boot", (-.50, 1.19, .036))
        backup.rotation_euler.z = -.15
        _rod("Anchored trouser leg", (-.50, 1.19, .3), (-.48, 1.56, 2), .116, "coat")
    rain_pass(5, -3.9, 9, 5, 35, count=245)


def _counter_set():
    paving((0, 4.7, .015), 9, 18)
    counting_tower((.12, 1.42, 3.97), 1.12)
    masonry_arch((.1, 2.1, .09), span=4.4, spring=3.22)
    masonry_arch((0, 7.9, .2), span=3.15, spring=2.9)
    _city_shell()
    for x in (-2.3, 2.3):
        rain_rail(x, -3.9, 1.8, 1.07, 1.07, posts=7)
    rain_pass(8, -6, 17, 8, 53, count=325)


def _kite_set(release):
    paving((0, .85, -.10), 8.5, 13.0)
    _block("Stone side balcony", (-2.6, 2.7, .32), (4, 8.8, 1.04), "stone")
    top = stair_flight((-1.30, 1.79, .70), steps=6, rise=.30, run=.63, width=3.7, measured=False)
    _block("Landing below the counting arch", (-1.30, 8.45, top - .45), (4.1, 6.1, .87), "stone")
    masonry_arch((-.98, 8.2, top), span=2.8, spring=1.43)
    rain_rail(.43, .61, 7.5, 1.90, 3.71, posts=9)
    _city_shell(roofline=True)
    if release:
        kite_at = (1.04, 1.89, 2.85)
        walker((-.21, 1.86, .78), facing=.67, reaching=True, scale=1.25)
        kite_holder = child((.99, .32, -.06), facing=-2.55, reaching=True, scale=.78)
    else:
        kite_at = (.53, 2.46, 3.25)
        kite_holder = child((.91, -.03, -.07), facing=-2.6, reaching=True, scale=.80)
        walker((-1.25, 3.55, 1.42), facing=.25, scale=.98)
        _cord("Thorned kite snag", [[(.45, 1.78, 2.04), (.44, 2.32, 2.92), (.63, 2.47, 3.31)]],
              .028, "iron")
    cloth_kite(kite_at, scale=.86 if release else 1.1, angle=-.26)
    kite_string((kite_at[0], kite_at[1], kite_at[2] - .40), _string_grip(kite_holder), .38)
    rain_pass(10, -6, 17, 8, 64, count=455)


def _terrace():
    paving((0, 1.45, -.12), 13.5, 14.9, step=1.6)
    _city_shell(roofline=True)
    rain_rail(-3.75, -3.9, 9.95, 1.05, 1.05, posts=10)
    rain_rail(3.75, -7.5, 9.95, 1.05, 1.05, posts=13)
    for x in (-4.62, 4.62):
        for y in (-4.5, -.8, 2.8, 7.5):
            _block("Terrace balustrade post", (x, y, .57), (.87, .81, 1.22), "stone")
            _block("Pillar capstone", (x, y, 1.22), (1.02, .98, .155), "edge")
    _block("Open-facing terrace boundary", (0, 9.9, -.39), (11.3, 2.5, .50), "wet")
    walker((-.75, .05, -.08), facing=math.pi * 1.03, scale=1.42)
    kite_holder = child((.58, .56, -.08), facing=math.pi * 1.01, reaching=True, scale=1.0)
    cloth_kite((.42, 5.76, 5.15), scale=1.36, angle=.27)
    kite_string((.42, 5.76, 4.69), _string_grip(kite_holder), .76)
    rain_pass(12, -10, 25, 12, 91, count=650)


def _child_insert():
    paving((0, 1.2, -.10), 8, 9.6)
    _block("Stone side terrace", (-2.6, 4.8, .18), (3.8, 7.3, .82), "stone")
    stair_flight((-1.31, 1.72, .15), steps=9, rise=.29, run=.63, width=3.6, measured=False)
    rain_rail(.44, .61, 7.51, 1.58, 3.35, posts=9)
    _city_shell(roofline=True)
    holder = child((.91, -.03, -.06), facing=-2.31, scale=.80, reaching=True, gripping=True)
    grip = _string_grip(holder)
    lower_grip = _string_grip(holder, "lower grip")
    kite_string((.54, 2.46, 2.88), grip, .03)
    _cord("Line trailing from the child's second hand",
          [_string_shape(grip, lower_grip, .018),
           _string_shape(lower_grip, (.30, -.05, .20), .081)], .009, "thread")
    _area("Silver along the child's cheek", (-1.1, .3, 2.8), (.79, -.04, 1.04), (.85, .94, 1), 160, 2.1)
    rain_pass(5.5, -5.8, 10, 6.5, 133, count=260)


def build_shot(shot):
    builders = {
        "city_of_steps": _wide_city,
        "brass_tread": _boot_set,
        "counting_tower": _counter_set,
        "caught_kite": lambda: _kite_set(release=False),
        "child_with_string": _child_insert,
        "outstretched_hand": lambda: _kite_set(release=True),
        "over_the_line": lambda: _boot_set(stepping_off=True),
        "open_rain": _terrace,
    }
    builders[shot]()
    _atmosphere()
    _lighting(shot)
    _camera(SHOTS[shot])


def animate_shot(scene, shot, phase):
    """Set deterministic scene motion independent of previous sample positions."""
    rain = scene.objects["Animated slanting rain"]
    rain.location = (-.38 * phase, .12 * phase, -2.83 * phase)
    if shot == "counting_tower":
        tick = max(0, min(1, 5.5 * (phase - .44)))
        scene.objects["Animated meter hand"].rotation_euler.y = -.95 + .26 * tick
    if shot == "brass_tread":
        boot = scene.objects["Animated traveler boot"]
        lift = max(0, 1 - 2.8 * phase) ** 2
        boot.location = (-.31, .01 + .12 * lift, .033 + .17 * lift)
        boot.rotation_euler.x = -.22 * lift
    if shot == "over_the_line":
        boot = scene.objects["Animated traveler boot"]
        crossing = phase ** 2 * (3 - 2 * phase)
        boot.location = (.10 + .48 * crossing, .14 - .28 * crossing, .034 + .16 * math.sin(math.pi * phase))
        boot.rotation_euler.x = -.15 * math.sin(2 * math.pi * phase)
    if shot in ("caught_kite", "outstretched_hand", "open_rain"):
        kite = scene.objects["Animated cloth kite"]
        sway = math.sin(phase * 2 * math.pi)
        if shot == "open_rain":
            kite.location = (.42 + .26 * phase, 5.76 + .23 * phase, 5.15 + .52 * phase)
            kite.rotation_euler.y = .27 + .17 * sway
        else:
            kite.rotation_euler.y = -.26 + .12 * sway
            kite.rotation_euler.x = .08 * math.cos(2 * math.pi * phase)
        string = scene.objects["Fine drifting kite string"]
        points = _string_shape(kite.location + Vector((0, 0, -.43)), string["held_end"], string["sag"])
        for point, xyz in zip(string.data.splines[0].points, points):
            point.co = (*xyz, 1)
