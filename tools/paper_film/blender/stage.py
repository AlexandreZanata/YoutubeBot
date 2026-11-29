"""Paper Diorama stage: the canvas, the paper, the light and the camera every scene is built from.

Everything is composed on a flat canvas seen by a reference camera 20 units in front of it:

* ``wide`` films (16:9): the canvas is 16 units wide and 9 tall, x in [-8, 8], z in [0, 9].
* ``tall`` films (9:16): the canvas is 9 units wide and 16 tall, x in [-4.5, 4.5], z in [-3.5, 12.5].

A sheet of paper placed at depth ``d`` (bigger = farther) is scaled so that it lands on the canvas
exactly as drawn, while a real camera move still slides the sheets against each other (parallax).
This module runs inside Blender (``bpy``); see docs/paper-film/ for the full guide.
"""

import math
import random

import bpy
from mathutils import Vector

FORMATS = {"wide": (1920, 1080), "tall": (1080, 1920)}
FORMAT = "wide"
WIDTH, HEIGHT, FPS = 1920, 1080, 30
REF = 20.0          # reference camera distance to the canvas plane (y = 0)
CENTER = (0.0, 4.5)  # canvas centre the depth scaling pivots around
LENS = 45.0          # 36 mm along the long side of the frame: 16 canvas units at REF


def set_format(name):
    """Choose ``wide`` (1920 x 1080) or ``tall`` (1080 x 1920) before building a scene."""
    global FORMAT, WIDTH, HEIGHT
    if name not in FORMATS:
        raise ValueError(f"unknown format {name!r}; use one of {sorted(FORMATS)}")
    FORMAT = name
    WIDTH, HEIGHT = FORMATS[name]


# Every asset and set registers itself here so the catalog, its preview sheets and the
# validation of a film project are always generated from the code that really exists.
CATALOG = {"assets": {}, "sets": {}, "natives": {}}


def asset(category, summary, recipe, preview=None):
    """Register a prop builder. ``recipe`` says, in plain words, how the shape is cut and layered."""
    def register(function):
        CATALOG["assets"][function.__name__] = {
            "category": category, "summary": summary, "recipe": recipe, "preview": preview or {},
            "function": function}
        return function
    return register


def stage_set(summary, variants, preview=None):
    """Register a location builder. ``variants`` lists the keyword arguments an agent may pass."""
    def register(function):
        CATALOG["sets"][function.__name__] = {"summary": summary, "variants": variants, "preview": preview or {},
                                              "function": function}
        return function
    return register


