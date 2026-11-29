"""Trees, plants, rocks and water."""

import math

from stage import asset, blob, curve, empty, glow_card, oval, paper, place, point, rect, rng, stroke


@asset('nature', 'Old olive tree with a twisted trunk and a low, wide crown.',
       'Tapered trunk stroke plus two limbs; crown of eleven dark ovals; seven smaller light ovals on top.',
       {'scale': 1.6})
def olive_tree(name, x, z, depth, scale=1.0, seed=1, roles=("bark", "olive", "olive_light"), flip=1):
    random = rng(seed)
    trunk = stroke(curve([(0.0, 0.0), (0.06, 0.35), (-0.05, 0.7), (0.05, 1.05), (0.0, 1.3)]), 0.22, 0.10)
    limb_a = stroke(curve([(0.02, 0.85), (0.3, 1.15), (0.55, 1.45)]), 0.10, 0.04)
    limb_b = stroke(curve([(0.0, 0.95), (-0.28, 1.25), (-0.5, 1.5)]), 0.10, 0.04)
    crown, light = [], []
    for _ in range(11):
        cx, cz = random.uniform(-0.75, 0.75), random.uniform(1.25, 1.95)
        rx = random.uniform(0.28, 0.46)
        crown.append(oval(cx, cz, rx, rx * random.uniform(0.6, 0.8), random.uniform(-0.4, 0.4), 18))
    for _ in range(7):
        cx, cz = random.uniform(-0.6, 0.6), random.uniform(1.5, 2.0)
        rx = random.uniform(0.14, 0.26)
        light.append(oval(cx - 0.08, cz + 0.05, rx, rx * 0.55, random.uniform(-0.5, 0.5), 14))
    put = lambda shapes: [place(s, x, z, scale, flip) for s in shapes]
    return [paper(name + " trunk", put([trunk, limb_a, limb_b]), depth, roles[0], 0.03),
            paper(name + " crown", put(crown), depth - 0.05, roles[1], 0.035),
            paper(name + " leaves", put(light), depth - 0.10, roles[2], 0.02)]


@asset('nature', 'Low dry-stone terrace wall following a line.',
       'A dark strip along the line, a row of small ovals for stones, lighter cap stones.',
       {'standard': False})
def stone_wall(name, points, depth, height=0.16, seed=3, roles=("stone_dark", "stone", "stone_light")):
    random = rng(seed)
    line = curve(points, 8)
    body = stroke([(x, z + height / 2) for x, z in line], height)
    stones, caps = [], []
    for (x0, z0), (x1, z1) in zip(line, line[1:]):
        if random.random() < 0.75:
            w = math.hypot(x1 - x0, z1 - z0) * random.uniform(0.38, 0.5)
            stones.append(oval((x0 + x1) / 2, (z0 + z1) / 2 + height * random.uniform(0.3, 0.6), w,
                               height * random.uniform(0.22, 0.32), math.atan2(z1 - z0, x1 - x0), 10))
        if random.random() < 0.5:
            w = math.hypot(x1 - x0, z1 - z0) * random.uniform(0.3, 0.45)
            caps.append(oval((x0 + x1) / 2, (z0 + z1) / 2 + height * 0.98, w, height * 0.2,
                             math.atan2(z1 - z0, x1 - x0), 10))
    return [paper(name, [body], depth, roles[0], 0.04),
            paper(name + " stones", stones, depth - 0.04, roles[1], 0.02),
            paper(name + " caps", caps, depth - 0.07, roles[2], 0.02)]


@asset('nature', 'Tufts of tapering grass blades along a line.',
       'Three-point curved strokes, five per tuft, random lean.',
       {'standard': False})
def grass(name, xs, z, depth, role="grass", seed=5, height=0.35, lean=0.2, thickness=0.02, per=5):
    random = rng(seed)
    blades = []
    for x in xs:
        for _ in range(per):
            bx = x + random.uniform(-0.18, 0.18)
            h = height * random.uniform(0.5, 1.2)
            tip = bx + random.uniform(-lean, lean) * h * 2
            blades.append(stroke(curve([(bx, z - 0.05), ((bx + tip) / 2, z + h * 0.55), (tip, z + h)]), 0.05, 0.006))
    return paper(name, blades, depth, role, thickness)


