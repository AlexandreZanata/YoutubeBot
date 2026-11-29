"""Story props: the things single Bible stories need, and the signs of church life.

Animals beyond the stable, the plagues, Babel, Sinai, the kings and the prophets, the Passion, Revelation and
the devotional symbols (heart, anchor, bell, praying hands). Same rules as every other prop: flat paper shapes,
two or three sheets of depth, no faces, colours only from the palette.
"""

import math

from stage import asset, blob, curve, empty, glow_card, oval, paper, rect, rng, stroke


def _beast(name, x, z, depth, scale, flip, roles, body=(1.0, 0.42), leg=0.6, neck=(0.42, 0.4), head=(0.24, 0.16),
           leg_width=0.11, droop=-0.25):
    """A four-legged animal seen from the side, facing +x. Returns (root, height of the back, head centre)."""
    main, dark = roles[0], roles[1]
    root = empty(name, x, z, depth, scale)
    root.scale.x *= flip
    half, tall = body[0] / 2, body[1]
    back = leg + tall
    for i, lx in enumerate((-half * 0.80, -half * 0.52, half * 0.46, half * 0.74)):
        far = i % 2 == 0
        paper(f"{name} leg {i}", [stroke([(lx, leg + 0.12), (lx + (-0.02 if far else 0.03), 0.0)], leg_width, leg_width * 0.8)],
              -0.01 if far else 0.03, dark if far else main, 0.02, parent=root)
    paper(name + " body", [oval(0.0, leg + tall / 2, half, tall / 2)], 0.02, main, 0.04, parent=root)
    hx, hz = half * 0.8 + neck[0], back - 0.12 + neck[1]
    paper(name + " neck", [stroke([(half * 0.62, leg + tall * 0.6), (hx - 0.04, hz - 0.02)], tall * 0.66, head[1] * 1.6)], 0.035,
          main, 0.035, parent=root)
    paper(name + " head", [oval(hx + head[0] * 0.45, hz - 0.02, head[0], head[1], droop)], 0.05, main, 0.035, parent=root)
    return root, back, (hx, hz)


# ============================================================================== animals

@asset("animals", "A goat (the sheep and the goats, the scapegoat, Jacob's flocks, the kid of the prodigal's brother).",
       "Side-view beast: oval body, four stroke legs (far pair darker), tapered neck, tilted head oval; two back-swept horn "
       "strokes, a chin beard triangle and a short raised tail.", {"scale": 1.25})
def goat(name, x, z, depth, scale=1.0, flip=1, roles=("wool_shade", "wool_dark", "hair")):
    root, back, (hx, hz) = _beast(name, x, z, depth, scale, flip, roles, body=(0.95, 0.4), leg=0.52, neck=(0.3, 0.34))
    horns = [stroke(curve([(hx + 0.02, hz + 0.12), (hx - 0.12, hz + 0.36), (hx - 0.32, hz + 0.4)]), 0.06, 0.015),
             stroke(curve([(hx + 0.1, hz + 0.12), (hx - 0.02, hz + 0.4), (hx - 0.2, hz + 0.48)]), 0.06, 0.015)]
    paper(name + " horns", horns, 0.06, roles[2], 0.015, parent=root)
    paper(name + " beard", [[(hx + 0.16, hz - 0.14), (hx + 0.26, hz - 0.14), (hx + 0.18, hz - 0.36)]], 0.045, roles[1], 0.012,
          parent=root)
    paper(name + " tail", [[(-0.46, back - 0.06), (-0.62, back + 0.12), (-0.5, back - 0.16)]], 0.01, roles[1], 0.02, parent=root)
    return {"root": root}


@asset("animals", "A ram with curled horns (the ram in the thicket on Moriah, Daniel's vision, the rams' horns of Jericho).",
       "Woolly body from overlapping ovals on stroke legs, dark face oval, one spiral horn stroke curling round the ear.",
       {"scale": 1.25})
def ram(name, x, z, depth, scale=1.0, flip=1, roles=("wool", "wool_dark", "sheep_face", "ochre")):
    root, back, (hx, hz) = _beast(name, x, z, depth, scale, flip, (roles[0], roles[1]), body=(1.0, 0.46), leg=0.48,
                                  neck=(0.22, 0.26), head=(0.2, 0.15))
    wool = [oval(-0.3 + 0.2 * i, back - 0.1 + 0.05 * math.sin(i * 1.7), 0.2, 0.17) for i in range(5)]
    paper(name + " wool", wool, 0.04, roles[0], 0.03, parent=root)
    paper(name + " face", [oval(hx + 0.14, hz - 0.03, 0.17, 0.12, -0.3)], 0.06, roles[2], 0.02, parent=root)
    spiral = [(hx - 0.02 + (0.2 - 0.022 * k) * math.cos(1.2 + k * 0.62), hz + 0.06 + (0.2 - 0.022 * k) * math.sin(1.2 + k * 0.62))
              for k in range(9)]
    paper(name + " horn", [stroke(spiral, 0.09, 0.03)], 0.07, roles[3], 0.02, parent=root)
    return {"root": root}


@asset("animals", "A pig (the far country of the prodigal son, the herd of the Gadarenes).",
       "Round body oval on short stroke legs, head oval with a flat snout disc, triangle ear and a curled tail stroke.",
       {"scale": 1.35})
def pig(name, x, z, depth, scale=1.0, flip=1, roles=("rose_robe", "rose_robe_dark")):
    root, back, (hx, hz) = _beast(name, x, z, depth, scale, flip, roles, body=(1.05, 0.52), leg=0.3, neck=(0.06, 0.02),
                                  head=(0.24, 0.2), leg_width=0.13, droop=-0.1)
    paper(name + " snout", [oval(hx + 0.34, hz - 0.05, 0.08, 0.1)], 0.06, roles[1], 0.02, parent=root)
    paper(name + " ear", [[(hx, hz + 0.12), (hx + 0.16, hz + 0.3), (hx + 0.2, hz + 0.1)]], 0.065, roles[1], 0.015, parent=root)
    curl = [(-0.56 - 0.08 * math.cos(k * 0.9) * (1 - k / 9), back - 0.14 + 0.08 * math.sin(k * 0.9) + k * 0.012) for k in range(8)]
    paper(name + " tail", [stroke(curl, 0.035, 0.02)], 0.01, roles[1], 0.01, parent=root)
    return {"root": root}


@asset("animals", "A dog; grey roles make it the wolf (the dogs at the rich man's gate, the wolf and the Good Shepherd).",
       "Lean body oval, long stroke legs, pointed muzzle blob, two triangle ears and a tail stroke; wolf = grey paper.",
       {"scale": 1.25, "args": {"wolf": False}})
def dog(name, x, z, depth, scale=1.0, flip=1, wolf=False, roles=None):
    roles = roles or (("grey_robe", "grey_robe_dark") if wolf else ("camel", "camel_dark"))
    root, back, (hx, hz) = _beast(name, x, z, depth, scale, flip, roles, body=(1.0, 0.34), leg=0.52, neck=(0.2, 0.26),
                                  head=(0.2, 0.13), leg_width=0.09, droop=-0.15)
    paper(name + " muzzle", [[(hx + 0.2, hz + 0.06), (hx + 0.5, hz - 0.04), (hx + 0.2, hz - 0.12)]], 0.055, roles[0], 0.025,
          parent=root)
    paper(name + " ears", [[(hx - 0.06, hz + 0.08), (hx - 0.02, hz + 0.34), (hx + 0.1, hz + 0.1)],
                           [(hx + 0.06, hz + 0.1), (hx + 0.14, hz + 0.32), (hx + 0.2, hz + 0.08)]], 0.06, roles[1], 0.015, parent=root)
    tail = curve([(-0.48, back - 0.1), (-0.72, back + (0.0 if wolf else 0.2)), (-0.86, back + (-0.2 if wolf else 0.42))])
    paper(name + " tail", [stroke(tail, 0.1, 0.03)], 0.01, roles[1], 0.02, parent=root)
    return {"root": root}


@asset("animals", "A deer (as the deer pants for streams of water, Psalm 42; feet like the feet of a deer).",
       "Slender body oval on long thin legs, long neck stroke, small head, branching antler strokes and a white tail dab.",
       {"scale": 1.1})
def deer(name, x, z, depth, scale=1.0, flip=1, antlers=True, roles=("camel", "camel_dark", "cream")):
    root, back, (hx, hz) = _beast(name, x, z, depth, scale, flip, roles, body=(1.0, 0.36), leg=0.78, neck=(0.24, 0.58),
                                  head=(0.2, 0.11), leg_width=0.07, droop=-0.2)
    if antlers:
        base = (hx + 0.02, hz + 0.08)
        beams = [stroke(curve([base, (hx - 0.1, hz + 0.4), (hx + 0.02, hz + 0.7)]), 0.04, 0.012),
                 stroke([(hx - 0.08, hz + 0.34), (hx - 0.26, hz + 0.52)], 0.03, 0.01),
                 stroke([(hx - 0.05, hz + 0.52), (hx + 0.16, hz + 0.62)], 0.03, 0.01),
                 stroke(curve([(hx + 0.1, hz + 0.08), (hx + 0.12, hz + 0.36), (hx + 0.3, hz + 0.56)]), 0.04, 0.012)]
        paper(name + " antlers", beams, 0.06, roles[1], 0.012, parent=root)
    paper(name + " ear", [oval(hx - 0.04, hz + 0.1, 0.11, 0.05, 2.4, 10)], 0.055, roles[1], 0.012, parent=root)
    paper(name + " tail", [oval(-0.52, back - 0.08, 0.08, 0.06)], 0.03, roles[2], 0.015, parent=root)
    return {"root": root}


