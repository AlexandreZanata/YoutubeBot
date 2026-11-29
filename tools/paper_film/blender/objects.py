"""Things people hold, use and gather around."""

import math

from stage import asset, blob, curve, empty, glow_card, oval, paper, place, point, rect, rng, stroke


@asset('objects', 'Wooden feeding trough on crossed legs, full of straw, with the swaddled child.',
       'Crossed leg strokes, trough trapezoid with plank lines and a light rim, straw strokes behind and in front, cream bundle with bands, face oval, hood, soft light card.',
       {'scale': 1.5})
def manger(name, x, z, depth, scale=1.0, child=True, glow=1.0):
    """A wooden feeding trough on crossed legs, full of straw. The child is a swaddled bundle, no face."""
    random = rng(41)
    root = empty(name, x, z, depth, scale)
    legs = [stroke([(-0.78, 0.0), (-0.30, 0.62)], 0.11), stroke([(-0.30, 0.0), (-0.78, 0.62)], 0.11),
            stroke([(0.78, 0.0), (0.30, 0.62)], 0.11), stroke([(0.30, 0.0), (0.78, 0.62)], 0.11)]
    paper(name + " legs", legs, -0.02, "wood_dark", 0.05, parent=root)
    paper(name + " rail", [stroke([(-0.55, 0.20), (0.55, 0.20)], 0.07)], -0.01, "wood_dark", 0.04, parent=root)
    back_straw = []
    for i in range(26):
        sx = random.uniform(-0.95, 0.95)
        back_straw.append(stroke(curve([(sx, 0.86), (sx + random.uniform(-0.12, 0.12), 1.06),
                                        (sx + random.uniform(-0.3, 0.3), 1.14 + random.uniform(0.0, 0.18))]), 0.035, 0.008))
    paper(name + " straw back", back_straw, 0.0, "straw_dark", 0.01, parent=root)
    trough = [(-1.08, 0.98), (-0.92, 0.52), (0.92, 0.52), (1.08, 0.98)]
    paper(name + " trough", [trough], 0.03, "wood", 0.06, parent=root)
    planks = [stroke([(-1.02, 0.83), (1.02, 0.83)], 0.02), stroke([(-0.97, 0.68), (0.97, 0.68)], 0.02),
              stroke([(-0.45, 0.54), (-0.50, 0.97)], 0.018), stroke([(0.42, 0.54), (0.47, 0.97)], 0.018)]
    paper(name + " planks", planks, 0.07, "wood_dark", 0.008, parent=root)
    paper(name + " rim", [stroke([(-1.10, 0.99), (1.10, 0.99)], 0.07)], 0.08, "wood_light", 0.03, parent=root)
    bed = blob([(-1.0, 0.98), (-0.8, 1.12), (-0.3, 1.20), (0.3, 1.20), (0.8, 1.14), (1.0, 0.98), (0.0, 0.94)])
    paper(name + " straw bed", [bed], 0.05, "straw", 0.03, parent=root)
    parts = {"root": root}
    if child:
        bundle = blob([(-0.58, 1.17), (-0.60, 1.27), (-0.44, 1.37), (-0.10, 1.45), (0.20, 1.47), (0.36, 1.40),
                       (0.40, 1.26), (0.30, 1.15), (0.0, 1.10), (-0.34, 1.11)])
        paper(name + " swaddle", [bundle], 0.09, "cream", 0.04, parent=root)
        bands = [stroke(curve([(k, 1.12 + 0.02 * i), (k + 0.07, 1.27 + 0.02 * i), (k + 0.03, 1.40 + 0.025 * i)]), 0.028)
                 for i, k in enumerate((-0.46, -0.28, -0.10, 0.08))]
        paper(name + " bands", bands, 0.11, "linen", 0.006, parent=root)
        fold = blob([(0.14, 1.14), (0.30, 1.16), (0.38, 1.28), (0.33, 1.42), (0.20, 1.46), (0.24, 1.30)])
        paper(name + " fold", [fold], 0.115, "linen", 0.01, parent=root)
        paper(name + " face", [oval(0.47, 1.33, 0.118, 0.112, 0.2)], 0.10, "skin", 0.02, parent=root)
        hood = blob([(0.36, 1.25), (0.34, 1.40), (0.44, 1.49), (0.58, 1.48), (0.63, 1.38), (0.56, 1.42), (0.47, 1.41),
                     (0.41, 1.33)])
        paper(name + " hood", [hood], 0.125, "cream", 0.02, parent=root)
        parts["light"] = glow_card(name + " light", 0.0, 1.32, 0.16, 1.9, "glory", power=0.20 * glow, falloff=2.6,
                                   parent=root)
    front = []
    for i in range(22):
        sx = random.uniform(-1.0, 1.0)
        front.append(stroke(curve([(sx, 1.0), (sx + random.uniform(-0.1, 0.1), 1.10),
                                   (sx + random.uniform(-0.28, 0.28), 1.02 + random.uniform(-0.2, 0.16))]), 0.03, 0.008))
    paper(name + " straw front", front, 0.13, "straw_light", 0.008, parent=root)
    return parts


@asset("objects", "An opened scroll with lines of writing (the Law, Isaiah in the synagogue, a letter, a decree).",
       "Parchment sheet, two wooden rods with knobs, short ink strokes in rows; sealed=True hangs a wax seal on a ribbon.",
       {"scale": 0.42})
