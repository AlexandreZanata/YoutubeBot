"""Animals of the biblical world."""

import math

from stage import asset, blob, curve, empty, oval, paper, place, rect, rng, stroke


@asset('animals', 'Fluffy sheep, standing or lying; the head pivots at the neck. lamb=True makes a lamb.',
       'Body oval plus eleven wool bumps, lighter tuft layer, curl strokes, dark face blob, ear, wool cap, thin legs.',
       {'scale': 1.9})
def sheep(name, x, z, depth, scale=1.0, flip=1, lying=False, seed=1, lamb=False, roles=None):
    """A fluffy cut-paper sheep about 1.5 units long. ``head`` pivots at the neck."""
    random = rng(seed * 13 + 5)
    wool_shade, wool, face = roles or ("wool_shade", "wool", "sheep_face")
    root = empty(name, x, z, depth, scale * (0.62 if lamb else 1.0))
    root.scale.x *= flip
    lift = 0.0 if lying else 0.34
    if not lying:
        legs = [rect(-0.42, 0.0, -0.34, 0.42), rect(-0.26, 0.0, -0.18, 0.42), rect(0.22, 0.0, 0.30, 0.42),
                rect(0.38, 0.0, 0.46, 0.42)]
        paper(name + " legs", legs, -0.02, face, 0.02, parent=root)
    body = [oval(0.0, lift + 0.34, 0.60, 0.33 if not lying else 0.30)]
    for i in range(11):
        a = i / 11 * math.tau
        body.append(oval(0.56 * math.cos(a), lift + 0.34 + 0.29 * math.sin(a) + (0.03 if lying else 0.0),
                         random.uniform(0.15, 0.21), random.uniform(0.13, 0.18), steps=14))
    if lying:
        body = [[(px, max(pz, 0.0)) for px, pz in shape] for shape in body]
    paper(name + " wool", body, 0.0, wool_shade, 0.04, parent=root)
    tufts = []
    for i in range(8):
        a = math.pi * (0.12 + 0.76 * i / 7)
        tufts.append(oval(0.42 * math.cos(a) - 0.04, lift + 0.42 + 0.20 * math.sin(a), random.uniform(0.13, 0.18),
                          random.uniform(0.10, 0.14), steps=12))
    tufts.append(oval(-0.05, lift + 0.44, 0.40, 0.18))
    paper(name + " tufts", tufts, 0.04, wool, 0.025, parent=root)
    curls = [stroke(curve([(cx - 0.07, cz), (cx, cz + 0.045), (cx + 0.07, cz)]), 0.016)
             for cx, cz in ((-0.3, lift + 0.30), (0.05, lift + 0.24), (0.28, lift + 0.36), (-0.12, lift + 0.5))]
    paper(name + " curls", curls, 0.06, wool_shade, 0.006, parent=root)
    paper(name + " tail", [oval(-0.66, lift + 0.36, 0.09, 0.11)], 0.02, wool, 0.03, parent=root)
    neck = (0.50, lift + 0.50)
    head = empty(name + " head", neck[0], neck[1], 0.07, 1.0, parent=root)
    paper(name + " face", [blob([(0.02, 0.10), (0.20, 0.10), (0.34, -0.02), (0.36, -0.12), (0.26, -0.17),
                                 (0.08, -0.10), (-0.02, 0.0)])], 0.0, face, 0.03, parent=head)
    paper(name + " ear", [oval(0.05, 0.05, 0.10, 0.045, -0.5, 12)], 0.03, face, 0.015, parent=head)
    paper(name + " cap", [oval(0.02, 0.13, 0.10, 0.07, steps=12), oval(0.12, 0.14, 0.08, 0.06, steps=12)], 0.04,
          wool, 0.02, parent=head)
    head.rotation_euler = (0.0, 0.55 if lying else 0.15, 0.0)
    return {"root": root, "head": head, "lying": lying}


@asset('animals', 'Standing donkey with long ears, facing +x.',
       'Leg strokes with hooves, body blob, belly shade, tail, head group: neck blob, skull, pale muzzle, two ears, mane.',
       {'scale': 1.5})