@asset("animals", "An eagle with spread wings (they shall mount up with wings like eagles; carried on eagles' wings).",
       "Body blob with a white head, hooked beak triangle and fan tail; two long feathered wing blobs that pivot at the "
       "shoulder so the action 'fly' can beat them.", {"scale": 1.1, "z": 1.0})
def eagle(name, x, z, depth, scale=1.0, flip=1, roles=("brown_robe", "brown_robe_dark", "cream", "ochre")):
    root = empty(name, x, z, depth, scale)
    root.scale.x *= flip
    paper(name + " tail", [[(-0.4, 0.04), (-0.86, 0.2), (-0.92, 0.0), (-0.86, -0.2), (-0.4, -0.06)]], -0.01, roles[1], 0.02,
          parent=root)
    feather = lambda sign: blob([(0.0, 0.0), (-0.3, 0.55 * sign), (-0.2, 1.25 * sign), (0.12, 1.0 * sign), (0.3, 1.3 * sign),
                                 (0.42, 0.7 * sign), (0.3, 0.05 * sign)], 4)
    far = paper(name + " far wing", [feather(1)], -0.005, roles[1], 0.02, parent=root, origin=(0.0, 0.08))
    paper(name + " body", [blob([(-0.5, 0.0), (-0.2, 0.2), (0.3, 0.18), (0.5, 0.06), (0.3, -0.16), (-0.2, -0.18)], 5)], 0.0,
          roles[0], 0.03, parent=root)
    paper(name + " head", [oval(0.5, 0.1, 0.17, 0.14)], 0.02, roles[2], 0.025, parent=root)
    paper(name + " beak", [[(0.62, 0.14), (0.84, 0.06), (0.74, -0.04), (0.6, 0.02)]], 0.03, roles[3], 0.012, parent=root)
    near = paper(name + " near wing", [feather(1)], 0.04, roles[0], 0.02, parent=root, origin=(0.05, 0.05))
    near.rotation_euler = (0.0, -0.5, 0.0)
    far.rotation_euler = (0.0, 0.35, 0.0)
    return {"root": root, "wings": {"far": far, "near": near}}


@asset("animals", "A frog (the second plague of Egypt).",
       "Squat body blob, folded back-leg blob, front-leg stroke and two eye bumps; no pupils.", {"scale": 2.4})
def frog(name, x, z, depth, scale=1.0, flip=1, roles=("meadow", "meadow_dark")):
    root = empty(name, x, z, depth, scale)
    root.scale.x *= flip
    paper(name + " back leg", [blob([(-0.3, 0.0), (-0.36, 0.2), (-0.12, 0.3), (0.06, 0.14), (-0.02, 0.0)], 4)], -0.01, roles[1],
          0.02, parent=root)
    paper(name + " body", [blob([(-0.26, 0.06), (-0.2, 0.3), (0.12, 0.4), (0.38, 0.3), (0.4, 0.14), (0.2, 0.04)], 5)], 0.0,
          roles[0], 0.03, parent=root)
    paper(name + " front leg", [stroke([(0.2, 0.14), (0.26, 0.0), (0.38, 0.0)], 0.05)], 0.02, roles[1], 0.012, parent=root)
    paper(name + " eyes", [oval(0.26, 0.42, 0.07), oval(0.36, 0.38, 0.06)], 0.01, roles[0], 0.02, parent=root)
    return {"root": root}


@asset("animals", "A quail (the meat God sent to the camp in the evening).",
       "Plump body oval, small head with a forward crest feather, short beak triangle, two stick legs.", {"scale": 2.2})
def quail(name, x, z, depth, scale=1.0, flip=1, roles=("camel", "camel_dark", "cream")):
    root = empty(name, x, z, depth, scale)
    root.scale.x *= flip
    paper(name + " legs", [stroke([(-0.05, 0.16), (-0.07, 0.0)], 0.03), stroke([(0.08, 0.16), (0.1, 0.0)], 0.03)], -0.01,
          roles[1], 0.008, parent=root)
    paper(name + " body", [oval(0.0, 0.3, 0.3, 0.2, 0.15)], 0.0, roles[0], 0.03, parent=root)
    paper(name + " wing", [oval(-0.05, 0.3, 0.18, 0.1, 0.3, 12)], 0.02, roles[1], 0.012, parent=root)
    paper(name + " head", [oval(0.28, 0.5, 0.11)], 0.02, roles[0], 0.025, parent=root)
    paper(name + " beak", [[(0.37, 0.52), (0.5, 0.48), (0.37, 0.44)]], 0.03, roles[2], 0.01, parent=root)
    paper(name + " crest", [stroke(curve([(0.28, 0.6), (0.34, 0.72), (0.44, 0.7)]), 0.03, 0.01)], 0.03, roles[1], 0.008,
          parent=root)
    return {"root": root}


@asset("animals", "An elephant (the animals going into the ark, the fullness of creation).",
       "Huge body oval on four pillar legs, great ear blob, trunk stroke curling down and a small tusk.", {"scale": 0.8})
def elephant(name, x, z, depth, scale=1.0, flip=1, roles=("grey_robe", "grey_robe_dark", "cream")):
    root, back, (hx, hz) = _beast(name, x, z, depth, scale, flip, roles, body=(1.7, 1.0), leg=0.75, neck=(0.0, -0.1),
                                  head=(0.42, 0.4), leg_width=0.3, droop=0.0)
    trunk = curve([(hx + 0.5, hz - 0.1), (hx + 0.72, hz - 0.6), (hx + 0.66, hz - 1.15), (hx + 0.86, hz - 1.3)])
    paper(name + " trunk", [stroke(trunk, 0.26, 0.1)], 0.045, roles[0], 0.03, parent=root)
    paper(name + " ear", [blob([(hx - 0.2, hz + 0.3), (hx - 0.4, hz - 0.1), (hx - 0.2, hz - 0.6), (hx + 0.12, hz - 0.3),
                                (hx + 0.1, hz + 0.2)], 5)], 0.07, roles[1], 0.025, parent=root)
    paper(name + " tusk", [stroke(curve([(hx + 0.42, hz - 0.36), (hx + 0.62, hz - 0.56), (hx + 0.84, hz - 0.5)]), 0.07, 0.02)],
          0.06, roles[2], 0.015, parent=root)
    paper(name + " tail", [stroke([(-0.84, back - 0.2), (-0.96, back - 0.75)], 0.05, 0.02)], 0.0, roles[1], 0.01, parent=root)
    return {"root": root}


@asset("animals", "A giraffe (the animals going into the ark two by two).",
       "Sloped body oval on long legs, a very long neck stroke, small head with two horn pins, darker patch ovals.",
       {"scale": 0.62})
def giraffe(name, x, z, depth, scale=1.0, flip=1, roles=("straw", "camel_dark")):
    root, back, (hx, hz) = _beast(name, x, z, depth, scale, flip, roles, body=(1.1, 0.5), leg=1.25, neck=(0.5, 1.7),
                                  head=(0.22, 0.11), leg_width=0.1, droop=-0.3)
    random = rng(41)
    spots = [oval(random.uniform(-0.4, 0.4), 1.25 + random.uniform(0.1, 0.4), random.uniform(0.05, 0.1), random.uniform(0.04, 0.08),
                  random.uniform(0, 3), 8) for _ in range(9)]
    spots += [oval(0.52 + 0.4 * k / 5, 1.75 + 1.35 * k / 5, 0.06, 0.08, 0.3, 8) for k in range(5)]
    paper(name + " spots", spots, 0.06, roles[1], 0.006, parent=root)
    paper(name + " horns", [stroke([(hx + 0.02, hz + 0.08), (hx, hz + 0.24)], 0.04), stroke([(hx + 0.1, hz + 0.08), (hx + 0.1, hz + 0.24)], 0.04)],
          0.055, roles[1], 0.01, parent=root)
    paper(name + " tail", [stroke([(-0.54, back - 0.1), (-0.64, back - 0.7)], 0.04, 0.02)], 0.0, roles[1], 0.01, parent=root)
    return {"root": root}


@asset("animals", "The great red dragon of Revelation 12, drawn as a sign in the sky rather than as a monster.",
       "Serpent body stroke in three coils, a wedge head with two horn strokes, one bat-wing blob with rib strokes and a "
       "tapering tail; all in dark crimson with a faint ember glow line along the back.", {"scale": 0.7, "z": 0.6})
def dragon(name, x, z, depth, scale=1.0, flip=1, roles=("crimson_dark", "crimson", "ember")):
    root = empty(name, x, z, depth, scale)
    root.scale.x *= flip
    spine = curve([(-2.2, 0.5), (-1.6, 0.1), (-1.0, 0.7), (-0.3, 0.2), (0.4, 0.9), (1.0, 1.5), (1.5, 1.4)], 8)
    wing = paper(name + " wing", [blob([(-0.2, 0.7), (-1.0, 2.4), (-0.3, 2.0), (0.1, 2.6), (0.5, 1.9), (1.0, 2.3), (0.8, 1.0)], 4)],
                 -0.01, roles[0], 0.02, parent=root, origin=(0.2, 0.8))
    paper(name + " body", [stroke(spine, 0.5, 0.2)], 0.0, roles[0], 0.04, parent=root)
    paper(name + " back", [stroke(spine, 0.05, 0.03)], 0.03, roles[2], 0.004, glow=0.9, parent=root)
    paper(name + " head", [[(1.4, 1.62), (2.2, 1.4), (1.5, 1.14)]], 0.04, roles[1], 0.035, parent=root)
    paper(name + " horns", [stroke([(1.5, 1.6), (1.2, 1.95)], 0.07, 0.02), stroke([(1.62, 1.58), (1.42, 2.0)], 0.07, 0.02)], 0.05,
          roles[0], 0.012, parent=root)
    return {"root": root, "wings": {"near": wing}}


