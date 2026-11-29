"""Fire, lamps, glory, angels, stars and weather light."""

import math

from stage import asset, blob, curve, empty, glow_card, oval, paper, place, point, ray, rect, rng, stroke


@asset('light', 'Watch fire: ring of stones, crossed logs, three flame layers, sparks and a warm point light.',
       'Dark logs and stones; flame blobs in flame/amber/gold glowing paper pivoting at the base; halo card; point light.',
       {'scale': 1.6})
def campfire(name, x, z, depth, scale=1.0, light_energy=260.0, lift=1.3):
    root = empty(name, x, z, depth, scale)
    logs = [stroke([(-0.55, 0.02), (0.45, 0.20)], 0.13, 0.11), stroke([(0.55, 0.02), (-0.42, 0.22)], 0.13, 0.10),
            stroke([(-0.25, 0.0), (0.3, 0.06)], 0.12)]
    paper(name + " logs", logs, 0.0, "coal", 0.05, parent=root)
    ring = [oval(-0.7, 0.03, 0.16, 0.10), oval(-0.45, -0.05, 0.17, 0.10), oval(0.0, -0.08, 0.2, 0.10),
            oval(0.42, -0.05, 0.16, 0.10), oval(0.7, 0.04, 0.15, 0.10)]
    paper(name + " stones", ring, 0.04, "stone_dark", 0.05, parent=root)
    paper(name + " coals", [oval(0.0, 0.14, 0.34, 0.07)], 0.02, "ember", 0.01, glow=3.0, parent=root)
    outer = blob([(-0.40, 0.08), (-0.34, 0.42), (-0.20, 0.66), (-0.22, 0.95), (-0.02, 1.38), (0.10, 0.98),
                  (0.26, 0.74), (0.30, 0.44), (0.40, 0.08), (0.0, 0.02)])
    middle = blob([(-0.26, 0.10), (-0.22, 0.40), (-0.10, 0.62), (-0.04, 1.02), (0.10, 0.66), (0.20, 0.40),
                   (0.26, 0.10), (0.0, 0.05)])
    inner = blob([(-0.13, 0.10), (-0.10, 0.32), (0.0, 0.62), (0.09, 0.34), (0.13, 0.10), (0.0, 0.06)])
    side = blob([(0.10, 0.08), (0.20, 0.32), (0.34, 0.50), (0.42, 0.78), (0.46, 0.44), (0.44, 0.10)])
    flames = [
        paper(name + " flame outer", [outer], 0.03, "flame", 0.012, glow=1.5, parent=root, origin=(0.0, 0.06)),
        paper(name + " flame side", [side], 0.035, "flame", 0.012, glow=1.5, parent=root, origin=(0.3, 0.08)),
        paper(name + " flame middle", [middle], 0.05, "amber", 0.012, glow=1.9, parent=root, origin=(0.0, 0.06)),
        paper(name + " flame inner", [inner], 0.07, "gold", 0.012, glow=2.4, parent=root, origin=(0.0, 0.06)),
    ]
    halo = glow_card(name + " halo", 0.0, 0.5, 0.10, 2.6, "amber", power=0.42, falloff=2.6, parent=root)
    sparks = []
    random = rng(31)
    for i in range(7):
        spark = paper(f"{name} spark {i}", [oval(0, 0, 0.022, 0.022, steps=6)], 0.09, "gold", 0, glow=7.0,
                      parent=root, origin=(0, 0))
        spark["phase"] = random.random()
        spark["drift"] = random.uniform(-0.5, 0.5)
        spark["speed"] = random.uniform(0.22, 0.4)
        sparks.append(spark)
    lamp = point(name + " light", x, z + 0.55 * scale, depth, light_energy, "amber", radius=0.35, lift=lift)
    return {"root": root, "flames": flames, "halo": halo, "sparks": sparks, "light": lamp,
            "energy": light_energy, "level": 1.0}