def donkey(name, x, z, depth, scale=1.0, flip=1, roles=("donkey", "wool_dark", "sheep_face")):
    """A standing donkey about 1.9 units long, facing +x."""
    body_role, shade, dark = roles
    root = empty(name, x, z, depth, scale)
    root.scale.x *= flip
    legs = [stroke([(-0.62, 0.62), (-0.66, 0.0)], 0.13, 0.10), stroke([(-0.40, 0.60), (-0.38, 0.0)], 0.13, 0.10),
            stroke([(0.42, 0.62), (0.40, 0.0)], 0.13, 0.10), stroke([(0.62, 0.62), (0.66, 0.0)], 0.13, 0.10)]
    paper(name + " legs", legs, -0.02, shade, 0.03, parent=root)
    paper(name + " hooves", [rect(-0.72, 0.0, -0.60, 0.07), rect(-0.44, 0.0, -0.32, 0.07), rect(0.34, 0.0, 0.46, 0.07),
                             rect(0.60, 0.0, 0.72, 0.07)], -0.01, dark, 0.03, parent=root)
    body = blob([(-0.80, 0.72), (-0.72, 1.00), (-0.30, 1.10), (0.30, 1.06), (0.70, 1.12), (0.86, 0.90), (0.76, 0.62),
                 (0.20, 0.52), (-0.40, 0.54), (-0.76, 0.58)])
    paper(name + " body", [body], 0.0, body_role, 0.04, parent=root)
    paper(name + " belly", [blob([(-0.60, 0.58), (-0.1, 0.52), (0.5, 0.58), (0.2, 0.66), (-0.3, 0.66)])], 0.03, shade,
          0.01, parent=root)
    paper(name + " tail", [stroke(curve([(-0.80, 0.92), (-0.92, 0.70), (-0.90, 0.42)]), 0.07, 0.04)], -0.01, dark, 0.02,
          parent=root)
    head = empty(name + " head", 0.72, 1.02, 0.03, 1.0, parent=root)
    neck = blob([(-0.12, -0.26), (0.10, 0.00), (0.34, 0.36), (0.52, 0.44), (0.58, 0.30), (0.40, 0.06), (0.22, -0.36)])
    paper(name + " neck", [neck], 0.0, body_role, 0.04, parent=head)
    skull = blob([(0.30, 0.44), (0.50, 0.50), (0.72, 0.34), (0.92, 0.16), (0.94, 0.04), (0.82, -0.02), (0.56, 0.10),
                  (0.36, 0.24)])
    paper(name + " skull", [skull], 0.02, body_role, 0.04, parent=head)
    paper(name + " muzzle", [oval(0.88, 0.07, 0.10, 0.08)], 0.04, "wool", 0.02, parent=head)
    paper(name + " ears", [blob([(0.34, 0.44), (0.30, 0.74), (0.40, 0.86), (0.48, 0.70), (0.46, 0.46)]),
                           blob([(0.44, 0.46), (0.46, 0.72), (0.56, 0.80), (0.60, 0.64), (0.54, 0.46)])], -0.01, dark,
          0.025, parent=head)
    paper(name + " mane", [stroke(curve([(-0.06, -0.10), (0.14, 0.18), (0.34, 0.42)]), 0.07)], 0.045, dark, 0.012,
          parent=head)
    return {"root": root, "head": head}


@asset('animals', 'Ox lying in straw, facing +x.',
       'Body blob, flank shade, folded leg, head group with horns, skull, muzzle and ear.',
       {'scale': 1.4})
def ox(name, x, z, depth, scale=1.0, flip=1):
    """An ox lying in the straw, facing +x."""
    root = empty(name, x, z, depth, scale)
    root.scale.x *= flip
    body = blob([(-1.10, 0.0), (-1.20, 0.40), (-0.90, 0.80), (-0.20, 0.92), (0.50, 0.86), (0.90, 0.60), (1.00, 0.20),
                 (0.90, 0.0)])
    paper(name + " body", [body], 0.0, "ox", 0.05, parent=root)
    paper(name + " flank", [blob([(-0.80, 0.50), (-0.2, 0.72), (0.4, 0.62), (0.0, 0.40), (-0.5, 0.36)])], 0.03, "wood",
          0.01, parent=root)
    paper(name + " leg", [blob([(0.30, 0.0), (0.36, 0.20), (0.80, 0.22), (1.06, 0.10), (1.02, 0.0)])], 0.04, "wood_dark",
          0.03, parent=root)
    head = empty(name + " head", 0.86, 0.66, 0.05, 1.0, parent=root)
    paper(name + " horns", [stroke(curve([(-0.06, 0.26), (-0.16, 0.44), (-0.06, 0.60)]), 0.07, 0.02),
                            stroke(curve([(0.20, 0.30), (0.34, 0.44), (0.30, 0.62)]), 0.07, 0.02)], -0.01, "linen", 0.02,
          parent=head)
    paper(name + " skull", [blob([(-0.16, 0.26), (0.14, 0.34), (0.38, 0.22), (0.52, -0.06), (0.50, -0.22), (0.32, -0.30),
                                  (0.06, -0.16), (-0.16, 0.0)])], 0.0, "ox", 0.05, parent=head)
    paper(name + " muzzle", [oval(0.42, -0.18, 0.13, 0.10)], 0.03, "linen", 0.02, parent=head)
    paper(name + " ear", [oval(-0.18, 0.18, 0.14, 0.06, 0.5, 12)], 0.02, "wood_dark", 0.02, parent=head)
    return {"root": root, "head": head}


