"""The Door That Kept the Apologies, staged as a miniature shadow theater."""

from __future__ import annotations

import math
import random
from functools import partial

import bpy
from mathutils import Vector


SHOTS = {
    "unwritten_threshold": "An unfinished draft inches into the light under a closed door.",
    "practiced_words": "A hand revises the apology late at a sloping writing table.",
    "paper_months": "Months of drafts fan out against a wall like cut-paper moths.",
    "upstairs_at_dawn": "The daughter crosses a high stairwell in an oblique shaft of dawn.",
    "knuckles_hover": "A suspended fist gathers the resolve to knock.",
    "light_yields": "The door swings inward and warm light takes its place.",
    "the_second_cup": "The father's hand brings a second cup into a small pool of dawn light.",
    "words_out_loud": "Two profiles share the open doorway and the first honest words.",
    "quiet_after": "An empty envelope is left in the quiet morning light.",
}

ASSETS = {
    "arched_doorway": "Stacked jambs, a paneled door on a hinge, brass hardware, and a cut-light reveal.",
    "folded_letter": "A score-folded, dog-eared envelope with direction, scale, and ink options.",
    "paper_fan": "A staggered collection of reoriented drafts for compressed time.",
    "switchback_stair": "Stair treads, a cast silhouette, and staggered iron rails.",
    "dawn_window": "A lit rounded opening with crossbars and a stained plaster backing.",
    "walking_profile": "A coat-clad silhouette walker with independently staged limbs.",
    "listening_profiles": "Large opposing profiles with paper-cut hair, hands and clothing.",
    "knocking_hand": "A raked-light fist, coat cuff, and lowering wrist for a threshold beat.",
    "cup_pair": "Two folded-stock cups and their handles, rims, and washed reflections.",
}

PALETTE = {
    "ink": "#160F1C",
    "near": "#241A2A",
    "mulberry": "#392A3C",
    "frame": "#4E3B4E",
    "timber": "#584151",
    "edge": "#816473",
    "plaster": "#675461",
    "haze": "#9D8290",
    "cold_paper": "#AC9295",
    "paper": "#BEA18F",
    "ivory": "#E6C7A0",
    "amber": "#CD945F",
    "sun": "#FFDEAA",
    "brass": "#AD775A",
    "rose": "#D1A498",
}


def linear_color(hex_color):
    channels = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in channels)


def stock(role):
    """Layer pigment, paper fibers and relief onto a named cutout stock."""
    name = f"Fallem shadow theater | {role}"
    material = bpy.data.materials.get(name)
    if material is not None:
        return material
    color = linear_color(PALETTE[role])
    material = bpy.data.materials.new(name)
    material.diffuse_color = (*color, 1)
    material.use_nodes = True
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    surface = nodes.get("Principled BSDF")
    point = nodes.new("ShaderNodeNewGeometry")
    grain = nodes.new("ShaderNodeTexNoise")
    grain.inputs["Scale"].default_value = 21
    grain.inputs["Detail"].default_value = 2
    fiber = nodes.new("ShaderNodeTexNoise")
    fiber.inputs["Scale"].default_value = 173
    fiber.inputs["Detail"].default_value = 1
    fleck = nodes.new("ShaderNodeVectorMath")
    fleck.operation = "MULTIPLY"
    fleck.inputs[1].default_value = (0.79, 1.0, 2.2)
    pigment = nodes.new("ShaderNodeValToRGB")
    for i, scale, threshold in ((0, 0.62, 0.15), (1, 1.22, 0.85)):
        stop = pigment.color_ramp.elements[i]
        stop.position = threshold
        stop.color = (*(min(component * scale, 1) for component in color), 1)
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.24
    bump.inputs["Distance"].default_value = 0.018
    links.new(point.outputs["Position"], grain.inputs["Vector"])
    links.new(point.outputs["Position"], fleck.inputs[0])
    links.new(fleck.outputs["Vector"], fiber.inputs["Vector"])
    links.new(grain.outputs["Fac"], pigment.inputs["Fac"])
    links.new(fiber.outputs["Fac"], bump.inputs["Height"])
    links.new(pigment.outputs["Color"], surface.inputs["Base Color"])
    links.new(pigment.outputs["Color"], surface.inputs["Emission Color"])
    links.new(bump.outputs["Normal"], surface.inputs["Normal"])
    surface.inputs["Roughness"].default_value = 0.88
    surface.inputs["Specular IOR Level"].default_value = 0.16
    surface.inputs["Emission Strength"].default_value = 0.47 if role in {"sun", "ivory"} else 0.23
    return material


def card(name, shapes, depth, role, thickness=0.024):
    """Cut one or more plates in local X/Z with a material and real edge depth."""
    vertices, faces = [], []
    for points in shapes:
        signed_area = sum(x0 * z1 - x1 * z0 for (x0, z0), (x1, z1) in zip(points, points[1:] + points[:1]))
        oriented = points if signed_area > 0 else list(reversed(points))
        first = len(vertices)
        vertices.extend((x, depth, z) for x, z in oriented)
        faces.append(list(range(first, len(vertices))))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    mesh.materials.append(stock(role))
    if thickness > 0:
        solid = obj.modifiers.new("Cut edge", "SOLIDIFY")
        solid.thickness = thickness
        solid.offset = -0.7
    return obj