# ============================================================================== weather and signs in the air

@asset("weather", "A swarm in the air: locusts, flies or gnats (the plagues), or birds far away.",
       "A cloud of tiny dark ovals scattered inside an ellipse on one sheet; move or shake the whole sheet.",
       {"scale": 0.9, "z": 1.2})
def swarm(name, x, z, depth, scale=1.0, count=120, width=3.2, height=1.6, role="wood_dark", seed=1):
    random = rng(seed * 11 + count)
    root = empty(name, x, z, depth, scale)
    bits = []
    for _ in range(count):
        angle, radius = random.uniform(0, math.tau), random.uniform(0, 1) ** 0.6
        bits.append(oval(radius * math.cos(angle) * width / 2, radius * math.sin(angle) * height / 2, random.uniform(0.02, 0.045),
                         random.uniform(0.012, 0.02), random.uniform(-0.6, 0.6), 6))
    paper(name + " dots", bits, 0.0, role, 0.004, parent=root, shadow=False, self_light=0.08)
    return {"root": root}


@asset("weather", "A whirlwind (Elijah taken up, the Lord answering Job out of the storm).",
       "Seven tilted ellipse rings, narrow at the ground and wide at the top, each its own sheet so 'sway' or 'spin' "
       "can twist them one after another.", {"scale": 0.55})
def whirlwind(name, x, z, depth, scale=1.0, roles=("cloud_shade", "cloud")):
    root = empty(name, x, z, depth, scale)
    rings = []
    for i in range(7):
        width = 0.35 + i * 0.3
        loop = oval(0.0, 0.0, width, 0.16 + i * 0.03, 0.12 * (1 if i % 2 else -1), 26)
        ring = paper(f"{name} ring {i}", [stroke(loop + loop[:2], 0.12 + i * 0.012)], i * 0.01, roles[i % 2], 0.012, parent=root,
                     origin=(0.0, 0.0), shadow=False, self_light=0.2)
        ring.location = (0.12 * math.sin(i * 1.3), -i * 0.01, 0.3 + i * 0.55)
        rings.append(ring)
    return {"root": root, "rings": rings}


# ============================================================================== objects of the Old Testament

@asset("objects", "One fruit (the fruit of the tree in Eden, first fruits, the fruit of the Spirit).",
       "A round oval with a small stem stroke and one leaf blob.", {"scale": 3.0})
def fruit(name, x, z, depth, scale=1.0, role="terracotta"):
    root = empty(name, x, z, depth, scale)
    paper(name + " body", [oval(0.0, 0.2, 0.2, 0.19)], 0.0, role, 0.03, parent=root)
    paper(name + " stem", [stroke([(0.0, 0.38), (0.03, 0.5)], 0.03)], 0.01, "bark", 0.008, parent=root)
    paper(name + " leaf", [blob([(0.03, 0.46), (0.16, 0.58), (0.3, 0.5), (0.16, 0.42)], 4)], 0.02, "leaf", 0.008, parent=root)
    return {"root": root}


@asset("objects", "The flaming sword that guards the way to the tree of life (Genesis 3:24).",
       "Sword silhouette with a glowing blade sheet and three flame tongues along it over a soft halo card.",
       {"scale": 1.2})
def flaming_sword(name, x, z, depth, scale=1.0, angle=0.0):
    root = empty(name, x, z, depth, scale)
    root.rotation_euler = (0.0, angle, 0.0)
    paper(name + " hilt", [rect(-0.05, 0.0, 0.05, 0.34), rect(-0.24, 0.3, 0.24, 0.38)], 0.0, "bronze_dark", 0.03, parent=root)
    blade = paper(name + " blade", [[(-0.08, 0.38), (0.08, 0.38), (0.06, 1.7), (0.0, 1.9), (-0.06, 1.7)]], 0.01, "white_gold",
                  0.012, glow=2.4, parent=root)
    flames = [paper(f"{name} flame {i}", [blob([(-0.12, 0.0), (-0.16, 0.25), (0.0, 0.6), (0.14, 0.22), (0.1, 0.0)], 4)], 0.02 + i * 0.004,
                    "flame" if i % 2 else "amber", 0.006, glow=2.0, parent=root, origin=(0.0, 0.0)) for i in range(3)]
    for i, flame in enumerate(flames):
        flame.location = ((-0.1, 0.1, -0.06)[i], -0.02 - i * 0.004, 0.6 + i * 0.42)
    halo = glow_card(name + " halo", 0.0, 1.1, 0.05, 1.9, "flame", power=0.3, falloff=2.4, parent=root)
    return {"root": root, "flames": flames + [blade], "halo": halo}


@asset("objects", "A stream of liquid falling: oil poured on a head, water from the rock, wine into a cup, a cord let down.",
       "One tapered band hanging from its top edge with a lighter centre line; the action 'grow' pours it downward.",
       {"scale": 1.2, "z": 2.2})
def stream(name, x, z, depth, scale=1.0, length=1.6, width=0.16, role="water", light="foam"):
    root = empty(name, x, z, depth, scale)
    paper(name + " flow", [[(-width / 2, 0.0), (width / 2, 0.0), (width * 0.36, -length), (-width * 0.36, -length)]], 0.0, role,
          0.012, parent=root, self_light=0.14)
    paper(name + " shine", [stroke([(0.0, -0.05), (0.0, -length + 0.05)], width * 0.22)], 0.01, light, 0.004, parent=root,
          shadow=False, self_light=0.2)
    return {"root": root}


@asset("objects", "The door of a house in Egypt with the blood on the lintel and the two doorposts (the first Passover).",
       "Mud-brick wall slab with a dark doorway, a timber lintel and two posts; the blood is a separate crimson sheet "
       "(part 'blood') so it can be brushed on with 'appear' or 'grow'.", {"scale": 0.72})
def passover_door(name, x, z, depth, scale=1.0, marked=True, roles=("wall_warm", "wall_warm_dark", "wood_dark", "door")):
    root = empty(name, x, z, depth, scale)
    paper(name + " wall", [rect(-1.5, 0.0, 1.5, 3.0)], 0.0, roles[0], 0.05, parent=root)
    paper(name + " bricks", [stroke([(-1.4, 0.5 * k), (1.4, 0.5 * k)], 0.02) for k in range(1, 6)], 0.01, roles[1], 0.004,
          parent=root, shadow=False)
    paper(name + " doorway", [rect(-0.52, 0.0, 0.52, 2.0)], 0.02, roles[3], 0.01, parent=root)
    paper(name + " frame", [rect(-0.72, 0.0, -0.52, 2.0), rect(0.52, 0.0, 0.72, 2.0), rect(-0.84, 2.0, 0.84, 2.26)], 0.04, roles[2],
          0.04, parent=root)
    made = {"root": root}
    if marked:
        marks = [stroke(curve([(-0.76, 2.14), (-0.3, 2.1), (0.3, 2.16), (0.76, 2.12)]), 0.12, 0.09),
                 stroke(curve([(-0.62, 1.9), (-0.6, 1.3), (-0.63, 0.8)]), 0.1, 0.05),
                 stroke(curve([(0.62, 1.9), (0.63, 1.2), (0.6, 0.7)]), 0.1, 0.05)]
        made["blood"] = paper(name + " blood", marks, 0.06, "crimson", 0.006, parent=root, origin=(0.0, 2.14), shadow=False,
                              self_light=0.12)
    return made


@asset("objects", "A bound sheaf of grain (Joseph's dream, Ruth gleaning, first fruits, bringing in the sheaves).",
       "Fan of stalk strokes pinched by a band, with ear ovals at the tips.", {"scale": 1.3})
def sheaf(name, x, z, depth, scale=1.0, roles=("wheat", "wheat_dark", "straw_light")):
    root = empty(name, x, z, depth, scale)
    stalks, ears = [], []
    for k in range(-4, 5):
        top = (k * 0.14, 1.25 - abs(k) * 0.04)
        stalks.append(stroke([(k * 0.07, 0.0), (k * 0.03, 0.55), top], 0.045, 0.03))
        ears.append(oval(top[0] + k * 0.012, top[1] + 0.14, 0.05, 0.16, -k * 0.09, 10))
    paper(name + " stalks", stalks, 0.0, roles[0], 0.02, parent=root)
    paper(name + " ears", ears, 0.01, roles[2], 0.015, parent=root)
    paper(name + " band", [stroke(curve([(-0.2, 0.52), (0.0, 0.47), (0.2, 0.52)]), 0.09)], 0.03, roles[1], 0.012, parent=root)
    return {"root": root}


@asset("objects", "A sack of grain (Joseph's storehouses, the brothers' sacks, the widow's flour).",
       "Slumped sack blob tied at the neck with a cord stroke, a darker fold and a few spilled grains.", {"scale": 1.6})