@asset('nature', 'Rounded field rocks with a lighter top facet.',
       'Seven-point blob per rock plus a small light blob on top.',
       {'standard': False})
def rocks(name, spots, depth, role="stone_dark", light="stone", seed=2):
    random = rng(seed)
    base, tops = [], []
    for x, z, r in spots:
        base.append(blob([(x - r, z), (x - r * 0.7, z + r * 0.55), (x - r * 0.1, z + r * 0.8),
                          (x + r * 0.6, z + r * 0.6), (x + r, z + r * 0.1), (x + r * 0.9, z - r * 0.15),
                          (x - r * 0.8, z - r * 0.15)]))
        tops.append(blob([(x - r * 0.6, z + r * 0.45), (x - r * 0.1, z + r * 0.72), (x + r * 0.45, z + r * 0.55),
                          (x + r * 0.1, z + r * 0.42)]))
    return [paper(name, base, depth, role, 0.04), paper(name + " light", tops, depth - 0.04, light, 0.015)]


@asset("nature", "Date palm with a curved, ringed trunk and seven drooping fronds.",
       "Tapered trunk stroke with short ring strokes; each frond is a long leaf blob rotated around the crown; dark dates under it.",
       {"scale": 1.0})
def palm_tree(name, x, z, depth, scale=1.0, seed=1, roles=("bark", "palm", "leaf_light"), flip=1):
    random = rng(seed * 5 + 1)
    lean = random.uniform(0.15, 0.4)
    spine = curve([(0.0, 0.0), (lean * 0.3, 0.9), (lean * 0.8, 1.9), (lean, 2.8)], 8)
    trunk = stroke(spine, 0.26, 0.15)
    rings = [stroke([(px - 0.12 + 0.04 * (i / len(spine)), pz), (px + 0.12 - 0.04 * (i / len(spine)), pz + 0.03)], 0.03)
             for i, (px, pz) in enumerate(spine) if i % 3 == 1]
    top = (lean, 2.8)
    fronds, ribs = [], []
    for i, angle in enumerate((-2.5, -1.9, -1.25, -0.5, 0.25, 0.95, 1.6)):
        length = random.uniform(1.25, 1.6)
        leaf = [(0.0, -0.05), (length * 0.3, 0.16), (length * 0.7, 0.13), (length, -0.22), (length * 0.7, -0.10),
                (length * 0.3, -0.12)]
        droop = [(px, pz - 0.28 * (px / length) ** 2 * length) for px, pz in blob(leaf, 5)]
        a = math.pi / 2 - angle * 0.62
        fronds.append([(top[0] + px * math.cos(a) - pz * math.sin(a), top[1] + px * math.sin(a) + pz * math.cos(a))
                       for px, pz in droop])
        ribs.append(stroke([(top[0], top[1]), (top[0] + length * 0.8 * math.cos(a) + 0.0,
                                               top[1] + length * 0.8 * math.sin(a) - 0.18 * length * 0.64)], 0.03, 0.01))
    dates = [oval(top[0] + dx, top[1] - 0.22 + dz, 0.07, 0.09, steps=10) for dx, dz in
             ((-0.12, 0.0), (0.0, -0.06), (0.12, 0.0), (-0.05, -0.14), (0.07, -0.13))]
    put = lambda shapes: [place(s, x, z, scale, flip) for s in shapes]
    return [paper(name + " trunk", put([trunk]), depth, roles[0], 0.03),
            paper(name + " rings", put(rings), depth - 0.03, "wood_dark", 0.006),
            paper(name + " fronds", put(fronds), depth - 0.05, roles[1], 0.025),
            paper(name + " ribs", put(ribs), depth - 0.08, roles[2], 0.006),
            paper(name + " dates", put(dates), depth - 0.02, "wood_dark", 0.02)]