PALETTE = {
    # night sky and hills
    "zenith": "#070B22", "night": "#0D1436", "deep": "#131C47", "indigo": "#1B2658",
    "slate": "#27336B", "dusk": "#35447F", "haze": "#4A5B96", "mist": "#6A7BB0",
    "horizon": "#2C3A78", "moon": "#C8D4F2",
    # earth at night
    "earth_far": "#1A2350", "earth_mid": "#18204A", "earth_near": "#141A3C", "earth_dark": "#0C102A",
    "grass": "#1F2C4F", "grass_light": "#2E3F63", "olive": "#1B2C46", "olive_light": "#2B4459",
    "stone": "#5B6390", "stone_light": "#8089B3", "stone_dark": "#343B66", "bark": "#2A2238",
    "path": "#3A4474",
    # fire, lamps, glory
    "ember": "#B8431F", "flame": "#E9742A", "amber": "#F4A63F", "gold": "#FFD27A", "glory": "#FFEBB8",
    "white_gold": "#FFF7E2", "lamp": "#FFC766", "coal": "#3A1A16",
    # cloth and wool
    "wool": "#E6DCC6", "wool_shade": "#B9AE9C", "wool_dark": "#8C8477", "sheep_face": "#2B2630",
    "russet": "#8A4A34", "russet_dark": "#5E3024", "camel": "#B08A5C", "camel_dark": "#7C5F3E",
    "sage": "#5F7662", "sage_dark": "#3F5245", "plum": "#6B4A72", "plum_dark": "#47304E",
    "terracotta": "#B5583B", "ochre": "#C79A4E", "teal": "#2F6470", "teal_dark": "#1F444E",
    "cream": "#F1E6CE", "linen": "#D9CBB0", "skin": "#B9825C", "skin_dark": "#8F5E42",
    "beard": "#CFC7BA", "hair": "#2A1E1C", "mary_blue": "#4F78B0", "mary_blue_dark": "#35548A",
    "joseph": "#7A5236", "joseph_dark": "#523523",
    # town and stable
    "wall": "#8A86A8", "wall_light": "#B1ABC4", "wall_dark": "#514F7A", "roof": "#3C3A63",
    "wall_warm": "#C9A871", "wall_warm_dark": "#8F6D45", "door": "#2B2136", "wood": "#6E4A2E",
    "wood_dark": "#452C1C", "wood_light": "#9A6C42", "straw": "#E2B45A", "straw_dark": "#B98A3B",
    "straw_light": "#F4D58A", "cave": "#3A2A2A", "cave_dark": "#201618", "cave_light": "#5E4336", "cave_mid": "#47322D",
    "ox": "#5A3F33", "donkey": "#6D6660", "parchment": "#E8D7AE", "wax": "#9C2B26",
    # dawn
    "dawn_rose": "#E79A86", "dawn_peach": "#F6C79A", "dawn_gold": "#FBE0A6", "dawn_blue": "#8FA9D2",
    "dawn_violet": "#6C6AA6", "dawn_hill_far": "#8A84B4", "dawn_hill_mid": "#6E6C9C",
    "dawn_hill_near": "#55577F", "dawn_earth": "#4A4666", "dawn_grass": "#5F6E63",
    "black": "#000000", "white": "#FFFFFF",
    # day, dusk and storm skies
    "day_zenith": "#3A74BE", "day_sky": "#6DA2D9", "day_horizon": "#C4DDED", "dusk_orange": "#F1955A",
    "dusk_red": "#C5533F", "dusk_purple": "#5A3E79", "dusk_hill": "#4A3B63", "storm_dark": "#161B29",
    "storm": "#303850", "storm_light": "#566078", "lightning": "#EAF2FF",
    "cloud": "#F3F1EA", "cloud_shade": "#C8CDD9", "cloud_night": "#2A3464", "cloud_storm": "#3C4459",
    # desert and day hills
    "sand": "#E1C189", "sand_light": "#F0D9A8", "sand_dark": "#BA9661", "sand_shadow": "#8E6E4B",
    "desert_rock": "#A8754F", "day_hill_far": "#A9C2D6", "day_hill_mid": "#8FAE9B", "day_hill_near": "#7C9C6A",
    "day_earth": "#B9A06E", "meadow": "#7EA65A", "meadow_dark": "#56793F",
    # water
    "sea_deep": "#12395D", "sea": "#1F5D85", "sea_light": "#3D8CAF", "foam": "#DDEFF2", "sea_night": "#0E2143",
    "sea_night_light": "#1D3A6B", "river": "#3F86A8", "river_light": "#7FBAD0",
    # green things
    "leaf": "#4D7A49", "leaf_light": "#7EA761", "leaf_dark": "#2E5135", "palm": "#3E7951", "cedar": "#244A39",
    "fig": "#5C7F3F", "vine": "#4A6B3A", "grape": "#5B2E63", "wheat": "#E0B55A", "wheat_dark": "#B88A3C",
    "flower": "#F3E9F0", "flower_heart": "#E7B84C", "night_garden": "#16302E", "night_leaf": "#1F3F3A",
    # stone, city and temple
    "marble": "#EDE6D6", "marble_shade": "#C8BDA5", "temple_gold": "#E2B246", "temple_gold_dark": "#A7782A",
    "jerusalem": "#D8C399", "jerusalem_dark": "#A78E62", "jerusalem_night": "#6C6A8C", "tomb_stone": "#9B958A",
    "tomb_dark": "#5B564F", "tomb_night": "#3B3F5C", "iron": "#3A3D46",
    # more cloth, armour and hair
    "white_robe": "#F4EFE2", "white_robe_shade": "#D6CFBE", "crimson": "#9D2A31", "crimson_dark": "#6A1B23",
    "royal": "#59398D", "royal_dark": "#3A2362", "roman_red": "#B4342A", "steel": "#8D97A5", "steel_dark": "#596270",
    "leather": "#6A4A30", "blue_robe": "#3E6EA7", "blue_robe_dark": "#294C78", "green_robe": "#4E795A",
    "green_robe_dark": "#33533D", "yellow_robe": "#D7A53D", "grey_robe": "#898690", "grey_robe_dark": "#5F5C68",
    "brown_robe": "#7A5A3E", "brown_robe_dark": "#523B28", "rose_robe": "#B86A72", "rose_robe_dark": "#8A4153",
    "white_hair": "#E5E0D6", "brown_hair": "#4A3023", "skin_light": "#CC9165",
    # food, vessels and treasure
    "bread": "#D8A765", "bread_dark": "#A8743A", "wine": "#6D1E2D", "clay": "#B4663E", "clay_dark": "#7D4228",
    "water": "#6EB2D1", "silver": "#C9CFD6", "silver_dark": "#8A929C", "gold_dark": "#B98A2E", "ink": "#2A2330",
    "rainbow_1": "#D9534F", "rainbow_2": "#EE9A4D", "rainbow_3": "#F2D16B", "rainbow_4": "#7FB86A",
    "rainbow_5": "#5B9BD5", "rainbow_6": "#6D6BB5", "smoke": "#6B6672",
    "bronze": "#B0793A", "bronze_dark": "#7A5226", "brick": "#9A5A40", "brick_dark": "#6E3D2B", "pearl": "#F6F2EA",
    "veil_blue": "#3C4F9A", "veil_purple": "#6A3F8E", "veil_scarlet": "#B23A3A",
}