def sack(name, x, z, depth, scale=1.0, roles=("linen", "wool_dark", "wheat")):
    root = empty(name, x, z, depth, scale)
    paper(name + " body", [blob([(-0.42, 0.0), (-0.5, 0.45), (-0.2, 0.86), (-0.1, 1.05), (0.12, 1.05), (0.2, 0.86), (0.5, 0.45),
                                 (0.42, 0.0)], 5)], 0.0, roles[0], 0.05, parent=root)
    paper(name + " tie", [stroke([(-0.16, 0.9), (0.18, 0.9)], 0.06)], 0.02, roles[1], 0.01, parent=root)
    paper(name + " fold", [stroke(curve([(-0.2, 0.75), (-0.1, 0.4), (-0.22, 0.1)]), 0.03, 0.01)], 0.02, roles[1], 0.004, parent=root)
    paper(name + " grain", [oval(0.5 + 0.09 * k, 0.03 + 0.02 * (k % 2), 0.035, 0.022, 0.3 * k, 6) for k in range(4)], 0.01, roles[2],
          0.008, parent=root)
    return {"root": root}


@asset("objects", "A cluster of grapes; pole=True hangs it from a carrying pole (the spies returning from Canaan).",
       "Twelve grape ovals stacked into a hanging triangle with a leaf blob and stem; optional pole stroke across the top.",
       {"scale": 1.6, "z": 0.2})
def grapes(name, x, z, depth, scale=1.0, pole=False, roles=("grape", "vine", "wood")):
    root = empty(name, x, z, depth, scale)
    berries = [oval((column - row / 2) * 0.17 - 0.0, 0.78 - row * 0.15, 0.095, 0.1, 0, 10)
               for row in range(5) for column in range(5 - row) if row > 0 or column in (1, 2, 3)]
    paper(name + " berries", berries, 0.0, roles[0], 0.03, parent=root)
    paper(name + " leaf", [blob([(0.0, 0.86), (-0.3, 1.02), (-0.18, 1.2), (0.0, 1.08), (0.2, 1.22), (0.3, 1.0)], 4)], 0.02, roles[1],
          0.012, parent=root)
    paper(name + " stem", [stroke([(0.0, 0.86), (0.0, 1.3)], 0.035)], 0.01, roles[2], 0.008, parent=root)
    if pole:
        paper(name + " pole", [stroke([(-1.5, 1.3), (1.5, 1.34)], 0.07)], -0.01, roles[2], 0.03, parent=root)
    return {"root": root}


@asset("objects", "Gideon's fleece laid on the threshing floor (Judges 6); dew=True beads it with water.",
       "Woolly blob outline from scalloped ovals, with optional light-blue dew dots.", {"scale": 1.5})
def fleece(name, x, z, depth, scale=1.0, dew=False):
    root = empty(name, x, z, depth, scale)
    lobes = [oval(0.5 * math.cos(a), 0.2 + 0.16 * math.sin(a), 0.22, 0.14, 0, 10) for a in (k * math.tau / 9 for k in range(9))]
    paper(name + " wool", lobes + [oval(0.0, 0.2, 0.5, 0.18)], 0.0, "wool", 0.03, parent=root)
    made = {"root": root}
    if dew:
        random = rng(5)
        made["dew"] = paper(name + " dew", [oval(random.uniform(-0.55, 0.55), 0.2 + random.uniform(-0.14, 0.2), 0.03, 0.04, 0, 6)
                                            for _ in range(18)], 0.02, "sea_light", 0.006, parent=root, self_light=0.3)
    return made


@asset("objects", "A millstone (Samson grinding in the prison, the warning of Matthew 18:6).",
       "Stone disc with a square eye, radial groove strokes and a wooden handle; turn it with 'spin'.", {"scale": 1.3})
def millstone(name, x, z, depth, scale=1.0):
    root = empty(name, x, z, depth, scale)
    wheel = paper(name + " stone", [oval(0.0, 0.0, 0.6, 0.6, 0, 32)], 0.0, "tomb_stone", 0.08, parent=root, origin=(0.0, 0.0))
    wheel.location = (0.0, 0.0, 0.6)
    grooves = [stroke([(0.14 * math.cos(a), 0.14 * math.sin(a)), (0.54 * math.cos(a), 0.54 * math.sin(a))], 0.025)
               for a in (k * math.tau / 10 for k in range(10))]
    paper(name + " grooves", grooves + [rect(-0.07, -0.07, 0.07, 0.07)], 0.05, "tomb_dark", 0.004, parent=wheel, shadow=False)
    return {"root": root, "wheel": wheel}


@asset("objects", "An idol on a pedestal: Dagon, Baal, the gods of the nations (it falls before the ark).",
       "Blocky figure with raised arms cut from one bronze sheet, standing on a two-step pedestal; no face.",
       {"scale": 0.9})
def idol(name, x, z, depth, scale=1.0, roles=("bronze", "bronze_dark", "stone_dark")):
    root = empty(name, x, z, depth, scale)
    paper(name + " base", [rect(-0.6, 0.0, 0.6, 0.22), rect(-0.44, 0.22, 0.44, 0.44)], 0.0, roles[2], 0.06, parent=root)
    figure = paper(name + " figure", [rect(-0.24, 0.0, 0.24, 1.0), oval(0.0, 1.22, 0.2, 0.22),
                                      stroke([(-0.22, 0.8), (-0.52, 1.0), (-0.5, 1.4)], 0.13),
                                      stroke([(0.22, 0.8), (0.52, 1.0), (0.5, 1.4)], 0.13)], 0.02, roles[0], 0.05, parent=root,
                   origin=(0.0, 0.0))
    figure.location = (0.0, -0.02, 0.44)
    paper(name + " bands", [stroke([(-0.24, 0.3), (0.24, 0.3)], 0.05), stroke([(-0.24, 0.62), (0.24, 0.62)], 0.05)], 0.03, roles[1],
          0.006, parent=figure, shadow=False)
    return {"root": root, "figure": figure}


@asset("objects", "The great statue of Nebuchadnezzar's dream: head of gold, chest of silver, belly of bronze, legs of "
                  "iron, feet of clay (Daniel 2).",
       "Five stacked sheets, one per metal, each its own part (list 'parts', top to bottom) so the stone can make them "
       "'collapse' one after another.", {"scale": 0.62})
def statue(name, x, z, depth, scale=1.0):
    root = empty(name, x, z, depth, scale)
    spec = [("gold", [oval(0.0, 3.5, 0.3, 0.34)], 3.2), ("silver", [[(-0.62, 2.3), (0.62, 2.3), (0.5, 3.14), (-0.5, 3.14)],
                                                                     stroke([(-0.56, 3.0), (-0.86, 2.3)], 0.2),
                                                                     stroke([(0.56, 3.0), (0.86, 2.3)], 0.2)], 2.3),
            ("bronze", [[(-0.5, 1.5), (0.5, 1.5), (0.62, 2.3), (-0.62, 2.3)]], 1.5),
            ("iron", [rect(-0.46, 0.4, -0.1, 1.5), rect(0.1, 0.4, 0.46, 1.5)], 0.4),
            ("clay", [rect(-0.62, 0.0, -0.06, 0.4), rect(0.06, 0.0, 0.62, 0.4)], 0.0)]
    parts = []
    for i, (role, shapes, base) in enumerate(spec):
        part = paper(f"{name} {role}", shapes, i * 0.004, role, 0.06, parent=root, origin=(0.0, base))
        parts.append(part)
    return {"root": root, "parts": parts}


@asset("objects", "A shepherd's sling with its stone (David and Goliath).",
       "Two cord strokes meeting in a leather pouch oval, with a round stone in it.", {"scale": 1.8})
def sling(name, x, z, depth, scale=1.0):
    root = empty(name, x, z, depth, scale)
    paper(name + " cords", [stroke(curve([(-0.5, 0.9), (-0.2, 0.4), (0.0, 0.14)]), 0.03),
                            stroke(curve([(0.4, 1.0), (0.2, 0.5), (0.0, 0.14)]), 0.03)], 0.0, "leather", 0.008, parent=root)
    paper(name + " pouch", [oval(0.0, 0.12, 0.18, 0.1)], 0.01, "wood_dark", 0.015, parent=root)
    stone = paper(name + " stone", [oval(0.0, 0.0, 0.085, 0.075, 0, 12)], 0.02, "tomb_stone", 0.03, parent=root, origin=(0.0, 0.0))
    stone.location = (0.0, -0.02, 0.17)
    return {"root": root, "stone": stone}


@asset("objects", "A spear (Goliath, Saul's spear, the soldier at the cross).",
       "Long shaft stroke with a leaf-shaped iron head.", {"scale": 0.7})
def spear(name, x, z, depth, scale=1.0, angle=0.0):
    root = empty(name, x, z, depth, scale)
    root.rotation_euler = (0.0, angle, 0.0)
    paper(name + " shaft", [stroke([(0.0, 0.0), (0.0, 2.9)], 0.07)], 0.0, "wood", 0.03, parent=root)
    paper(name + " head", [[(-0.1, 2.9), (0.0, 3.4), (0.1, 2.9), (0.0, 2.8)]], 0.01, "steel", 0.02, parent=root)
    return {"root": root}


@asset("objects", "A round shield (the shield of faith, Goliath's shield-bearer, 'the Lord is my shield').",
       "Bronze disc with a darker rim ring, a centre boss and four rivets.", {"scale": 1.5})