def animate_fire(fire, seconds, level=None):
    from stage import flicker, wobble
    level = fire["level"] if level is None else level
    for i, flame in enumerate(fire["flames"]):
        w = wobble(seconds, 0.3 + i * 0.37, 4.2)
        w2 = wobble(seconds, 0.9 + i * 0.21, 6.5)
        size = 0.35 + 0.65 * level
        flame.scale = ((1.0 + 0.07 * w2) * (0.6 + 0.4 * level), 1.0, (1.0 + 0.16 * w) * size)
        flame.rotation_euler = (0.0, 0.07 * w2, 0.0)
        flame.color = (1, 1, 1, 0.25 + 0.75 * level)
    glow = flicker(seconds, 0.5) * level
    fire["halo"].color = (1, 1, 1, glow)
    fire["light"].data.energy = fire["energy"] * glow
    for spark in fire["sparks"]:
        life = (seconds * spark["speed"] + spark["phase"]) % 1.0
        spark.location = (spark["drift"] * life + 0.08 * math.sin(life * 9 + spark["phase"] * 20), -0.09,
                          0.5 + 1.9 * life)
        spark.color = (1, 1, 1, max(0.0, (1 - life) ** 1.5) * level * (0.6 if life > 0.05 else 0.0))


@asset('light', 'Heaven opening: a soft disc of light with a fan of rays below it.',
       'Two additive glow cards (core and heart) and eleven ray wedges; every piece starts at alpha 0.',
       {'standard': False})
def glory(name, x, z, depth, radius=6.0, rays=11, seed=4, spread=1.25, length=9.0):
    """A soft disc of light with a fan of rays below it. Everything starts invisible (alpha 0)."""
    random = rng(seed)
    core = glow_card(name + " core", x, z, depth, radius, "glory", power=0.80, falloff=2.4)
    heart = glow_card(name + " heart", x, z, depth - 0.2, radius * 0.30, "white_gold", power=1.1, falloff=2.0)
    beams = []
    for i in range(rays):
        angle = (i / (rays - 1) - 0.5) * 2 * spread + random.uniform(-0.05, 0.05)
        beam = ray(f"{name} ray {i}", x, z, depth - 0.4 - i * 0.03, length * random.uniform(0.75, 1.1),
                   random.uniform(0.5, 1.1), angle, "glory", power=0.34, falloff=1.6)
        beam["angle"] = angle
        beam["seed"] = random.random()
        beams.append(beam)
    for obj in (core, heart, *beams):
        obj.color = (1, 1, 1, 0)
    return {"core": core, "heart": heart, "rays": beams}


def animate_glory(parts, seconds, level):
    from stage import wobble
    parts["core"].color = (1, 1, 1, level * (1.0 + 0.04 * wobble(seconds, 0.2, 0.8)))
    parts["heart"].color = (1, 1, 1, level * (1.0 + 0.06 * wobble(seconds, 0.6, 1.1)))
    for beam in parts["rays"]:
        shimmer = 0.75 + 0.25 * wobble(seconds, beam["seed"] * 9, 0.6)
        beam.color = (1, 1, 1, max(0.0, level * shimmer))
        beam.rotation_euler = (0.0, math.pi + beam["angle"] + 0.03 * wobble(seconds, beam["seed"] * 5, 0.25), 0.0)


@asset('light', 'A tall figure cut from light: no face, a robe like a flame and two lifted wings.',
       'Wing blobs (gold, then lighter inner wing), robe blob, inner robe, head oval, all glowing paper, plus an aura card.',
       {'scale': 1.25, 'state': 'angel'})