@asset("animals", "A one-humped camel, standing, facing +x (Abraham's servant, the Magi, caravans).",
       "Four long leg strokes, body blob with a hump, long curved neck, small head with ear, a saddle cloth and tassels.",
       {"scale": 1.0})
def camel(name, x, z, depth, scale=1.0, flip=1, roles=("camel", "camel_dark", "terracotta")):
    root = empty(name, x, z, depth, scale)
    root.scale.x *= flip
    legs = [stroke(curve([(px, 1.15), (px + bend, 0.6), (px, 0.0)]), 0.16, 0.10)
            for px, bend in ((-0.75, -0.05), (-0.45, 0.04), (0.5, -0.04), (0.8, 0.05))]
    paper(name + " legs", legs, -0.02, roles[1], 0.03, parent=root)
    body = blob([(-1.0, 1.25), (-0.9, 1.7), (-0.4, 1.85), (-0.1, 2.35), (0.25, 2.3), (0.5, 1.85), (0.95, 1.75), (1.1, 1.35),
                 (0.6, 1.05), (-0.5, 1.05)])
    paper(name + " body", [body], 0.0, roles[0], 0.05, parent=root)
    paper(name + " tail", [stroke(curve([(-1.0, 1.55), (-1.15, 1.2), (-1.1, 0.9)]), 0.06, 0.03)], -0.01, roles[1], 0.02, parent=root)
    head = empty(name + " head", 1.0, 1.6, 0.03, 1.0, parent=root)
    neck = stroke(curve([(0.0, 0.0), (0.3, 0.45), (0.38, 1.0), (0.5, 1.35)]), 0.34, 0.18)
    paper(name + " neck", [neck], 0.0, roles[0], 0.045, parent=head)
    skull = blob([(0.38, 1.25), (0.56, 1.5), (0.86, 1.48), (1.05, 1.32), (1.02, 1.2), (0.7, 1.16), (0.5, 1.1)])
    paper(name + " skull", [skull], 0.02, roles[0], 0.04, parent=head)
    paper(name + " ear", [oval(0.5, 1.52, 0.05, 0.1, 0.3, 10)], 0.03, roles[1], 0.02, parent=head)
    saddle = blob([(-0.55, 1.75), (-0.1, 2.38), (0.3, 2.3), (0.55, 1.78), (0.4, 1.45), (-0.4, 1.45)])
    paper(name + " saddle", [saddle], 0.04, roles[2], 0.03, parent=root)
    paper(name + " tassels", [stroke([(k, 1.46), (k, 1.3)], 0.05) for k in (-0.3, -0.1, 0.1, 0.3)], 0.05, "ochre", 0.01, parent=root)
    return {"root": root, "head": head}


@asset("animals", "A white dove, flying with lifted wings or perched; sprig=True puts an olive leaf in its beak.",
       "Teardrop body, fan tail, two wing blobs (the far one darker), small head, beak triangle, optional leaf strokes.",
       {"scale": 1.4, "z": 1.0, "args": {"sprig": True}})