def oval(x, z, width, height, phase=0.0, samples=48):
    return [
        (x + width * math.cos(i * math.tau / samples + phase),
         z + height * math.sin(i * math.tau / samples + phase))
        for i in range(samples)
    ]


def panel(x0, x1, z0, z1):
    return [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]


def stroke(points, width):
    left, right = [], []
    for i, (x, z) in enumerate(points):
        start, end = points[max(0, i - 1)], points[min(i + 1, len(points) - 1)]
        dx, dz = end[0] - start[0], end[1] - start[1]
        half = width * 0.5 / max(0.001, math.hypot(dx, dz))
        left.append((x - dz * half, z + dx * half))
        right.append((x + dz * half, z - dx * half))
    return left + right[::-1]


def transform(points, x, z, scale=1.0, angle=0.0, facing=1.0):
    c, s = math.cos(angle), math.sin(angle)
    return [(x + scale * (px * facing * c - pz * s), z + scale * (px * facing * s + pz * c))
            for px, pz in points]


def put(shape, child=None):
    if child is not None:
        shape.parent = child
    return shape


def group(name, x=0.0, y=0.0, z=0.0):
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    obj.location = (x, y, z)
    return obj


def broad_light(name, source, target, watts, size, tone):
    light = bpy.data.lights.new(name, "AREA")
    light.energy = watts
    light.size = size
    light.color = linear_color(tone)
    obj = bpy.data.objects.new(name, light)
    bpy.context.collection.objects.link(obj)
    obj.location = source
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()
    return obj