def scroll(name, x, z, depth, scale=1.0, sealed=False, rows=9):
    random = rng(3)
    root = empty(name, x, z, depth, scale)
    paper(name + " sheet", [[(-2.2, 0.1), (2.2, 0.1), (2.3, 4.1), (-2.3, 4.1)]], 0.0, "parchment", 0.03, parent=root)
    paper(name + " rods", [rect(-2.62, 4.02, 2.62, 4.22), rect(-2.58, 0.0, 2.58, 0.19)], 0.03, "wood", 0.06, parent=root)
    paper(name + " knobs", [oval(k, zz, 0.13, 0.2) for k in (-2.72, 2.72) for zz in (4.12, 0.095)], 0.06, "wood_dark", 0.06, parent=root)
    lines = []
    for row in range(rows):
        level, cursor = 3.6 - row * 0.36, -1.75
        while cursor < 1.5:
            width = random.uniform(0.25, 0.7)
            lines.append(stroke([(cursor, level), (min(1.75, cursor + width), level + random.uniform(-0.01, 0.01))], 0.045))
            cursor += width + 0.12
    paper(name + " writing", lines, 0.04, "coal", 0.004, parent=root)
    if sealed:
        paper(name + " ribbon", [stroke([(1.2, 0.6), (1.35, 0.0), (1.3, -0.6)], 0.16)], 0.05, "wax", 0.02, parent=root)
        paper(name + " seal", [oval(1.3, -0.6, 0.34, 0.33)], 0.07, "wax", 0.05, parent=root)
        paper(name + " seal mark", [oval(1.3, -0.6, 0.17, 0.16)], 0.10, "russet_dark", 0.02, parent=root)
    return {"root": root}


@asset("objects", "The two tablets of the Law.",
       "Two round-topped stone slabs leaning together, each with five short engraved strokes.",
       {"scale": 1.0})
def tablets(name, x, z, depth, scale=1.0, glow=0.0):
    root = empty(name, x, z, depth, scale)
    slab = [(-0.42, 0.0), (0.42, 0.0), (0.42, 1.0)] + [(0.42 * math.cos(a), 1.0 + 0.42 * math.sin(a))
                                                      for a in (k * math.pi / 10 for k in range(1, 10))] + [(-0.42, 1.0)]
    for i, (dx, tilt) in enumerate(((-0.45, 0.06), (0.45, -0.06))):
        piece = paper(f"{name} slab {i}", [slab], i * 0.02, "tomb_stone", 0.07, parent=root, origin=(0.0, 0.0))
        piece.location = (dx, -i * 0.02, 0.0)
        piece.rotation_euler = (0.0, tilt, 0.0)
        marks = [stroke([(-0.26, 1.1 - k * 0.2), (0.26, 1.1 - k * 0.2)], 0.04) for k in range(5)]
        paper(f"{name} marks {i}", marks, 0.01, "gold" if glow else "tomb_dark", 0.004, glow=1.6 * glow, parent=piece, shadow=False)
    return {"root": root}


@asset("objects", "A clay water jar with two handles (Cana, the woman at the well, the widow's oil).",
       "Jar blob with a neck and lip, two ear-shaped handle strokes and a darker band; optional liquid ellipse at the mouth.",
       {"scale": 1.4, "args": {"content": "water"}})
def jar(name, x, z, depth, scale=1.0, roles=("clay", "clay_dark"), content=None):
    """``content`` = 'water', 'wine' or 'oil' shows the liquid at the mouth; reach it in actions as "<name>.content"."""
    body = blob([(-0.3, 0.0), (-0.52, 0.5), (-0.44, 1.0), (-0.2, 1.22), (-0.22, 1.42), (0.22, 1.42), (0.2, 1.22), (0.44, 1.0),
                 (0.52, 0.5), (0.3, 0.0)])
    handles = [stroke(curve([(k * 0.2, 1.3), (k * 0.52, 1.25), (k * 0.46, 0.95)]), 0.06) for k in (-1, 1)]
    band = stroke(curve([(-0.5, 0.62), (0.0, 0.56), (0.5, 0.62)]), 0.07)
    put = lambda shapes: [place(s, x, z, scale) for s in shapes]
    made = {"pieces": [paper(name + " handles", put(handles), depth + 0.01, roles[1], 0.02),
                       paper(name, put([body]), depth, roles[0], 0.05),
                       paper(name + " band", put([band]), depth - 0.03, roles[1], 0.01)]}
    if content:
        liquid = {"water": "water", "wine": "wine", "oil": "ochre"}[content]
        made["content"] = paper(name + " content", put([oval(0.0, 1.42, 0.2, 0.05, steps=14)]), depth - 0.04, liquid, 0.006,
                                self_light=0.15)
    return made


@asset("objects", "A woven basket; filled='bread', 'fish' or 'both' for the loaves and the fishes.",
       "Basket trapezoid with weave strokes and a lighter rim; loaves as ovals and two small fish laid on top.",
       {"scale": 1.3, "args": {"filled": "both"}})
def basket(name, x, z, depth, scale=1.0, filled="both"):
    root = empty(name, x, z, depth, scale)
    if filled in ("bread", "both"):
        paper(name + " loaves", [oval(-0.3, 0.86, 0.3, 0.16), oval(0.25, 0.9, 0.28, 0.15), oval(0.0, 1.0, 0.26, 0.14)], -0.01,
              "bread", 0.04, parent=root)
    if filled in ("fish", "both"):
        for i, (fx, fz, angle) in enumerate(((-0.45, 0.98, 0.3), (0.5, 1.02, -0.25))):
            fishy = blob([(-0.3, 0.0), (-0.1, 0.1), (0.2, 0.08), (0.34, 0.0), (0.2, -0.08), (-0.1, -0.1)], 4)
            tail = [(-0.28, 0.0), (-0.46, 0.12), (-0.46, -0.12)]
            paper(f"{name} fish {i}", [place(s, fx, fz, 1.0, 1, angle) for s in (fishy, tail)], 0.0, "silver", 0.02, parent=root)
    paper(name + " body", [[(-0.75, 0.8), (-0.55, 0.0), (0.55, 0.0), (0.75, 0.8)]], 0.02, "wood_dark", 0.05, parent=root)
    weave = [stroke(curve([(-0.52 - k * 0.04, 0.12 + k * 0.13), (0.0, 0.08 + k * 0.13), (0.52 + k * 0.04, 0.12 + k * 0.13)]), 0.04)
             for k in range(5)]
    paper(name + " weave", weave, 0.05, "ochre", 0.009, parent=root)
    paper(name + " rim", [stroke(curve([(-0.78, 0.8), (0.0, 0.72), (0.78, 0.8)]), 0.08)], 0.07, "straw_light", 0.02, parent=root)
    return {"root": root}