def dove(name, x, z, depth, scale=1.0, flip=1, perched=False, sprig=False, glow=0.0):
    root = empty(name, x, z, depth, scale)
    root.scale.x *= flip
    light = 0.0 if not glow else glow
    kind = {"glow": light} if light else {}
    tail = blob([(-0.55, 0.05), (-0.95, 0.22), (-1.0, 0.0), (-0.95, -0.18), (-0.55, -0.08)], 4)
    paper(name + " tail", [tail], -0.01, "wool_shade", 0.02, parent=root, **kind)
    far = blob([(-0.15, 0.1), (-0.5, 0.75), (-0.15, 1.05), (0.2, 0.7), (0.25, 0.15)], 4)
    near = blob([(-0.1, 0.05), (-0.05, 0.85), (0.4, 1.0), (0.55, 0.55), (0.35, 0.08)], 4)
    wings = {}
    if not perched:
        wings["far"] = paper(name + " far wing", [far], -0.005, "wool_shade", 0.02, parent=root, origin=(0.0, 0.1), **kind)
    body = blob([(-0.6, 0.0), (-0.25, 0.22), (0.3, 0.2), (0.55, 0.05), (0.3, -0.2), (-0.25, -0.2)], 5)
    paper(name + " body", [body], 0.0, "wool", 0.03, parent=root, **kind)
    paper(name + " head", [oval(0.6, 0.18, 0.15, 0.14)], 0.02, "wool", 0.03, parent=root, **kind)
    paper(name + " beak", [[(0.72, 0.2), (0.9, 0.14), (0.72, 0.1)]], 0.03, "ochre", 0.012, parent=root)
    if perched:
        paper(name + " folded wing", [blob([(-0.45, 0.1), (0.1, 0.2), (0.3, 0.02), (-0.1, -0.12), (-0.5, -0.06)], 4)], 0.04,
              "wool_shade", 0.015, parent=root)
        paper(name + " feet", [stroke([(-0.05, -0.2), (-0.05, -0.36)], 0.03), stroke([(0.1, -0.2), (0.1, -0.36)], 0.03)], -0.01,
              "terracotta", 0.01, parent=root)
    else:
        wings["near"] = paper(name + " near wing", [near], 0.04, "wool", 0.02, parent=root, origin=(0.1, 0.05), **kind)
    if sprig:
        paper(name + " sprig", [stroke([(0.86, 0.14), (1.2, 0.02)], 0.02), oval(1.02, 0.14, 0.09, 0.04, 0.5, 8),
                                oval(1.12, 0.0, 0.09, 0.04, -0.7, 8), oval(1.22, 0.06, 0.08, 0.035, 0.2, 8)], 0.05,
              "leaf", 0.008, parent=root)
    return {"root": root, "wings": wings}


@asset("animals", "A lion, lying or standing (Daniel's den, Samson, the lion of Judah).",
       "Body blob, four legs or folded paws, a mane of overlapping ovals in a darker tone, face oval, ears, muzzle, tufted tail.",
       {"scale": 1.25})
def lion(name, x, z, depth, scale=1.0, flip=1, lying=True, roles=("ochre", "camel_dark", "wood_dark")):
    random = rng(53)
    root = empty(name, x, z, depth, scale)
    root.scale.x *= flip
    lift = 0.0 if lying else 0.55
    if not lying:
        legs = [rect(-0.85, 0.0, -0.65, 0.7), rect(-0.5, 0.0, -0.3, 0.7), rect(0.35, 0.0, 0.55, 0.7), rect(0.7, 0.0, 0.9, 0.7)]
        paper(name + " legs", legs, -0.02, roles[1], 0.03, parent=root)
    paper(name + " tail", [stroke(curve([(-1.05, lift + 0.5), (-1.45, lift + 0.7), (-1.55, lift + 0.3)]), 0.07, 0.04),
                           oval(-1.55, lift + 0.24, 0.1, 0.13)], -0.01, roles[1], 0.02, parent=root)
    body = blob([(-1.1, lift + 0.0), (-1.2, lift + 0.5), (-0.7, lift + 0.85), (0.3, lift + 0.8), (0.7, lift + 0.5), (0.8, lift + 0.0)])
    paper(name + " body", [body], 0.0, roles[0], 0.05, parent=root)
    if lying:
        paper(name + " paws", [oval(0.95, 0.1, 0.32, 0.11), oval(0.6, 0.08, 0.3, 0.1)], 0.03, roles[0], 0.03, parent=root)
    head = empty(name + " head", 0.75, lift + 0.85, 0.05, 1.0, parent=root)
    mane = [oval(0.42 * math.cos(a), 0.05 + 0.42 * math.sin(a), random.uniform(0.2, 0.27), random.uniform(0.17, 0.22), a, 14)
            for a in (math.tau * k / 11 for k in range(11))] + [oval(0.0, 0.05, 0.42, 0.42)]
    paper(name + " mane", mane, 0.0, roles[1], 0.04, parent=head)
    paper(name + " ears", [oval(-0.2, 0.4, 0.09, 0.09), oval(0.22, 0.4, 0.09, 0.09)], 0.02, roles[0], 0.02, parent=head)
    paper(name + " face", [oval(0.02, 0.05, 0.3, 0.3)], 0.04, roles[0], 0.03, parent=head)
    paper(name + " muzzle", [oval(0.04, -0.08, 0.15, 0.11)], 0.06, "wool", 0.02, parent=head)
    paper(name + " nose", [[(-0.03, -0.01), (0.11, -0.01), (0.04, -0.08)]], 0.08, roles[2], 0.008, parent=head)
    return {"root": root, "head": head}