def angel(name, x, z, depth, scale=1.0, power=1.0):
    """A tall figure cut from light: no face, a robe like a flame and two lifted wings."""
    root = empty(name, x, z, depth, scale)
    wing = [(0.10, 1.55), (0.55, 2.05), (1.15, 2.45), (1.75, 2.55), (1.55, 2.15), (1.62, 1.75), (1.30, 1.55),
            (1.28, 1.20), (0.95, 1.12), (0.82, 0.82), (0.50, 0.90), (0.18, 1.05)]
    inner_wing = [(0.12, 1.50), (0.50, 1.90), (1.0, 2.2), (1.45, 2.30), (1.28, 1.95), (1.30, 1.65), (1.0, 1.45),
                  (0.95, 1.20), (0.60, 1.10), (0.22, 1.15)]
    robe = [(-0.34, 0.0), (0.0, -0.10), (0.34, 0.0), (0.30, 0.6), (0.24, 1.2), (0.22, 1.62), (0.0, 1.74),
            (-0.22, 1.62), (-0.24, 1.2), (-0.30, 0.6)]
    parts = {"root": root, "pieces": []}
    for flip in (1, -1):
        parts["pieces"].append(paper(f"{name} wing {flip}", [blob(place(wing, flip=flip))], 0.0, "gold", 0.02,
                                     glow=0.75 * power, parent=root, origin=(0.1 * flip, 1.5)))
        parts["pieces"].append(paper(f"{name} wing light {flip}", [blob(place(inner_wing, flip=flip))], 0.03,
                                     "glory", 0.015, glow=1.05 * power, parent=root, origin=(0.1 * flip, 1.5)))
    parts["wings"] = parts["pieces"][:]
    parts["pieces"].append(paper(name + " robe", [blob(robe)], 0.06, "gold", 0.02, glow=1.1 * power, parent=root))
    parts["pieces"].append(paper(name + " robe light", [blob(place(robe, 0, 0.12, 0.72))], 0.08, "glory", 0.01,
                                 glow=1.5 * power, parent=root))
    parts["pieces"].append(paper(name + " head", [oval(0.0, 1.95, 0.17, 0.20)], 0.07, "white_gold", 0.015,
                                 glow=1.9 * power, parent=root))
    parts["halo"] = glow_card(name + " aura", 0.0, 1.5, 0.12, 3.4, "glory", power=0.42, falloff=2.4, parent=root)
    return parts


def animate_angel(parts, seconds, level, seed=0.0):
    """``level`` 0..1: the figure unfolds out of the light as it brightens and is simply not there at 0."""
    from stage import smooth, wobble
    root = parts["root"]
    if "full" not in parts:
        parts["full"] = tuple(root.scale)
    grow = 0.0005 + 0.9995 * smooth(min(1.0, level * 1.25)) ** 0.7
    root.scale = tuple(value * grow for value in parts["full"])
    for piece in parts["pieces"]:
        piece.color = (1, 1, 1, level)
    parts["halo"].color = (1, 1, 1, level * (1 + 0.05 * wobble(seconds, seed, 0.9)))
    for i, wing in enumerate(parts["wings"]):
        side = 1 if i < 2 else -1
        wing.rotation_euler = (0.0, side * (0.05 * wobble(seconds, seed + 0.3, 0.55) + 0.03), 0.0)


@asset('light', 'Clay oil lamp, hanging or standing, with a small flame and its light.',
       'Clay bowl blob, flame blob in glowing gold paper, halo card and a warm point light; optional cord.',
       {'scale': 2.4, 'args': {'hanging': False}})
def oil_lamp(name, x, z, depth, scale=1.0, energy=180.0, hanging=True, lift=1.2):
    root = empty(name, x, z, depth, scale)
    if hanging:
        paper(name + " cord", [stroke([(0.0, 0.16), (0.0, 3.2)], 0.025)], -0.01, "wood_dark", 0.01, parent=root)
    bowl = blob([(-0.26, 0.10), (-0.20, -0.06), (0.10, -0.10), (0.34, 0.02), (0.44, 0.10), (0.20, 0.13), (-0.1, 0.14)])
    paper(name + " bowl", [bowl], 0.0, "terracotta", 0.04, parent=root, shadow=False)
    flame = paper(name + " flame", [blob([(0.36, 0.08), (0.30, 0.20), (0.40, 0.44), (0.48, 0.20), (0.44, 0.08)])], 0.03,
                  "gold", 0.01, glow=2.6, parent=root, origin=(0.40, 0.09))
    halo = glow_card(name + " halo", 0.40, 0.24, 0.06, 2.4, "lamp", power=0.40, falloff=2.6, parent=root)
    light = point(name + " light", x + 0.40 * scale, z + 0.3 * scale, depth, energy, "lamp", radius=0.3, lift=lift)
    return {"root": root, "flames": [flame], "halo": halo, "sparks": [], "light": light, "energy": energy, "level": 1.0}