@asset("objects", "A round loaf, whole or broken.",
       "Loaf oval with crust strokes; broken=True splits it into two halves with a pale crumb edge.",
       {"scale": 3.0, "z": 0.4})
def bread(name, x, z, depth, scale=1.0, broken=False):
    root = empty(name, x, z, depth, scale)
    if broken:
        for i, side in enumerate((-1, 1)):
            half = blob([(side * 0.05, 0.0), (side * 0.42, 0.02), (side * 0.48, 0.16), (side * 0.3, 0.28), (side * 0.06, 0.26)], 4)
            paper(f"{name} half {i}", [place(half, side * 0.08, 0.0)], 0.0, "bread", 0.05, parent=root)
            paper(f"{name} crumb {i}", [stroke([(side * 0.14, 0.02), (side * 0.15, 0.25)], 0.05)], 0.03, "cream", 0.01, parent=root)
    else:
        paper(name + " loaf", [oval(0.0, 0.15, 0.45, 0.17)], 0.0, "bread", 0.05, parent=root)
        paper(name + " crust", [stroke([(-0.2 + k * 0.2, 0.1), (-0.12 + k * 0.2, 0.24)], 0.03) for k in range(3)], 0.03,
              "bread_dark", 0.006, parent=root)
    return {"root": root}


@asset("objects", "A cup or chalice.",
       "Bowl, stem and foot in one blob, a dark wine ellipse at the lip and one highlight stroke.",
       {"scale": 2.4})
def cup(name, x, z, depth, scale=1.0, role="clay"):
    shape = blob([(-0.22, 0.0), (0.22, 0.0), (0.16, 0.08), (0.06, 0.14), (0.06, 0.34), (0.3, 0.56), (0.33, 0.82), (-0.33, 0.82),
                  (-0.3, 0.56), (-0.06, 0.34), (-0.06, 0.14), (-0.16, 0.08)], 4)
    put = lambda shapes: [place(s, x, z, scale) for s in shapes]
    return [paper(name, put([shape]), depth, role, 0.04), paper(name + " wine", put([oval(0.0, 0.81, 0.3, 0.035, steps=14)]), depth - 0.03, "wine", 0.005),
            paper(name + " shine", put([stroke([(-0.2, 0.6), (-0.22, 0.76)], 0.035)]), depth - 0.04, "linen", 0.004)]


@asset("objects", "A king's crown.",
       "Gold band with five points, three small jewel ovals and a darker inner band.",
       {"scale": 2.4, "z": 0.3})
def crown(name, x, z, depth, scale=1.0):
    band = [(-0.5, 0.0), (0.5, 0.0), (0.55, 0.5), (0.3, 0.26), (0.18, 0.56), (0.0, 0.28), (-0.18, 0.56), (-0.3, 0.26), (-0.55, 0.5)]
    jewels = [oval(k, 0.12, 0.05, 0.06, steps=10) for k in (-0.28, 0.0, 0.28)]
    put = lambda shapes: [place(s, x, z, scale) for s in shapes]
    return [paper(name, put([band]), depth, "temple_gold", 0.05), paper(name + " rim", put([rect(-0.5, 0.0, 0.5, 0.06)]), depth - 0.03, "gold_dark", 0.01),
            paper(name + " jewels", put(jewels), depth - 0.04, "crimson", 0.012)]


@asset("objects", "The crown of thorns, lying alone (Good Friday told with restraint).",
       "Two interwoven ring strokes in dark wood with short thorn strokes pointing outward.",
       {"scale": 1.8, "z": 0.6})
def crown_of_thorns(name, x, z, depth, scale=1.0):
    rings, thorns = [], []
    for phase, rx in ((0.0, 0.62), (0.5, 0.56)):
        ring = [(rx * math.cos(a), 0.2 * math.sin(a) + 0.03 * math.sin(a * 5 + phase)) for a in (math.tau * k / 40 for k in range(41))]
        rings.append(stroke(ring, 0.05))
    for k in range(16):
        a = math.tau * k / 16
        base = (0.6 * math.cos(a), 0.2 * math.sin(a))
        thorns.append(stroke([base, (base[0] * 1.22 + 0.04 * math.sin(k), base[1] * 1.9 + 0.05)], 0.035, 0.004))
    put = lambda shapes: [place(s, x, z, scale) for s in shapes]
    return [paper(name, put(rings), depth, "wood_dark", 0.03), paper(name + " thorns", put(thorns), depth - 0.02, "bark", 0.012)]


@asset("objects", "A small harp or lyre (David, the psalms).",
       "U-shaped frame stroke, crossbar, a sound box and seven string strokes.",
       {"scale": 1.25})
def harp(name, x, z, depth, scale=1.0):
    frame = stroke(curve([(-0.42, 1.5), (-0.5, 0.7), (-0.3, 0.25), (0.0, 0.1), (0.3, 0.25), (0.5, 0.7), (0.42, 1.5)], 8), 0.1)
    bar = stroke([(-0.52, 1.46), (0.52, 1.52)], 0.09)
    box = oval(0.0, 0.3, 0.34, 0.2)
    strings = [stroke([(-0.33 + k * 0.11, 1.46), (-0.2 + k * 0.066, 0.4)], 0.014) for k in range(7)]
    put = lambda shapes: [place(s, x, z, scale) for s in shapes]
    return [paper(name + " strings", put(strings), depth + 0.01, "straw_light", 0.004),
            paper(name, put([frame, bar]), depth, "wood", 0.04), paper(name + " box", put([box]), depth - 0.03, "wood_light", 0.04)]