def lin(hex_color):
    channels = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in channels)


def col(role):
    return lin(PALETTE[role] if role in PALETTE else role)


# ----------------------------------------------------------------------------- materials

def paper_material(role, glow=0.0, self_light=0.045):
    """Matte paper stock. Object colour tints it; object alpha scales an emissive (glowing) stock."""
    name = f"paper:{role}:{glow:.2f}:{self_light:.3f}"
    material = bpy.data.materials.get(name)
    if material:
        return material
    base = col(role)
    material = bpy.data.materials.new(name)
    material.diffuse_color = (*base, 1)
    material.use_nodes = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    surface = nodes.get("Principled BSDF")
    point = nodes.new("ShaderNodeNewGeometry")
    info = nodes.new("ShaderNodeObjectInfo")
    pulp = nodes.new("ShaderNodeTexNoise")
    pulp.inputs["Scale"].default_value = 7.0
    pulp.inputs["Detail"].default_value = 3.0
    fibers = nodes.new("ShaderNodeTexNoise")
    fibers.inputs["Scale"].default_value = 60.0
    fibers.inputs["Detail"].default_value = 2.0
    pigment = nodes.new("ShaderNodeValToRGB")
    pigment.color_ramp.elements[0].position = 0.25
    pigment.color_ramp.elements[0].color = (*(v * 0.84 for v in base), 1)
    pigment.color_ramp.elements[1].position = 0.80
    pigment.color_ramp.elements[1].color = (*(min(1.0, v * 1.12 + 0.004) for v in base), 1)
    tint = nodes.new("ShaderNodeMixRGB")
    tint.blend_type = "MULTIPLY"
    tint.inputs[0].default_value = 1.0
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.16
    bump.inputs["Distance"].default_value = 0.02
    links.new(point.outputs["Position"], pulp.inputs["Vector"])
    links.new(point.outputs["Position"], fibers.inputs["Vector"])
    links.new(pulp.outputs["Fac"], pigment.inputs["Fac"])
    links.new(pigment.outputs["Color"], tint.inputs[1])
    links.new(info.outputs["Color"], tint.inputs[2])
    links.new(fibers.outputs["Fac"], bump.inputs["Height"])
    links.new(tint.outputs["Color"], surface.inputs["Base Color"])
    links.new(tint.outputs["Color"], surface.inputs["Emission Color"])
    links.new(bump.outputs["Normal"], surface.inputs["Normal"])
    surface.inputs["Roughness"].default_value = 0.93
    surface.inputs["Specular IOR Level"].default_value = 0.10
    if glow > 0:
        strength = nodes.new("ShaderNodeMath")
        strength.operation = "MULTIPLY"
        strength.inputs[1].default_value = glow
        links.new(info.outputs["Alpha"], strength.inputs[0])
        links.new(strength.outputs[0], surface.inputs["Emission Strength"])
    else:
        surface.inputs["Emission Strength"].default_value = self_light
    return material