@asset("light", "A great star with long rays (the star the Magi followed).",
       "An eight-point star polygon in glowing paper, a small bright heart, a wide halo and one long ray pointing down.",
       {"scale": 1.3, "state": "light", "z": 1.2})
def star(name, x, z, depth, scale=1.0, beam=4.0):
    root = empty(name, x, z, depth, scale)
    points = []
    for k in range(16):
        a = math.tau * k / 16 + math.pi / 2
        r = (1.0 if k % 4 == 0 else 0.5 if k % 2 == 0 else 0.16)
        points.append((r * math.cos(a), r * math.sin(a)))
    pieces = [paper(name + " star", [points], 0.0, "glory", 0.0, glow=2.6, parent=root, shadow=False),
              paper(name + " heart", [oval(0.0, 0.0, 0.16, 0.16)], 0.02, "white_gold", 0.0, glow=4.0, parent=root, shadow=False)]
    halo = glow_card(name + " halo", 0.0, 0.0, 0.05, 2.6, "glory", power=0.7, falloff=2.4, parent=root)
    shaft = ray(name + " beam", 0.0, 0.0, 0.03, beam, 0.5, 0.0, "glory", power=0.5, falloff=1.4, parent=root)
    return {"root": root, "pieces": pieces, "halo": halo, "beam": shaft}


@asset("light", "A single candle with a living flame (prayer, vigil, devotional close-ups).",
       "Wax column with a drip, a wick stroke, a flame blob in glowing gold, halo card and a small warm light.",
       {"scale": 1.5, "state": "fire"})
def candle(name, x, z, depth, scale=1.0, height=1.1, energy=160.0):
    root = empty(name, x, z, depth, scale)
    paper(name + " wax", [rect(-0.16, 0.0, 0.16, height)], 0.0, "cream", 0.05, parent=root)
    paper(name + " drip", [blob([(0.02, height), (0.16, height), (0.17, height - 0.34), (0.1, height - 0.42), (0.05, height - 0.2)], 4)],
          0.03, "linen", 0.02, parent=root)
    paper(name + " wick", [stroke([(0.0, height), (0.0, height + 0.1)], 0.025)], 0.02, "coal", 0.006, parent=root)
    flame = paper(name + " flame", [blob([(-0.09, height + 0.08), (-0.08, height + 0.24), (0.0, height + 0.56), (0.08, height + 0.24),
                                          (0.09, height + 0.08)], 5)], 0.05, "gold", 0.01, glow=2.6, parent=root,
                  origin=(0.0, height + 0.08))
    halo = glow_card(name + " halo", 0.0, height + 0.3, 0.08, 2.4, "lamp", power=0.42, falloff=2.6, parent=root)
    lamp = point(name + " light", x, z + (height + 0.3) * scale, depth, energy, "lamp", radius=0.3, lift=1.2)
    return {"root": root, "flames": [flame], "halo": halo, "sparks": [], "light": lamp, "energy": energy, "level": 1.0}


@asset("light", "A hand torch (the arrest in the garden, Gideon's jars, a night search).",
       "Wooden handle stroke, a dark wrapped head and two flame blobs with a halo and light.",
       {"scale": 1.2, "state": "fire"})
def torch(name, x, z, depth, scale=1.0, energy=220.0):
    root = empty(name, x, z, depth, scale)
    paper(name + " handle", [stroke([(0.0, 0.0), (0.0, 1.2)], 0.09, 0.07)], 0.0, "wood_dark", 0.03, parent=root)
    paper(name + " head", [oval(0.0, 1.26, 0.13, 0.16)], 0.02, "coal", 0.04, parent=root)
    outer = blob([(-0.2, 1.3), (-0.17, 1.55), (-0.08, 1.75), (0.0, 2.1), (0.1, 1.76), (0.18, 1.55), (0.2, 1.3), (0.0, 1.26)], 4)
    inner = blob([(-0.09, 1.32), (-0.07, 1.5), (0.0, 1.76), (0.07, 1.5), (0.09, 1.32)], 4)
    flames = [paper(name + " flame", [outer], 0.04, "flame", 0.01, glow=1.6, parent=root, origin=(0.0, 1.28)),
              paper(name + " flame core", [inner], 0.06, "gold", 0.01, glow=2.4, parent=root, origin=(0.0, 1.28))]
    halo = glow_card(name + " halo", 0.0, 1.6, 0.09, 2.2, "amber", power=0.42, falloff=2.6, parent=root)
    lamp = point(name + " light", x, z + 1.6 * scale, depth, energy, "amber", radius=0.3, lift=1.2)
    return {"root": root, "flames": flames, "halo": halo, "sparks": [], "light": lamp, "energy": energy, "level": 1.0}