@asset("objects", "A fishing net, hanging or heaped (the miraculous catch, fishers of men).",
       "A sagging mesh of crossed thin strokes inside a blob outline, with cork floats along the top rope.",
       {"scale": 1.1})
def net(name, x, z, depth, scale=1.0):
    mesh = []
    for k in range(9):
        t = k / 8
        mesh.append(stroke(curve([(-1.0 + 2.0 * t, 1.0), (-0.9 + 1.8 * t + 0.1, 0.5), (-0.6 + 1.2 * t, 0.05 + 0.1 * math.sin(t * 6))]), 0.018))
    for k in range(6):
        level = 0.92 - k * 0.16
        half = 1.0 - k * 0.07
        mesh.append(stroke(curve([(-half, level), (0.0, level - 0.12 - k * 0.02), (half, level)]), 0.018))
    floats = [oval(-0.9 + k * 0.36, 1.02, 0.07, 0.05, steps=8) for k in range(6)]
    put = lambda shapes: [place(s, x, z, scale) for s in shapes]
    return [paper(name, put(mesh), depth, "camel", 0.006), paper(name + " rope", put([stroke([(-1.05, 1.0), (1.05, 1.0)], 0.04)]), depth - 0.01, "camel_dark", 0.01),
            paper(name + " floats", put(floats), depth - 0.02, "wood_light", 0.02)]


@asset("objects", "A small heap of silver coins and a leather purse (thirty pieces, the lost coin, the widow's mites).",
       "Overlapping coin ellipses in two silver tones and a pouch blob tied with a cord.",
       {"scale": 1.7})
def coins(name, x, z, depth, scale=1.0, purse=True):
    random = rng(13)
    heap, shade = [], []
    for k in range(14):
        cx, cz = random.uniform(-0.45, 0.45), random.uniform(0.02, 0.22) * (1 - abs(k - 7) / 14)
        (heap if k % 2 else shade).append(oval(cx, cz + 0.05, 0.1, 0.045, steps=12))
    put = lambda shapes: [place(s, x, z, scale) for s in shapes]
    made = [paper(name + " shade", put(shade), depth, "silver_dark", 0.015), paper(name, put(heap), depth - 0.02, "silver", 0.015)]
    if purse:
        pouch = blob([(0.5, 0.0), (0.42, 0.3), (0.6, 0.46), (0.56, 0.6), (0.9, 0.6), (0.86, 0.46), (1.04, 0.3), (0.96, 0.0)], 4)
        made.append(paper(name + " purse", put([pouch]), depth - 0.01, "leather", 0.04))
        made.append(paper(name + " cord", put([stroke([(0.57, 0.47), (0.89, 0.47)], 0.035)]), depth - 0.04, "camel", 0.008))
    return made


@asset("objects", "The seven-branched lampstand of the temple, with seven small flames.",
       "Central shaft on a stepped base, three pairs of curved arm strokes, seven cups and seven glowing flame blobs with a halo.",
       {"scale": 0.85, "state": "light"})
def menorah(name, x, z, depth, scale=1.0, lit=True):
    root = empty(name, x, z, depth, scale)
    paper(name + " base", [rect(-0.5, 0.0, 0.5, 0.12), rect(-0.32, 0.12, 0.32, 0.24)], 0.0, "temple_gold_dark", 0.05, parent=root)
    arms = [stroke([(0.0, 0.24), (0.0, 2.2)], 0.09)]
    for k, half in enumerate((0.35, 0.7, 1.05)):
        low = 0.7 + k * 0.3
        for side in (-1, 1):
            arms.append(stroke(curve([(0.0, low), (side * half * 0.6, low + 0.1), (side * half, low + 0.5), (side * half, 2.2)], 7), 0.075))
    paper(name + " arms", arms, 0.02, "temple_gold", 0.035, parent=root)
    tips = [0.0] + [side * half for half in (0.35, 0.7, 1.05) for side in (-1, 1)]
    paper(name + " cups", [oval(tx, 2.22, 0.1, 0.05, steps=10) for tx in tips], 0.04, "temple_gold_dark", 0.03, parent=root)
    parts = {"root": root, "flames": [], "sparks": [], "level": 1.0}
    if lit:
        for i, tx in enumerate(tips):
            flame = blob([(tx - 0.06, 2.26), (tx - 0.05, 2.38), (tx, 2.56), (tx + 0.05, 2.38), (tx + 0.06, 2.26)], 4)
            parts["flames"].append(paper(f"{name} flame {i}", [flame], 0.05, "gold", 0.008, glow=2.4, parent=root, origin=(tx, 2.26)))
        parts["halo"] = glow_card(name + " halo", 0.0, 2.4, 0.08, 2.4, "lamp", power=0.34, falloff=2.4, parent=root, aspect=1.5)
        parts["light"] = point(name + " light", x, z + 2.4 * scale, depth, 260.0, "lamp", radius=0.4, lift=1.2)
        parts["energy"] = 260.0
    return parts


@asset("objects", "The ark of the covenant with its carrying poles and two facing wings on the cover.",
       "Gold chest rectangle with a rim, two pole strokes through rings, two wing blobs meeting above; a quiet glow between them.",
       {"scale": 0.9, "state": "light"})