def glow_material(role, power=2.0, falloff=2.0, shape="radial"):
    """Additive light card. ``radial`` fades from the object origin; ``ray`` fades along local +Z."""
    name = f"glow:{role}:{power}:{falloff}:{shape}"
    material = bpy.data.materials.get(name)
    if material:
        return material
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    material.surface_render_method = "BLENDED"
    material.use_transparency_overlap = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    coord = nodes.new("ShaderNodeTexCoord")
    info = nodes.new("ShaderNodeObjectInfo")
    if shape == "radial":
        length = nodes.new("ShaderNodeVectorMath")
        length.operation = "LENGTH"
        links.new(coord.outputs["Object"], length.inputs[0])
        distance = length.outputs["Value"]
    else:
        split = nodes.new("ShaderNodeSeparateXYZ")
        links.new(coord.outputs["Object"], split.inputs[0])
        # a ray: bright at the source (z = 0), gone at z = 1, soft across x in [-1, 1]
        across = nodes.new("ShaderNodeMath")
        across.operation = "ABSOLUTE"
        links.new(split.outputs["X"], across.inputs[0])
        along = nodes.new("ShaderNodeMath")
        along.operation = "MAXIMUM"
        links.new(split.outputs["Z"], along.inputs[0])
        links.new(across.outputs[0], along.inputs[1])
        distance = along.outputs[0]
    invert = nodes.new("ShaderNodeMath")
    invert.operation = "SUBTRACT"
    invert.use_clamp = True
    invert.inputs[0].default_value = 1.0
    links.new(distance, invert.inputs[1])
    power_node = nodes.new("ShaderNodeMath")
    power_node.operation = "POWER"
    power_node.inputs[1].default_value = falloff
    links.new(invert.outputs[0], power_node.inputs[0])
    gain = nodes.new("ShaderNodeMath")
    gain.operation = "MULTIPLY"
    links.new(power_node.outputs[0], gain.inputs[0])
    links.new(info.outputs["Alpha"], gain.inputs[1])
    gain2 = nodes.new("ShaderNodeMath")
    gain2.operation = "MULTIPLY"
    gain2.inputs[1].default_value = power
    links.new(gain.outputs[0], gain2.inputs[0])
    tint = nodes.new("ShaderNodeMixRGB")
    tint.blend_type = "MULTIPLY"
    tint.inputs[0].default_value = 1.0
    tint.inputs[1].default_value = (*col(role), 1)
    links.new(info.outputs["Color"], tint.inputs[2])
    emission = nodes.new("ShaderNodeEmission")
    links.new(tint.outputs["Color"], emission.inputs["Color"])
    links.new(gain2.outputs[0], emission.inputs["Strength"])
    clear = nodes.new("ShaderNodeBsdfTransparent")
    add = nodes.new("ShaderNodeAddShader")
    links.new(clear.outputs[0], add.inputs[0])
    links.new(emission.outputs[0], add.inputs[1])
    links.new(add.outputs[0], out.inputs["Surface"])
    return material


def sky_material(stops, name="sky"):
    """Vertical emission gradient. ``stops`` = [(height 0..1, role), ...]; object colour tints it."""
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    coord = nodes.new("ShaderNodeTexCoord")
    split = nodes.new("ShaderNodeSeparateXYZ")
    links.new(coord.outputs["Generated"], split.inputs[0])
    ramp = nodes.new("ShaderNodeValToRGB")
    elements = ramp.color_ramp.elements
    while len(elements) < len(stops):
        elements.new(0.5)
    for element, (position, role) in zip(elements, stops):
        element.position = position
        element.color = (*col(role), 1)
    links.new(split.outputs["Z"], ramp.inputs[0])
    grain = nodes.new("ShaderNodeTexNoise")
    grain.inputs["Scale"].default_value = 90.0
    wash = nodes.new("ShaderNodeTexNoise")
    wash.inputs["Scale"].default_value = 2.2
    wash.inputs["Detail"].default_value = 4.0
    mix = nodes.new("ShaderNodeMixRGB")
    mix.blend_type = "MULTIPLY"
    mix.inputs[0].default_value = 0.22
    links.new(ramp.outputs["Color"], mix.inputs[1])
    links.new(grain.outputs["Fac"], mix.inputs[2])
    mix2 = nodes.new("ShaderNodeMixRGB")
    mix2.blend_type = "OVERLAY"
    mix2.inputs[0].default_value = 0.20
    links.new(mix.outputs[0], mix2.inputs[1])
    links.new(wash.outputs["Fac"], mix2.inputs[2])
    info = nodes.new("ShaderNodeObjectInfo")
    tint = nodes.new("ShaderNodeMixRGB")
    tint.blend_type = "MULTIPLY"
    tint.inputs[0].default_value = 1.0
    links.new(mix2.outputs[0], tint.inputs[1])
    links.new(info.outputs["Color"], tint.inputs[2])
    emission = nodes.new("ShaderNodeEmission")
    links.new(tint.outputs[0], emission.inputs["Color"])
    links.new(emission.outputs[0], out.inputs["Surface"])
    return material


