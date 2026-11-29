"""Towns, walls, temple, tomb, tents, boats and every other built thing."""

import math

from stage import asset, blob, curve, empty, glow_card, oval, paper, place, point, rect, rng, stroke


@asset('buildings', 'A hill town of flat-roofed houses with lamp-lit windows (Bethlehem, Nazareth, any village).',
       'Rows of rectangles in three wall tones, parapet strips, a few domes, arched windows (lit ones glow) and doors.',
       {'scale': 1.0, 'z': 0.6})
def town(name, x, z, depth, scale=1.0, seed=11, rows=3, lit=0.45, night=True, wide=13, glow=3.2):
    """Flat-roofed houses stacked on a rise. Returns the lamp-lit windows object for animation."""
    random = rng(seed)
    tones = ("wall", "wall_light", "wall_dark") if night else ("dawn_gold", "cream", "dawn_peach")
    walls = {tone: [] for tone in tones}
    roofs, lit_windows, dark_windows, doors, domes = [], [], [], [], []
    objects = []
    for row in range(rows):
        count = wide - row * 3
        base_z = row * 0.34
        for i in range(count):
            w = random.uniform(0.36, 0.62)
            h = random.uniform(0.34, 0.62) + (0.12 if row == rows - 1 and i == count // 2 else 0.0)
            left = (i - count / 2) * 0.50 + random.uniform(-0.08, 0.08)
            bottom = base_z + random.uniform(-0.05, 0.06) - 0.10 * abs(i - count / 2) / count * 2
            tone = random.choice(tones)
            walls[tone].append(rect(left, bottom, left + w, bottom + h))
            roofs.append(rect(left - 0.03, bottom + h - 0.02, left + w + 0.03, bottom + h + 0.045))
            if random.random() < 0.22:
                domes.append([(left + w * 0.2, bottom + h + 0.04)] + [
                    (left + w * 0.5 + math.cos(a) * w * 0.3, bottom + h + 0.04 + math.sin(a) * w * 0.26)
                    for a in (math.pi - k * math.pi / 8 for k in range(9))])
            columns = 1 if w < 0.46 else 2
            for c in range(columns):
                wx = left + w * (c + 1) / (columns + 1)
                wz = bottom + h * random.uniform(0.55, 0.72)
                window = [(wx - 0.035, wz - 0.06), (wx + 0.035, wz - 0.06), (wx + 0.035, wz + 0.035),
                          (wx, wz + 0.07), (wx - 0.035, wz + 0.035)]
                (lit_windows if random.random() < lit else dark_windows).append(window)
            if random.random() < 0.55:
                dx = left + w * random.uniform(0.25, 0.75)
                doors.append([(dx - 0.045, bottom), (dx + 0.045, bottom), (dx + 0.045, bottom + 0.13),
                              (dx, bottom + 0.17), (dx - 0.045, bottom + 0.13)])
        d = depth + (rows - 1 - row) * -0.25 + (rows - 1) * 0.25 - row * 0.0
        row_depth = depth - row * -0.3
        put = lambda shapes: [place(s, x, z, scale) for s in shapes]
        for tone in tones:
            if walls[tone]:
                objects.append(paper(f"{name} walls {row} {tone}", put(walls[tone]), row_depth, tone, 0.05))
        objects.append(paper(f"{name} roofs {row}", put(roofs + domes), row_depth - 0.04, "roof" if night else "dawn_rose", 0.03))
        objects.append(paper(f"{name} doors {row}", put(doors + dark_windows), row_depth - 0.06, "door", 0.012))
        walls = {tone: [] for tone in tones}
        roofs, dark_windows, doors, domes = [], [], [], []
    windows = paper(name + " lamps", [place(s, x, z, scale) for s in lit_windows], depth - 0.09, "lamp", 0.01,
                    glow=glow, shadow=False)
    return {"objects": objects, "windows": windows}


@asset("buildings", "One village house, big enough for a close shot: flat roof, stair, door and a window that can be lit.",
       "Wall rectangle, parapet strip, outside stair of three steps, arched door and window; a lit window is glowing paper.",
       {"scale": 0.75})
def house(name, x, z, depth, scale=1.0, lit=True, roles=("wall", "wall_light", "roof"), dome=False, flip=1):
    root = empty(name, x, z, depth, scale)
    root.scale.x *= flip
    paper(name + " wall", [rect(-1.5, 0.0, 1.5, 2.3)], 0.0, roles[0], 0.08, parent=root)
    paper(name + " parapet", [rect(-1.6, 2.26, 1.6, 2.5)], 0.04, roles[2], 0.05, parent=root)
    paper(name + " stair", [rect(1.5, 0.0, 2.3, 0.34), rect(1.5, 0.34, 2.05, 0.68), rect(1.5, 0.68, 1.8, 1.02)], 0.02,
          roles[1], 0.06, parent=root)
    if dome:
        paper(name + " dome", [[(-0.7, 2.5)] + [(0.0 + 0.7 * math.cos(a), 2.5 + 0.6 * math.sin(a))
                                                for a in (math.pi - k * math.pi / 12 for k in range(13))]], 0.03,
              roles[2], 0.05, parent=root)
    door = [(-0.95, 0.0), (-0.25, 0.0), (-0.25, 1.15), (-0.6, 1.5), (-0.95, 1.15)]
    paper(name + " door", [door], 0.06, "door", 0.02, parent=root)
    window = [(0.45, 1.2), (1.0, 1.2), (1.0, 1.75), (0.725, 2.0), (0.45, 1.75)]
    lamp = paper(name + " window", [window], 0.07, "lamp" if lit else "door", 0.01, glow=2.4 if lit else 0.0, parent=root,
                 shadow=False)
    return {"root": root, "window": lamp}


@asset("buildings", "City wall with towers and an arched gate (Jerusalem, Jericho, any walled city).",
       "A long wall rectangle topped with square teeth, three taller towers, a dark arched gate, rows of mortar strokes.",
       {"scale": 0.42, "z": 0.3})
def city_wall(name, x, z, depth, scale=1.0, roles=("jerusalem", "jerusalem_dark", "door"), width=12.0, gate=True):
    root = empty(name, x, z, depth, scale)
    half = width / 2
    wall = [rect(-half, 0.0, half, 2.4)]
    teeth = [rect(-half + i * 0.6, 2.4, -half + i * 0.6 + 0.36, 2.72) for i in range(int(width / 0.6))]
    paper(name + " wall", wall + teeth, 0.0, roles[0], 0.10, parent=root)
    towers, tower_teeth = [], []
    for tx in (-half * 0.72, 0.0, half * 0.72):
        towers.append(rect(tx - 0.8, 0.0, tx + 0.8, 3.5))
        tower_teeth += [rect(tx - 0.86 + k * 0.46, 3.5, tx - 0.86 + k * 0.46 + 0.3, 3.82) for k in range(4)]
    paper(name + " towers", towers + tower_teeth, 0.05, roles[0], 0.10, parent=root)
    lines = [stroke([(-half, 0.6 * k), (half, 0.6 * k)], 0.025) for k in range(1, 4)]
    slits = [rect(tx - 0.07, 2.5, tx + 0.07, 3.0) for tx in (-half * 0.72, half * 0.72)]
    paper(name + " courses", lines, 0.10, roles[1], 0.006, parent=root)
    paper(name + " slits", slits, 0.11, roles[2], 0.01, parent=root)
    if gate:
        arch = [(-0.55, 0.0), (0.55, 0.0), (0.55, 1.3)] + [(0.55 * math.cos(a), 1.3 + 0.55 * math.sin(a))
                                                           for a in (k * math.pi / 10 for k in range(1, 10))] + [(-0.55, 1.3)]
        paper(name + " gate", [arch], 0.12, roles[2], 0.02, parent=root)
    return {"root": root}


@asset("buildings", "The temple: a tall sanctuary on a stepped platform with gold trim and a row of columns.",
       "Three wide steps, a marble block with a tall dark doorway framed in gold, a gold cornice with small spikes, "
       "four fluted columns on each side.",
       {"scale": 0.38, "z": 0.2})
def temple(name, x, z, depth, scale=1.0, roles=("marble", "marble_shade", "temple_gold", "door")):
    root = empty(name, x, z, depth, scale)
    steps = [rect(-4.6 + i * 0.3, i * 0.22, 4.6 - i * 0.3, (i + 1) * 0.22) for i in range(3)]
    paper(name + " steps", steps, 0.0, roles[1], 0.08, parent=root)
    paper(name + " wings", [rect(-3.7, 0.66, 3.7, 2.9)], 0.02, roles[1], 0.08, parent=root)
    columns, flutes = [], []
    for cx in (-3.3, -2.6, -1.9, 1.9, 2.6, 3.3):
        columns.append(rect(cx - 0.2, 0.66, cx + 0.2, 2.7))
        flutes.append(rect(cx - 0.03, 0.8, cx + 0.03, 2.6))
    paper(name + " columns", columns, 0.06, roles[0], 0.06, parent=root)
    paper(name + " flutes", flutes, 0.09, roles[1], 0.01, parent=root)
    paper(name + " lintel", [rect(-3.9, 2.7, 3.9, 3.0)], 0.08, roles[0], 0.08, parent=root)
    paper(name + " sanctuary", [rect(-1.5, 0.66, 1.5, 4.6)], 0.10, roles[0], 0.10, parent=root)
    paper(name + " cornice", [rect(-1.7, 4.5, 1.7, 4.85)] + [[(-1.6 + k * 0.4, 4.85), (-1.4 + k * 0.4, 5.15), (-1.2 + k * 0.4, 4.85)]
                                                              for k in range(8)], 0.14, roles[2], 0.05, parent=root)
    paper(name + " frame", [rect(-0.75, 0.66, 0.75, 3.6)], 0.15, roles[2], 0.04, parent=root)
    paper(name + " doorway", [rect(-0.55, 0.66, 0.55, 3.4)], 0.18, roles[3], 0.02, parent=root)
    paper(name + " vine", [stroke(curve([(-0.55, 3.75), (0.0, 4.05), (0.55, 3.75)]), 0.08)], 0.16, roles[2], 0.02, parent=root)
    return {"root": root}


@asset("buildings", "A fluted column with base and capital (palace, temple court, Roman hall).",
       "Shaft rectangle with three thin flute strips, wider base and capital blocks.",
       {"scale": 0.62})
def column(name, x, z, depth, scale=1.0, height=4.0, roles=("wall", "wall_dark", "wall_light")):
    shapes = [rect(-0.3, 0.2, 0.3, height - 0.2)]
    flutes = [rect(k - 0.03, 0.3, k + 0.03, height - 0.3) for k in (-0.17, 0.0, 0.17)]
    caps = [rect(-0.42, 0.0, 0.42, 0.2), rect(-0.46, height - 0.2, 0.46, height)]
    put = lambda group: [place(s, x, z, scale) for s in group]
    return [paper(name, put(shapes), depth, roles[0], 0.08), paper(name + " flutes", put(flutes), depth - 0.04, roles[1], 0.02),
            paper(name + " caps", put(caps), depth - 0.05, roles[2], 0.08)]


@asset("buildings", "The garden tomb: a rock face with a round entrance and the great stone, rolled away or in place.",
       "Rock blob in two tones, a dark round-topped opening, a groove strip, and a stone disc with chisel strokes "
       "that is its own object so it can roll.",
       {"scale": 0.75})
def tomb(name, x, z, depth, scale=1.0, opened=True, roles=("tomb_stone", "tomb_dark", "door"), glow=0.0):
    root = empty(name, x, z, depth, scale)
    rock = blob([(-2.6, 0.0), (-2.9, 1.4), (-2.2, 2.9), (-0.8, 3.6), (0.9, 3.5), (2.3, 2.7), (2.9, 1.3), (2.6, 0.0), (0.0, -0.1)])
    paper(name + " rock", [rock], 0.0, roles[0], 0.12, parent=root)
    facets = [blob([(-2.2, 1.6), (-1.6, 2.6), (-0.9, 2.2), (-1.5, 1.4)]), blob([(1.2, 2.5), (2.0, 2.4), (2.3, 1.6), (1.5, 1.8)]),
              blob([(-0.2, 3.0), (0.6, 3.2), (0.9, 2.7), (0.1, 2.6)])]
    paper(name + " facets", facets, 0.05, roles[1], 0.02, parent=root)
    mouth = [(-0.75, 0.0), (0.75, 0.0), (0.75, 1.0)] + [(0.75 * math.cos(a), 1.0 + 0.75 * math.sin(a))
                                                        for a in (k * math.pi / 12 for k in range(1, 12))] + [(-0.75, 1.0)]
    paper(name + " mouth", [mouth], 0.08, roles[2], 0.02, parent=root)
    parts = {"root": root}
    if glow:
        parts["light"] = glow_card(name + " light", 0.0, 0.9, 0.10, 2.6, "glory", power=0.5 * glow, falloff=2.2, parent=root)
        paper(name + " inner light", [place(mouth, 0, 0.04, 0.86)], 0.09, "glory", 0.01, glow=1.4 * glow, parent=root, shadow=False)
    paper(name + " groove", [rect(-2.4, -0.06, 2.4, 0.08)], 0.10, roles[1], 0.03, parent=root)
    stone_x = 1.75 if opened else 0.0
    stone = paper(name + " stone", [oval(0.0, 0.0, 0.98, 0.98, steps=40)], 0.14, roles[0], 0.10, parent=root, origin=(0.0, 0.0))
    stone.location = (stone_x, -0.14, 1.0)
    marks = [stroke(curve([(0.5 * math.cos(a), 0.5 * math.sin(a)), (0.72 * math.cos(a + 0.3), 0.72 * math.sin(a + 0.3))]), 0.04)
             for a in (0.4, 1.7, 3.0, 4.4, 5.5)]
    chisel = paper(name + " stone marks", marks, 0.012, roles[1], 0.006, parent=stone)
    parts["stone"] = stone
    return parts


@asset("buildings", "A stone well with posts, crossbeam, rope and a water jar beside it.",
       "Trapezoid of stone with rows of oval blocks and a lighter rim, two posts and a beam, a rope stroke, a clay jar.",
       {"scale": 1.05})
def well(name, x, z, depth, scale=1.0):
    root = empty(name, x, z, depth, scale)
    paper(name + " posts", [rect(-0.82, 0.0, -0.68, 2.2), rect(0.68, 0.0, 0.82, 2.2), rect(-0.95, 2.1, 0.95, 2.26)], -0.02,
          "wood_dark", 0.05, parent=root)
    paper(name + " rope", [stroke([(0.0, 2.1), (0.0, 0.9)], 0.03)], 0.0, "linen", 0.01, parent=root)
    paper(name + " body", [[(-0.95, 0.0), (0.95, 0.0), (0.85, 0.95), (-0.85, 0.95)]], 0.02, "stone_dark", 0.08, parent=root)
    blocks = [oval(-0.6 + 0.4 * k + (0.2 if row % 2 else 0.0), 0.18 + row * 0.26, 0.17, 0.09, steps=10)
              for row in range(3) for k in range(4 if row % 2 == 0 else 3)]
    paper(name + " blocks", blocks, 0.06, "stone", 0.02, parent=root)
    paper(name + " rim", [stroke([(-0.92, 0.97), (0.92, 0.97)], 0.14)], 0.08, "stone_light", 0.04, parent=root)
    jar = blob([(1.25, 0.0), (1.08, 0.3), (1.14, 0.62), (1.28, 0.74), (1.26, 0.86), (1.56, 0.86), (1.54, 0.74), (1.68, 0.62),
                (1.74, 0.3), (1.57, 0.0)])
    paper(name + " jar", [jar], 0.05, "clay", 0.05, parent=root)
    paper(name + " jar band", [stroke([(1.1, 0.45), (1.72, 0.45)], 0.05)], 0.08, "clay_dark", 0.012, parent=root)
    return {"root": root}


@asset("buildings", "A nomad tent (Abraham, the wilderness camp, the tabernacle court).",
       "Sloping striped cloth polygon, a darker open flap, two poles and guy-rope strokes.",
       {"scale": 0.8})
def tent(name, x, z, depth, scale=1.0, roles=("camel", "russet_dark", "linen"), flip=1):
    root = empty(name, x, z, depth, scale)
    root.scale.x *= flip
    paper(name + " ropes", [stroke([(-1.3, 1.5), (-2.3, 0.0)], 0.03), stroke([(1.3, 1.5), (2.3, 0.0)], 0.03)], -0.02,
          roles[2], 0.008, parent=root)
    paper(name + " poles", [rect(-1.32, 0.0, -1.22, 1.75), rect(1.22, 0.0, 1.32, 1.75)], -0.01, "wood_dark", 0.03, parent=root)
    cloth = [(-1.9, 0.0), (-1.3, 1.5), (0.0, 2.05), (1.3, 1.5), (1.9, 0.0)]
    paper(name + " cloth", [cloth], 0.0, roles[0], 0.05, parent=root)
    stripes = [stroke([(-1.3 + k * 0.52, 1.5 + (0.55 - abs(-1.3 + k * 0.52) * 0.42) * 0.0 + 0.2 * (1 - abs(k - 2.5) / 2.5)),
                       (-1.75 + k * 0.7, 0.02)], 0.07) for k in range(6)]
    paper(name + " stripes", stripes, 0.03, roles[1], 0.008, parent=root)
    paper(name + " opening", [[(-0.42, 0.0), (0.0, 1.5), (0.42, 0.0)]], 0.05, "door", 0.015, parent=root)
    paper(name + " flap", [[(0.42, 0.0), (0.0, 1.5), (0.85, 0.15)]], 0.07, roles[2], 0.02, parent=root)
    return {"root": root}


@asset("buildings", "An altar of uncut stones with wood and a fire (Abraham, Elijah on Carmel, Noah).",
       "Three courses of rounded stone blocks, crossed logs and three glowing flame blobs; returns a fire the stage can flicker.",
       {"scale": 1.0, "state": "fire"})
def altar(name, x, z, depth, scale=1.0, fire=True, light_energy=260.0):
    root = empty(name, x, z, depth, scale)
    stones = []
    for row, count in enumerate((5, 4, 4)):
        for k in range(count):
            w = 2.0 / count
            stones.append(oval(-1.0 + w * (k + 0.5) + (0.1 if row == 1 else 0.0), 0.2 + row * 0.36, w * 0.5, 0.19, steps=12))
    paper(name + " core", [rect(-1.0, 0.0, 1.0, 1.05)], 0.0, "stone_dark", 0.08, parent=root)
    paper(name + " stones", stones, 0.04, "stone", 0.03, parent=root)
    paper(name + " wood", [stroke([(-0.7, 1.12), (0.6, 1.3)], 0.13), stroke([(0.7, 1.12), (-0.55, 1.32)], 0.13)], 0.06,
          "wood_dark", 0.04, parent=root)
    parts = {"root": root}
    if fire:
        outer = blob([(-0.5, 1.2), (-0.42, 1.6), (-0.25, 1.9), (-0.27, 2.25), (-0.02, 2.8), (0.12, 2.3), (0.33, 2.0),
                      (0.38, 1.62), (0.5, 1.2), (0.0, 1.12)])
        middle = blob([(-0.32, 1.22), (-0.27, 1.6), (-0.12, 1.88), (-0.05, 2.36), (0.12, 1.92), (0.25, 1.6), (0.32, 1.22), (0.0, 1.16)])
        inner = blob([(-0.16, 1.22), (-0.12, 1.5), (0.0, 1.86), (0.11, 1.52), (0.16, 1.22), (0.0, 1.18)])
        flames = [paper(name + " flame outer", [outer], 0.08, "flame", 0.012, glow=1.5, parent=root, origin=(0.0, 1.16)),
                  paper(name + " flame middle", [middle], 0.10, "amber", 0.012, glow=1.9, parent=root, origin=(0.0, 1.16)),
                  paper(name + " flame inner", [inner], 0.12, "gold", 0.012, glow=2.4, parent=root, origin=(0.0, 1.16))]
        halo = glow_card(name + " halo", 0.0, 1.8, 0.16, 2.8, "amber", power=0.42, falloff=2.6, parent=root)
        lamp = point(name + " light", x, z + 1.8 * scale, depth, light_energy, "amber", radius=0.4, lift=1.4)
        parts.update({"flames": flames, "halo": halo, "sparks": [], "light": lamp, "energy": light_energy, "level": 1.0})
    return parts


@asset("buildings", "A fishing boat of Galilee with mast, furled or open sail and an oar.",
       "Curved hull blob with plank strokes and a lighter rail, a mast, a sail polygon in linen, one oar stroke; "
       "the root can be rocked.",
       {"scale": 0.8})
def boat(name, x, z, depth, scale=1.0, sail=True, flip=1, roles=("wood", "wood_dark", "wood_light", "linen")):
    root = empty(name, x, z, depth, scale)
    root.scale.x *= flip
    paper(name + " mast", [rect(-0.05, 0.5, 0.05, 3.3)], -0.02, roles[1], 0.04, parent=root)
    if sail:
        paper(name + " yard", [stroke([(-1.15, 3.0), (1.15, 3.15)], 0.07)], -0.01, roles[1], 0.03, parent=root)
        cloth = blob([(-1.1, 3.0), (1.1, 3.12), (1.0, 2.0), (0.9, 1.15), (-0.85, 1.05), (-1.0, 2.0)], 4)
        paper(name + " sail", [cloth], 0.0, roles[3], 0.03, parent=root)
        paper(name + " seams", [stroke([(k, 1.12), (k * 1.08, 3.05)], 0.02) for k in (-0.5, 0.0, 0.5)], 0.02, "wool_shade",
              0.006, parent=root)
    hull = blob([(-2.1, 0.95), (-1.6, 0.25), (-0.6, 0.0), (0.8, 0.0), (1.8, 0.3), (2.35, 1.05), (1.6, 0.85), (0.0, 0.78),
                 (-1.4, 0.82)])
    paper(name + " hull", [hull], 0.03, roles[0], 0.06, parent=root)
    planks = [stroke(curve([(-1.75, 0.6), (-0.6, 0.38), (0.9, 0.38), (2.0, 0.66)]), 0.03),
              stroke(curve([(-1.45, 0.34), (-0.5, 0.17), (0.8, 0.17), (1.7, 0.4)]), 0.03)]
    paper(name + " planks", planks, 0.07, roles[1], 0.008, parent=root)
    paper(name + " rail", [stroke(curve([(-2.1, 0.96), (-1.4, 0.84), (0.0, 0.8), (1.6, 0.87), (2.35, 1.06)]), 0.08)], 0.09,
          roles[2], 0.03, parent=root)
    paper(name + " oar", [stroke([(0.9, 1.0), (2.1, -0.25)], 0.05), oval(2.2, -0.36, 0.1, 0.24, 0.75, 10)], 0.11, roles[1],
          0.02, parent=root)
    return {"root": root}


@asset("buildings", "Noah's ark: a great hull with a long house and a pitched roof.",
       "Big hull blob with plank strokes, a cabin rectangle with a row of small windows, a roof polygon and a door with ramp.",
       {"scale": 0.5, "z": 0.2})
def ark(name, x, z, depth, scale=1.0, flip=1):
    root = empty(name, x, z, depth, scale)
    root.scale.x *= flip
    hull = blob([(-4.2, 2.0), (-3.6, 0.6), (-2.0, 0.0), (2.0, 0.0), (3.6, 0.6), (4.3, 2.1), (2.5, 1.8), (-2.5, 1.8)])
    paper(name + " hull", [hull], 0.0, "wood", 0.10, parent=root)
    planks = [stroke(curve([(-3.9, 1.5 - k * 0.42), (-2.0, 1.3 - k * 0.42), (2.0, 1.3 - k * 0.42), (4.0, 1.55 - k * 0.42)]), 0.035)
              for k in range(3)]
    paper(name + " planks", planks, 0.05, "wood_dark", 0.008, parent=root)
    paper(name + " cabin", [rect(-2.6, 1.8, 2.6, 3.0)], 0.02, "wood_light", 0.08, parent=root)
    paper(name + " windows", [rect(-2.2 + k * 0.72, 2.3, -1.9 + k * 0.72, 2.65) for k in range(7)], 0.06, "door", 0.01, parent=root)
    paper(name + " roof", [[(-2.9, 3.0), (2.9, 3.0), (2.2, 3.7), (-2.2, 3.7)]], 0.07, "wood_dark", 0.06, parent=root)
    paper(name + " door", [rect(-0.4, 0.5, 0.4, 1.6)], 0.08, "door", 0.015, parent=root)
    return {"root": root}


@asset("buildings", "An empty wooden cross; cloth=True drapes a linen strip over the beam (Easter morning).",
       "Two rough beams with grain strokes; optional linen blob hanging from the crossbeam. No figure is ever shown on it.",
       {"scale": 0.75})
def cross(name, x, z, depth, scale=1.0, cloth=False, role="wood_dark", tilt=0.0):
    root = empty(name, x, z, depth, scale)
    root.rotation_euler = (0.0, tilt, 0.0)
    paper(name + " post", [rect(-0.16, 0.0, 0.16, 3.6)], 0.0, role, 0.06, parent=root)
    paper(name + " beam", [rect(-1.15, 2.5, 1.15, 2.82)], 0.02, role, 0.06, parent=root)
    paper(name + " grain", [stroke([(-0.06, 0.2), (-0.04, 3.4)], 0.02), stroke([(0.07, 0.1), (0.06, 2.4)], 0.02),
                            stroke([(-1.0, 2.62), (1.0, 2.7)], 0.02)], 0.05, "wood", 0.006, parent=root)
    if cloth:
        drape = blob([(-1.05, 2.86), (-0.9, 2.2), (-0.5, 1.9), (0.0, 2.3), (0.5, 1.85), (0.95, 2.15), (1.05, 2.86), (0.5, 2.7),
                      (0.0, 2.84), (-0.5, 2.7)], 4)
        paper(name + " cloth", [drape], 0.07, "white_robe", 0.03, parent=root)
    return {"root": root}


@asset("buildings", "Golgotha: three bare crosses on a dark hill, always seen from far away.",
       "A low rock mound and three dark crosses, the middle one taller; nothing else, nobody on them.",
       {"scale": 0.6})
def crosses(name, x, z, depth, scale=1.0, role="earth_dark", hill_role="earth_near"):
    hill = blob([(-3.4, 0.0), (-2.4, 0.9), (-0.9, 1.5), (0.6, 1.6), (2.0, 1.1), (3.4, 0.0), (0.0, -0.2)])
    made = [paper(name + " hill", [place(hill, x, z, scale)], depth, hill_role, 0.08)]
    for i, (cx, base, size) in enumerate(((-1.5, 1.2, 0.62), (0.2, 1.55, 0.80), (1.75, 1.15, 0.60))):
        post = rect(-0.09, 0.0, 0.09, 2.6)
        beam = rect(-0.7, 1.85, 0.7, 2.03)
        made.append(paper(f"{name} cross {i}", [place(s, x + cx * scale, z + base * scale, size * scale) for s in (post, beam)],
                          depth - 0.05, role, 0.04))
    return made


@asset("buildings", "A prison wall with a barred window and a chain ring (Joseph, Jeremiah, Paul and Silas).",
       "Stone wall rectangle with block courses, a small window whose opening is night sky, iron bar strokes and a ring.",
       {"scale": 0.48})
def prison_wall(name, x, z, depth, scale=1.0, window_glow=0.0):
    root = empty(name, x, z, depth, scale)
    paper(name + " wall", [rect(-3.5, 0.0, 3.5, 4.2)], 0.0, "stone_dark", 0.10, parent=root)
    blocks = [rect(-3.4 + k * 1.15 + (0.55 if row % 2 else 0.0), 0.12 + row * 0.68, -2.4 + k * 1.15 + (0.55 if row % 2 else 0.0),
                   0.68 + row * 0.68) for row in range(6) for k in range(6)]
    paper(name + " blocks", [b for b in blocks if b[1][0] <= 3.45], 0.04, "tomb_night", 0.015, parent=root)
    paper(name + " window", [rect(-0.7, 2.5, 0.7, 3.6)], 0.07, "moon" if window_glow else "night", 0.01,
          glow=0.9 * window_glow, parent=root, shadow=False)
    paper(name + " bars", [rect(-0.45 + k * 0.3, 2.45, -0.38 + k * 0.3, 3.65) for k in range(4)], 0.09, "iron", 0.03, parent=root)
    ring = [(0.26 * math.cos(a), 0.26 * math.sin(a)) for a in (math.tau * k / 20 for k in range(21))]
    paper(name + " ring", [place(stroke(ring, 0.06), -2.2, 1.6)], 0.09, "iron", 0.02, parent=root)
    return {"root": root}


@asset("buildings", "A long low table set with bread, a cup and a lamp (the upper room, a house meal, Emmaus).",
       "Table top strip and legs, a linen runner, three loaf ovals, a cup blob and a small lamp flame with halo.",
       {"scale": 0.75})
def table(name, x, z, depth, scale=1.0, served=True):
    root = empty(name, x, z, depth, scale)
    paper(name + " legs", [rect(-2.3, 0.0, -2.1, 0.9), rect(2.1, 0.0, 2.3, 0.9)], -0.02, "wood_dark", 0.05, parent=root)
    paper(name + " top", [rect(-2.6, 0.9, 2.6, 1.1)], 0.0, "wood", 0.08, parent=root)
    paper(name + " runner", [rect(-1.6, 0.86, 1.6, 1.13)], 0.04, "linen", 0.03, parent=root)
    parts = {"root": root}
    if served:
        loaves = [oval(-1.0, 1.25, 0.3, 0.13), oval(-0.45, 1.24, 0.26, 0.12), oval(1.15, 1.25, 0.3, 0.13)]
        paper(name + " bread", loaves, 0.07, "bread", 0.04, parent=root)
        paper(name + " crust", [stroke([(-1.15, 1.28), (-0.85, 1.3)], 0.025), stroke([(1.0, 1.28), (1.3, 1.3)], 0.025)], 0.10,
              "bread_dark", 0.006, parent=root)
        cup = blob([(0.12, 1.13), (0.34, 1.13), (0.3, 1.22), (0.26, 1.3), (0.4, 1.56), (0.06, 1.56), (0.2, 1.3), (0.16, 1.22)], 4)
        paper(name + " cup", [cup], 0.08, "clay", 0.04, parent=root)
        paper(name + " wine", [oval(0.23, 1.55, 0.15, 0.03, steps=12)], 0.11, "wine", 0.005, parent=root)
    return parts


@asset("buildings", "A high-backed throne on two steps (Herod, Pharaoh, Solomon, the king in a parable).",
       "Two step rectangles, seat block, tall back with a pointed top, gold trim strokes and a crimson cushion.",
       {"scale": 0.72})
def throne(name, x, z, depth, scale=1.0, roles=("royal", "temple_gold", "crimson")):
    root = empty(name, x, z, depth, scale)
    paper(name + " steps", [rect(-1.7, 0.0, 1.7, 0.3), rect(-1.35, 0.3, 1.35, 0.6)], 0.0, "wall_dark", 0.08, parent=root)
    back = [(-0.85, 0.6), (0.85, 0.6), (0.85, 3.1), (0.0, 3.8), (-0.85, 3.1)]
    paper(name + " back", [back], 0.03, roles[0], 0.08, parent=root)
    paper(name + " trim", [stroke([(-0.85, 0.6), (-0.85, 3.1), (0.0, 3.8), (0.85, 3.1), (0.85, 0.6)], 0.1)], 0.07, roles[1],
          0.03, parent=root)
    paper(name + " seat", [rect(-0.95, 0.6, 0.95, 1.5)], 0.09, roles[0], 0.08, parent=root)
    paper(name + " arms", [rect(-1.1, 1.4, -0.8, 2.0), rect(0.8, 1.4, 1.1, 2.0)], 0.11, roles[1], 0.06, parent=root)
    paper(name + " cushion", [oval(0.0, 1.55, 0.75, 0.16)], 0.12, roles[2], 0.04, parent=root)
    return {"root": root}


@asset("buildings", "A stairway of light rising into the sky (Jacob's dream at Bethel).",
       "Glowing step rectangles that shrink and rise toward the top; an aura card behind them.",
       {"scale": 0.55, "state": "light"})
def stairway(name, x, z, depth, scale=1.0, steps=11):
    root = empty(name, x, z, depth, scale)
    pieces = []
    for i in range(steps):
        t = i / (steps - 1)
        width = 1.3 * (1 - t * 0.72)
        level = i * 0.52
        offset = 0.9 * t * t
        pieces.append(paper(f"{name} step {i}", [rect(offset - width, level, offset + width, level + 0.26)], i * 0.012,
                            "glory", 0.03, glow=1.0 + 1.4 * t, parent=root, shadow=False))
    aura = glow_card(name + " aura", 0.5, 3.4, 0.2, 4.4, "glory", power=0.34, falloff=2.2, parent=root, aspect=0.7)
    return {"root": root, "pieces": pieces, "halo": aura}


@asset("buildings", "A door in a wall: closed, or open with warm light and a listener's shadow in it.",
       "Arched door polygon; open=True swaps the dark leaf for glowing paper and adds a halo card.",
       {"scale": 1.3, "args": {"opened": True}})
def door(name, x, z, depth, scale=1.0, opened=False, frame_role="wall_dark"):
    root = empty(name, x, z, depth, scale)
    leaf = [(-0.5, 0.0), (0.5, 0.0), (0.5, 1.5), (0.0, 1.95), (-0.5, 1.5)]
    paper(name + " frame", [place(leaf, 0.0, 0.0, 1.16)], 0.0, frame_role, 0.05, parent=root)
    parts = {"root": root}
    if opened:
        parts["glow"] = paper(name + " light", [leaf], 0.03, "lamp", 0.01, glow=1.6, parent=root, shadow=False)
        parts["halo"] = glow_card(name + " halo", 0.0, 1.0, 0.06, 2.2, "lamp", power=0.45, falloff=2.4, parent=root)
    else:
        paper(name + " leaf", [leaf], 0.03, "wood_dark", 0.03, parent=root)
        paper(name + " boards", [stroke([(k, 0.05), (k, 1.6)], 0.02) for k in (-0.25, 0.0, 0.25)], 0.05, "door", 0.006, parent=root)
    return parts


@asset("buildings", "Pyramids of Egypt (Joseph, the slavery, the flight to Egypt).",
       "Three triangles of different sizes, each with a darker shaded half.",
       {"scale": 0.5})
def pyramids(name, x, z, depth, scale=1.0, roles=("sand", "sand_dark")):
    light, dark = [], []
    for cx, half, tall in ((-2.6, 1.7, 2.3), (0.4, 2.5, 3.4), (3.4, 1.4, 1.9)):
        light.append([(cx - half, 0.0), (cx + half, 0.0), (cx, tall)])
        dark.append([(cx + half * 0.15, 0.0), (cx + half, 0.0), (cx, tall)])
    put = lambda shapes: [place(s, x, z, scale) for s in shapes]
    return [paper(name, put(light), depth, roles[0], 0.05), paper(name + " shade", put(dark), depth - 0.03, roles[1], 0.01)]


@asset("buildings", "The fiery furnace: a brick kiln with an arched mouth full of flame (Daniel 3).",
       "Brick block with course strokes, an arched mouth, three glowing flame blobs inside and above, halo and light.",
       {"scale": 0.7, "state": "fire"})
def furnace(name, x, z, depth, scale=1.0, light_energy=900.0):
    root = empty(name, x, z, depth, scale)
    paper(name + " kiln", [[(-2.2, 0.0), (2.2, 0.0), (2.0, 3.6), (0.9, 4.4), (-0.9, 4.4), (-2.0, 3.6)]], 0.0, "brick", 0.1, parent=root)
    courses = [stroke([(-2.15 + 0.02 * k, 0.45 * k), (2.15 - 0.02 * k, 0.45 * k)], 0.03) for k in range(1, 9)]
    paper(name + " courses", courses, 0.05, "brick_dark", 0.006, parent=root)
    mouth = [(-1.2, 0.0), (1.2, 0.0), (1.2, 1.7)] + [(1.2 * math.cos(a), 1.7 + 1.0 * math.sin(a))
                                                    for a in (k * math.pi / 12 for k in range(1, 12))] + [(-1.2, 1.7)]
    paper(name + " mouth", [mouth], 0.07, "coal", 0.02, parent=root)
    outer = blob([(-1.0, 0.05), (-0.9, 0.9), (-0.5, 1.5), (-0.55, 2.1), (-0.05, 3.0), (0.3, 2.2), (0.7, 1.6), (0.85, 0.9),
                  (1.0, 0.05), (0.0, 0.0)])
    middle = blob([(-0.65, 0.08), (-0.55, 0.8), (-0.25, 1.3), (-0.1, 2.2), (0.25, 1.4), (0.5, 0.8), (0.65, 0.08), (0.0, 0.04)])
    inner = blob([(-0.33, 0.1), (-0.26, 0.7), (0.0, 1.4), (0.24, 0.7), (0.33, 0.1), (0.0, 0.06)])
    flames = [paper(name + " flame outer", [outer], 0.09, "flame", 0.012, glow=1.5, parent=root, origin=(0.0, 0.04)),
              paper(name + " flame middle", [middle], 0.11, "amber", 0.012, glow=1.9, parent=root, origin=(0.0, 0.04)),
              paper(name + " flame inner", [inner], 0.13, "gold", 0.012, glow=2.4, parent=root, origin=(0.0, 0.04))]
    halo = glow_card(name + " halo", 0.0, 1.5, 0.16, 4.2, "amber", power=0.5, falloff=2.4, parent=root)
    lamp = point(name + " light", x, z + 1.6 * scale, depth, light_energy, "amber", radius=0.6, lift=1.8)
    return {"root": root, "flames": flames, "halo": halo, "sparks": [], "light": lamp, "energy": light_energy, "level": 1.0}


@asset("buildings", "The tabernacle: the tent of meeting inside its curtained court.",
       "A long low tent in three coloured covering strips with gold posts at the door, behind a fence of white curtains on poles.",
       {"scale": 0.55, "z": 0.2})
def tabernacle(name, x, z, depth, scale=1.0):
    root = empty(name, x, z, depth, scale)
    paper(name + " tent", [[(-2.6, 0.5), (2.6, 0.5), (2.4, 2.5), (-2.4, 2.5)]], 0.0, "russet_dark", 0.08, parent=root)
    paper(name + " covering", [rect(-2.5, 2.1, 2.5, 2.55)], 0.03, "bark", 0.05, parent=root)
    for k, role in enumerate(("veil_blue", "veil_purple", "veil_scarlet")):
        paper(f"{name} door {k}", [rect(-0.75 + k * 0.5, 0.5, -0.25 + k * 0.5, 2.1)], 0.05, role, 0.02, parent=root)
    paper(name + " posts", [rect(k - 0.07, 0.5, k + 0.07, 2.3) for k in (-0.85, 0.85)], 0.07, "temple_gold", 0.04, parent=root)
    poles = [rect(-4.2 + k * 1.05 - 0.05, 0.0, -4.2 + k * 1.05 + 0.05, 1.5) for k in range(9)]
    paper(name + " court poles", poles, 0.10, "bronze", 0.04, parent=root)
    curtains = [rect(-4.2 + k * 1.05 + 0.05, 0.12, -4.2 + (k + 1) * 1.05 - 0.05, 1.35) for k in range(8) if k not in (3, 4)]
    paper(name + " court", curtains, 0.09, "white_robe", 0.03, parent=root)
    return {"root": root}


@asset("buildings", "The veil of the temple in two halves, so it can be torn from top to bottom.",
       "Two tall curtain sheets with blue, purple and scarlet bands and gold fringe; move them apart with the 'move' action.",
       {"scale": 0.6})
def veil(name, x, z, depth, scale=1.0):
    root = empty(name, x, z, depth, scale)
    halves = {}
    for tag, side in (("L", -1), ("R", 1)):
        half = empty(f"{name} {tag}", 0.0, 0.0, 0.0, 1.0, parent=root)
        edge = [(0.0, 0.0), (side * 1.6, 0.0), (side * 1.6, 5.6), (0.0, 5.6)]
        tear = [(side * 0.02 * ((k * 7) % 5 - 2), 5.6 - k * 0.4) for k in range(15)]
        sheet = [(side * 1.6, 0.0), (side * 1.6, 5.6)] + tear + [(0.0, 0.0)] if side > 0 else \
                [(side * 1.6, 5.6), (side * 1.6, 0.0), (0.0, 0.0)] + tear[::-1]
        paper(f"{name} {tag} cloth", [sheet], 0.0, "veil_purple", 0.04, parent=half)
        bands = [rect(min(0.0, side * 1.6), 0.8 + k * 1.5, max(0.0, side * 1.6), 1.15 + k * 1.5) for k in range(3)]
        for k, role in enumerate(("veil_blue", "veil_scarlet", "veil_blue")):
            paper(f"{name} {tag} band {k}", [bands[k]], 0.02, role, 0.006, parent=half)
        paper(f"{name} {tag} fringe", [rect(min(0.0, side * 1.6), 0.0, max(0.0, side * 1.6), 0.14)], 0.03, "temple_gold", 0.01,
              parent=half)
        halves[tag] = half
    return {"root": root, "left": halves["L"], "right": halves["R"]}