def shield(name, x, z, depth, scale=1.0, roles=("bronze", "bronze_dark", "gold")):
    root = empty(name, x, z, depth, scale)
    paper(name + " rim", [oval(0.0, 0.6, 0.6, 0.6, 0, 32)], 0.0, roles[1], 0.04, parent=root)
    paper(name + " face", [oval(0.0, 0.6, 0.5, 0.5, 0, 32)], 0.02, roles[0], 0.03, parent=root)
    paper(name + " boss", [oval(0.0, 0.6, 0.15, 0.15, 0, 16)] + [oval(0.34 * math.cos(a), 0.6 + 0.34 * math.sin(a), 0.035, 0.035, 0, 8)
                                                                  for a in (0.8, 2.35, 3.9, 5.5)], 0.04, roles[2], 0.02, parent=root)
    return {"root": root}


@asset("objects", "A royal sceptre (Esther before the king, the sceptre shall not depart from Judah).",
       "Gold rod stroke with a round knob and a small lily crown at the top.", {"scale": 1.1})
def scepter(name, x, z, depth, scale=1.0, angle=0.0):
    root = empty(name, x, z, depth, scale)
    root.rotation_euler = (0.0, angle, 0.0)
    paper(name + " rod", [stroke([(0.0, 0.0), (0.0, 1.6)], 0.06)], 0.0, "temple_gold", 0.025, parent=root)
    paper(name + " knob", [oval(0.0, 1.66, 0.11), [(-0.12, 1.74), (-0.16, 1.98), (-0.05, 1.86), (0.0, 2.04), (0.05, 1.86),
                                                   (0.16, 1.98), (0.12, 1.74)]], 0.01, "gold", 0.02, parent=root)
    return {"root": root}


@asset("objects", "An axe (the axe head that floated, the axe laid to the root of the trees).",
       "Wooden haft stroke with an iron blade blob; the head is its own part so it can sink and float.", {"scale": 1.5})
def axe(name, x, z, depth, scale=1.0, angle=0.0):
    root = empty(name, x, z, depth, scale)
    root.rotation_euler = (0.0, angle, 0.0)
    paper(name + " haft", [stroke([(0.0, 0.0), (0.0, 1.2)], 0.07)], 0.0, "wood", 0.03, parent=root)
    head = paper(name + " head", [blob([(-0.04, -0.14), (0.3, -0.24), (0.42, 0.0), (0.3, 0.24), (-0.04, 0.14)], 4)], 0.01,
                 "iron", 0.03, parent=root, origin=(0.0, 0.0))
    head.location = (0.0, -0.01, 1.05)
    return {"root": root, "head": head}


@asset("objects", "A potter's wheel with a vessel on it (Jeremiah 18, 'we are the clay').",
       "Low stand, a flat wheel ellipse and a clay pot blob that is its own part: 'grow' raises it, 'collapse' spoils it.",
       {"scale": 1.3})
def potters_wheel(name, x, z, depth, scale=1.0):
    root = empty(name, x, z, depth, scale)
    paper(name + " stand", [[(-0.3, 0.0), (0.3, 0.0), (0.12, 0.5), (-0.12, 0.5)]], 0.0, "wood_dark", 0.05, parent=root)
    wheel = paper(name + " wheel", [oval(0.0, 0.0, 0.7, 0.12, 0, 24)], 0.02, "wood", 0.05, parent=root, origin=(0.0, 0.0))
    wheel.location = (0.0, -0.02, 0.56)
    pot = paper(name + " pot", [blob([(-0.2, 0.0), (-0.36, 0.34), (-0.24, 0.66), (-0.14, 0.82), (0.14, 0.82), (0.24, 0.66),
                                      (0.36, 0.34), (0.2, 0.0)], 5)], 0.04, "clay", 0.04, parent=root, origin=(0.0, 0.0))
    pot.location = (0.0, -0.04, 0.62)
    return {"root": root, "wheel": wheel, "pot": pot}


@asset("objects", "Ezekiel's wheel within a wheel, its rims full of eyes (Ezekiel 1), glowing like beryl.",
       "Two glowing ring strokes, one seen face-on and one edge-on, with small bright dots along the rims; parts 'rings' "
       "turn with 'spin'.", {"scale": 1.2, "z": 0.2})
def wheel(name, x, z, depth, scale=1.0):
    root = empty(name, x, z, depth, scale)
    rings = []
    for i, squeeze in enumerate((1.0, 0.32)):
        ring = paper(f"{name} ring {i}", [stroke(oval(0.0, 0.0, 0.8 * squeeze, 0.8, 0, 40) + [(0.8 * squeeze, 0.0)], 0.1)], i * 0.01,
                     "gold" if i == 0 else "white_gold", 0.01, glow=1.5, parent=root, origin=(0.0, 0.0))
        ring.location = (0.0, -i * 0.01, 0.85)
        dots = [oval(0.8 * squeeze * math.cos(a), 0.8 * math.sin(a), 0.04, 0.04, 0, 8) for a in (k * math.tau / 14 for k in range(14))]
        paper(f"{name} eyes {i}", dots, 0.01, "teal", 0.004, glow=0.8, parent=ring, shadow=False)
        rings.append(ring)
    halo = glow_card(name + " halo", 0.0, 0.85, 0.05, 1.8, "gold", power=0.22, falloff=2.4, parent=root)
    return {"root": root, "rings": rings, "halo": halo}


@asset("objects", "Dry bones on the valley floor (Ezekiel 37).",
       "Nine separate bone sheets (shaft stroke with two knob ovals) and one skull-like round, each a part in the list "
       "'pieces' so 'gather' can bring them together bone to bone.", {"scale": 1.2})
def bones(name, x, z, depth, scale=1.0, seed=1):
    random = rng(seed * 13 + 4)
    root = empty(name, x, z, depth, scale)
    pieces = []
    for i in range(9):
        length = random.uniform(0.26, 0.5)
        bone = paper(f"{name} bone {i}", [stroke([(-length / 2, 0.0), (length / 2, 0.0)], 0.05),
                                          oval(-length / 2, 0.0, 0.055, 0.07), oval(length / 2, 0.0, 0.055, 0.07)], i * 0.003,
                     "cream", 0.015, parent=root, origin=(0.0, 0.0))
        bone.location = (random.uniform(-1.2, 1.2), -i * 0.003, random.uniform(0.04, 0.3))
        bone.rotation_euler = (0.0, random.uniform(-0.6, 0.6), 0.0)
        pieces.append(bone)
    skull = paper(name + " skull", [oval(0.0, 0.0, 0.13, 0.15)], 0.03, "cream", 0.03, parent=root, origin=(0.0, 0.0))
    skull.location = (0.2, -0.03, 0.16)
    return {"root": root, "pieces": pieces + [skull]}


@asset("objects", "The writing on the wall: MENE, MENE, TEKEL (Daniel 5), or the law written on the heart.",
       "Four rows of short glowing mark strokes; every mark is its own part (list 'marks') so 'appear' writes them "
       "one by one. They are marks, not readable letters.", {"scale": 1.0, "z": 0.3})
def writing(name, x, z, depth, scale=1.0, rows=3, per_row=7, role="gold", seed=3):
    random = rng(seed * 7 + rows)
    root = empty(name, x, z, depth, scale)
    marks = []
    for row in range(rows):
        for column in range(per_row):
            cx, cz = -1.2 + column * 0.4, 1.2 - row * 0.42
            kind = random.randrange(3)
            if kind == 0:
                shape = stroke([(-0.1, 0.12), (-0.1, -0.12), (0.1, -0.12)], 0.05)
            elif kind == 1:
                shape = stroke(curve([(-0.12, -0.12), (0.0, 0.14), (0.12, -0.12)]), 0.05)
            else:
                shape = stroke([(-0.12, 0.1), (0.12, 0.1), (0.04, -0.14)], 0.05)
            mark = paper(f"{name} mark {row}{column}", [shape], 0.0, role, 0.004, glow=2.2, parent=root, origin=(0.0, 0.0),
                         shadow=False)
            mark.location = (cx, 0.0, cz)
            marks.append(mark)
    return {"root": root, "marks": marks}


@asset("objects", "An open hand: the hand that wrote on the wall, the hand that heals, the hand of God, a hand that gives.",
       "Palm blob with four finger strokes and a thumb, plus a cuff of sleeve; glow > 0 makes it a hand of light.",
       {"scale": 1.4})
def hand(name, x, z, depth, scale=1.0, flip=1, glow=0.0, angle=0.0, role="skin"):
    root = empty(name, x, z, depth, scale)
    root.scale.x *= flip
    root.rotation_euler = (0.0, angle, 0.0)
    fingers = [stroke([(-0.15 + 0.1 * k, 0.5), (-0.2 + 0.13 * k, 0.9 + (0.08 if k in (1, 2) else 0.0))], 0.085, 0.07) for k in range(4)]
    thumb = stroke(curve([(0.16, 0.3), (0.36, 0.42), (0.4, 0.62)]), 0.09, 0.07)
    role = "white_gold" if glow else role
    paper(name + " hand", [blob([(-0.2, 0.2), (-0.22, 0.5), (0.2, 0.52), (0.22, 0.24), (0.1, 0.1), (-0.1, 0.1)], 4)] + fingers + [thumb],
          0.0, role, 0.02, glow=glow, parent=root)
    paper(name + " cuff", [[(-0.24, 0.0), (0.24, 0.0), (0.18, 0.2), (-0.18, 0.2)]], 0.01, "white_robe", 0.03, glow=glow * 0.5,
          parent=root)
    made = {"root": root}
    if glow:
        made["halo"] = glow_card(name + " halo", 0.0, 0.5, 0.05, 1.6, "glory", power=0.3 * glow, falloff=2.4, parent=root)
    return made