# ----------------------------------------------------------------------------- geometry

def curve(points, resolution=6, closed=False):
    """Catmull-Rom through the points."""
    points = list(points)
    padded = [points[-1], *points, points[0], points[1]] if closed else [points[0], *points, points[-1]]
    out = []
    for a, b, c, d in zip(padded, padded[1:], padded[2:], padded[3:]):
        for step in range(resolution):
            u = step / resolution
            out.append(tuple(
                0.5 * ((2 * B) + (-A + C) * u + (2 * A - 5 * B + 4 * C - D) * u * u
                       + (-A + 3 * B - 3 * C + D) * u * u * u)
                for A, B, C, D in zip(a, b, c, d)))
    return out if closed else out + [points[-1]]


def stroke(points, width, end_width=None):
    left, right = [], []
    end_width = width if end_width is None else end_width
    count = len(points)
    for i, (x, z) in enumerate(points):
        a, b = points[max(0, i - 1)], points[min(count - 1, i + 1)]
        dx, dz = b[0] - a[0], b[1] - a[1]
        norm = math.hypot(dx, dz) or 1.0
        radius = (width + (end_width - width) * i / max(1, count - 1)) / 2
        ox, oz = -dz / norm * radius, dx / norm * radius
        left.append((x + ox, z + oz))
        right.append((x - ox, z - oz))
    return left + right[::-1]


def oval(x, z, rx, rz=None, angle=0.0, steps=28):
    rz = rx if rz is None else rz
    ca, sa = math.cos(angle), math.sin(angle)
    return [(x + rx * math.cos(a) * ca - rz * math.sin(a) * sa, z + rx * math.cos(a) * sa + rz * math.sin(a) * ca)
            for a in (i * math.tau / steps for i in range(steps))]


def rect(x0, z0, x1, z1):
    return [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]


def blob(points, resolution=6):
    return curve(points, resolution, closed=True)


def place(points, x=0.0, z=0.0, scale=1.0, flip=1, angle=0.0):
    ca, sa = math.cos(angle), math.sin(angle)
    return [(x + (px * ca - pz * sa) * scale * flip, z + (px * sa + pz * ca) * scale) for px, pz in points]


def depth_scale(depth):
    return (depth + REF) / REF


def to_world(x, z, depth):
    s = depth_scale(depth)
    return Vector((CENTER[0] + (x - CENTER[0]) * s, depth, CENTER[1] + (z - CENTER[1]) * s))


def _mesh(name, shapes):
    vertices, faces = [], []
    for points in shapes:
        points = list(points)
        if len(points) < 3:
            continue
        area = sum(x0 * z1 - x1 * z0 for (x0, z0), (x1, z1) in zip(points, points[1:] + points[:1]))
        if area < 0:
            points.reverse()
        first = len(vertices)
        vertices.extend((x, 0.0, z) for x, z in points)
        faces.append(list(range(first, len(vertices))))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    return mesh