@asset("light", "A fork of lightning (Sinai, the storm on the lake, Elijah on the mountain).",
       "A jagged glowing stroke from the top of the frame with one short branch; alpha 0 until the shot flashes it.",
       {"scale": 0.7, "state": "light", "z": 3.4})
def lightning(name, x, z, depth, scale=1.0, seed=1):
    random = rng(seed * 31 + 7)
    spine, px, pz = [(0.0, 0.0)], 0.0, 0.0
    for _ in range(9):
        px += random.uniform(-0.5, 0.5)
        pz -= random.uniform(0.35, 0.6)
        spine.append((px, pz))
    branch = [spine[4], (spine[4][0] + 0.6, spine[4][1] - 0.5), (spine[4][0] + 0.75, spine[4][1] - 1.1)]
    put = lambda shapes: [place(s, x, z, scale) for s in shapes]
    bolt = paper(name, put([stroke(spine, 0.12, 0.03), stroke(branch, 0.06, 0.015)]), depth, "lightning", 0.0, glow=5.0, shadow=False)
    flash = glow_card(name + " flash", x, z - 2.0 * scale, depth - 0.1, 7.0 * scale, "lightning", power=0.6, falloff=2.0)
    parts = {"bolt": bolt, "flash": flash, "full": tuple(bolt.scale)}
    return parts


def strike(parts, level):
    """Show the lightning at ``level`` 0..1 (0 removes the bolt completely, not just its glow)."""
    bolt = parts["bolt"]
    bolt.scale = parts["full"] if level > 0.02 else (0.0001, 0.0001, 0.0001)
    bolt.color = (1, 1, 1, level)
    parts["flash"].color = (1, 1, 1, level)


@asset("light", "A pillar of fire by night (the Exodus).",
       "One flame as tall as the frame: three nested flame blobs with wavering edges in three glowing tones, with a tall halo.",
       {"scale": 0.5, "state": "fire"})
def pillar_of_fire(name, x, z, depth, scale=1.0, energy=900.0):
    root = empty(name, x, z, depth, scale)
    outer = blob([(-0.95, 0.0), (-1.05, 1.2), (-0.7, 2.4), (-0.85, 3.6), (-0.4, 4.9), (-0.5, 5.8), (0.0, 7.2), (0.45, 5.9),
                  (0.35, 4.8), (0.8, 3.7), (0.65, 2.5), (1.0, 1.3), (0.95, 0.0), (0.0, -0.15)])
    middle = blob([(-0.6, 0.1), (-0.65, 1.3), (-0.4, 2.5), (-0.5, 3.7), (-0.15, 5.0), (0.0, 6.2), (0.2, 5.0), (0.5, 3.8),
                   (0.38, 2.6), (0.65, 1.4), (0.6, 0.1), (0.0, 0.0)])
    inner = blob([(-0.3, 0.15), (-0.32, 1.4), (-0.18, 2.8), (0.0, 4.6), (0.2, 2.8), (0.32, 1.4), (0.3, 0.15), (0.0, 0.08)])
    flames = [paper(name + " flame outer", [outer], 0.0, "flame", 0.01, glow=1.5, parent=root, origin=(0.0, 0.0)),
              paper(name + " flame middle", [middle], 0.02, "amber", 0.01, glow=1.9, parent=root, origin=(0.0, 0.0)),
              paper(name + " flame inner", [inner], 0.04, "gold", 0.01, glow=2.4, parent=root, origin=(0.0, 0.0))]
    halo = glow_card(name + " halo", 0.0, 3.6, 0.15, 5.0, "amber", power=0.5, falloff=2.4, parent=root, aspect=0.55)
    lamp = point(name + " light", x, z + 2.5 * scale, depth, energy, "amber", radius=0.8, lift=2.0)
    return {"root": root, "flames": flames, "halo": halo, "sparks": [], "light": lamp, "energy": energy, "level": 1.0}