@asset("objects", "Chains with two open shackles (Peter freed by the angel, Paul and Silas, Joseph, the man among the tombs).",
       "Two shackle rings and a run of oval links on each side; parts 'left' and 'right' fall away separately.",
       {"scale": 1.3})
def chains(name, x, z, depth, scale=1.0):
    root = empty(name, x, z, depth, scale)
    made = {"root": root}
    for side, label in ((-1, "left"), (1, "right")):
        links = [stroke(oval(side * (0.2 + 0.2 * k), 0.14 + 0.05 * (k % 2), 0.11, 0.07, 0.3 * side, 14)
                        + [(side * (0.2 + 0.2 * k) + 0.11 * math.cos(0.3 * side), 0.14 + 0.05 * (k % 2) + 0.11 * math.sin(0.3 * side))], 0.035)
                 for k in range(4)]
        cuff = stroke(oval(side * 1.08, 0.26, 0.2, 0.2, 0, 20)[:17], 0.07)
        part = paper(f"{name} {label}", links + [cuff], 0.0, "iron", 0.02, parent=root, origin=(side * 0.6, 0.0))
        made[label] = part
    return made


@asset("objects", "A treasure chest: the treasure hidden in a field, the temple treasury, gold for the temple.",
       "Box with iron bands, a domed lid that is its own part ('lid' pivots at the back edge) and, when opened, a pile "
       "of coins with a glow card ('light').", {"scale": 1.2, "args": {"opened": True}})
def treasure_chest(name, x, z, depth, scale=1.0, opened=True):
    root = empty(name, x, z, depth, scale)
    made = {"root": root}
    if opened:
        coins = [oval(-0.4 + 0.13 * k, 0.72 + 0.05 * math.sin(k * 2.1), 0.08, 0.06, 0, 10) for k in range(7)]
        paper(name + " gold", coins, -0.005, "gold", 0.02, glow=0.9, parent=root)
        made["light"] = glow_card(name + " light", 0.0, 0.9, 0.06, 1.6, "gold", power=0.32, falloff=2.4, parent=root)
    paper(name + " box", [rect(-0.6, 0.0, 0.6, 0.7)], 0.0, "wood", 0.06, parent=root)
    paper(name + " bands", [rect(-0.44, 0.0, -0.34, 0.7), rect(0.34, 0.0, 0.44, 0.7), rect(-0.07, 0.3, 0.07, 0.5)], 0.02, "iron", 0.01,
          parent=root)
    lid = paper(name + " lid", [[(-0.62, 0.0), (0.62, 0.0), (0.56, 0.24), (0.3, 0.36), (-0.3, 0.36), (-0.56, 0.24)]], 0.03,
                "wood_dark", 0.06, parent=root, origin=(-0.6, 0.0))
    lid.location = (-0.6, -0.03, 0.7)
    lid.rotation_euler = (0.0, -1.0 if opened else 0.0, 0.0)
    made["lid"] = lid
    return made


@asset("objects", "Three nails (the cross, 'the print of the nails').",
       "Three tapered iron spikes with square heads, laid in a fan.", {"scale": 2.2})
def nails(name, x, z, depth, scale=1.0):
    root = empty(name, x, z, depth, scale)
    shapes = []
    for k, angle in enumerate((-0.5, 0.0, 0.5)):
        cx = -0.3 + 0.3 * k
        tip = (cx + 0.5 * math.sin(angle), 0.02)
        top = (cx, 0.5 * math.cos(angle) + 0.05)
        shapes += [stroke([top, tip], 0.07, 0.015), oval(top[0], top[1], 0.07, 0.05, angle, 8)]
    paper(name + " iron", shapes, 0.0, "iron", 0.02, parent=root)
    return {"root": root}


@asset("objects", "A wooden ladder (the descent from the cross, the spies on the roof, Jacob's ladder in a simple telling).",
       "Two rail strokes and seven rung strokes.", {"scale": 0.75})
def ladder(name, x, z, depth, scale=1.0, angle=0.0, height=3.0):
    root = empty(name, x, z, depth, scale)
    root.rotation_euler = (0.0, angle, 0.0)
    rails = [stroke([(-0.3, 0.0), (-0.24, height)], 0.07), stroke([(0.3, 0.0), (0.24, height)], 0.07)]
    rungs = [stroke([(-0.3, 0.3 + k * (height - 0.5) / 6), (0.3, 0.3 + k * (height - 0.5) / 6)], 0.05) for k in range(7)]
    paper(name + " wood", rails + rungs, 0.0, "wood", 0.03, parent=root)
    return {"root": root}


@asset("objects", "A long straight trumpet (the silver trumpets of the priests, the seven trumpets, 'the trumpet shall sound').",
       "Thin tube stroke flaring into a bell, with a mouthpiece disc and a small banner cloth.", {"scale": 1.1})
def trumpet(name, x, z, depth, scale=1.0, flip=1, angle=0.35, banner=True):
    root = empty(name, x, z, depth, scale)
    root.scale.x *= flip
    root.rotation_euler = (0.0, -angle, 0.0)
    paper(name + " tube", [stroke([(0.0, 0.0), (1.5, 0.0)], 0.05, 0.07), [(1.5, -0.04), (1.9, -0.2), (1.9, 0.2), (1.5, 0.04)],
                           oval(0.0, 0.0, 0.05, 0.07, 0, 8)], 0.0, "silver", 0.025, parent=root)
    if banner:
        paper(name + " banner", [[(0.5, -0.03), (1.2, -0.03), (1.2, -0.6), (0.85, -0.45), (0.5, -0.6)]], -0.01, "crimson", 0.008,
              parent=root)
    return {"root": root}


@asset("objects", "A stack of mud bricks with straw (the slavery in Egypt, the tower of Babel).",
       "Three courses of offset brick rectangles with a few straw strokes on top.", {"scale": 1.4})
def bricks(name, x, z, depth, scale=1.0, courses=3):
    root = empty(name, x, z, depth, scale)
    blocks = []
    for row in range(courses):
        count = 4 - row
        for k in range(count):
            left = -0.25 * count + k * 0.5 + 0.02
            blocks.append(rect(left, row * 0.24 + 0.01, left + 0.46, row * 0.24 + 0.23))
    paper(name + " bricks", blocks, 0.0, "brick", 0.05, parent=root)
    paper(name + " straw", [stroke([(-0.3 + 0.2 * k, courses * 0.24), (-0.2 + 0.2 * k, courses * 0.24 + 0.12)], 0.02) for k in range(4)],
          0.01, "straw", 0.004, parent=root)
    return {"root": root}


@asset("objects", "A two-wheeled chariot or cart: Pharaoh's army, the Ethiopian official, Joseph's wagons, the ark on its cart.",
       "Car body blob with a rail, a pole stroke toward the horse and one spoked wheel that is its own part ('wheel') "
       "so 'spin' can roll it. Put a horse in front of it.", {"scale": 1.1})
def chariot(name, x, z, depth, scale=1.0, flip=1, cart=False, roles=("wood", "wood_dark", "bronze")):
    root = empty(name, x, z, depth, scale)
    root.scale.x *= flip
    if cart:
        body = [rect(-0.9, 0.55, 0.7, 0.75), rect(-0.9, 0.75, -0.8, 1.1), rect(0.6, 0.75, 0.7, 1.1)]
    else:
        body = [blob([(-0.7, 0.5), (-0.74, 1.3), (-0.5, 1.4), (-0.2, 0.9), (0.5, 0.8), (0.6, 0.5)], 4)]
    paper(name + " body", body, 0.0, roles[0], 0.05, parent=root)
    paper(name + " pole", [stroke([(0.5, 0.6), (1.7, 0.8)], 0.06)], -0.01, roles[1], 0.02, parent=root)
    if not cart:
        paper(name + " trim", [stroke(curve([(-0.72, 1.3), (-0.5, 1.4), (-0.2, 0.92), (0.5, 0.82)]), 0.06)], 0.02, roles[2], 0.01,
              parent=root)
    spokes = [stroke([(0.0, 0.0), (0.44 * math.cos(a), 0.44 * math.sin(a))], 0.04) for a in (k * math.tau / 8 for k in range(8))]
    rim = stroke(oval(0.0, 0.0, 0.46, 0.46, 0, 30) + [(0.46, 0.0)], 0.07)
    wheel = paper(name + " wheel", spokes + [rim, oval(0.0, 0.0, 0.08, 0.08, 0, 10)], 0.04, roles[1], 0.03, parent=root,
                  origin=(0.0, 0.0))
    wheel.location = (-0.1, -0.04, 0.5)
    return {"root": root, "wheel": wheel}


# ============================================================================== signs of faith and church life

@asset("symbols", "An anchor (hope as an anchor of the soul, Hebrews 6:19; Paul's shipwreck).",
       "Shank stroke with a ring at the top, a crossbar, and a curved arm stroke ending in two flukes.", {"scale": 1.2})