def ark_of_covenant(name, x, z, depth, scale=1.0, glow=1.0):
    root = empty(name, x, z, depth, scale)
    paper(name + " poles", [rect(-2.1, 0.5, 2.1, 0.62)], -0.02, "wood", 0.05, parent=root)
    paper(name + " chest", [rect(-1.2, 0.0, 1.2, 1.0)], 0.0, "temple_gold", 0.08, parent=root)
    paper(name + " trim", [rect(-1.28, 0.9, 1.28, 1.06), rect(-1.2, 0.0, 1.2, 0.08)], 0.04, "temple_gold_dark", 0.03, parent=root)
    paper(name + " rings", [oval(k, 0.56, 0.1, 0.12, steps=12) for k in (-1.0, 1.0)], 0.05, "temple_gold_dark", 0.03, parent=root)
    for side in (-1, 1):
        wing = blob([(side * 1.0, 1.06), (side * 1.05, 1.6), (side * 0.6, 2.0), (side * 0.1, 1.8), (side * 0.35, 1.5), (side * 0.5, 1.06)], 4)
        paper(f"{name} wing {side}", [wing], 0.06, "gold", 0.03, parent=root)
    parts = {"root": root}
    if glow:
        parts["halo"] = glow_card(name + " presence", 0.0, 1.5, 0.10, 1.8, "glory", power=0.5 * glow, falloff=2.2, parent=root)
    return parts


@asset("objects", "An open book with a ribbon (a psalm, a devotional, any Scripture reading).",
       "Dark cover blob, two cream page blobs that curve from the spine, text strokes and a crimson ribbon.",
       {"scale": 0.95})
def book(name, x, z, depth, scale=1.0, glow=0.0):
    root = empty(name, x, z, depth, scale)
    paper(name + " cover", [blob([(-1.5, 0.0), (0.0, 0.14), (1.5, 0.0), (1.56, 1.0), (0.0, 1.2), (-1.56, 1.0)], 4)], 0.0, "leather",
          0.06, parent=root)
    for side in (-1, 1):
        page = blob([(0.0, 0.2), (side * 0.7, 0.3), (side * 1.42, 0.14), (side * 1.46, 1.0), (side * 0.7, 1.22), (0.0, 1.14)], 4)
        paper(f"{name} page {side}", [page], 0.04, "cream", 0.03, glow=0.5 * glow, parent=root)
        lines = [stroke(curve([(side * 0.18, 1.0 - k * 0.14), (side * 0.7, 1.07 - k * 0.14), (side * 1.25, 0.9 - k * 0.14)]), 0.022)
                 for k in range(5)]
        paper(f"{name} text {side}", lines, 0.07, "coal", 0.003, parent=root)
    paper(name + " ribbon", [stroke(curve([(0.04, 1.16), (0.1, 0.5), (0.02, -0.1)]), 0.07)], 0.08, "crimson", 0.008, parent=root)
    parts = {"root": root}
    if glow:
        parts["halo"] = glow_card(name + " halo", 0.0, 0.9, 0.10, 2.4, "glory", power=0.4 * glow, falloff=2.4, parent=root)
    return parts


@asset("objects", "Three gifts: a casket of gold, a jar of frankincense and a flask of myrrh (the Magi).",
       "A small chest with a lid and clasp, a round covered jar and a long-necked flask, each in its own colour.",
       {"scale": 1.35})
def gifts(name, x, z, depth, scale=1.0):
    chest = [rect(-1.3, 0.0, -0.5, 0.42), [(-1.34, 0.42), (-0.46, 0.42), (-0.56, 0.68), (-1.24, 0.68)]]
    jar_shape = blob([(-0.22, 0.0), (-0.34, 0.3), (-0.2, 0.56), (0.2, 0.56), (0.34, 0.3), (0.22, 0.0)], 4)
    lid = [oval(0.0, 0.62, 0.2, 0.08, steps=12), oval(0.0, 0.72, 0.06, 0.06, steps=8)]
    flask = blob([(0.66, 0.0), (0.56, 0.26), (0.74, 0.46), (0.76, 0.8), (0.72, 0.9), (0.98, 0.9), (0.94, 0.8), (0.96, 0.46),
                  (1.14, 0.26), (1.04, 0.0)], 4)
    put = lambda shapes: [place(s, x, z, scale) for s in shapes]
    return [paper(name + " chest", put(chest), depth, "temple_gold", 0.05), paper(name + " clasp", put([rect(-0.96, 0.34, -0.84, 0.5)]), depth - 0.03, "gold_dark", 0.02),
            paper(name + " jar", put([jar_shape] + lid), depth, "terracotta", 0.05), paper(name + " flask", put([flask]), depth, "royal", 0.05)]


@asset("objects", "A short sword (Peter in the garden, Goliath's sword, the word as a sword).",
       "Blade polygon with a centre line, crossguard, grip and pommel.",
       {"scale": 1.25})
def sword(name, x, z, depth, scale=1.0, angle=0.0):
    blade = [(-0.09, 0.5), (0.09, 0.5), (0.07, 1.9), (0.0, 2.1), (-0.07, 1.9)]
    put = lambda shapes: [place(s, x, z, scale, 1, angle) for s in shapes]
    return [paper(name + " blade", put([blade]), depth, "steel", 0.03), paper(name + " ridge", put([stroke([(0.0, 0.55), (0.0, 1.95)], 0.02)]), depth - 0.02, "steel_dark", 0.004),
            paper(name + " hilt", put([rect(-0.3, 0.42, 0.3, 0.52), rect(-0.05, 0.1, 0.05, 0.42), oval(0.0, 0.06, 0.08, 0.08, steps=10)]), depth - 0.01, "temple_gold_dark", 0.04)]


@asset("objects", "A swaddled infant on its own (carried in the 'carry' pose, laid in a basket, presented in the temple).",
       "Cream bundle blob with band strokes, a small face oval and a hood; never any features.",
       {"scale": 2.4, "z": 0.3})