@asset("light", "A pillar of cloud by day.",
       "A leaning stack of flat-bottomed cloud puffs that grows wider toward the top.",
       {"scale": 0.5})
def pillar_of_cloud(name, x, z, depth, scale=1.0, roles=("cloud_shade", "cloud")):
    random = rng(41)
    low, high = [], []
    for i in range(9):
        level = i * 0.75
        half = 0.55 + i * 0.09
        for k in range(3):
            cx = (k - 1) * half * 0.7 + random.uniform(-0.1, 0.1) + i * 0.05
            low.append(oval(cx, level + 0.35, half * 0.62, 0.42, steps=16))
            high.append(oval(cx - 0.1, level + 0.5, half * 0.4, 0.28, steps=14))
    put = lambda shapes: [place(s, x, z, scale) for s in shapes]
    return [paper(name, put(low), depth, roles[0], 0.03, self_light=0.2), paper(name + " light", put(high), depth - 0.05, roles[1], 0.02, self_light=0.26)]


@asset("light", "A quiet column of light from above: the way to show that God is near without drawing Him.",
       "Three overlapping ray wedges of different widths and a small heart glow where the light lands.",
       {"standard": False})
def presence(name, x, z, depth, length=9.0, width=1.3, power=0.5):
    beams = [ray(f"{name} beam {i}", x, z, depth - i * 0.05, length * (1.0 - i * 0.08), width * (1.0 - i * 0.28), 0.0, "glory",
                 power=power * (0.7 + 0.3 * i), falloff=1.5) for i in range(3)]
    pool = glow_card(name + " pool", x, z - length * 0.92, depth - 0.2, width * 1.6, "glory", power=power * 0.8, falloff=2.2, aspect=1.8)
    for index, beam in enumerate(beams):
        beam["angle"], beam["seed"] = 0.0, 0.2 + 0.31 * index
    for obj in (*beams, pool):
        obj.color = (1, 1, 1, 0)
    return {"rays": beams, "core": pool, "heart": pool}


@asset("light", "A chariot and horse of fire (Elijah taken up; the hills full of horses and chariots around Elisha).",
       "A wheel of glowing strokes, a curved car and a galloping horse (legs, body, neck, head, mane), all in flame "
       "colours, with a long halo.",
       {"scale": 0.7, "state": "fire"})