def anchor(name, x, z, depth, scale=1.0, role="iron"):
    root = empty(name, x, z, depth, scale)
    arms = curve([(-0.6, 0.6), (-0.5, 0.2), (0.0, 0.05), (0.5, 0.2), (0.6, 0.6)], 8)
    shapes = [stroke([(0.0, 0.08), (0.0, 1.5)], 0.1), stroke([(-0.36, 1.2), (0.36, 1.2)], 0.09), stroke(arms, 0.1),
              stroke(oval(0.0, 1.66, 0.14, 0.14, 0, 18) + [(0.14, 1.66)], 0.05),
              [(-0.74, 0.5), (-0.56, 0.78), (-0.46, 0.5)], [(0.74, 0.5), (0.56, 0.78), (0.46, 0.5)]]
    paper(name + " iron", shapes, 0.0, role, 0.04, parent=root)
    return {"root": root}


@asset("symbols", "A heart: a clean heart, a heart of flesh for a heart of stone, love poured out.",
       "Two-lobed heart blob; glow > 0 lights it from within with a halo card. role='tomb_stone' is the heart of stone.",
       {"scale": 1.5, "args": {"glow": 1.0}})
def heart(name, x, z, depth, scale=1.0, role="crimson", glow=0.0):
    root = empty(name, x, z, depth, scale)
    shape = [(0.62 * 0.0625 * (16 * math.sin(a) ** 3),
              0.5 + 0.62 * 0.0625 * (13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a)))
             for a in (k * math.tau / 44 for k in range(44))]
    body = paper(name + " heart", [shape], 0.0, role, 0.05, glow=1.1 * glow, parent=root, origin=(0.0, 0.5))
    made = {"root": root, "body": body}
    if glow:
        made["halo"] = glow_card(name + " halo", 0.0, 0.55, 0.05, 1.7, "flame", power=0.26 * glow, falloff=2.4, parent=root)
    return made


@asset("symbols", "Two hands pressed together in prayer.",
       "Two mirrored hand blobs meeting palm to palm, pointing up, over two sleeve cuffs.", {"scale": 1.3})
def praying_hands(name, x, z, depth, scale=1.0, role="skin"):
    root = empty(name, x, z, depth, scale)
    for side, shade, offset in ((-1, "skin_dark", -0.01), (1, role, 0.01)):
        palm = blob([(side * 0.02, 0.5), (side * 0.26, 0.56), (side * 0.2, 1.1), (side * 0.06, 1.62), (side * 0.0, 1.66),
                     (side * -0.03, 1.1)], 5)
        thumb = stroke(curve([(side * 0.2, 0.7), (side * 0.34, 0.95), (side * 0.22, 1.16)]), 0.09, 0.06)
        paper(f"{name} hand {side}", [palm, thumb], offset, shade, 0.03, parent=root)
        lines = [stroke([(side * (0.07 + 0.045 * k), 1.0), (side * (0.035 + 0.02 * k), 1.5 - 0.04 * k)], 0.012) for k in range(1, 4)]
        paper(f"{name} fingers {side}", lines, offset + 0.012, "skin_dark" if side > 0 else "hair", 0.003, parent=root, shadow=False)
        paper(f"{name} cuff {side}", [[(side * 0.0, 0.0), (side * 0.46, 0.06), (side * 0.3, 0.6), (side * 0.0, 0.52)]], offset + 0.005,
              "white_robe" if side > 0 else "white_robe_shade", 0.03, parent=root)
    return {"root": root}


@asset("symbols", "A halo: a thin ring of light to hold behind a head, or a crown of glory.",
       "A glowing ring stroke over a soft radial light card.", {"scale": 1.6, "z": 0.6})
def halo(name, x, z, depth, scale=1.0, radius=0.34, power=1.0):
    root = empty(name, x, z, depth, scale)
    ring = paper(name + " ring", [stroke(oval(0.0, 0.0, radius, radius, 0, 36) + [(radius, 0.0)], 0.045)], 0.0, "gold", 0.004,
                 glow=2.4 * power, parent=root, shadow=False)
    card = glow_card(name + " light", 0.0, 0.0, 0.01, radius * 2.6, "glory", power=0.24 * power, falloff=2.2, parent=root)
    return {"root": root, "ring": ring, "light": card}


@asset("symbols", "A church bell in its yoke (a call to worship, Easter morning, Christmas).",
       "Bell blob with a lip band and clapper disc hanging from a wooden yoke; swing the part 'bell' with 'sway'.",
       {"scale": 1.2})
def bell(name, x, z, depth, scale=1.0, roles=("bronze", "bronze_dark", "wood_dark")):
    root = empty(name, x, z, depth, scale)
    paper(name + " yoke", [rect(-0.7, 1.36, 0.7, 1.54)], 0.0, roles[2], 0.05, parent=root)
    body = paper(name + " bell", [blob([(-0.14, 0.0), (-0.2, -0.3), (-0.4, -0.9), (-0.56, -1.12), (0.56, -1.12), (0.4, -0.9),
                                        (0.2, -0.3), (0.14, 0.0)], 5), oval(0.0, -1.22, 0.11, 0.11, 0, 12)], 0.02, roles[0], 0.05,
                 parent=root, origin=(0.0, 0.0))
    body.location = (0.0, -0.02, 1.38)
    paper(name + " lip", [stroke(curve([(-0.56, -1.1), (0.0, -1.16), (0.56, -1.1)]), 0.08)], 0.03, roles[1], 0.01, parent=body)
    return {"root": root, "bell": body}


@asset("symbols", "A string of prayer beads with a small cross.",
       "Thirty bead ovals along a drooping loop, a short pendant of three beads and a small cross.", {"scale": 1.5})
def rosary(name, x, z, depth, scale=1.0, role="wood_dark"):
    root = empty(name, x, z, depth, scale)
    beads = [oval(0.42 * math.sin(a), 1.0 + 0.5 * math.cos(a), 0.04, 0.04, 0, 8) for a in (k * math.tau / 30 for k in range(30))]
    beads += [oval(0.0, 0.42 - 0.1 * k, 0.04, 0.04, 0, 8) for k in range(3)]
    paper(name + " beads", beads, 0.0, role, 0.02, parent=root)
    paper(name + " cross", [rect(-0.03, -0.12, 0.03, 0.14), rect(-0.1, 0.02, 0.1, 0.08)], 0.01, "temple_gold", 0.015, parent=root)
    return {"root": root}


@asset("symbols", "Two wedding rings (marriage, covenant, the wedding at Cana, the bride of Christ).",
       "Two interlocked gold ring strokes with a small highlight arc on each.", {"scale": 2.0})
def rings(name, x, z, depth, scale=1.0):
    root = empty(name, x, z, depth, scale)
    for i, cx in enumerate((-0.16, 0.16)):
        paper(f"{name} ring {i}", [stroke(oval(cx, 0.3, 0.26, 0.26, 0, 30) + [(cx + 0.26, 0.3)], 0.07)], i * 0.01, "gold", 0.02,
              parent=root)
        paper(f"{name} shine {i}", [stroke(oval(cx, 0.3, 0.26, 0.26, 0, 30)[3:8], 0.025)], i * 0.01 + 0.012, "white_gold", 0.003,
              parent=root, shadow=False)
    return {"root": root}


@asset("symbols", "A gravestone with a cross (grief, the hope of resurrection, 'O death, where is your sting').",
       "Round-topped stone slab with a carved cross and a tuft of grass at the foot.", {"scale": 1.2})
def gravestone(name, x, z, depth, scale=1.0, roles=("tomb_stone", "tomb_dark", "grass_light")):
    root = empty(name, x, z, depth, scale)
    arch = [(0.4 * math.cos(a), 0.9 + 0.4 * math.sin(a)) for a in (k * math.pi / 12 for k in range(13))]
    paper(name + " stone", [[(0.4, 0.0)] + arch + [(-0.4, 0.0)]], 0.0, roles[0], 0.07, parent=root)
    paper(name + " cross", [rect(-0.04, 0.45, 0.04, 1.05), rect(-0.18, 0.78, 0.18, 0.86)], 0.02, roles[1], 0.006, parent=root,
          shadow=False)
    paper(name + " grass", [[(-0.5 + 0.12 * k, 0.0), (-0.44 + 0.12 * k, 0.0), (-0.5 + 0.12 * k + 0.06 * (k % 3 - 1), 0.26)]
                            for k in range(9)], 0.04, roles[2], 0.006, parent=root)
    return {"root": root}


@asset("symbols", "A stained-glass window: an arched church window with coloured panes that glow.",
       "Pointed-arch dark frame, six coloured pane sheets that glow (list 'panes'), lead lines and a soft light card.",
       {"scale": 0.85, "args": {"lit": 1.0}})
def stained_glass(name, x, z, depth, scale=1.0, lit=1.0):
    root = empty(name, x, z, depth, scale)
    arch = [(-0.8, 0.0), (0.8, 0.0), (0.8, 1.6)] + [(0.8 * math.cos(a), 1.6 + 1.0 * math.sin(a))
                                                     for a in (k * math.pi / 12 for k in range(1, 12))] + [(-0.8, 1.6)]
    paper(name + " frame", [[(px * 1.14, pz * 1.05 - 0.06) for px, pz in arch]], 0.0, "wall_dark", 0.06, parent=root)
    panes = []
    spec = [("royal", rect(-0.72, 0.08, -0.04, 0.8)), ("crimson", rect(0.04, 0.08, 0.72, 0.8)),
            ("temple_gold", rect(-0.72, 0.88, -0.04, 1.6)), ("teal", rect(0.04, 0.88, 0.72, 1.6)),
            ("rose_robe", [(-0.72, 1.68), (-0.04, 1.68), (-0.04, 2.5), (-0.4, 2.3), (-0.68, 1.95)]),
            ("mary_blue", [(0.72, 1.68), (0.04, 1.68), (0.04, 2.5), (0.4, 2.3), (0.68, 1.95)])]
    for i, (role, shape) in enumerate(spec):
        panes.append(paper(f"{name} pane {i}", [shape], 0.02, role, 0.004, glow=1.3 * lit, parent=root, shadow=False))
    paper(name + " cross", [rect(-0.05, 0.5, 0.05, 2.1), rect(-0.4, 1.5, 0.4, 1.6)], 0.03, "white_gold", 0.004, glow=1.8 * lit,
          parent=root, shadow=False)
    made = {"root": root, "panes": panes}
    if lit:
        made["light"] = glow_card(name + " light", 0.0, 1.3, 0.05, 2.6, "lamp", power=0.16 * lit, falloff=2.4, parent=root)
    return made


