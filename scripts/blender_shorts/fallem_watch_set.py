"""An original, poseable mountain watch for Fallem Prince's silver-stipple films."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

import bpy
from mathutils import Vector

from fallem_etching import _box, _ellipsoid, _line, _member, _mesh, _plain, _scalar, silver_plate


SEAT_XY = (-.60, -.28)
BRAZIER_XY = (.74, -.06)
LOOKOUT_XY = (.20, 1.12)
SEAT_HEIGHT = .48
SEATED_YAW = 1.73
FRAME_HEIGHT = 3.78
FRAME_WIDTH = FRAME_HEIGHT * 16 / 9


@dataclass
class Warrior:
    root: bpy.types.Object
    trunk: bpy.types.Object
    head: bpy.types.Object
    cloak: bpy.types.Object
    thighs: tuple
    shins: tuple
    feet: tuple
    arms: tuple
    forearms: tuple
    hands: tuple


@dataclass
class WatchSet:
    warrior: Warrior
    camera: bpy.types.Object
    key: bpy.types.Object
    fill: bpy.types.Object
    fire: bpy.types.Object
    flames: tuple
    embers: tuple
    sky: bpy.types.Material
    ridge_materials: tuple
    stars: bpy.types.Material
    moon: bpy.types.Object
    sun: bpy.types.Object
    sky_center: Vector
    sky_right: Vector
    sky_up: Vector


def _empty(name, parent=None):
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    obj.parent = parent
    return obj


def _mounted(parent, obj):
    obj.parent = parent
    return obj


def _stipple(name, ink, silver, scale=1.0, glint=.10):
    """Ink density and irregular mark edges remain attached to moving parts."""
    material = _plain(name, ink, .12, .12)
    nodes, links = material.node_tree.nodes, material.node_tree.links
    coord = nodes.new("ShaderNodeTexCoord").outputs["Object"]
    broad = nodes.new("ShaderNodeTexNoise")
    broad.inputs["Scale"].default_value = 3.2 * scale
    broad.inputs["Detail"].default_value = 2.7
    links.new(coord, broad.inputs["Vector"])
    cells = nodes.new("ShaderNodeTexVoronoi")
    cells.inputs["Scale"].default_value = 44 * scale
    links.new(coord, cells.inputs["Vector"])
    radius = _scalar(nodes, links, "ADD", .11, _scalar(nodes, links, "MULTIPLY", broad.outputs["Fac"], .16))
    flecks = _scalar(nodes, links, "LESS_THAN", cells.outputs["Distance"], radius)
    value = _scalar(nodes, links, "ADD", _scalar(nodes, links, "MULTIPLY", broad.outputs["Fac"], .31),
                    _scalar(nodes, links, "MULTIPLY", flecks, glint + .28))
    tint = nodes.new("ShaderNodeValToRGB")
    tint.color_ramp.elements[0].color = (*ink, 1)
    tint.color_ramp.elements[1].color = (*silver, 1)
    links.new(value, tint.inputs[0])
    surface = nodes.get("Principled BSDF")
    links.new(tint.outputs[0], surface.inputs["Base Color"])
    links.new(tint.outputs[0], surface.inputs["Emission Color"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = .095
    bump.inputs["Distance"].default_value = .012
    links.new(cells.outputs["Distance"], bump.inputs["Height"])
    links.new(bump.outputs[0], surface.inputs["Normal"])
    return material


def _palette():
    return {
        "stone": _stipple("Weathered graphite and silver dots", (.022, .023, .027), (.237, .249, .263)),
        "edge": _stipple("Worn silver edges of basalt", (.035, .037, .041), (.43, .46, .48)),
        "armor": _stipple("Dark hammered silver", (.020, .023, .029), (.41, .43, .47), 1.2),
        "steel": _stipple("Riveted silver highlights", (.125, .130, .15), (.63, .66, .71), 1.6),
        "cloth": _stipple("Charcoal cloak felt", (.006, .007, .009), (.14, .161, .181), 1.85),
        "leather": _stipple("Old umber leather", (.015, .013, .01), (.17, .147, .11), 1.3),
        "skin": _stipple("Dark warm gray portrait ink", (.05, .039, .03), (.28, .251, .21), 1.7),
        "etch": silver_plate("Fine warm silver incisions", (.07, .064, .058), (.20, .185, .164), 1.8),
        "incise": _plain("Dull engraved lines", (.16, .17, .19), .20),
        "ink": _plain("Blackened seams", (.006, .007, .009), .13),
        "coal": _plain("Banked ground coal", (.23, .081, .019), .61),
        "ember": _plain("Honey colored nearby light", (.81, .308, .064), 2.3),
        "warm": _plain("Low amber fire", (.88, .280, .043), 1.55),
        "fire": _plain("Pale flame tips", (1.0, .56, .155), 2.4),
    }


def _plates(name, rings, material, sides=12):
    """Faceted elliptical rings form chipped stone, armor and draped cloth."""
    vertices = []
    for rx, ry, sx, sy, z, *jag in rings:
        for side in range(sides):
            a = math.tau * side / sides
            scale = 1.0 + (jag[0] if jag else 0.0) * math.sin(side * 2.58 + .61)
            vertices.append((sx + rx * math.cos(a) * scale, sy + ry * math.sin(a) * scale, z))
    faces = [tuple(reversed(range(sides)))]
    faces.extend((ring * sides + side, ring * sides + (side + 1) % sides,
                  (ring + 1) * sides + (side + 1) % sides, (ring + 1) * sides + side)
                 for ring in range(len(rings) - 1) for side in range(sides))
    faces.append(tuple(range((len(rings) - 1) * sides, len(rings) * sides)))
    return _mesh(name, vertices, faces, material)


def _segment(parent, name, length, low, high, material):
    pivot = _empty(name, parent)
    _mounted(pivot, _member(f"{name} leather joints", (0, 0, 0), (0, 0, length), low, high, material, 10))
    return pivot


def _greave(parent, name, length, diameter, material):
    _mounted(parent, _plates(name, [
        (diameter * .81, diameter * .62, 0, 0, .038),
        (diameter, diameter * .86, 0, 0, .091),
        (diameter * .75, diameter * .64, 0, 0, length - .045),
        (diameter * .58, diameter * .64, 0, 0, length - .024),
    ], material, 8))


def _warrior(materials):
    root = _empty("The silver watchman")
    body = _empty("Pelvis and torso pivot", root)
    cuirass = _plates("Ribbed traveling cuirass", [
        (.22, .146, 0, .021, -.068), (.237, .174, 0, 0, .064), (.212, .161, 0, .018, .204),
        (.295, .188, 0, .016, .398), (.27, .16, 0, .037, .524), (.144, .114, 0, .047, .571),
    ], materials["armor"], 14)
    _mounted(body, cuirass)
    _mounted(body, _plates("Belt with chased silver edge", [
        (.241, .175, 0, .001, .047), (.241, .179, 0, .001, .120),
    ], materials["leather"], 14))
    buckle = _box("Old square belt buckle", (0, -.177, .090), (.075, .025, .061), materials["etch"], .012)
    _mounted(body, buckle)
    lines = []
    for sign in (-1, 1):
        lines.append([(sign * .02, -.191, .42), (sign * .146, -.170, .377),
                      (sign * .192, -.127, .290), (sign * .125, -.144, .190)])
    lines.append([(0, -.196, .486), (0, -.183, .42), (0, -.164, .28), (0, -.160, .16)])
    _mounted(body, _line("Incised ribs of armor", lines, .0075, materials["incise"]))
    for x in (-.042, .042):
        _mounted(body, _ellipsoid("Tarnished collar rivet", (x, -.139, .513), (.013,) * 3, materials["steel"]))

    head = _empty("Helmet turns at neck", body)
    _mounted(head, _ellipsoid("High linen collar", (0, .009, -.033), (.095, .084, .11), materials["cloth"]))
    _mounted(head, _plates("Tapered silver helm", [
        (.091, .097, 0, .009, .025), (.131, .134, 0, .009, .067), (.145, .140, 0, .020, .214),
        (.112, .117, 0, .029, .304), (.040, .068, 0, .035, .359),
    ], materials["armor"], 12))
    _mounted(head, _ellipsoid("Dark open face of helm", (0, -.118, .149), (.108, .027, .067), materials["ink"]))
    _mounted(head, _ellipsoid("Chin under helmet", (0, -.101, .078), (.068, .033, .040), materials["skin"]))
    _mounted(head, _line("Raised helm spine and brow", [
        [(0, .098, .286), (0, .017, .365), (0, -.073, .307), (0, -.123, .217), (0, -.145, .128)],
        [(-.113, -.091, .212), (-.067, -.126, .215), (0, -.128, .217), (.067, -.126, .215), (.113, -.091, .212)],
    ], .0082, materials["steel"]))

    cloak = _empty("Pinned mantle", body)
    cloak.location = (0, .137, .458)
    panels = []
    for row, (span, y, z) in enumerate(((.259, .0, .017), (.245, .053, -.201),
                                        (.272, .093, -.44), (.304, .126, -.668))):
        for col in range(7):
            u = col / 6 * 2 - 1
            panels.append((span * u, y - .093 * abs(u) + .018 * math.cos(col * 2.70),
                           z + (0.023 * math.sin(col * 2.0) if row == 3 else 0.0)))
    strips = [(row * 7 + col, (row + 1) * 7 + col, (row + 1) * 7 + col + 1, row * 7 + col + 1)
              for row in range(3) for col in range(6)]
    mantle = _mounted(cloak, _mesh("Wool mantle with angular folds", panels, strips, materials["cloth"]))
    mantle.modifiers.new("Wool thickness", "SOLIDIFY").thickness = .027
    hem = [panels[21:28], [panels[7 * row] for row in range(4)], [panels[7 * row + 6] for row in range(4)]]
    _mounted(cloak, _line("Thin edge stitching", hem, .0067, materials["incise"]))
    _mounted(cloak, _member("Rolled blanket on the back", (-.21, .088, -.07), (.23, .09, -.08),
                            .086, .088, materials["leather"], 12))

    thighs, shins, feet, arms, forearms, hands = [], [], [], [], [], []
    for side in ("Left", "Right"):
        thigh = _segment(root, f"{side} thigh", .435, .107, .074, materials["cloth"])
        _greave(thigh, f"{side} thigh plate", .335, .117, materials["armor"])
        shin = _segment(root, f"{side} shin", .380, .076, .053, materials["leather"])
        _greave(shin, f"{side} greave", .305, .094, materials["armor"])
        _mounted(shin, _ellipsoid(f"{side} knee rivet", (0, -.019, .010), (.075, .081, .067), materials["armor"]))
        foot = _empty(f"{side} boot", root)
        _mounted(foot, _ellipsoid(f"{side} solid boot", (0, -.087, -.039), (.088, .170, .068), materials["leather"]))
        _mounted(foot, _ellipsoid(f"{side} steel toe", (0, -.168, -.045), (.084, .110, .054), materials["armor"]))
        arm = _segment(root, f"{side} arm", .315, .088, .058, materials["cloth"])
        _mounted(arm, _plates(f"{side} angular pauldron", [
            (.094, .093, 0, 0, -.048), (.137, .139, 0, 0, .027), (.130, .128, 0, 0, .103),
            (.090, .091, 0, 0, .137),
        ], materials["armor"], 8))
        forearm = _segment(root, f"{side} forearm", .276, .061, .046, materials["cloth"])
        _greave(forearm, f"{side} articulated bracer", .255, .078, materials["armor"])
        hand = _empty(f"{side} gauntlet pivot", root)
        _mounted(hand, _ellipsoid(f"{side} closed leather gauntlet", (0, 0, .020),
                                 (.055, .048, .077), materials["leather"]))
        _mounted(hand, _ellipsoid(f"{side} knuckle plate", (0, -.035, .039), (.047, .024, .047), materials["armor"]))
        for sequence, part in ((thighs, thigh), (shins, shin), (feet, foot), (arms, arm),
                               (forearms, forearm), (hands, hand)):
            sequence.append(part)
    return Warrior(root, body, head, cloak, tuple(thighs), tuple(shins), tuple(feet),
                   tuple(arms), tuple(forearms), tuple(hands))


def _at(obj, start, end):
    obj.location = start
    axis = Vector(end) - Vector(start)
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = axis.to_track_quat("Z", "Y")


def _joint(origin, target, upper, lower, bend):
    """A deterministic two-bone joint with a projected bend direction."""
    line = target - origin
    reach = max(.001, min(line.length, upper + lower - .0001))
    axis = line.normalized()
    normal = (bend - bend.dot(axis) * axis).normalized()
    along = (upper * upper + reach * reach - lower * lower) / (2 * reach)
    bend_dist = math.sqrt(max(0.0, upper ** 2 - along ** 2))
    return origin + along * axis + bend_dist * normal


def pose_warrior(rig, x, y, yaw, sit=0.0, gait=0.0, walk=0.0, reach=0.0, gaze=0.0, breathe=0.0):
    """Pose the same character from rest through a walk and a low right-hand reach.

    The figure faces -Y at yaw zero. Sit, walk, and reach are weights in [0, 1].
    Gait, gaze, and breathing phase are radians. Start and end can use the same values.
    """
    rig.root.location = (x, y, 0)
    rig.root.rotation_euler.z = yaw
    lift = .011 * walk * (0.5 - 0.5 * math.cos(gait * 2))
    pelvis = Vector((.014 * walk * math.sin(gait), .10 * sit, .869 - .311 * sit + lift))
    tilt = .14 * (4 * sit * (1 - sit)) + .31 * reach + .031 * walk + .012 * math.sin(breathe)
    rig.trunk.location = pelvis
    rig.trunk.rotation_euler = (tilt, .022 * walk * math.cos(gait), .035 * walk * math.sin(gait))
    trunk_rotation = rig.trunk.rotation_euler.to_matrix()
    rig.head.location = (0, .019, .586)
    rig.head.rotation_euler = (.035 * sit + .21 * reach, 0, gaze)
    rig.cloak.rotation_euler = (.24 * sit + .10 * walk + .022 * math.sin(breathe + .32),
                               .032 * walk * math.sin(gait), .018 * math.sin(breathe))
    for i, sign in enumerate((-1, 1)):
        swing = gait + math.pi * i
        stride = .27 * walk * math.cos(swing)
        heel = .13 * walk * max(0.0, -math.sin(swing)) ** 1.35
        ankle = Vector((sign * (.145 + .042 * sit), -.39 * sit + stride * (1 - sit), .112 + heel * (1 - sit)))
        hip = pelvis + Vector((sign * .130, .0, .0))
        knee = _joint(hip, ankle, .435, .380, Vector((sign * .15 * sit, -1, 0)))
        _at(rig.thighs[i], hip, knee)
        _at(rig.shins[i], knee, ankle)
        rig.feet[i].location = ankle
        rig.feet[i].rotation_euler = (.16 * walk * math.sin(swing), 0, sign * (.09 + .16 * sit))

        shoulder = pelvis + trunk_rotation @ Vector((sign * .268, .01, .447))
        wrist = Vector((sign * (.311 - .104 * sit), .088 - .39 * sit + .24 * walk * math.cos(swing),
                        -.087 + .19 * sit + .10 * walk)) + shoulder + Vector((-sign * .265, -.09, -.446))
        if i == 1:
            wrist = wrist.lerp(pelvis + Vector((.288, -.40, -.064)), reach)
        elbow = _joint(shoulder, wrist, .315, .276, Vector((sign * .17, .74, -.55)))
        _at(rig.arms[i], shoulder, elbow)
        _at(rig.forearms[i], elbow, wrist)
        _at(rig.hands[i], wrist, wrist + (wrist - elbow) * .26)


def _landscape_floor(materials):
    rim = [(-13.0, -7.3), (13.0, -7.3), (12.6, .35), (9.7, .74), (7.3, .69), (5.5, .99),
           (4.66, .73), (3.80, .83), (3.1, .94), (2.06, 1.29), (1.30, 1.57), (.73, 1.45),
           (.23, 1.63), (-.42, 1.49), (-.81, 1.61), (-1.66, 1.38), (-3.0, 1.71),
           (-4.7, 1.44), (-6.1, 1.22), (-9.0, 1.69), (-12.4, 1.65)]
    top = [(x, y, -.016 + .015 * math.sin(9 * x)) for x, y in rim]
    low = [(x * .94, y * .96, -1.1 + .28 * math.sin(4 * x)) for x, y in rim]
    sides = [(i, (i + 1) % len(rim), (i + 1) % len(rim) + len(rim), i + len(rim)) for i in range(len(rim))]
    _mesh("Precipice of split gray rock", top + low, [tuple(range(len(rim))), *sides], materials["stone"])
    seam = [top[-1], *top[-2:1:-1]]
    _line("Silver edge on the far cliff", [seam[:5], seam[5:13], seam[13:]], .009, materials["incise"])
    rng = random.Random(6154)
    cracks = []
    for _ in range(97):
        x, y = rng.uniform(-5.6, 6.4), rng.uniform(-3.1, 1.08)
        if (x + .28) ** 2 / 1.23 + (y - .01) ** 2 < .57:
            continue
        cracks.append([(x, y, .014), (x + .085, y + .048, .010),
                       (x + rng.uniform(.12, .29), y + .036, .013)])
    _line("Open seams in the old paths", cracks, .0039, materials["incise"])

    x, y = SEAT_XY
    bench = _plates("Weathered low sitting stone", [
        (.51, .40, 0, 0, -.07, .14), (.48, .36, -.04, -.02, .15, .14),
        (.46, .32, .01, .008, .40, .07), (.39, .33, 0, .007, SEAT_HEIGHT, .10),
    ], materials["edge"], 12)
    bench.location = (x - .11, y - .04, 0)
    for i, (x, y, diameter) in enumerate(((-1.23, .86, .45), (-.98, 1.24, .29), (1.10, .94, .46),
                                         (1.22, 1.29, .33), (-1.17, -.98, .23), (.62, -.92, .12),
                                         (2.82, .49, .34), (3.68, .51, .24), (4.15, -.74, .23),
                                         (-2.45, .16, .35), (-2.71, .56, .19))):
        rock = _plates(f"Break in rock face {i}", [
            (diameter, diameter * .59, 0, 0, -.10, .18), (diameter * .92, diameter * .61, .04, 0, .091, .12),
            (diameter * .60, diameter * .43, .015, .057, .12 + .11 * diameter, .11),
        ], materials["stone"], 8)
        rock.location = (x, y, 0)
        rock.rotation_euler.z = rng.uniform(-1, 1)

    heights = [(-1.18, 1.14, .57), (-1.21, 1.05, .31), (.87, 1.35, .31)]
    for i, (x, y, height) in enumerate(heights):
        relic = _plates(f"Part of the ancient way marker {i}", [
            (.18, .134, 0, 0, -.05, .06), (.16, .124, -.013, 0, height * .61, .06),
            (.107, .086, -.013, .028, height, .13),
        ], materials["edge"], 7)
        relic.location = (x, y, 0)
    weeds = []
    for x, y in ((-1.25, .9), (-.94, 1.37), (.97, .96), (1.30, 1.2), (-1.21, -.75), (.94, -.83),
                 (2.91, .46), (3.72, .48), (-2.42, .21)):
        for blade in range(12):
            px, py = x + rng.uniform(-.12, .12), y + rng.uniform(-.10, .10)
            z = rng.uniform(.04, .21)
            dx = rng.uniform(-.085, .056)
            weeds.append([(px, py, .014), (px + dx / 3, py, z * .56), (px + dx, py, z)])
    _line("Bare upland grasses", weeds, .0045, materials["incise"])


def _lamp(name, position, color, energy, kind, target=None):
    data = bpy.data.lights.new(name, kind)
    data.energy, data.color = energy, color
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.location = position
    if target is not None:
        obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()
    return obj


def _brazier(materials):
    x, y = BRAZIER_XY
    for i in range(3):
        a = (i + .12) * math.tau / 3
        c, s = math.cos(a), math.sin(a)
        _member("Wrought brazier support", (x + .211 * c, y + .211 * s, .012),
                (x + .117 * c, y + .117 * s, .272), .027, .040, materials["armor"], 8)
    bowl = _plates("Wide blackened fire bowl", [
        (.089, .089, 0, 0, .214), (.144, .144, 0, 0, .248), (.238, .238, 0, 0, .376),
        (.221, .221, 0, 0, .391), (.165, .165, 0, 0, .276),
    ], materials["armor"], 18)
    bowl.location = (x, y, 0)
    paths = [[(x + math.cos(a) * .233, y + math.sin(a) * .233, .378)
              for a in (i * math.tau / 48 for i in range(49))]]
    _line("Thin brazier rim", paths, .008, materials["incise"])
    rng = random.Random(172)
    for i in range(14):
        a = rng.uniform(0, math.tau)
        radius = rng.uniform(0.0, .143)
        _ellipsoid("Fading coals", (x + math.cos(a) * radius, y + math.sin(a) * radius, rng.uniform(.307, .342)),
                   (.04, .028, rng.uniform(.011, .022)), materials["coal"] if i % 4 else materials["ember"])
    flames, embers = [], []
    for i in range(5):
        a = i * math.tau / 5
        flame = _plates(f"Fold of fire {i}", [
            (.049, .043, 0, 0, 0.0), (.065, .052, 0, 0, .071), (.041, .038, .015, 0, .147),
            (.026, .015, -.007, .016, .217), (.002, .003, -.052, .017, .306),
        ], materials["warm"] if i % 3 else materials["fire"], 7)
        flame.location = (x + math.cos(a) * .061, y + math.sin(a) * .061, .332)
        flames.append(flame)
    for i in range(24):
        embers.append(_ellipsoid(f"Moving ember {i}", (x, y, .45), (.0045,) * 3, materials["ember"]))
    light = _lamp("Lively fire spill", (x, y, .59), (1.0, .53, .20), 10, "POINT")
    light.data.shadow_soft_size = .26
    return light, tuple(flames), tuple(embers)


def _backdrop_material(name, scale):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    rgb = []
    for label in ("Bottom wash", "Top wash"):
        intent = nodes.new("ShaderNodeRGB")
        intent.name = label
        rgb.append(intent.outputs[0])
    uv = nodes.new("ShaderNodeTexCoord").outputs["UV"]
    xyz = nodes.new("ShaderNodeSeparateXYZ")
    links.new(uv, xyz.inputs[0])
    vertical = nodes.new("ShaderNodeMapRange")
    vertical.inputs["From Min"].default_value = .35
    vertical.inputs["From Max"].default_value = 1.02
    links.new(xyz.outputs["Y"], vertical.inputs[0])
    mix = nodes.new("ShaderNodeMixRGB")
    for source, dest in ((vertical.outputs[0], mix.inputs[0]), (rgb[0], mix.inputs[1]), (rgb[1], mix.inputs[2])):
        links.new(source, dest)
    coords = nodes.new("ShaderNodeVectorMath")
    coords.operation = "MULTIPLY"
    coords.inputs[1].default_value = (FRAME_WIDTH / FRAME_HEIGHT, 1.0, 1.0)
    links.new(uv, coords.inputs[0])
    dot = nodes.new("ShaderNodeTexVoronoi")
    dot.voronoi_dimensions = "2D"
    dot.inputs["Scale"].default_value = scale
    links.new(coords.outputs[0], dot.inputs["Vector"])
    grain = nodes.new("ShaderNodeTexNoise")
    grain.inputs["Scale"].default_value = 15
    links.new(coords.outputs[0], grain.inputs["Vector"])
    radius = _scalar(nodes, links, "ADD", .101, _scalar(nodes, links, "MULTIPLY", grain.outputs["Fac"], .13))
    fleck = _scalar(nodes, links, "LESS_THAN", dot.outputs["Distance"], radius)
    grain_gain = _scalar(nodes, links, "ADD", .83, _scalar(nodes, links, "MULTIPLY", grain.outputs["Fac"], .29))
    density = _scalar(nodes, links, "SUBTRACT", grain_gain, _scalar(nodes, links, "MULTIPLY", fleck, .37))
    tint = nodes.new("ShaderNodeMixRGB")
    tint.blend_type = "MULTIPLY"
    tint.inputs[0].default_value = 1.0
    links.new(mix.outputs[0], tint.inputs[1])
    links.new(density, tint.inputs[2])
    output = nodes.new("ShaderNodeEmission")
    links.new(tint.outputs[0], output.inputs[0])
    links.new(output.outputs[0], nodes.get("Material Output").inputs[0])
    return material


def _card(name, outline, material, center, right, up):
    coords = [center + (u - .5) * FRAME_WIDTH * right + (v - .5) * FRAME_HEIGHT * up for u, v in outline]
    card = _mesh(name, coords, [tuple(range(len(outline)))], material)
    uv = card.data.uv_layers.new()
    for i, point in enumerate(outline):
        uv.data[i].uv = point
    return card


def _ridge_outline(silhouette, seed):
    rng = random.Random(seed)
    coords = []
    for (x, z), (x1, z1) in zip(silhouette, silhouette[1:]):
        coords.append((x, z))
        for j in range(1, 7):
            at = j / 7
            coords.append((x + (x1 - x) * at, z + (z1 - z) * at + rng.uniform(-.007, .007)))
    return [(-.17, -.15), *coords, silhouette[-1], (1.17, -.15)]


def _orb(name, radius, material, center, right, up):
    disk = [radius * (math.cos(a) * right + math.sin(a) * up)
            for a in (i * math.tau / 64 for i in range(64))]
    obj = _mesh(name, disk, [tuple(range(len(disk)))], material)
    obj.location = center
    return obj


def _emissive(name, value):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    emission = nodes.new("ShaderNodeEmission")
    emission.name = "Sky light"
    emission.inputs[0].default_value = (*value, 1)
    links.new(emission.outputs[0], nodes.get("Material Output").inputs[0])
    return material


def _sky(camera, look):
    rotation = camera.rotation_euler.to_quaternion()
    forward = rotation @ Vector((0, 0, -1))
    right, up = rotation @ Vector((1, 0, 0)), rotation @ Vector((0, 1, 0))
    center = look + forward * 17
    sky = _backdrop_material("Cloudless sky, finely stippled", 265)
    _card("Full sky plate", [(-.19, -.18), (1.19, -.18), (1.19, 1.19), (-.19, 1.19)], sky,
          center, right, up)
    outline = (
        ((-.18, .595), (-.04, .678), (.039, .626), (.14, .639), (.252, .745), (.302, .681), (.37, .653),
         (.44, .611), (.58, .69), (.638, .656), (.75, .583), (.885, .642), (.995, .692), (1.18, .64)),
        ((-.18, .53), (-.058, .565), (.022, .619), (.144, .548), (.28, .537), (.398, .633), (.457, .615),
         (.56, .546), (.65, .59), (.758, .559), (.833, .612), (.91, .587), (1.18, .585)),
        ((-.18, .48), (-.073, .521), (.03, .55), (.10, .532), (.185, .488), (.35, .51),
         (.43, .493), (.58, .472), (.677, .525), (.771, .507), (.92, .474), (1.04, .53), (1.18, .54)),
    )
    ridges = []
    for i, profile in enumerate(outline):
        material = _backdrop_material(f"Ridge {i + 1} hand-stippled wash", 221 - 23 * i)
        _card(f"Overlapping mountain chain {i + 1}", _ridge_outline(profile, 751 + i), material,
              center - forward * (.6 + i * .47), right, up)
        ridges.append(material)
    foreground = center - forward * .22
    sun = _orb("Pale passing solar disk", .107, _emissive("Sun under washed daylight", (.52, .49, .45)),
               foreground, right, up)
    moon = _orb("Moon crossing the mountain watch", .059, _emissive("Silver moon", (.30, .34, .39)),
                foreground, right, up)
    stars = _emissive("Dust of distant stars", (.28, .304, .35))
    rng = random.Random(67)
    vertices, faces = [], []
    for i in range(95):
        u, v = rng.uniform(-.13, 1.13), rng.uniform(.59, 1.12)
        place = foreground + right * ((u - .5) * FRAME_WIDTH) + up * ((v - .5) * FRAME_HEIGHT)
        radius = rng.uniform(.0013, .0041)
        first = len(vertices)
        vertices.extend(place + radius * (math.cos(a) * right + math.sin(a) * up)
                        for a in (j * math.tau / 5 for j in range(5)))
        faces.append(tuple(range(first, first + 5)))
    _mesh("Pinpoints above the mountains", vertices, faces, stars)
    return sky, tuple(ridges), stars, moon, sun, foreground, right, up


def build_watch():
    """Construct the fixed-camera mountain set and place the watchman on his seat."""
    scene = bpy.context.scene
    scene.world = bpy.data.worlds.new("Slate silver atmosphere")
    scene.world.use_nodes = True
    backdrop = scene.world.node_tree.nodes.get("Background")
    backdrop.inputs["Color"].default_value = (.089, .095, .12, 1)
    backdrop.inputs["Strength"].default_value = .25
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    data = bpy.data.cameras.new("Fixed three-quarter watch camera")
    data.type, data.sensor_fit, data.ortho_scale = "ORTHO", "VERTICAL", FRAME_HEIGHT
    camera = bpy.data.objects.new("Fixed three-quarter watch camera", data)
    bpy.context.collection.objects.link(camera)
    camera.location = (5.18, -8.31, 4.35)
    look = Vector((.84, .55, 1.01))
    camera.rotation_euler = (look - camera.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = camera
    materials = _palette()
    _landscape_floor(materials)
    warrior = _warrior(materials)
    fire, flames, embers = _brazier(materials)
    key = _lamp("Orbiting sun and moon key", (-4, -3.3, 5.2), (.83, .90, 1), 350, "AREA", (0, 0, .66))
    key.data.size = 4.2
    fill = _lamp("Muted negative-space fill", (4.3, -3.6, 5.0), (.79, .85, .94), 140, "AREA", (0, 0, .7))
    fill.data.size = 5.5
    sky, ridges, stars, moon, sun, background, right, up = _sky(camera, look)
    watch = WatchSet(warrior, camera, key, fill, fire, flames, embers, sky, ridges,
                     stars, moon, sun, background, right, up)
    pose_warrior(warrior, *SEAT_XY, SEATED_YAW, sit=1.0)
    pose_atmosphere(watch, 0)
    return watch


# Colors are intentionally nearly monochrome. The small warm shift is limited to the
# horizon at sunrise and sunset. The brazier supplies the concentrated amber accent.
DAY = (
    (0.00, (.033, .038, .048), (.009, .012, .019), 137, 108, (.79, .88, 1), .94),
    (0.13, (.26, .214, .181), (.079, .093, .114), 337, 117, (1, .85, .72), .23),
    (0.29, (.44, .46, .48), (.226, .255, .288), 560, 194, (.94, .97, 1), 0),
    (0.47, (.39, .418, .44), (.148, .179, .210), 494, 183, (.94, .966, 1), 0),
    (0.62, (.276, .190, .146), (.096, .092, .108), 286, 113, (1, .79, .66), .08),
    (0.78, (.048, .055, .068), (.018, .021, .034), 145, 110, (.83, .90, 1), .73),
    (1.00, (.033, .038, .048), (.009, .012, .019), 137, 108, (.79, .88, 1), .94),
)


def _ease(value):
    return value * value * (3 - 2 * value)


def _between(a, b, weight):
    return a + (b - a) * weight


def _day_values(phase):
    a, b = next((a, b) for a, b in zip(DAY, DAY[1:]) if a[0] <= phase <= b[0])
    weight = _ease((phase - a[0]) / (b[0] - a[0]))
    return tuple(tuple(_between(v1, v2, weight) for v1, v2 in zip(left, right)) if isinstance(left, tuple)
                 else _between(left, right, weight) for left, right in zip(a[1:], b[1:]))


def _wash(material, low, high):
    nodes = material.node_tree.nodes
    nodes["Bottom wash"].outputs[0].default_value = (*low, 1)
    nodes["Top wash"].outputs[0].default_value = (*high, 1)


def _orb_progress(obj, rig, progress, moon=False):
    active = 0 < progress < 1
    obj.hide_render = not active
    if active:
        x = .04 + progress * .94
        y = .515 + (.24 if moon else .315) * math.sin(progress * math.pi)
        obj.location = rig.sky_center + rig.sky_right * ((x - .5) * FRAME_WIDTH) + rig.sky_up * ((y - .5) * FRAME_HEIGHT)
        opacity = _ease(min(1.0, progress * 17, (1 - progress) * 16))
        obj.data.materials[0].node_tree.nodes["Sky light"].inputs[1].default_value = opacity * (.8 if moon else 1)


def pose_atmosphere(rig, phase):
    """Advance the same direction through an exactly periodic mountain day."""
    phase %= 1.0
    low, high, key, fill, tint, night = _day_values(phase)
    _wash(rig.sky, low, high)
    for layer, material in enumerate(rig.ridge_materials):
        attenuation = (.72, .51, .34)[layer]
        floor = .007 + .009 * (2 - layer)
        _wash(material, tuple(floor + v * attenuation for v in low),
              tuple(floor + v * attenuation * .55 for v in high))
    rig.key.data.energy, rig.key.data.color = key, tint
    rig.fill.data.energy = fill
    theta = math.tau * (phase - .11)
    rig.key.location = (-4.45 * math.cos(theta), -2.45 - 1.1 * math.sin(theta), 4.32 + max(0, 4.0 * math.sin(theta)))
    rig.key.rotation_euler = (Vector((0, 0, .65)) - rig.key.location).to_track_quat("-Z", "Y").to_euler()
    rig.stars.node_tree.nodes["Sky light"].inputs[1].default_value = .55 * night
    _orb_progress(rig.sun, rig, (phase - .104) / .543)
    _orb_progress(rig.moon, rig, ((phase - .678) % 1.0) / .428, True)

    rig.fire.data.energy = 4.5 + 8 * night + 1.9 * math.sin(math.tau * phase * 51) ** 2
    x, y = BRAZIER_XY
    for i, flame in enumerate(rig.flames):
        cycle = math.tau * phase * (50 + i * 3) + i * 1.36
        flame.scale = (.81 + .11 * math.sin(cycle), .83 + .13 * math.cos(cycle),
                       .65 + .27 * night + .21 * math.sin(cycle + .8))
        flame.rotation_euler = (.14 * math.sin(cycle), .105 * math.cos(cycle), i * math.tau / 5 + .29 * math.sin(cycle))
    for i, ember in enumerate(rig.embers):
        rise = (phase * (24 + i % 8) + i * .1733) % 1.0
        living = math.sin(rise * math.pi) ** .86 * (.62 + .38 * night)
        drift = .083 * math.sin(i * 6.41 + rise * 4.9) * rise
        ember.location = (x + .065 * math.sin(i * 2.7) + drift + rise * rise * .19,
                          y + .077 * math.cos(i * 2.1) + rise * .12, .382 + rise * (.33 + .13 * (i % 4)))
        ember.scale = (.006 * living, .006 * living, .009 * living)