def paper(name, shapes, depth, role, thickness=0.03, glow=0.0, parent=None, origin=None, shadow=True,
          material=None, self_light=0.045):
    """Cut ``shapes`` (canvas coordinates) from one sheet at ``depth``.

    With ``parent`` the shapes are in the parent's local plane and ``depth`` is a small local offset
    toward the camera. ``origin`` moves the object's pivot (same coordinate system as the shapes).
    """
    ox, oz = origin or (0.0, 0.0)
    obj = bpy.data.objects.new(name, _mesh(name, [[(x - ox, z - oz) for x, z in points] for points in shapes]))
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(material or paper_material(role, glow, self_light))
    if parent is None:
        s = depth_scale(depth)
        obj.location = to_world(ox, oz, depth)
        obj.scale = (s, 1.0, s)
    else:
        obj.parent = parent
        obj.location = (ox, -depth, oz)
    if thickness:
        solid = obj.modifiers.new("stock", "SOLIDIFY")
        solid.thickness = thickness
        solid.offset = -1.0
        if thickness >= 0.02:
            edge = obj.modifiers.new("edge", "BEVEL")
            edge.width = thickness * 0.3
            edge.segments = 2
            edge.limit_method = "ANGLE"
    obj.visible_shadow = shadow and glow == 0.0
    return obj


def empty(name, x, z, depth, scale=1.0, parent=None):
    """A puppet root. Its children are drawn in local units and inherit the depth scaling."""
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    if parent is None:
        s = depth_scale(depth) * scale
        obj.location = to_world(x, z, depth)
        obj.scale = (s, s, s)
    else:
        obj.parent = parent
        obj.location = (x, -depth, z)
        obj.scale = (scale, scale, scale)
    obj["depth"] = depth
    obj["size"] = scale
    obj["x"], obj["z"] = x, z
    return obj


def adopt(name, x, z, depth, objects):
    """Give loose sheets (or lights) one root at canvas (x, z) so the group can move, grow or turn as one thing."""
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    root.location = to_world(x, z, depth)
    bpy.context.view_layer.update()
    inverse = root.matrix_world.inverted()
    for obj in objects:
        if obj.parent is None and obj is not root:
            obj.parent = root
            obj.matrix_parent_inverse = inverse
    root["depth"], root["size"], root["x"], root["z"] = depth, 1.0, x, z
    return root


def objects_in(made):
    """Every Blender object inside whatever an asset builder returned (object, list or dict)."""
    found = []
    if isinstance(made, bpy.types.Object):
        found.append(made)
    elif isinstance(made, dict):
        for value in made.values():
            found += objects_in(value)
    elif isinstance(made, (list, tuple)):
        for value in made:
            found += objects_in(value)
    return found


def move(obj, x, z):
    """Reposition a root object in canvas coordinates, keeping its depth layer."""
    obj.location = to_world(x, z, obj["depth"])


def glow_card(name, x, z, depth, radius, role, power=2.0, falloff=2.0, parent=None, aspect=1.0):
    mesh = _mesh(name, [rect(-1, -1, 1, 1)])
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(glow_material(role, power, falloff))
    if parent is None:
        s = depth_scale(depth) * radius
        obj.location = to_world(x, z, depth)
        obj.scale = (s * aspect, 1.0, s)
    else:
        obj.parent = parent
        obj.location = (x, -depth, z)
        obj.scale = (radius * aspect, 1.0, radius)
    obj.visible_shadow = False
    return obj


def ray(name, x, z, depth, length, width, angle, role="glory", power=1.2, falloff=1.4, parent=None):
    """A soft wedge of light starting at (x, z) and pointing along ``angle`` (0 = straight down)."""
    mesh = _mesh(name, [[(-0.12, 0.0), (0.12, 0.0), (1.0, 1.0), (-1.0, 1.0)]])
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(glow_material(role, power, falloff, "ray"))
    if parent is None:
        s = depth_scale(depth)
        obj.location = to_world(x, z, depth)
        obj.scale = (s * width, 1.0, s * length)
    else:
        obj.parent = parent
        obj.location = (x, -depth, z)
        obj.scale = (width, 1.0, length)
    obj.rotation_euler = (0.0, math.pi + angle, 0.0)
    obj.visible_shadow = False
    return obj


# ----------------------------------------------------------------------------- scene, camera, light