def infant(name, x, z, depth, scale=1.0, flip=1):
    root = empty(name, x, z, depth, scale)
    root.scale.x *= flip
    bundle = blob([(-0.58, 0.07), (-0.60, 0.17), (-0.44, 0.27), (-0.10, 0.35), (0.20, 0.37), (0.36, 0.30), (0.40, 0.16),
                   (0.30, 0.05), (0.0, 0.0), (-0.34, 0.01)])
    paper(name + " swaddle", [bundle], 0.0, "cream", 0.04, parent=root)
    bands = [stroke(curve([(k, 0.02 + 0.02 * i), (k + 0.07, 0.17 + 0.02 * i), (k + 0.03, 0.30 + 0.025 * i)]), 0.028)
             for i, k in enumerate((-0.46, -0.28, -0.10, 0.08))]
    paper(name + " bands", bands, 0.02, "linen", 0.006, parent=root)
    paper(name + " face", [oval(0.47, 0.23, 0.118, 0.112, 0.2)], 0.01, "skin", 0.02, parent=root)
    paper(name + " hood", [blob([(0.36, 0.15), (0.34, 0.30), (0.44, 0.39), (0.58, 0.38), (0.63, 0.28), (0.56, 0.32),
                                 (0.47, 0.31), (0.41, 0.23)])], 0.035, "cream", 0.02, parent=root)
    return {"root": root}


@asset("objects", "The basket among the reeds with the child Moses in it.",
       "A boat-shaped woven basket with weave strokes and a lid half open; the swaddled bundle shows inside.",
       {"scale": 1.5})
def moses_basket(name, x, z, depth, scale=1.0):
    root = empty(name, x, z, depth, scale)
    hull = blob([(-0.9, 0.5), (-0.7, 0.12), (-0.3, 0.0), (0.3, 0.0), (0.7, 0.12), (0.9, 0.5), (0.0, 0.42)])
    bundle = blob([(-0.5, 0.44), (-0.45, 0.62), (0.0, 0.7), (0.34, 0.62), (0.38, 0.44)], 4)
    paper(name + " child", [bundle], -0.01, "cream", 0.03, parent=root)
    paper(name + " face", [oval(0.44, 0.56, 0.1, 0.095)], -0.005, "skin", 0.02, parent=root)
    paper(name + " hull", [hull], 0.0, "camel", 0.05, parent=root)
    weave = [stroke(curve([(-0.78, 0.38 - k * 0.11), (0.0, 0.3 - k * 0.11), (0.78, 0.38 - k * 0.11)]), 0.03) for k in range(3)]
    paper(name + " weave", weave, 0.03, "camel_dark", 0.008, parent=root)
    paper(name + " rim", [stroke(curve([(-0.9, 0.5), (0.0, 0.42), (0.9, 0.5)]), 0.07)], 0.05, "straw_light", 0.02, parent=root)
    return {"root": root}


@asset("objects", "The grave cloths lying folded (the empty tomb).",
       "Two folded linen rectangles with fold strokes and the head cloth rolled up beside them.",
       {"scale": 1.6})
def linen(name, x, z, depth, scale=1.0):
    sheets = [blob([(-0.9, 0.0), (0.5, 0.0), (0.55, 0.2), (-0.86, 0.22)], 3), blob([(-0.7, 0.2), (0.4, 0.2), (0.44, 0.36), (-0.66, 0.38)], 3)]
    folds = [stroke([(-0.8, 0.1), (0.45, 0.09)], 0.02), stroke([(-0.6, 0.29), (0.36, 0.28)], 0.02)]
    roll = [oval(0.95, 0.14, 0.24, 0.15)]
    put = lambda shapes: [place(s, x, z, scale) for s in shapes]
    return [paper(name, put(sheets), depth, "white_robe", 0.04), paper(name + " folds", put(folds), depth - 0.03, "white_robe_shade", 0.006),
            paper(name + " napkin", put(roll), depth - 0.01, "linen", 0.05),
            paper(name + " curl", put([stroke(curve([(0.83, 0.14), (0.95, 0.2), (1.05, 0.12)]), 0.02)]), depth - 0.04, "white_robe_shade", 0.006)]


@asset("objects", "A palm branch (the entry into Jerusalem, the multitude in Revelation).",
       "A curved rib stroke with a row of narrow leaflets on each side.",
       {"scale": 1.4})
def palm_branch(name, x, z, depth, scale=1.0, angle=0.0, flip=1):
    rib_line = curve([(0.0, 0.0), (0.1, 0.6), (0.3, 1.2), (0.62, 1.7)], 8)
    leaflets = []
    for i, (px, pz) in enumerate(rib_line[3:]):
        for side in (-1, 1):
            leaflets.append(oval(px + side * 0.14, pz + 0.07, 0.2, 0.045, 0.9 * side + 0.5, 8))
    put = lambda shapes: [place(s, x, z, scale, flip, angle) for s in shapes]
    return [paper(name + " leaflets", put(leaflets), depth, "palm", 0.012), paper(name, put([stroke(rib_line, 0.045, 0.015)]), depth - 0.02, "leaf_light", 0.012)]


@asset("objects", "A ram's horn trumpet (Jericho, Gideon, the feast of trumpets, the last trumpet).",
       "One thick curved stroke that widens to the bell, with two band strokes.",
       {"scale": 1.6, "z": 0.4})
def shofar(name, x, z, depth, scale=1.0, flip=1):
    horn = stroke(curve([(-0.7, 0.1), (-0.3, 0.0), (0.15, 0.1), (0.5, 0.4), (0.62, 0.8)], 8), 0.07, 0.3)
    bands = [stroke([(-0.32, -0.07), (-0.3, 0.07)], 0.03), stroke([(0.1, 0.0), (0.2, 0.2)], 0.03)]
    put = lambda shapes: [place(s, x, z, scale, flip) for s in shapes]
    return [paper(name, put([horn]), depth, "linen", 0.04), paper(name + " bands", put(bands), depth - 0.03, "camel_dark", 0.008)]


@asset("objects", "Smooth stones: count=1 for the sling stone, 5 from the brook, 12 for a memorial heap.",
       "Rounded blobs in two stone tones, piled in rows when there are many.",
       {"scale": 1.5, "args": {"count": 5}})