@asset("nature", "Tall cypress or cedar: a dark, layered flame shape.",
       "Short trunk and four overlapping leaf blobs that narrow toward the tip, the upper ones in a lighter green.",
       {"scale": 0.95})
def cypress(name, x, z, depth, scale=1.0, roles=("bark", "cedar", "leaf_dark"), flip=1):
    trunk = rect(-0.07, 0.0, 0.07, 0.5)
    tiers, lights = [], []
    for i in range(4):
        base, top, half = 0.3 + i * 0.62, 1.35 + i * 0.62, 0.52 - i * 0.10
        tiers.append(blob([(-half, base), (-half * 0.75, base + 0.5), (0.0, top), (half * 0.75, base + 0.5), (half, base),
                           (0.0, base - 0.12)]))
        lights.append(blob([(-half * 0.5, base + 0.25), (-half * 0.25, base + 0.7), (0.02, top - 0.15),
                            (half * 0.05, base + 0.5), (-half * 0.1, base + 0.15)]))
    put = lambda shapes: [place(s, x, z, scale, flip) for s in shapes]
    return [paper(name + " trunk", put([trunk]), depth, roles[0], 0.03),
            paper(name + " tiers", put(tiers), depth - 0.04, roles[1], 0.035),
            paper(name + " light", put(lights), depth - 0.08, roles[2], 0.015)]


@asset("nature", "Broad leafy tree (fig, sycamore, the tree in the garden); fruit=True hangs fruit in it.",
       "Forked trunk strokes; a big crown of ovals, a lighter cluster on top, optional small round fruit.",
       {"scale": 1.25, "args": {"fruit": True}})
def leafy_tree(name, x, z, depth, scale=1.0, seed=1, roles=("bark", "leaf", "leaf_light"), fruit=False,
               fruit_role="terracotta", flip=1):
    random = rng(seed * 11 + 2)
    trunk = stroke(curve([(0.0, 0.0), (0.05, 0.5), (-0.03, 1.0), (0.0, 1.4)]), 0.34, 0.18)
    limbs = [stroke(curve([(0.0, 1.0), (0.4, 1.4), (0.75, 1.75)]), 0.16, 0.06),
             stroke(curve([(0.0, 1.1), (-0.4, 1.5), (-0.7, 1.8)]), 0.16, 0.06)]
    crown, light, fruits = [], [], []
    for _ in range(14):
        cx, cz = random.uniform(-1.0, 1.0), random.uniform(1.5, 2.6)
        r = random.uniform(0.36, 0.56)
        crown.append(oval(cx, cz, r, r * 0.85, random.uniform(-0.3, 0.3), 18))
    for _ in range(9):
        cx, cz = random.uniform(-0.8, 0.7), random.uniform(1.9, 2.7)
        r = random.uniform(0.18, 0.3)
        light.append(oval(cx - 0.1, cz + 0.06, r, r * 0.7, random.uniform(-0.5, 0.5), 14))
    if fruit:
        for _ in range(9):
            fruits.append(oval(random.uniform(-0.9, 0.9), random.uniform(1.55, 2.5), 0.075, 0.08, steps=10))
    put = lambda shapes: [place(s, x, z, scale, flip) for s in shapes]
    made = [paper(name + " trunk", put([trunk] + limbs), depth, roles[0], 0.03),
            paper(name + " crown", put(crown), depth - 0.05, roles[1], 0.035),
            paper(name + " leaves", put(light), depth - 0.10, roles[2], 0.02)]
    if fruits:
        made.append(paper(name + " fruit", put(fruits), depth - 0.13, fruit_role, 0.02))
    return made


@asset("nature", "Low desert shrub (broom bush, thorn bush).",
       "A fan of thin tapered strokes from one root with a few small leaf ovals at the tips.",
       {"scale": 2.2})