def chariot_of_fire(name, x, z, depth, scale=1.0, flip=1):
    root = empty(name, x, z, depth, scale)
    root.scale.x *= flip
    rim = [(0.55 * math.cos(a), 0.6 + 0.55 * math.sin(a)) for a in (math.tau * k / 28 for k in range(29))]
    spokes = [stroke([(0.0, 0.6), (0.5 * math.cos(a), 0.6 + 0.5 * math.sin(a))], 0.04) for a in (math.tau * k / 8 for k in range(8))]
    car = blob([(-0.9, 0.7), (-1.0, 1.6), (-0.6, 1.9), (-0.2, 1.2), (0.7, 1.0), (0.7, 0.7)], 4)
    legs = [stroke([(1.3, 0.95), (1.05, 0.25)], 0.12, 0.07), stroke([(1.55, 0.95), (1.75, 0.2)], 0.12, 0.07),
            stroke([(2.35, 1.0), (2.2, 0.25)], 0.12, 0.07), stroke([(2.6, 1.0), (3.05, 0.45)], 0.12, 0.07)]
    body = blob([(1.1, 1.0), (1.15, 1.4), (1.7, 1.5), (2.4, 1.45), (2.85, 1.55), (2.95, 1.2), (2.8, 0.9), (2.1, 0.8), (1.5, 0.82)])
    neck = blob([(2.6, 1.2), (2.8, 1.6), (3.05, 2.15), (3.3, 2.3), (3.38, 2.05), (3.2, 1.6), (3.0, 1.15)])
    skull = blob([(3.1, 2.3), (3.3, 2.4), (3.62, 2.1), (3.78, 1.82), (3.68, 1.72), (3.4, 1.95), (3.18, 2.08)])
    mane = blob([(2.75, 1.5), (2.5, 2.1), (2.9, 1.95), (2.8, 2.55), (3.15, 2.3)], 3)
    tail = blob([(1.15, 1.35), (0.75, 1.7), (0.95, 1.2), (0.7, 1.05)], 3)
    pieces = [paper(name + " car", [car], 0.0, "flame", 0.02, glow=1.5, parent=root),
              paper(name + " horse legs", legs, 0.005, "flame", 0.02, glow=1.5, parent=root),
              paper(name + " horse", [body, neck, skull], 0.01, "amber", 0.02, glow=1.8, parent=root),
              paper(name + " mane", [mane, tail], 0.03, "gold", 0.01, glow=2.4, parent=root),
              paper(name + " wheel", [stroke(rim, 0.08)] + spokes, 0.04, "gold", 0.02, glow=2.4, parent=root)]
    halo = glow_card(name + " halo", 0.9, 1.4, 0.08, 3.6, "amber", power=0.5, falloff=2.4, parent=root, aspect=1.5)
    return {"root": root, "pieces": pieces, "halo": halo}


@asset("light", "Tongues of fire, one above each head (Pentecost). Each flame is its own object so they can appear in turn.",
       "A row of small three-layer flames with a shared soft halo; give 'count' and 'spacing'.",
       {"scale": 1.0, "state": "fire", "z": 0.6})
def tongues_of_fire(name, x, z, depth, scale=1.0, count=7, spacing=0.9):
    made = {"flames": [], "sparks": [], "level": 1.0}
    roots_made = []
    for i in range(count):
        fx = x + (i - (count - 1) / 2) * spacing * scale
        root = empty(f"{name} {i}", fx, z, depth, scale)
        outer = blob([(-0.14, 0.0), (-0.13, 0.22), (-0.04, 0.42), (0.02, 0.7), (0.1, 0.4), (0.15, 0.2), (0.14, 0.0), (0.0, -0.04)], 4)
        inner = blob([(-0.07, 0.03), (-0.05, 0.2), (0.0, 0.42), (0.06, 0.2), (0.07, 0.03)], 4)
        made["flames"].append(paper(f"{name} {i} flame", [outer], 0.0, "amber", 0.01, glow=1.9, parent=root, origin=(0.0, 0.0)))
        made["flames"].append(paper(f"{name} {i} core", [inner], 0.02, "gold", 0.01, glow=2.6, parent=root, origin=(0.0, 0.03)))
        glow_card(f"{name} {i} halo", 0.0, 0.3, 0.04, 0.9, "amber", power=0.4, falloff=2.4, parent=root)
        roots_made.append(root)
    made["tongues"] = roots_made
    return made


@asset("light", "Smoke or cloud that fills a place (the temple filled with smoke, the cloud on the mountain, incense).",
       "A column of soft grey puffs, each its own object so they can rise and fade one after another.",
       {"scale": 0.7})
def smoke(name, x, z, depth, scale=1.0, puffs=6, role="cloud_shade"):
    random = rng(puffs * 5 + 3)
    made = []
    for i in range(puffs):
        r = (0.35 + i * 0.09) * scale
        puff = paper(f"{name} {i}", [oval(0.0, 0.0, r, r * 0.8), oval(r * 0.7, 0.08 * scale, r * 0.7, r * 0.55),
                                     oval(-r * 0.6, -0.05 * scale, r * 0.6, r * 0.5)], depth - i * 0.02, role, 0.02,
                     origin=(0.0, 0.0), self_light=0.22, shadow=False)
        from stage import to_world
        puff.location = to_world(x + random.uniform(-0.25, 0.25) * scale, z + i * 0.6 * scale, depth - i * 0.02)
        made.append(puff)
    return made