# ============================================================================== more places

@asset("buildings", "The tower of Babel: a stepped brick tower whose top was meant to reach the heavens (Genesis 11).",
       "Six receding brick tiers, each its own sheet (list 'levels', bottom to top) with a ramp stroke and door slits: "
       "'grow' builds it tier by tier, 'collapse' brings it down.", {"scale": 0.5})
def tower(name, x, z, depth, scale=1.0, levels=6, roles=("brick", "brick_dark", "door")):
    root = empty(name, x, z, depth, scale)
    tiers = []
    for i in range(levels):
        half, base = 2.2 - i * 0.32, i * 0.92
        tier = paper(f"{name} level {i}", [[(-half, 0.0), (half, 0.0), (half - 0.14, 0.92), (-half + 0.14, 0.92)]], i * 0.01,
                     roles[0], 0.07, parent=root, origin=(0.0, 0.0))
        tier.location = (0.0, -i * 0.01, base)
        marks = [stroke([(-half + 0.1, 0.3), (half - 0.1, 0.62)], 0.05)]
        marks += [rect(-half + 0.3 + k * 0.5, 0.3, -half + 0.42 + k * 0.5, 0.62) for k in range(int((half * 2 - 0.5) / 0.5))]
        paper(f"{name} marks {i}", marks, 0.02, roles[1] if i % 2 == 0 else roles[2], 0.004, parent=tier, shadow=False)
        tiers.append(tier)
    return {"root": root, "levels": tiers}


@asset("buildings", "A small stone chapel with a steeple, a cross and a lit window (prayer, Sunday, coming home).",
       "Gabled nave slab, side steeple with a pointed roof and cross, arched door and one glowing arched window with "
       "its light card.", {"scale": 0.6})
def church(name, x, z, depth, scale=1.0, lit=True, flip=1, roles=("wall_light", "wall", "roof", "door")):
    root = empty(name, x, z, depth, scale)
    root.scale.x *= flip
    paper(name + " steeple", [rect(-1.9, 0.0, -1.0, 3.2), [(-2.04, 3.2), (-0.86, 3.2), (-1.45, 4.5)]], -0.01, roles[1], 0.06,
          parent=root)
    paper(name + " cross", [rect(-1.49, 4.4, -1.41, 5.1), rect(-1.68, 4.78, -1.22, 4.86)], 0.0, "temple_gold", 0.02, parent=root)
    paper(name + " nave", [[(-1.1, 0.0), (1.9, 0.0), (1.9, 1.9), (0.4, 3.0), (-1.1, 1.9)]], 0.0, roles[0], 0.06, parent=root)
    paper(name + " roof", [stroke([(-1.24, 1.84), (0.4, 3.06), (2.04, 1.84)], 0.16)], 0.02, roles[2], 0.03, parent=root)
    arch = lambda cx, w, h: [(cx - w, 0.0), (cx + w, 0.0), (cx + w, h)] + [(cx + w * math.cos(a), h + w * math.sin(a))
                                                                          for a in (k * math.pi / 8 for k in range(1, 8))] + [(cx - w, h)]
    paper(name + " door", [arch(0.4, 0.34, 0.9)], 0.03, roles[3], 0.01, parent=root)
    window = paper(name + " window", [[(px, pz + 1.0) for px, pz in arch(-1.45, 0.16, 0.5)],
                                      [(px, pz + 1.55) for px, pz in arch(0.4, 0.22, 0.34)]], 0.03, "lamp", 0.004,
                   glow=1.7 if lit else 0.0, parent=root, shadow=False)
    made = {"root": root, "window": window}
    if lit:
        made["light"] = glow_card(name + " glow", 0.4, 1.9, 0.06, 1.6, "lamp", power=0.2, falloff=2.4, parent=root)
    return made


@asset("buildings", "The New Jerusalem coming down out of heaven, bright as a jewel, with gates of pearl (Revelation 21).",
       "Gold wall slab with three pearl gate arches, a row of square towers, jewel-coloured foundation bands and a wide "
       "glory card behind it ('light').", {"scale": 0.5})
def new_jerusalem(name, x, z, depth, scale=1.0, power=1.0):
    root = empty(name, x, z, depth, scale)
    light = glow_card(name + " light", 0.0, 1.8, -0.05, 6.0, "glory", power=0.34 * power, falloff=2.0, parent=root, aspect=1.5)
    towers = [rect(-3.2 + k * 1.28 - 0.3, 1.5, -3.2 + k * 1.28 + 0.3, 2.6 + 0.3 * (k % 2)) for k in range(6)]
    paper(name + " towers", towers, 0.0, "white_gold", 0.05, glow=0.8 * power, parent=root)
    paper(name + " wall", [rect(-3.6, 0.36, 3.6, 1.7)], 0.02, "gold", 0.06, glow=0.6 * power, parent=root)
    for i, role in enumerate(("teal", "royal", "crimson")):
        paper(f"{name} foundation {i}", [rect(-3.6, 0.12 * i, 3.6, 0.12 * i + 0.12)], 0.03, role, 0.02, glow=0.5 * power, parent=root)
    gate = lambda cx: [(cx - 0.3, 0.36), (cx + 0.3, 0.36), (cx + 0.3, 1.0)] + [(cx + 0.3 * math.cos(a), 1.0 + 0.3 * math.sin(a))
                                                                              for a in (k * math.pi / 8 for k in range(1, 8))] + [(cx - 0.3, 1.0)]
    paper(name + " gates", [gate(-2.2), gate(0.0), gate(2.2)], 0.04, "pearl", 0.01, glow=1.6 * power, parent=root, shadow=False)
    return {"root": root, "light": light}


@asset("buildings", "A pit or dry cistern in the ground (Joseph and his brothers, Jeremiah, 'he lifted me out of the pit').",
       "Dark hole ellipse with a lighter stone rim ring and three rim stones; put people behind it and slide them down.",
       {"scale": 1.2})
def pit(name, x, z, depth, scale=1.0, roles=("stone", "stone_dark", "black")):
    root = empty(name, x, z, depth, scale)
    paper(name + " rim", [oval(0.0, 0.16, 1.0, 0.3, 0, 30)], 0.0, roles[0], 0.04, parent=root)
    paper(name + " hole", [oval(0.0, 0.17, 0.82, 0.2, 0, 30)], 0.02, roles[2], 0.004, parent=root, shadow=False, self_light=0.0)
    paper(name + " stones", [oval(-0.9, 0.14, 0.18, 0.12), oval(0.86, 0.2, 0.2, 0.12), oval(-0.2, -0.08, 0.2, 0.1)], 0.04, roles[1],
          0.04, parent=root)
    return {"root": root}


@asset("buildings", "The mouth of a cave in a rock face (Elijah at Horeb, David at Adullam, Lazarus, the stable cave).",
       "Rounded rock mass blob with a dark arched opening and two crack strokes; glow > 0 lights the opening from within.",
       {"scale": 0.75})
def cave(name, x, z, depth, scale=1.0, glow=0.0, roles=("desert_rock", "stone_dark", "cave_dark")):
    root = empty(name, x, z, depth, scale)
    paper(name + " rock", [blob([(-2.2, 0.0), (-2.0, 1.4), (-1.0, 2.5), (0.3, 2.8), (1.5, 2.2), (2.2, 1.0), (2.3, 0.0)], 5)], 0.0,
          roles[0], 0.08, parent=root)
    mouth = [(-0.7, 0.0), (0.7, 0.0), (0.7, 0.8)] + [(0.7 * math.cos(a), 0.8 + 0.8 * math.sin(a))
                                                      for a in (k * math.pi / 10 for k in range(1, 10))] + [(-0.7, 0.8)]
    paper(name + " mouth", [mouth], 0.03, roles[2], 0.004, parent=root, shadow=False)
    paper(name + " cracks", [stroke(curve([(-1.6, 1.5), (-1.2, 1.0), (-1.3, 0.4)]), 0.04, 0.01),
                             stroke(curve([(1.3, 1.9), (1.5, 1.2), (1.2, 0.7)]), 0.04, 0.01)], 0.02, roles[1], 0.004, parent=root,
          shadow=False)
    made = {"root": root}
    if glow:
        made["light"] = paper(name + " light", [[(px * 0.86, pz * 0.9) for px, pz in mouth]], 0.04, "glory", 0.004, glow=1.6 * glow,
                              parent=root, shadow=False)
        made["halo"] = glow_card(name + " halo", 0.0, 0.8, 0.06, 2.2, "glory", power=0.3 * glow, falloff=2.4, parent=root)
    return made