def bush(name, x, z, depth, scale=1.0, seed=1, roles=("bark", "olive_light"), flip=1):
    random = rng(seed * 3 + 9)
    twigs, leaves = [], []
    for i in range(13):
        a = math.pi * (0.12 + 0.76 * i / 12) + random.uniform(-0.08, 0.08)
        length = random.uniform(0.45, 0.8)
        tip = (length * math.cos(a), length * math.sin(a))
        twigs.append(stroke(curve([(0.0, 0.0), (tip[0] * 0.5, tip[1] * 0.6), tip]), 0.035, 0.01))
        leaves.append(oval(tip[0], tip[1], 0.09, 0.05, a, 8))
        leaves.append(oval(tip[0] * 0.7, tip[1] * 0.75, 0.08, 0.045, a + 0.6, 8))
    put = lambda shapes: [place(s, x, z, scale, flip) for s in shapes]
    return [paper(name + " twigs", put(twigs), depth, roles[0], 0.012), paper(name + " leaves", put(leaves), depth - 0.03, roles[1], 0.012)]


@asset("nature", "Reeds and cattails for a river bank or the Nile.",
       "Tall thin blades leaning a little; every third blade carries a dark oval head.",
       {"scale": 1.3})
def reeds(name, x, z, depth, scale=1.0, seed=1, count=11, roles=("leaf", "wood_dark"), flip=1):
    random = rng(seed * 13 + 4)
    blades, heads = [], []
    for i in range(count):
        bx = -0.7 + 1.4 * i / max(1, count - 1) + random.uniform(-0.05, 0.05)
        h = random.uniform(1.0, 1.9)
        lean = random.uniform(-0.25, 0.25)
        blades.append(stroke(curve([(bx, 0.0), (bx + lean * 0.4, h * 0.55), (bx + lean, h)]), 0.06, 0.012))
        if i % 3 == 0:
            heads.append(oval(bx + lean * 0.9, h * 0.93, 0.045, 0.16, -lean * 0.4, 10))
    put = lambda shapes: [place(s, x, z, scale, flip) for s in shapes]
    return [paper(name, put(blades), depth, roles[0], 0.015), paper(name + " heads", put(heads), depth - 0.03, roles[1], 0.02)]


@asset("nature", "A stand of ripe wheat (sower, harvest, gleaning, grain fields on the Sabbath).",
       "Stems as thin strokes; each ear is a slim oval with short awn strokes; lighter ears in front.",
       {"scale": 1.5})
def wheat(name, x, z, depth, scale=1.0, seed=1, count=16, width=1.6, roles=("wheat_dark", "wheat", "straw_light"), flip=1):
    random = rng(seed * 17 + 6)
    stems, ears, awns = [], [], []
    for i in range(count):
        bx = -width / 2 + width * i / max(1, count - 1) + random.uniform(-0.04, 0.04)
        h = random.uniform(0.8, 1.2)
        lean = random.uniform(-0.16, 0.16)
        tip = (bx + lean, h)
        stems.append(stroke(curve([(bx, 0.0), (bx + lean * 0.4, h * 0.5), tip]), 0.028, 0.012))
        angle = math.atan2(h * 0.5, lean * 0.6) - math.pi / 2
        ears.append(oval(tip[0] + lean * 0.12, tip[1] + 0.13, 0.045, 0.16, angle, 10))
        for side in (-1, 1):
            awns.append(stroke([(tip[0] + lean * 0.12, tip[1] + 0.2), (tip[0] + lean * 0.25 + side * 0.07, tip[1] + 0.42)], 0.012, 0.004))
    put = lambda shapes: [place(s, x, z, scale, flip) for s in shapes]
    return [paper(name + " stems", put(stems), depth, roles[0], 0.01), paper(name + " ears", put(ears), depth - 0.02, roles[1], 0.014),
            paper(name + " awns", put(awns), depth - 0.03, roles[2], 0.004)]


@asset("nature", "Grapevine on a post with leaves and hanging clusters (I am the vine, the vineyard parables).",
       "A wooden post, a curling stem stroke, five-lobed leaf blobs and clusters made of small circles.",
       {"scale": 1.2})