@asset("animals", "One fish (the catch, the loaves and fishes, the coin in the fish's mouth).",
       "Body blob, forked tail, a fin and a darker back stripe.",
       {"scale": 1.9, "z": 0.8})
def fish(name, x, z, depth, scale=1.0, flip=1, roles=("silver", "silver_dark")):
    root = empty(name, x, z, depth, scale)
    root.scale.x *= flip
    paper(name + " tail", [[(-0.42, 0.0), (-0.7, 0.2), (-0.62, 0.0), (-0.7, -0.2)]], -0.01, roles[1], 0.015, parent=root)
    paper(name + " body", [blob([(-0.45, 0.0), (-0.15, 0.17), (0.25, 0.15), (0.5, 0.0), (0.25, -0.15), (-0.15, -0.15)], 5)], 0.0,
          roles[0], 0.025, parent=root)
    paper(name + " back", [stroke(curve([(-0.35, 0.08), (0.0, 0.15), (0.38, 0.07)]), 0.04, 0.01)], 0.02, roles[1], 0.006, parent=root)
    paper(name + " fin", [[(-0.05, -0.12), (0.12, -0.12), (0.0, -0.26)]], -0.005, roles[1], 0.012, parent=root)
    return {"root": root}


@asset("animals", "The great fish of Jonah, far larger than a boat.",
       "Long body blob with a pale belly blob, a broad tail fluke, a fin and a row of small curved strokes for the brow.",
       {"scale": 0.5, "z": 0.8})
def great_fish(name, x, z, depth, scale=1.0, flip=1, roles=("sea_deep", "sea_light", "foam")):
    root = empty(name, x, z, depth, scale)
    root.scale.x *= flip
    fluke = blob([(-3.3, 0.5), (-4.4, 1.6), (-4.0, 0.5), (-4.5, -0.5), (-3.3, 0.2)], 4)
    paper(name + " fluke", [fluke], -0.02, roles[0], 0.05, parent=root)
    body = blob([(-3.4, 0.3), (-2.0, 1.2), (0.4, 1.7), (2.6, 1.4), (3.6, 0.6), (3.2, -0.5), (1.0, -1.0), (-1.6, -0.5)])
    paper(name + " body", [body], 0.0, roles[0], 0.08, parent=root)
    belly = blob([(-1.8, -0.3), (0.6, -0.2), (3.0, 0.1), (3.3, -0.4), (1.0, -0.95), (-1.4, -0.5)], 5)
    paper(name + " belly", [belly], 0.04, roles[1], 0.02, parent=root)
    paper(name + " fin", [blob([(0.6, -0.5), (1.5, -0.6), (0.9, -1.6), (0.3, -1.1)], 4)], 0.05, roles[0], 0.04, parent=root)
    paper(name + " brow", [stroke(curve([(2.3, 0.9), (2.6, 1.02), (2.9, 0.9)]), 0.05)], 0.06, roles[2], 0.008, parent=root)
    return {"root": root}


@asset("animals", "A raven in flight; bread=True gives it a piece of bread (Elijah at the brook).",
       "Black body, wedge tail, two wing blobs, beak; optional small loaf oval in the beak.",
       {"scale": 1.4, "z": 1.0, "args": {"bread": True}})