def stones(name, x, z, depth, scale=1.0, count=5, roles=("tomb_stone", "tomb_dark")):
    random = rng(count * 7 + 1)
    light, dark = [], []
    row, placed, level = 0, 0, 0.0
    while placed < count:
        in_row = max(1, min(count - placed, 5 - row))
        for k in range(in_row):
            cx = (k - (in_row - 1) / 2) * 0.34 + random.uniform(-0.03, 0.03)
            shape = oval(cx, level + 0.11, random.uniform(0.15, 0.19), random.uniform(0.1, 0.13), random.uniform(-0.2, 0.2), 12)
            (light if (k + row) % 2 == 0 else dark).append(shape)
        placed += in_row
        row += 1
        level += 0.19
    put = lambda shapes: [place(s, x, z, scale) for s in shapes]
    return [paper(name + " dark", put(dark), depth, roles[1], 0.04), paper(name, put(light), depth - 0.02, roles[0], 0.04)]


@asset("objects", "A basin with a towel (the washing of the feet, Pilate's hands, Naaman).",
       "Wide bowl blob on a foot, a water ellipse, a towel blob over the rim with two stripe strokes.",
       {"scale": 1.6})
def basin(name, x, z, depth, scale=1.0):
    bowl = blob([(-0.7, 0.5), (-0.5, 0.14), (-0.2, 0.06), (-0.25, 0.0), (0.25, 0.0), (0.2, 0.06), (0.5, 0.14), (0.7, 0.5)], 4)
    towel = blob([(0.3, 0.52), (0.72, 0.52), (0.86, 0.1), (0.8, -0.1), (0.5, -0.08), (0.52, 0.2)], 4)
    put = lambda shapes: [place(s, x, z, scale) for s in shapes]
    return [paper(name, put([bowl]), depth, "clay", 0.05), paper(name + " water", put([oval(0.0, 0.49, 0.62, 0.05, steps=16)]), depth - 0.03, "water", 0.006),
            paper(name + " towel", put([towel]), depth - 0.05, "white_robe", 0.03),
            paper(name + " stripes", put([stroke([(0.55, 0.0), (0.82, 0.02)], 0.03), stroke([(0.56, 0.1), (0.84, 0.12)], 0.03)]), depth - 0.07, "blue_robe", 0.006)]


@asset("objects", "The pearl of great price.",
       "A pale disc with a highlight stroke and a soft glow, resting in an open shell.",
       {"scale": 2.0, "state": "light", "z": 0.2})
def pearl(name, x, z, depth, scale=1.0):
    root = empty(name, x, z, depth, scale)
    paper(name + " shell", [blob([(-0.6, 0.2), (-0.45, -0.05), (0.0, -0.14), (0.45, -0.05), (0.6, 0.2), (0.0, 0.1)], 4)], 0.0,
          "linen", 0.04, parent=root)
    paper(name + " pearl", [oval(0.0, 0.3, 0.24, 0.24)], 0.03, "pearl", 0.03, glow=0.5, parent=root)
    paper(name + " shine", [stroke(curve([(-0.12, 0.38), (-0.05, 0.46), (0.05, 0.47)]), 0.03)], 0.06, "white", 0.004, parent=root)
    halo = glow_card(name + " halo", 0.0, 0.3, 0.08, 1.3, "glory", power=0.4, falloff=2.4, parent=root)
    return {"root": root, "halo": halo}


@asset("objects", "A great key (the keys of the kingdom, the key of David).",
       "A ring bow, a shaft stroke and two square teeth, in old gold.",
       {"scale": 1.5, "z": 0.3})
def key(name, x, z, depth, scale=1.0, angle=0.0):
    ring = [(0.26 * math.cos(a) - 0.7, 0.26 * math.sin(a) + 0.3) for a in (math.tau * k / 24 for k in range(25))]
    put = lambda shapes: [place(s, x, z, scale, 1, angle) for s in shapes]
    return [paper(name, put([stroke(ring, 0.09), stroke([(-0.45, 0.3), (0.85, 0.3)], 0.09), rect(0.55, 0.05, 0.66, 0.3),
                             rect(0.76, 0.1, 0.87, 0.3)]), depth, "temple_gold_dark", 0.04)]


@asset("objects", "A sleeping mat on two poles (the paralytic and his four friends; take up your bed and walk).",
       "A mat blob with stripe strokes between two carrying poles.",
       {"scale": 1.0})
def mat(name, x, z, depth, scale=1.0):
    root = empty(name, x, z, depth, scale)
    paper(name + " poles", [stroke([(-1.5, 0.08), (1.5, 0.08)], 0.07), stroke([(-1.5, 0.34), (1.5, 0.34)], 0.07)], -0.01,
          "wood_dark", 0.03, parent=root)
    paper(name + " mat", [blob([(-1.1, 0.0), (1.1, 0.0), (1.15, 0.42), (-1.15, 0.42)], 3)], 0.0, "camel", 0.04, parent=root)
    paper(name + " stripes", [stroke([(-0.8 + k * 0.4, 0.03), (-0.8 + k * 0.4, 0.39)], 0.05) for k in range(5)], 0.03,
          "russet_dark", 0.006, parent=root)
    return {"root": root}


@asset("objects", "A scatter of small things on the ground: seeds from the sower's hand, manna, crumbs, hailstones.",
       "Many tiny ovals spread at random inside a wide flat area; pass the role for what they are.",
       {"scale": 1.2, "args": {"role": "white_robe"}})
def scatter(name, x, z, depth, scale=1.0, count=40, width=3.0, height=0.5, role="wheat", size=0.05, seed=1):
    random = rng(seed * 3 + count)
    bits = [oval(random.uniform(-width / 2, width / 2), random.uniform(0.0, height), size * random.uniform(0.7, 1.3),
                 size * random.uniform(0.5, 0.9), random.uniform(0, 3.1), 8) for _ in range(count)]
    return [paper(name, [place(b, x, z, scale) for b in bits], depth, role, 0.012, self_light=0.12)]