def vine(name, x, z, depth, scale=1.0, seed=1, flip=1):
    random = rng(seed * 19 + 8)
    post = [rect(-0.06, 0.0, 0.06, 1.7), rect(-0.7, 1.55, 0.7, 1.66)]
    stem = stroke(curve([(0.05, 0.1), (0.25, 0.6), (-0.15, 1.0), (0.1, 1.5), (0.6, 1.62), (-0.55, 1.7)], 8), 0.05, 0.02)
    leaves, grapes = [], []
    for cx, cz in ((-0.45, 1.75), (0.0, 1.86), (0.5, 1.74), (0.3, 1.05), (-0.25, 1.2)):
        r = random.uniform(0.16, 0.22)
        leaves.append(blob([(cx + r * math.cos(a) * (1.0 if k % 2 else 0.62), cz + r * math.sin(a) * (1.0 if k % 2 else 0.62))
                            for k, a in enumerate(math.tau * j / 10 for j in range(10))], 3))
    for cx, cz in ((-0.3, 1.5), (0.35, 1.48), (0.02, 1.45)):
        for row in range(4):
            for k in range(4 - row):
                grapes.append(oval(cx + (k - (3 - row) / 2) * 0.085, cz - row * 0.085, 0.05, 0.05, steps=8))
    put = lambda shapes: [place(s, x, z, scale, flip) for s in shapes]
    return [paper(name + " post", put(post), depth, "wood_dark", 0.03), paper(name + " stem", put([stem]), depth - 0.02, "bark", 0.012),
            paper(name + " leaves", put(leaves), depth - 0.04, "vine", 0.014), paper(name + " grapes", put(grapes), depth - 0.06, "grape", 0.02)]


@asset("nature", "Wild lilies of the field.",
       "Thin stems, two leaf strokes each and a six-petal flower: petal ovals around a golden heart.",
       {"scale": 2.6})
def lilies(name, x, z, depth, scale=1.0, seed=1, count=5, flip=1):
    random = rng(seed * 23 + 5)
    stems, petals, hearts = [], [], []
    for i in range(count):
        bx = -0.5 + i * (1.0 / max(1, count - 1)) + random.uniform(-0.04, 0.04)
        h = random.uniform(0.45, 0.75)
        stems.append(stroke(curve([(bx, 0.0), (bx + 0.03, h * 0.5), (bx, h)]), 0.022, 0.012))
        stems.append(stroke(curve([(bx, h * 0.3), (bx + 0.12, h * 0.42), (bx + 0.2, h * 0.36)]), 0.03, 0.006))
        for k in range(6):
            a = math.tau * k / 6
            petals.append(oval(bx + 0.07 * math.cos(a), h + 0.07 * math.sin(a), 0.07, 0.035, a, 8))
        hearts.append(oval(bx, h, 0.03, 0.03, steps=8))
    put = lambda shapes: [place(s, x, z, scale, flip) for s in shapes]
    return [paper(name + " stems", put(stems), depth, "leaf", 0.008), paper(name + " petals", put(petals), depth - 0.02, "flower", 0.01),
            paper(name + " hearts", put(hearts), depth - 0.03, "flower_heart", 0.01)]


@asset("nature", "Water in bands: sea, lake or river. Each band is its own sheet so it can sway on its own.",
       "Several wave strips, each a ridge whose top edge is a row of small scallops, alternating two water colours; "
       "thin foam strokes ride the nearest bands.",
       {"standard": False})