def raven(name, x, z, depth, scale=1.0, flip=1, bread=False):
    root = empty(name, x, z, depth, scale)
    root.scale.x *= flip
    paper(name + " tail", [[(-0.5, 0.05), (-0.95, 0.15), (-0.95, -0.15), (-0.5, -0.05)]], -0.01, "ink", 0.02, parent=root)
    far = paper(name + " far wing", [blob([(-0.2, 0.1), (-0.65, 0.7), (-0.25, 0.95), (0.15, 0.6), (0.2, 0.12)], 4)], -0.005,
                "hair", 0.02, parent=root, origin=(0.0, 0.1))
    paper(name + " body", [blob([(-0.55, 0.0), (-0.2, 0.2), (0.3, 0.18), (0.6, 0.06), (0.3, -0.18), (-0.2, -0.18)], 5)], 0.0,
          "ink", 0.03, parent=root)
    paper(name + " beak", [[(0.58, 0.12), (0.88, 0.04), (0.58, -0.02)]], 0.02, "hair", 0.012, parent=root)
    near = paper(name + " near wing", [blob([(-0.1, 0.05), (-0.05, 0.8), (0.42, 0.95), (0.56, 0.5), (0.36, 0.08)], 4)], 0.04,
                 "ink", 0.02, parent=root, origin=(0.1, 0.05))
    if bread:
        paper(name + " bread", [oval(0.95, 0.03, 0.12, 0.07)], 0.05, "bread", 0.02, parent=root)
    return {"root": root, "wings": {"far": far, "near": near}}


@asset("animals", "A rooster, crowing (Peter's denial).",
       "Body blob, lifted head, red comb and wattle, beak, three curved tail feathers, two thin legs.",
       {"scale": 2.2})
def rooster(name, x, z, depth, scale=1.0, flip=1, roles=("terracotta", "russet_dark", "wax", "ochre")):
    root = empty(name, x, z, depth, scale)
    root.scale.x *= flip
    paper(name + " legs", [stroke([(-0.05, 0.3), (-0.08, 0.0)], 0.04), stroke([(0.15, 0.3), (0.18, 0.0)], 0.04)], -0.02, roles[3],
          0.01, parent=root)
    feathers = [stroke(curve([(-0.3, 0.55), (-0.75, 1.0 + k * 0.14), (-1.0 + k * 0.1, 0.75 + k * 0.2)]), 0.14, 0.04) for k in range(3)]
    paper(name + " tail", feathers, -0.01, roles[1], 0.02, parent=root)
    paper(name + " body", [blob([(-0.42, 0.3), (-0.45, 0.65), (-0.1, 0.8), (0.3, 0.9), (0.42, 1.25), (0.6, 1.2), (0.5, 0.7), (0.3, 0.3)])],
          0.0, roles[0], 0.04, parent=root)
    paper(name + " wing", [blob([(-0.3, 0.42), (0.15, 0.7), (0.25, 0.45), (0.0, 0.33)], 4)], 0.03, roles[1], 0.015, parent=root)
    paper(name + " comb", [blob([(0.36, 1.24), (0.4, 1.42), (0.5, 1.32), (0.56, 1.46), (0.62, 1.3), (0.6, 1.2)], 3)], 0.02, roles[2],
          0.015, parent=root)
    paper(name + " wattle", [oval(0.6, 1.02, 0.045, 0.08)], 0.04, roles[2], 0.012, parent=root)
    paper(name + " beak", [[(0.58, 1.18), (0.78, 1.14), (0.58, 1.08)]], 0.03, roles[3], 0.012, parent=root)
    return {"root": root}


@asset("animals", "A serpent (the garden, the staff of Moses, the bronze serpent on the pole).",
       "One long S-curve stroke that tapers to the tail, a wedge head and a pale belly line.",
       {"scale": 1.6})
def serpent(name, x, z, depth, scale=1.0, flip=1, roles=("sage_dark", "sage")):
    spine = curve([(-1.2, 0.1), (-0.8, 0.5), (-0.3, 0.15), (0.2, 0.55), (0.6, 0.9), (0.95, 0.75)], 8)
    body = stroke(spine[::-1], 0.2, 0.04)
    head = blob([(0.85, 0.66), (1.0, 0.92), (1.3, 0.86), (1.4, 0.72), (1.2, 0.6)], 4)
    belly = stroke(spine[2:-2], 0.04)
    put = lambda shapes: [place(s, x, z, scale, flip) for s in shapes]
    return [paper(name, put([body, head]), depth, roles[0], 0.03), paper(name + " belly", put([belly]), depth - 0.03, roles[1], 0.006)]


@asset("animals", "A small bird in flight: sparrows that do not fall unseen, quail in the camp, birds of the air.",
       "Body blob, wedge tail, two wing blobs and a beak in earth colours.",
       {"scale": 1.2, "z": 1.0})