def stage(x, z, span, dawn=0.0, skew=0.0):
    scene = bpy.context.scene
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = 0.18
    scene.world = bpy.data.worlds.new("Shadow theater black box")
    scene.world.use_nodes = True
    ambient = scene.world.node_tree.nodes.get("Background")
    ambient.inputs["Color"].default_value = (*linear_color("#59455C"), 1)
    ambient.inputs["Strength"].default_value = 0.13
    lens = bpy.data.cameras.new("Stage aperture")
    lens.type = "ORTHO"
    lens.ortho_scale = span
    lens.sensor_fit = "VERTICAL"
    camera = bpy.data.objects.new("Stage aperture", lens)
    bpy.context.collection.objects.link(camera)
    camera.location = (x + skew, -23.0, z + 0.17)
    camera.rotation_euler = (Vector((x, 0.0, z)) - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera["review_focus_distance"] = 23.0
    scene.camera = camera
    broad_light("Raking paper light", (-3.8, -5.3, 7.1), (x, 0, z), 850 + 410 * dawn, 6.0, "#F8CDCC")
    broad_light("Return from stage left", (5.8, -7.0, 3.1), (x, 0, z), 365 + 785 * dawn, 5.0, "#FFE5BA")


def plaster(z=2.9, role="frame", seed=49):
    card("Full-stage plaster", [panel(-12, 12, -9, 13)], 2.6, role)
    rng = random.Random(seed)
    scores, flecks = [], []
    for _ in range(190):
        x0 = rng.uniform(-4.8, 4.8)
        z0 = rng.uniform(z - 4.4, z + 4.4)
        length = rng.uniform(0.02, 0.31)
        if rng.uniform(0, 1) < 0.61:
            scores.append(stroke([(x0, z0), (x0 + length, z0 + length / 6)], rng.uniform(0.003, 0.010)))
        else:
            flecks.append(oval(x0, z0, length / 9, length / 12, samples=6))
    card("Broken trowel marks", scores, 2.58, "timber", 0)
    card("Pinholes in plaster", flecks, 2.57, "mulberry", 0)


def arch_curve(x, top, half, rise):
    return [(x + half * math.cos(i * math.pi / 36), top + rise * math.sin(i * math.pi / 36)) for i in range(37)]


def arch_ring(x, base, top, half, rise, wall):
    inner = [(x + half, base), *arch_curve(x, top, half, rise), (x - half, base)]
    outer = [(x + half + wall, base), *arch_curve(x, top, half + wall, rise + wall), (x - half - wall, base)]
    return [outer + inner[::-1]]


def crossbar_shadow(x, z, depth, scale=1.0, angle=0.0, role="near"):
    bars = [
        [(-2.98, -0.34), (-1.05, 2.88), (-0.87, 2.87), (-2.54, -0.70)],
        [(-1.92, -0.84), (-0.10, 3.0), (0.07, 2.99), (-1.39, -0.96)],
        [(0.21, -1.25), (1.12, 2.9), (1.28, 2.90), (0.78, -1.28)],
        [(1.77, -1.35), (2.37, 2.75), (2.56, 2.74), (2.41, -1.51)],
    ]
    return card("Passing shadows of ironwork", [transform(points, x, z, scale, angle) for points in bars], depth, role)


def arched_doorway(x=0.0, floor=0.0, width=2.01, crown=4.13, warm=False):
    half = width * 0.5
    height = crown - floor
    room = [(x - half, floor), (x + half, floor), *arch_curve(x, crown, half, 0.52)]
    card("Dark backing behind door", [room], 1.28, "amber" if warm else "near")
    if warm:
        card("Inner vellum wall", [panel(x - half, x + half, floor + 0.07, crown - 0.15)], 1.24, "ivory")
        crossbar_shadow(x - 0.10, floor + 0.65, 1.21, 0.62, -0.16, "amber")
    for offset, width_add, role in ((0.88, 0.40, "mulberry"), (0.61, 0.26, "frame"), (0.40, 0.09, "edge")):
        card(f"Arch reveal {role}", arch_ring(x, floor - 0.18, crown, half + width_add, 0.52, 0.16), offset, role)
    door = group("Door hinge", x - half, 0.18, floor + 0.11)
    outline = [(0.0, 0.0), (width - 0.035, 0.008), *arch_curve(half - 0.022, height - 0.13, half - 0.02, 0.50)]
    put(card("Hinged timber slab", [outline], 0, "near", 0.10), door)
    for number, (z0, z1) in enumerate(((0.30, 1.48), (1.67, 3.24))):
        outer = panel(0.16, width - 0.15, z0, z1)
        inset = panel(0.22, width - 0.22, z0 + 0.065, z1 - 0.065)
        put(card(f"Scored frame {number}", [outer], -0.09, "frame"), door)
        put(card(f"Dark inset {number}", [inset], -0.12, "timber"), door)
        lines = [
            stroke([(0.28, h), (width - 0.31, h + 0.02)], 0.006)
            for h in (z0 + 0.17, z0 + 0.24, z0 + 0.33, z0 + 0.69, z0 + 0.74)
        ]
        put(card(f"Scuffs in door {number}", lines, -0.15, "frame", 0), door)
    brass_x = width - 0.20
    put(card("Rubbing around keyhole", [oval(brass_x, 1.63, 0.10, 0.19)], -0.11, "brass"), door)
    put(card("Cut brass latch", [oval(brass_x - 0.03, 1.69, 0.045, 0.05)], -0.155, "ivory"), door)
    put(card("Lock recess detail", [oval(brass_x, 1.58, 0.027, 0.038)], -0.156, "near"), door)
    card("Stone threshold", [panel(x - width * 0.68, x + width * 0.68, floor - 0.065, floor + 0.019)], -0.20, "edge")
    card("Light cut under the door", [panel(x - half + 0.028, x + half - 0.045, floor + 0.025, floor + 0.09)], 0.035, "sun")
    return door


def folded_letter(name, x, z, depth, scale=1.0, angle=0.0, role="paper", creased=False):
    anchor = group(name, x, depth, z)
    outline = [(-0.66, -0.36), (0.61, -0.35), (0.68, -0.30), (0.67, 0.34), (-0.61, 0.37), (-0.65, 0.17)]
    front = [(-0.62, 0.33), (0.01, -0.12), (0.65, 0.31), (0.59, 0.36)]
    seams = [[(-0.65, -0.32), (-0.19, -0.035)], [(0.64, -0.30), (0.26, 0.062)]]
    layers = (("Envelope stock", [outline], 0, role),
              ("Folded flap", [front], -0.04, "ivory" if role == "paper" else "paper"),
              ("Scored interior folds", [stroke(line, 0.012) for line in seams], -0.043, "edge"))
    for label, shapes, y, pigment in layers:
        put(card(label, [transform(shape, 0, 0, scale, angle) for shape in shapes], y, pigment), anchor)
    if creased:
        lines = [stroke([(-0.47, 0.26), (-0.42, 0.19), (-0.44, -0.09)], 0.014),
                 stroke([(0.51, 0.15), (0.49, 0.064), (0.58, -0.09)], 0.009)]
        put(card("Dents from repeated folding", [transform(line, 0, 0, scale, angle) for line in lines],
                 -0.047, "haze"), anchor)
    return anchor


def writing_hand(x, z, scale=1.0, depth=-0.9):
    contour = [(-0.91, -0.67), (-0.67, -0.31), (-0.52, -0.24), (-0.42, -0.11), (-0.28, 0.09),
               (-0.12, 0.15), (0.07, 0.19), (0.24, 0.13), (0.51, 0.07), (0.48, 0.012),
               (0.24, 0.035), (0.11, -0.036), (-0.04, -0.12), (0.10, -0.20), (0.31, -0.19),
               (0.39, -0.25), (0.29, -0.32), (0.09, -0.32), (-0.16, -0.28), (-0.42, -0.49), (-0.58, -0.80)]
    card("Hand practicing a letter", [transform(contour, x, z, scale)], depth, "near")
    card("Pen body and nib", [transform(stroke([(-0.30, 0.38), (0.56, -0.48)], 0.051), x, z, scale)],
         depth + 0.08, "near")
    card("Exposed nib", [transform([(0.48, -0.42), (0.54, -0.53), (0.63, -0.61), (0.59, -0.50)], x, z, scale)],
         depth + 0.07, "brass")
    card("Lit cuff seam", [transform(stroke([(-0.78, -0.59), (-0.57, -0.48), (-0.52, -0.55)], 0.021), x, z, scale)],
         depth - 0.02, "edge")


def drafted_page(name, x, z, scale=1.0, angle=0.0, depth=0.4, seed=16, role="paper"):
    outline = [(-0.61, -0.52), (0.54, -0.58), (0.61, 0.56), (-0.49, 0.58), (-0.60, 0.47)]
    card(name, [transform(outline, x, z, scale, angle)], depth, role)
    rng = random.Random(seed)
    glyphlines = []
    for row in range(7):
        offset = 0.38 - row * 0.104
        line = [(-0.42 + j * 0.099, offset + rng.uniform(-0.013, 0.015)) for j in range(rng.randrange(4, 9))]
        glyphlines.append(stroke(line, rng.uniform(0.008, 0.013)))
    glyphlines.extend([stroke([(-0.44, -0.13), (0.31, -0.11)], 0.016),
                       stroke([(-0.45, -0.18), (0.34, -0.21)], 0.012)])
    card(f"{name} ink traces", [transform(line, x, z, scale, angle) for line in glyphlines], depth - 0.03,
         "timber", 0)


def paper_fan(x=0.0, z=0.0):
    for i, (dx, dz, turn, scale, role) in enumerate((
        (0.80, 0.81, -0.24, 0.87, "edge"),
        (0.38, 0.94, 0.23, 1.03, "haze"),
        (-0.31, 0.59, 0.61, 1.08, "cold_paper"),
        (-0.66, 0.23, 0.84, 1.23, "haze"),
        (0.58, 0.19, -0.41, 1.16, "cold_paper"),
        (0.18, -0.25, -0.14, 1.37, "paper"),
    )):
        drafted_page(f"Discarded draft {i + 1}", x + dx, z + dz, scale, turn, 0.6 - i * 0.09, 21 + i, role)
    folded_letter("Draft with folded corner", x - 0.3, z - 0.52, -0.2, 1.08, 0.16, creased=True)


def dawn_window(x, z, width, height, depth=1.9, radius=0.24):
    x0, x1, z0, z1 = x - width / 2, x + width / 2, z - height / 2, z + height / 2
    rounded = [(x0, z0), (x1, z0), *arch_curve(x, z1 - width * radius, width / 2, width * radius)]
    card("Wash around stairwell window", [transform(rounded, -x * 0.075, -z * 0.075, 1.15)], depth + 0.06, "haze")
    card("Card of morning light", [rounded], depth, "ivory")
    card("Window crossbars", [
        panel(x - width * 0.025, x + width * 0.025, z0, z1 + 0.01),
        panel(x0, x1, z - height * 0.02, z + height * 0.027),
        panel(x0, x1, z0 - 0.07, z0 + 0.02),
    ], depth - 0.04, "timber")
    card("Window mullion edge", [panel(x - width * 0.022, x - width * 0.012, z0, z1)], depth - 0.07, "haze")


def switchback_stair(x, z, steps=9, run=0.52, rise=0.34):
    edge = [(x, z)]
    for i in range(steps):
        edge.extend([(x + (i + 1) * run, z + i * rise), (x + (i + 1) * run, z + (i + 1) * rise)])
    edge.append((x + (steps + 2) * run, edge[-1][1]))
    card("Shadows behind the stair", [transform(edge + [(edge[-1][0], -5), (x, -5)], 0.30, 0.21)], 1.60, "mulberry")
    card("Full stair carcass", [edge + [(edge[-1][0], -5), (x, -5)]], 0.36, "near")
    treads = []
    for i in range(steps):
        a, b = edge[2 * i:2 * i + 2]
        treads.append(stroke([(a[0] + 0.01, a[1] - 0.019), (b[0] + 0.039, b[1] - 0.016)], 0.041))
    card("Lit edge of each tread", treads, 0.31, "edge")
    rail = [(x, z + 0.85), (x + steps * run, z + steps * rise + 0.93), (edge[-1][0], z + steps * rise + 0.93)]
    posts = [stroke([(x + i * run, z + i * rise - 0.04), (x + i * run, z + i * rise + 0.87)], 0.055)
             for i in range(steps + 1)]
    card("Inner iron stair rail", [stroke(rail, 0.07), *posts], 0.17, "frame")
    card("Foreground iron stair rail", [stroke(rail, 0.092), *posts], -0.36, "ink")


_PROFILE = [(-0.34, -0.45), (-0.22, -0.29), (-0.25, -0.04), (-0.29, 0.21), (-0.22, 0.46), (-0.02, 0.55),
            (0.16, 0.47), (0.23, 0.33), (0.24, 0.22), (0.36, 0.11), (0.375, 0.051), (0.265, 0.015),
            (0.28, -0.07), (0.22, -0.11), (0.24, -0.172), (0.18, -0.23), (0.04, -0.25), (0.045, -0.46)]


def profile_face(name, x, z, scale, depth, facing=1, elder=False, anchor=None):
    contour = list(_PROFILE)
    if elder:
        contour[0:7] = [(-0.32, -0.44), (-0.26, -0.22), (-0.32, 0.02), (-0.31, 0.26), (-0.19, 0.49),
                        (0.025, 0.52), (0.22, 0.43)]
        contour[13:18] = [(0.284, -0.08), (0.24, -0.22), (0.14, -0.35), (-0.026, -0.43), (-0.028, -0.49)]
    put(card(name, [transform(contour, x, z, scale, facing=facing)], depth, "near"), anchor)
    if not elder:
        bun = oval(-0.33, 0.20, 0.22, 0.26, samples=24)
        hair = stroke([(-0.36, 0.43), (-0.16, 0.49), (0.012, 0.44), (0.20, 0.31)], 0.116)
        put(card("Tied-back hair cutout", [transform(shape, x, z, scale, facing=facing) for shape in (bun, hair)],
                 depth - 0.035, "ink"), anchor)
    accent = [stroke([(-0.126, 0.24), (-0.014, 0.29), (0.13, 0.25)], 0.013),
              stroke([(0.17, 0.16), (0.214, 0.139), (0.19, 0.124)], 0.017)]
    put(card("Folds of temple and brow", [transform(line, x, z, scale, facing=facing) for line in accent],
             depth - 0.045, "timber", 0), anchor)


def walking_profile(x, z, scale=1.0, depth=-0.10):
    anchor = group("Daughter climbing", x, depth, z)
    profile_face("Traveling profile", 0.063, 1.48, 0.38, -0.029, anchor=anchor)
    skirt = [(-0.19, 0.65), (-0.30, 0.39), (0.11, 0.37), (0.22, 0.55), (0.17, 0.96), (0.20, 1.18),
             (0.05, 1.35), (-0.11, 1.34), (-0.22, 1.21), (-0.24, 1.00)]
    put(card("Long coat of the traveler", [skirt], 0, "near"), anchor)
    put(card("Lit collar and belt", [stroke([(-0.096, 1.23), (0.085, 1.15), (0.185, 1.21)], 0.024),
                                    stroke([(-0.192, 0.96), (0.139, 0.91)], 0.029)], -0.033, "edge"), anchor)
    for index, name in enumerate(("Near leg", "Far leg")):
        leg = put(group(name, index * 0.09 - 0.07, (0.5 - index) * -0.032, 0.49), anchor)
        outline = [(-0.055, 0.04), (0.065, 0.038), (0.052, -0.25), (0.117, -0.39), (0.22, -0.42),
                   (0.225, -0.48), (0.03, -0.48), (-0.066, -0.29)]
        put(card(f"Coat and boot {index}", [outline], 0, "ink" if index == 0 else "frame"), leg)
    arm = put(group("Sleeve counterweight", -0.05, -0.06, 1.24), anchor)
    put(card("Cutout sleeve", [stroke([(-0.001, 0.00), (0.067, -0.185), (0.21, -0.241)], 0.105)], 0, "ink"), arm)
    anchor.scale = (scale,) * 3
    return anchor


def knocking_hand(x, z, scale=1.0, depth=-0.18):
    anchor = group("Waiting fist pivot", x, depth, z)
    outline = [(-1.06, -0.69), (-0.63, -0.36), (-0.47, -0.28), (-0.26, -0.06), (-0.22, 0.02),
               (-0.12, 0.11), (0.06, 0.17), (0.20, 0.141), (0.31, 0.073), (0.37, -0.025),
               (0.335, -0.145), (0.236, -0.18), (0.178, -0.25), (0.093, -0.298),
               (-0.07, -0.258), (-0.24, -0.35), (-0.55, -0.59), (-0.72, -0.78)]
    cutlight = [
        stroke([(-0.25, -0.09), (-0.15, 0.004), (0.04, 0.10), (0.19, 0.10)], 0.018),
        stroke([(0.16, 0.057), (0.198, 0.005), (0.214, -0.052)], 0.018),
        stroke([(0.215, 0.074), (0.253, 0.020), (0.266, -0.044)], 0.013),
        stroke([(0.268, 0.048), (0.301, -0.008), (0.309, -0.058)], 0.011),
    ]
    cuff = [(-0.89, -0.72), (-0.50, -0.35), (-0.33, -0.47), (-0.70, -0.82)]
    for label, shapes, y, role in (("Waiting fist", [outline], 0.0, "near"),
                                    ("Raked edge of the knuckles", cutlight, -0.034, "haze"),
                                    ("Frayed wool cuff", [cuff], -0.05, "ink")):
        put(card(label, [transform(points, 0, 0, scale) for points in shapes], y, role), anchor)
    return anchor


def listening_profiles(x=0.0, z=2.50, scale=1.0):
    for i, (offset, face, elder, coat) in enumerate(((-0.84, 1, False, "mulberry"), (0.79, -1, True, "frame"))):
        person_x = x + offset * scale
        face_scale = 1.36 * scale
        anchor = group(f"{'Father' if elder else 'Daughter'} listening", person_x, -0.52 - i * 0.02, z)
        profile_face("Listening face cutout", 0.0, 0.0, face_scale, -0.045, face, elder, anchor)
        shoulders = [(-1.48, -1.96), (-1.28, -1.18), (-0.72, -0.75), (-0.35, -0.59), (-0.18, -0.46),
                     (0.115, -0.49), (0.28, -0.69), (0.65, -1.01), (0.86, -1.80)]
        seam = stroke([(-0.17, -0.52), (0.21, -0.76), (0.45, -1.19)], 0.038)
        put(card("Shoulder silhouettes", [transform(shoulders, 0, 0, scale, facing=face)], 0, coat), anchor)
        put(card("Worn lapel edge", [transform(seam, 0, 0, scale, facing=face)], -0.068, "edge"), anchor)
        if i == 0:
            braid = stroke([(-0.224, -0.14), (-0.326, -0.40), (-0.275, -0.71), (-0.356, -0.97)], 0.105)
            put(card("Long braid", [transform(braid, 0, 0, scale)], -0.076, "ink"), anchor)


def branch_shadow(x, z, depth, scale=1.0, facing=1):
    branch = stroke([(-0.16, -1.71), (0.17, -0.91), (0.05, -0.35), (0.26, 0.40), (0.11, 1.10)], 0.045)
    leaves = [branch]
    for i in range(10):
        z0 = -1.18 + i * 0.231
        tip = -1 if i % 2 == 0 else 1
        x0 = 0.13 + math.sin(i * 1.6) * 0.11
        n = 0.34 + 0.17 * math.cos(i * 2.0)
        leaves.append([(x0, z0), (x0 + tip * n * 0.65, z0 + 0.088), (x0 + tip * n, z0 + 0.34),
                       (x0 + tip * n * 0.48, z0 + 0.282)])
    return card("Cut-paper plant silhouette", [transform(points, x, z, scale, facing=facing) for points in leaves],
                depth, "near")


def paper_cup(x, z, depth, scale=1.0, facing=1, role="frame"):
    side = [(-0.22, 0.36), (0.23, 0.37), (0.196, 0.114), (0.125, 0.025), (-0.159, 0.025), (-0.201, 0.113)]
    arm = stroke([(0.187, 0.30), (0.318, 0.307), (0.356, 0.212), (0.285, 0.13), (0.167, 0.126)], 0.052)
    rim = oval(0.002, 0.363, 0.228, 0.043)
    dark = oval(0.003, 0.372, 0.183, 0.029)
    glint = stroke([(-0.165, 0.293), (-0.145, 0.11), (-0.109, 0.07)], 0.025)
    for name, shapes, delta, pigment in (("Cup board and handle", [side, arm], 0.0, role),
                                         ("Rim and side highlight", [rim, glint], -0.040, "ivory"),
                                         ("Inside the cup", [dark], -0.065, "near")):
        card(name, [transform(shape, x, z, scale, facing=facing) for shape in shapes], depth + delta, pigment)


def cup_pair(x=0.0, z=0.0, depth=0.0, scale=1.0):
    paper_cup(x - 0.34 * scale, z, depth, 0.95 * scale, -1, "timber")
    paper_cup(x + 0.37 * scale, z + 0.059 * scale, depth + 0.078, 0.88 * scale, 1, "edge")


ASSET_FACTORIES = {
    "arched_doorway": partial(arched_doorway, warm=True),
    "folded_letter": partial(folded_letter, "Folded shadow theater letter", 0.0, 0.0, 0.0, creased=True),
    "paper_fan": paper_fan,
    "switchback_stair": partial(switchback_stair, -2.2, 0.0),
    "dawn_window": partial(dawn_window, 0.0, 1.70, 1.80, 3.40, 0.0),
    "walking_profile": partial(walking_profile, 0.0, 0.0),
    "listening_profiles": partial(listening_profiles, z=1.75),
    "knocking_hand": partial(knocking_hand, 0.0, 0.0),
    "cup_pair": cup_pair,
}


def unwritten_threshold():
    stage(-0.095, 2.39, 6.25, skew=-0.23)
    plaster(2.6, "frame")
    arched_doorway(-0.03, floor=0.37)
    card("Bare stairwell floor", [[(-7, -3), (7, -3), (4.8, 0.36), (-5.6, 0.36)]], 0.72, "near")
    card("Faint wedge on the floor", [[(-1.0, 0.39), (0.97, 0.38), (1.72, -1.14), (-1.87, -1.14)]], -0.16, "frame")
    card("Polished locks of floor scuffs",
         [stroke([(-2.9, v), (2.8, v * 0.91)], 0.019) for v in (-0.52, -0.74, -1.09, -1.57)],
         -0.168, "mulberry")
    letter = folded_letter("Draft at the threshold", -0.32, 0.04, -0.59, 0.54, -0.11, creased=True)
    letter.scale.z = 0.68
    card("Passing rail at the edge of the frame", [[(-2.9, -0.85), (-2.27, -0.82), (-1.02, 2.55), (-1.12, 2.62)]],
         -0.76, "ink")


def practiced_words():
    stage(0.04, 2.66, 4.81, skew=-0.30)
    plaster(2.9, "mulberry", 122)
    dawn_window(0.74, 4.79, 1.45, 2.82, 1.92)
    card("Side of writing table", [[(-5.0, 2.62), (4.6, 3.57), (5.2, 1.18), (-4.0, 0.51)]], 0.65, "frame")
    card("Sloped desk reflection", [[(-4.9, 2.61), (4.7, 3.60), (4.7, 1.80), (-4.0, 1.12)]], 0.58, "timber")
    card("Ends of the desk planks", [stroke([(-3.0, z), (3.2, z + 0.50)], 0.013) for z in (1.38, 1.51, 1.90, 2.16, 2.44)],
         0.53, "edge")
    folded_letter("Waiting envelope", 0.29, 3.13, -0.027, 0.71, 0.28, "cold_paper")
    drafted_page("Letter being written", 0.31, 2.17, 1.70, 0.10, -0.09, 73, "ivory")
    writing_hand(-0.42, 2.61, 1.47, -0.24)
    card("Cup cutout on desk", [
        [(-1.26, 2.65), (-0.96, 2.67), (-0.99, 2.20), (-1.17, 2.18)],
        stroke([(-0.975, 2.57), (-0.84, 2.55), (-0.844, 2.41), (-1.01, 2.36)], 0.054),
    ], -0.21, "near")
    branch_shadow(1.38, 0.81, -0.76, 0.84, -1)


def paper_months():
    stage(0.0, 2.53, 5.96)
    plaster(2.5, "mulberry", 94)
    card("Soft edge of the old wall light", [oval(0.12, 2.84, 1.58, 2.15)], 2.31, "timber")
    card("Worn oval of late light", [oval(0.16, 2.96, 1.38, 1.97)], 2.25, "plaster")
    crossbar_shadow(-0.25, 2.38, 1.83, 1.16, -0.17, "frame")
    paper_fan(-0.08, 2.66)
    folded_letter("Draft for another day", 0.47, 0.72, -0.12, 0.71, -0.17, "haze", True)
    branch_shadow(-1.61, 1.02, -0.32, 1.23)


def upstairs_at_dawn():
    stage(0.04, 2.77, 6.97, dawn=0.50, skew=0.23)
    plaster(3.0, "plaster", 109)
    card("Side wall under the plaster", [panel(-8, -1.33, -4, 10)], 2.23, "frame")
    dawn_window(0.66, 4.30, 1.88, 3.64, 1.92)
    card("Projected morning light", [[(-2.52, -0.22), (-0.25, 2.60), (1.59, 3.33), (3.06, 1.29)]], 1.80, "haze")
    crossbar_shadow(-0.23, 0.84, 1.68, 0.90, -0.22, "frame")
    switchback_stair(-3.16, 0.35, 12, 0.49, 0.32)
    walking_profile(-0.59, 1.95, 1.06)
    card("Cutaway wall under the last landing", [[(1.73, -0.20), (1.90, 2.45), (3.71, 3.58), (5.0, -2.0)]],
         -0.69, "ink")


def knuckles_hover():
    stage(0.04, 2.35, 4.22, skew=0.22)
    plaster(2.8, "plaster", 118)
    arched_doorway(0.38, floor=0.20, width=2.66, crown=4.83)
    card("Incision of light on the old frame", [
        [(1.75, -0.2), (1.85, -0.24), (1.73, 5.87), (1.68, 5.95)],
    ], -0.24, "brass")
    card("Faint doubled hand shadow", [transform([(-1.29, -0.57), (-0.81, -0.18), (-0.53, 0.17), (-0.16, 0.30),
                                                 (0.01, 0.24), (0.14, 0.073), (-0.09, -0.14), (-0.9, -0.78)],
                                                0.53, 2.64, 1.25)],
         -0.14, "mulberry")
    knocking_hand(0.41, 2.46, 1.47, -0.46)


def light_yields():
    stage(-0.07, 2.54, 6.10, dawn=0.77, skew=-0.24)
    plaster(2.9, "frame", 49)
    arched_doorway(0.03, floor=0.34, width=2.14, warm=True)
    card("New-lit passage tile", [[(-1.00, 0.36), (1.03, 0.36), (2.35, -1.16), (-2.82, -1.14)]], -0.17, "amber")
    flare = card("Morning light opens across tile", [[(0.04, 0.36), (1.04, 0.36), (2.32, -1.16), (0.26, -1.14)]],
                 -0.18, "ivory")
    flare.scale.x = 0.2
    profile_face("Visitor in warm silhouette", -0.93, 2.57, 1.15, -0.66)
    card("Waiting shoulders",
         [[(-2.45, 0.06), (-2.1, 1.36), (-1.26, 2.08), (-0.82, 2.06), (-0.63, 1.65),
           (-0.35, 0.84), (-0.28, -0.63), (-2.6, -0.70)]],
         -0.65, "near")
    card("Seam of the visitor's coat", [stroke([(-1.16, 2.02), (-0.80, 1.76), (-0.65, 1.38)], 0.044)], -0.711, "edge")


def the_second_cup():
    stage(0.015, 2.41, 2.93, dawn=0.78, skew=0.34)
    plaster(2.59, "mulberry", 81)
    card("Round window light on the room wall", [oval(-0.26, 2.76, 0.88, 1.13)], 1.67, "haze")
    card("Dawn within the circle", [oval(-0.22, 2.71, 0.76, 0.99)], 1.62, "amber")
    card("Thread of light along the round aperture", [
        stroke([(x, z) for x, z in oval(-0.22, 2.72, 0.70, 0.93)[11:28]], 0.013),
    ], 1.56, "ivory")
    card("Table inside the room", [[(-3.2, 2.06), (3.0, 2.20), (3.3, 0.76), (-3.3, 0.71)]], 0.79, "frame")
    card("Strip of dawn across the table", [[(-3.2, 2.06), (3.0, 2.20), (3.2, 1.97), (-3.35, 1.73)]], 0.71, "paper")
    card("Cut edge under the light", [stroke([(-2.11, 1.76), (1.9, 1.95)], 0.018)], 0.65, "timber")
    card("Cup shadows in the patch of dawn", [oval(-0.36, 2.02, 0.32, 0.063), oval(0.47, 2.048, 0.28, 0.045)],
         0.62, "edge", 0)
    paper_cup(-0.37, 2.05, -0.1, 1.18, -1, "timber")
    paper_cup(0.33, 2.21, -0.14, 1.03, 1, "edge")
    hand = knocking_hand(0.78, 2.55, 0.84, -0.197)
    hand.scale.x = -1.0
    hand.rotation_euler.y = -0.44
    card("Plum cutaway beside the table", [
        [(-2.31, 0.4), (-1.04, 0.54), (-0.68, 1.86), (-0.74, 2.88), (-1.17, 4.37), (-2.2, 4.17)],
    ], -0.37, "near")


def words_out_loud():
    stage(0.0, 2.32, 4.61, dawn=0.73)
    plaster(2.67, "frame", 79)
    dawn_window(0.04, 3.02, 1.68, 4.74, 1.92)
    card("Skin of light at the left edge",
         [[(-1.61, -0.31), (-1.51, -0.37), (-0.80, 5.5), (-0.90, 5.51)]], 1.34, "haze")
    card("Pale air between the figures", [panel(-0.17, 0.22, -0.46, 5.46)], 1.16, "ivory")
    listening_profiles(0.0, 2.59)
    left_hand = [(-0.03, -0.15), (0.19, -0.076), (0.29, -0.082), (0.26, 0.004), (0.12, 0.053), (-0.01, -0.02)]
    right_hand = [(-0.07, 0.018), (0.01, 0.09), (0.18, 0.044), (0.39, -0.11), (0.33, -0.21), (0.06, -0.06)]
    card("Hands resting in the light", [transform(left_hand, -0.57, 1.18), transform(right_hand, 0.18, 1.20)],
         -0.67, "timber")


def quiet_after():
    stage(-0.06, 2.36, 4.95, dawn=0.54, skew=-0.22)
    plaster(2.53, "plaster", 98)
    dawn_window(0.21, 4.31, 2.55, 3.7, 2.00)
    card("Triangular spill of morning light", [[(-2.19, -0.8), (2.23, -0.36), (1.5, 4.85), (-0.56, 4.78)]],
         1.7, "haze")
    crossbar_shadow(-0.59, 2.87, 1.56, 1.23, -0.14, "plaster")
    card("Stone of the window-side table", [[(-4, 1.92), (3.5, 2.32), (3.5, 1.31), (-3.9, 0.98)]], 0.26, "frame")
    card("Worn top plane of the table", [[(-4, 1.92), (3.5, 2.32), (4.1, 2.52), (-3.0, 2.23)]], 0.22, "paper")
    cup_pair(0.08, 2.17, -0.25, 1.35)
    letter = folded_letter("Letter left to morning", -0.51, 2.02, -0.29, 0.88, 0.09, "paper", True)
    letter.scale.z = 0.44
    card("Angled edge of window shade", [[(-3.3, -0.6), (-0.92, 0.19), (-0.75, 1.55), (-2.80, 2.09)]],
         -0.27, "mulberry")
    branch_shadow(1.18, 2.9, -0.47, 0.97, -1)


_BUILDERS = {
    "unwritten_threshold": unwritten_threshold,
    "practiced_words": practiced_words,
    "paper_months": paper_months,
    "upstairs_at_dawn": upstairs_at_dawn,
    "knuckles_hover": knuckles_hover,
    "light_yields": light_yields,
    "the_second_cup": the_second_cup,
    "words_out_loud": words_out_loud,
    "quiet_after": quiet_after,
}


def build_shot(shot):
    _BUILDERS[shot]()
    animate_shot(bpy.context.scene, shot, 0.48)


def animate_shot(scene, shot, phase):
    """Stage reproducible cutout action at a normalized point in the shot."""
    if shot == "unwritten_threshold":
        letter = scene.objects["Draft at the threshold"]
        extension = math.sin(math.pi * phase) ** 1.15
        letter.location.x = -0.36 + 0.14 * extension
        letter.location.y = 0.28 - 0.90 * extension
        letter.location.z = 0.29 - 0.34 * extension
        letter.rotation_euler.y = -0.17 * extension
    elif shot == "upstairs_at_dawn":
        walker = scene.objects["Daughter climbing"]
        walker.location.x = -0.84 + 1.21 * phase
        walker.location.z = 1.77 + 0.79 * phase + 0.042 * math.sin(phase * math.tau * 2)
        swing = math.sin(phase * math.tau * 2)
        scene.objects["Near leg"].rotation_euler.y = -0.48 * swing
        scene.objects["Far leg"].rotation_euler.y = 0.48 * swing
        scene.objects["Sleeve counterweight"].rotation_euler.y = 0.25 * swing
    elif shot == "knuckles_hover":
        fist = scene.objects["Waiting fist pivot"]
        hesitation = 0.25 * max(0.0, 1 - abs(phase - 0.68) / 0.18) ** 1.5
        fist.location.x = 0.33 + 0.31 * phase + hesitation
        fist.location.z = 2.36 + 0.16 * phase
        fist.rotation_euler.y = 0.15 - 0.13 * phase
    elif shot == "light_yields":
        easing = phase * phase * (3 - 2 * phase)
        scene.objects["Door hinge"].rotation_euler.z = 0.09 + 1.08 * easing
        scene.objects["Morning light opens across tile"].scale.x = 0.10 + 0.91 * easing