def water(name, top, depth, rows=5, x0=-19.0, x1=19.0, drop=0.42, gap=0.9, roles=("sea_deep", "sea", "sea_light"),
          foam="foam", seed=1, wave=0.07, length=1.4, floor=-7.0, split=None):
    """``split`` = canvas x: every band is cut there into a left and a right sheet so the sea can be parted."""
    random = rng(seed * 29 + 1)
    bands = []
    sides = [("", x0, x1)] if split is None else [(" L", x0, split), (" R", split, x1)]
    for row in range(rows):
        level = top - row * drop
        offset = random.uniform(0, length)
        height = wave * (1 + row * 0.12)
        for tag, left, right in sides:
            points, px = [], left
            while px < right:
                points.append((px, level + height * math.sin((px + offset) / length * math.tau)))
                px += length / 12
            points.append((right, level + height * math.sin((right + offset) / length * math.tau)))
            shape = points + [(right, floor), (left, floor)]
            band = paper(f"{name} band {row}{tag}", [shape], depth - row * gap, roles[row % len(roles)], 0.03, self_light=0.07)
            band["wave"] = row
            band["side"] = -1 if tag == " L" else 1 if tag == " R" else 0
            bands.append(band)
            if row >= rows - 3:
                foam_strokes = []
                for k in range(5 if split is not None else 9):
                    fx = random.uniform(left * 0.6 if split is None else left + 0.6, right * 0.6 if split is None else right - 1.2)
                    foam_strokes.append(stroke(curve([(fx, level - 0.14), (fx + 0.25, level - 0.10), (fx + 0.5, level - 0.15)]),
                                               0.025, 0.006))
                crest = paper(f"{name} band {row}{tag} foam", foam_strokes, depth - row * gap - 0.03, foam, 0.004,
                              self_light=0.14)
                crest["wave"] = row
                crest["side"] = band["side"]
                bands.append(crest)
    return bands


@asset("nature", "The bush that burns and is not consumed.",
       "A dark thorny bush with green leaves; flame blobs in three glowing layers rise through it; halo card and warm light.",
       {"scale": 1.3, "state": "fire"})
def burning_bush(name, x, z, depth, scale=1.0, light_energy=420.0, lift=1.4):
    root = empty(name, x, z, depth, scale)
    random = rng(77)
    twigs, leaves = [], []
    for i in range(15):
        a = math.pi * (0.10 + 0.80 * i / 14)
        length = random.uniform(0.6, 1.05)
        tip = (length * math.cos(a), length * math.sin(a))
        twigs.append(stroke(curve([(0.0, 0.0), (tip[0] * 0.45, tip[1] * 0.6), tip]), 0.05, 0.012))
        leaves.append(oval(tip[0], tip[1], 0.1, 0.055, a, 8))
        leaves.append(oval(tip[0] * 0.66, tip[1] * 0.72, 0.09, 0.05, a - 0.7, 8))
    paper(name + " twigs", twigs, 0.0, "bark", 0.014, parent=root)
    paper(name + " leaves", leaves, 0.02, "leaf", 0.012, parent=root)
    outer = blob([(-0.70, 0.10), (-0.60, 0.55), (-0.36, 0.86), (-0.40, 1.25), (-0.06, 1.85), (0.16, 1.30), (0.44, 1.00),
                  (0.52, 0.58), (0.70, 0.10), (0.0, 0.0)])
    middle = blob([(-0.44, 0.14), (-0.38, 0.52), (-0.18, 0.82), (-0.06, 1.36), (0.18, 0.86), (0.34, 0.52), (0.44, 0.14),
                   (0.0, 0.06)])
    inner = blob([(-0.22, 0.14), (-0.17, 0.44), (0.0, 0.84), (0.16, 0.46), (0.22, 0.14), (0.0, 0.08)])
    flames = [
        paper(name + " flame outer", [outer], 0.04, "flame", 0.012, glow=1.4, parent=root, origin=(0.0, 0.06)),
        paper(name + " flame middle", [middle], 0.06, "amber", 0.012, glow=1.8, parent=root, origin=(0.0, 0.06)),
        paper(name + " flame inner", [inner], 0.08, "gold", 0.012, glow=2.3, parent=root, origin=(0.0, 0.06)),
    ]
    halo = glow_card(name + " halo", 0.0, 0.8, 0.12, 3.0, "amber", power=0.44, falloff=2.6, parent=root)
    lamp = point(name + " light", x, z + 0.8 * scale, depth, light_energy, "amber", radius=0.4, lift=lift)
    return {"root": root, "flames": flames, "halo": halo, "sparks": [], "light": lamp, "energy": light_energy, "level": 1.0}