def sparrow(name, x, z, depth, scale=1.0, flip=1, roles=("camel_dark", "camel", "wood_dark")):
    root = empty(name, x, z, depth, scale * 0.6)
    root.scale.x *= flip
    paper(name + " tail", [[(-0.5, 0.05), (-0.9, 0.15), (-0.9, -0.12), (-0.5, -0.05)]], -0.01, roles[2], 0.02, parent=root)
    far = paper(name + " far wing", [blob([(-0.2, 0.1), (-0.6, 0.65), (-0.2, 0.85), (0.15, 0.55), (0.2, 0.12)], 4)], -0.005,
                roles[2], 0.02, parent=root, origin=(0.0, 0.1))
    paper(name + " body", [blob([(-0.55, 0.0), (-0.2, 0.2), (0.3, 0.18), (0.58, 0.06), (0.3, -0.18), (-0.2, -0.18)], 5)], 0.0,
          roles[1], 0.03, parent=root)
    paper(name + " beak", [[(0.56, 0.1), (0.78, 0.04), (0.56, 0.0)]], 0.02, "ochre", 0.012, parent=root)
    near = paper(name + " near wing", [blob([(-0.1, 0.05), (-0.05, 0.75), (0.4, 0.88), (0.52, 0.48), (0.34, 0.08)], 4)], 0.04,
                 roles[0], 0.02, parent=root, origin=(0.1, 0.05))
    return {"root": root, "wings": {"far": far, "near": near}}


@asset("animals", "A horse, standing, facing +x (Pharaoh's chariots, the road to Damascus, the riders of Revelation).",
       "Leg strokes with hooves, body blob, arched neck, long head, mane and tail strokes.",
       {"scale": 1.2})
def horse(name, x, z, depth, scale=1.0, flip=1, roles=("brown_robe", "brown_robe_dark", "hair")):
    root = empty(name, x, z, depth, scale)
    root.scale.x *= flip
    legs = [stroke([(-0.7, 0.8), (-0.74, 0.0)], 0.14, 0.1), stroke([(-0.45, 0.78), (-0.42, 0.0)], 0.14, 0.1),
            stroke([(0.45, 0.8), (0.42, 0.0)], 0.14, 0.1), stroke([(0.7, 0.8), (0.75, 0.0)], 0.14, 0.1)]
    paper(name + " legs", legs, -0.02, roles[1], 0.03, parent=root)
    paper(name + " hooves", [rect(-0.81, 0.0, -0.67, 0.08), rect(-0.49, 0.0, -0.35, 0.08), rect(0.35, 0.0, 0.49, 0.08),
                             rect(0.68, 0.0, 0.82, 0.08)], -0.01, roles[2], 0.03, parent=root)
    paper(name + " tail", [stroke(curve([(-0.9, 1.15), (-1.2, 0.9), (-1.2, 0.35)]), 0.16, 0.05)], -0.01, roles[2], 0.02, parent=root)
    paper(name + " body", [blob([(-0.92, 0.9), (-0.85, 1.28), (-0.3, 1.36), (0.4, 1.3), (0.85, 1.4), (0.98, 1.1), (0.85, 0.78),
                                 (0.2, 0.68), (-0.5, 0.7)])], 0.0, roles[0], 0.05, parent=root)
    head = empty(name + " head", 0.8, 1.25, 0.03, 1.0, parent=root)
    paper(name + " neck", [blob([(-0.14, -0.3), (0.06, 0.1), (0.3, 0.62), (0.56, 0.74), (0.6, 0.5), (0.42, 0.1), (0.24, -0.4)])],
          0.0, roles[0], 0.045, parent=head)
    paper(name + " skull", [blob([(0.34, 0.74), (0.54, 0.82), (0.86, 0.5), (1.0, 0.22), (0.9, 0.12), (0.62, 0.36), (0.4, 0.5)])],
          0.02, roles[0], 0.04, parent=head)
    paper(name + " ear", [[(0.4, 0.76), (0.44, 0.98), (0.54, 0.8)]], -0.01, roles[1], 0.02, parent=head)
    paper(name + " mane", [stroke(curve([(-0.06, -0.1), (0.14, 0.3), (0.36, 0.72)]), 0.12, 0.05)], 0.045, roles[2], 0.012,
          parent=head)
    return {"root": root, "head": head}