def new_scene(exposure=0.0, world=("night", 0.25), look="AgX - Medium High Contrast", samples=24):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.eevee.taa_render_samples = samples
    scene.eevee.use_shadows = True
    scene.eevee.shadow_ray_count = 1
    scene.eevee.shadow_step_count = 6
    scene.eevee.use_gtao = False
    scene.render.resolution_x, scene.render.resolution_y = WIDTH, HEIGHT
    scene.render.resolution_percentage = 100
    scene.render.fps = FPS
    scene.render.film_transparent = False
    scene.render.use_motion_blur = False
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = look
    except TypeError:
        pass
    scene.view_settings.exposure = exposure
    scene.world = bpy.data.worlds.new("ambient")
    scene.world.use_nodes = True
    background = scene.world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value = (*col(world[0]), 1)
    background.inputs["Strength"].default_value = world[1]
    data = bpy.data.cameras.new("camera")
    data.lens = LENS
    if FORMAT == "tall":
        data.sensor_fit = "VERTICAL"
        data.sensor_height = 36.0
    else:
        data.sensor_fit = "HORIZONTAL"
    data.sensor_width = 36.0
    data.clip_start, data.clip_end = 0.5, 400.0
    camera = bpy.data.objects.new("camera", data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    set_camera(scene, 0.0, 4.5, REF)
    return scene


def set_camera(scene, x, z, dist, yaw=0.0, pitch=0.0, roll=0.0, focus=None, fstop=None):
    """Place the camera ``dist`` in front of canvas point (x, z). Smaller ``dist`` is a real dolly-in."""
    camera = scene.camera
    camera.location = (x, -dist, z)
    camera.rotation_euler = (math.pi / 2 + pitch, roll, yaw)
    dof = camera.data.dof
    if fstop:
        dof.use_dof = True
        dof.focus_distance = dist + (focus or 0.0)
        dof.aperture_fstop = fstop
    else:
        dof.use_dof = False


def sun(name, direction, energy, role="moon", angle=0.06):
    data = bpy.data.lights.new(name, "SUN")
    data.energy = energy
    data.color = col(role)
    data.angle = angle
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.rotation_euler = Vector(direction).normalized().to_track_quat("-Z", "Y").to_euler()
    return obj


def point(name, x, z, depth, energy, role="amber", radius=0.25, lift=0.7):
    """A point light floating ``lift`` units in front of the layer at ``depth``."""
    data = bpy.data.lights.new(name, "POINT")
    data.energy = energy
    data.color = col(role)
    data.shadow_soft_size = radius
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.location = to_world(x, z, depth) + Vector((0.0, -lift, 0.0))
    return obj


def area(name, x, z, depth, energy, role, size=6.0, lift=6.0, target=None):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.color = col(role)
    data.size = size
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.location = to_world(x, z, depth) + Vector((0.0, -lift, 0.0))
    aim = to_world(*(target or (x, z)), depth) if target is None or len(target) == 2 else to_world(*target)
    obj.rotation_euler = (aim - obj.location).to_track_quat("-Z", "Y").to_euler()
    return obj


# ----------------------------------------------------------------------------- easing and noise

def smooth(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def ease_out(t):
    t = min(1.0, max(0.0, t))
    return 1 - (1 - t) ** 3


def ease_in(t):
    t = min(1.0, max(0.0, t))
    return t ** 3


def lerp(a, b, t):
    return a + (b - a) * t


def ramp(t, t0, t1):
    """0 before t0, 1 after t1, smooth in between."""
    if t1 <= t0:
        return 1.0 if t >= t1 else 0.0
    return smooth((t - t0) / (t1 - t0))


def pulse(t, t0, t1, fade=0.15):
    return ramp(t, t0, t0 + fade) * (1 - ramp(t, t1 - fade, t1))


def wobble(seconds, seed=0.0, speed=1.0):
    """Smooth pseudo-noise in [-1, 1]."""
    s = seconds * speed
    return (math.sin(s * 1.7 + seed * 12.9) * 0.5 + math.sin(s * 3.1 + seed * 7.3) * 0.3
            + math.sin(s * 5.3 + seed * 3.7) * 0.2)


def flicker(seconds, seed=0.0):
    """Fire-like brightness around 1.0."""
    return 1.0 + 0.16 * wobble(seconds, seed, 5.0) + 0.08 * math.sin(seconds * 23.0 + seed * 5.0)


def rng(seed):
    return random.Random(seed)