@asset("objects", "A censer with rising smoke (the prayers of the saints, Zechariah at the altar of incense).",
       "A small footed bowl with a lid; three smoke puffs above it are separate so they can 'rise'.",
       {"scale": 1.4})
def censer(name, x, z, depth, scale=1.0):
    root = empty(name, x, z, depth, scale)
    paper(name + " bowl", [blob([(-0.3, 0.3), (-0.22, 0.1), (-0.08, 0.06), (-0.14, 0.0), (0.14, 0.0), (0.08, 0.06), (0.22, 0.1),
                                 (0.3, 0.3)], 4)], 0.0, "temple_gold", 0.04, parent=root)
    paper(name + " lid", [blob([(-0.28, 0.3), (-0.14, 0.44), (0.0, 0.5), (0.14, 0.44), (0.28, 0.3)], 4)], 0.02,
          "temple_gold_dark", 0.03, parent=root)
    puffs = []
    for i, (px, pz, r) in enumerate(((0.05, 0.75, 0.16), (-0.08, 1.1, 0.2), (0.1, 1.5, 0.25))):
        puffs.append(paper(f"{name} smoke {i}", [oval(0.0, 0.0, r, r * 0.8), oval(r * 0.7, 0.05, r * 0.7, r * 0.55)], 0.04 + i * 0.01,
                           "cloud_shade", 0.02, parent=root, origin=(0.0, 0.0), self_light=0.2))
        puffs[-1].location = (px, puffs[-1].location[1], pz)
    return {"root": root, "smoke": puffs}


@asset("objects", "A staff on its own: Moses' rod, a shepherd's crook, Aaron's rod (bud=True puts almond blossom on it).",
       "One tapered stroke, hooked at the top when crook=True; optional leaf and blossom ovals near the tip.",
       {"scale": 1.2, "args": {"bud": True}})
def staff(name, x, z, depth, scale=1.0, crook=True, bud=False, angle=0.0):
    line = (curve([(0.0, 0.0), (0.0, 1.9), (-0.03, 2.03), (-0.12, 2.09), (-0.20, 2.02), (-0.19, 1.90)], 6) if crook
            else [(0.0, 0.0), (0.0, 2.1)])
    put = lambda shapes: [place(s, x, z, scale, 1, angle) for s in shapes]
    made = [paper(name, put([stroke(line, 0.05, 0.04)]), depth, "wood", 0.03)]
    if bud:
        leaves = [oval(0.1, 1.5, 0.11, 0.045, 0.6, 8), oval(-0.1, 1.7, 0.11, 0.045, 2.5, 8), oval(0.1, 1.85, 0.1, 0.04, 0.8, 8)]
        flowers = [oval(0.16, 1.62, 0.06, 0.06, steps=8), oval(-0.15, 1.82, 0.06, 0.06, steps=8)]
        made += [paper(name + " leaves", put(leaves), depth - 0.02, "leaf", 0.01), paper(name + " blossom", put(flowers), depth - 0.03, "flower", 0.012)]
    return made


@asset("objects", "The bronze serpent lifted on a pole.",
       "A tall pole with a crossbar and one S-curve stroke coiled around it, in bronze.",
       {"scale": 0.9})
def bronze_serpent(name, x, z, depth, scale=1.0):
    coil = curve([(-0.3, 1.5), (0.25, 1.75), (-0.22, 2.05), (0.22, 2.35), (-0.15, 2.65), (0.12, 2.9)], 8)
    put = lambda shapes: [place(s, x, z, scale) for s in shapes]
    return [paper(name + " pole", put([rect(-0.06, 0.0, 0.06, 3.0), rect(-0.45, 2.3, 0.45, 2.4)]), depth, "wood_dark", 0.04),
            paper(name, put([stroke(coil, 0.13, 0.05), oval(0.16, 2.95, 0.13, 0.09, 0.4, 10)]), depth - 0.03, "bronze", 0.03)]


@asset("objects", "The golden calf on its pedestal (Exodus 32, Jeroboam's calves).",
       "Standing calf: body blob, four legs, head with small horns, all in gold, on a stone block.",
       {"scale": 0.9})
def golden_calf(name, x, z, depth, scale=1.0, flip=1):
    root = empty(name, x, z, depth, scale)
    root.scale.x *= flip
    paper(name + " plinth", [rect(-1.1, 0.0, 1.1, 0.5)], 0.0, "stone_dark", 0.08, parent=root)
    legs = [rect(-0.7, 0.5, -0.52, 1.2), rect(-0.4, 0.5, -0.22, 1.2), rect(0.3, 0.5, 0.48, 1.2), rect(0.6, 0.5, 0.78, 1.2)]
    paper(name + " legs", legs, 0.02, "gold_dark", 0.03, parent=root)
    paper(name + " body", [blob([(-0.9, 1.1), (-0.85, 1.6), (-0.3, 1.75), (0.5, 1.7), (0.9, 1.5), (0.9, 1.1), (0.0, 1.0)])], 0.04,
          "temple_gold", 0.05, parent=root)
    paper(name + " head", [blob([(0.7, 1.6), (0.85, 2.0), (1.15, 2.05), (1.4, 1.8), (1.38, 1.6), (1.1, 1.5)], 4)], 0.06,
          "temple_gold", 0.05, parent=root)
    paper(name + " horns", [stroke(curve([(0.9, 2.0), (0.85, 2.2), (0.95, 2.32)]), 0.06, 0.02),
                            stroke(curve([(1.1, 2.03), (1.2, 2.2), (1.15, 2.34)]), 0.06, 0.02)], 0.05, "gold_dark", 0.02, parent=root)
    return {"root": root}
