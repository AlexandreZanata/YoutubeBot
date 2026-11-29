"""Sky, stars, sun, moon, clouds and hills: everything behind the story."""

import math

from stage import (asset, blob, col, curve, glow_card, oval, paper, place, rect, rng, sky_material, stroke)


NIGHT_SKY = [(0.0, "horizon"), (0.40, "horizon"), (0.52, "indigo"), (0.70, "night"), (1.0, "zenith")]


DAWN_SKY = [(0.0, "dawn_gold"), (0.40, "dawn_gold"), (0.47, "dawn_peach"), (0.58, "dawn_rose"),
            (0.74, "dawn_violet"), (1.0, "dawn_blue")]


@asset('sky', 'A full-frame sheet washed from horizon colour to zenith colour; it is the only thing that is pure light.',
       'One rectangle far behind everything (depth 46) with an emission gradient material; object colour tints it for dawn or glory.',
       {'standard': False})
def sky(stops=NIGHT_SKY, depth=46.0, name="sky"):
    return paper(name, [rect(-17, -4.5, 17, 16.5)], depth, "night", 0, material=sky_material(stops, name),
                 shadow=False)


@asset('sky', 'A field of tiny cut diamonds and a few four-point sparkles.',
       'Random diamonds in six groups (so they can twinkle apart), glowing paper, no shadows.',
       {'standard': False})
def stars(count=260, seed=7, depth=44.0, groups=6, zmin=4.6, zmax=13.5, big=10, glow=5.0, spread=14.0):
    """Tiny cut diamonds in a few groups so each group can twinkle on its own."""
    random = rng(seed)
    buckets = [[] for _ in range(groups)]
    for i in range(count):
        x, z = random.uniform(-spread, spread), random.uniform(zmin, zmax)
        r = random.uniform(0.012, 0.030) * (1.9 if i < big else 1.0)
        diamond = [(x - r, z), (x, z - r * 1.25), (x + r, z), (x, z + r * 1.25)]
        if i < big:
            diamond = [(x - r * 1.8, z), (x - r * 0.3, z - r * 0.3), (x, z - r * 2.2), (x + r * 0.3, z - r * 0.3),
                       (x + r * 1.8, z), (x + r * 0.3, z + r * 0.3), (x, z + r * 2.2), (x - r * 0.3, z + r * 0.3)]
        buckets[i % groups].append(diamond)
    return [paper(f"stars {i}", shapes, depth - i * 0.05, "white_gold", 0, glow=glow, shadow=False)
            for i, shapes in enumerate(buckets)]


def twinkle(star_groups, seconds, level=1.0):
    for i, group in enumerate(star_groups):
        value = 0.72 + 0.28 * math.sin(seconds * (0.9 + 0.23 * i) + i * 2.1)
        group.color = (1, 1, 1, max(0.0, value * level))


@asset('sky', 'A hill, dune or far mountain: a smooth contour filled down to the floor.',
       'Catmull-Rom curve through the given points, closed along the bottom, one sheet per depth layer.',
       {'standard': False})
def ridge(name, points, depth, role, thickness=0.05, floor=-7.0, resolution=6, glow=0.0, self_light=0.045):
    top = curve(points, resolution)
    return paper(name, [top + [(top[-1][0], floor), (top[0][0], floor)]], depth, role, thickness, glow=glow,
                 self_light=self_light)


DAY_SKY = [(0.0, "day_horizon"), (0.42, "day_horizon"), (0.60, "day_sky"), (1.0, "day_zenith")]
DUSK_SKY = [(0.0, "dusk_orange"), (0.40, "dusk_orange"), (0.50, "dusk_red"), (0.66, "dusk_purple"), (1.0, "night")]
STORM_SKY = [(0.0, "storm_light"), (0.42, "storm"), (0.70, "storm_dark"), (1.0, "zenith")]
SKIES = {"night": NIGHT_SKY, "dawn": DAWN_SKY, "day": DAY_SKY, "dusk": DUSK_SKY, "storm": STORM_SKY}


@asset("sky", "The sun as a cut disc with a wide soft glow; put it just behind a far ridge for sunrise or sunset.",
       "One glowing disc of paper far away (depth 40) and one additive glow card a little in front of it.",
       {"standard": False})
def sun_disc(name, x, z, depth=40.0, radius=0.62, role="dawn_gold", glow=1.6, halo=7.5, power=0.55):
    disc = paper(name, [oval(x, z, radius, radius, steps=40)], depth, role, 0.0, glow=glow, shadow=False)
    light = glow_card(name + " glow", x, z, depth - 1.0, halo, role, power=power, falloff=2.2, aspect=1.5)
    return {"disc": disc, "glow": light}


@asset("sky", "Full moon or crescent with a quiet halo.",
       "Full: a pale glowing disc. Crescent: the outline of a disc minus a shifted disc, traced as one shape.",
       {"scale": 1.6, "z": 1.3, "args": {"phase": "crescent"}})
def moon(name, x, z, depth=43.0, scale=1.0, phase="full", role="moon", glow=1.3, halo=0.20):
    radius = 0.5 * scale
    if phase == "full":
        shape = oval(x, z, radius, radius, steps=40)
    else:
        # left limb of the disc, then back along a flatter inner arc: a crescent open to the right
        outer = [(x + radius * math.cos(a), z + radius * math.sin(a))
                 for a in (math.pi * (0.5 + k / 24) for k in range(25))]
        inner = [(x + radius * 0.42 * math.cos(a), z + radius * math.sin(a))
                 for a in (math.pi * (1.5 - k / 24) for k in range(1, 24))]
        shape = outer + inner
    disc = paper(name, [shape], depth, role, 0.0, glow=glow, shadow=False)
    halo = glow_card(name + " halo", x, z, depth - 0.3, radius * 5.0, role, power=halo, falloff=2.4)
    return {"disc": disc, "glow": halo}


@asset("sky", "A layered cumulus cloud; pass night or storm roles for dark weather.",
       "A flat-bottomed cluster of ovals in the shade colour and a smaller, higher cluster in the light colour.",
       {"scale": 1.2, "z": 0.8})
def cloud(name, x, z, depth, scale=1.0, seed=1, roles=("cloud_shade", "cloud"), flip=1):
    random = rng(seed * 7 + 3)
    low, high = [], []
    for i in range(7):
        cx = -1.2 + i * 0.4 + random.uniform(-0.08, 0.08)
        r = random.uniform(0.34, 0.52) * (1.0 - abs(i - 3) * 0.10)
        low.append([(px, max(pz, 0.0)) for px, pz in oval(cx, 0.22 + r * 0.45, r, r * 0.9, steps=18)])
    low.append(rect(-1.45, 0.0, 1.45, 0.3))
    for i in range(5):
        cx = -0.8 + i * 0.4 + random.uniform(-0.06, 0.06)
        r = random.uniform(0.24, 0.36)
        high.append(oval(cx - 0.05, 0.5 + r * 0.3, r, r * 0.85, steps=16))
    put = lambda shapes: [place(s, x, z, scale, flip) for s in shapes]
    return [paper(name, put(low), depth, roles[0], 0.03, self_light=0.20),
            paper(name + " light", put(high), depth - 0.06, roles[1], 0.02, self_light=0.24)]


@asset("sky", "The bow in the clouds: six concentric bands.",
       "Six half-circle strokes from red (outside) to violet (inside), slightly self-lit so it reads against any sky.",
       {"scale": 0.36, "z": 0.2})
def rainbow(name, x, z, depth, scale=1.0, radius=4.0, band=0.16):
    objects = []
    for i in range(6):
        r = (radius - i * band) * scale
        arc = [(x + r * math.cos(a), z + r * math.sin(a)) for a in (math.pi * k / 48 for k in range(49))]
        objects.append(paper(f"{name} band {i}", [stroke(arc, band * scale * 1.04)], depth + i * 0.01, f"rainbow_{i + 1}", 0.0,
                             self_light=0.55, shadow=False))
    return objects


@asset("sky", "A sharp mountain range (Sinai, Ararat, Hermon) with optional pale caps.",
       "Straight-edged polygon through the given peak points, closed along the bottom; a small cap blob on every summit.",
       {"standard": False})
def mountain(name, points, depth, role, cap_role=None, cap=0.5, floor=-7.0, self_light=0.045):
    points = list(points)
    body = paper(name, [points + [(points[-1][0], floor), (points[0][0], floor)]], depth, role, 0.05, self_light=self_light)
    caps = []
    if cap_role:
        for (xa, za), (xb, zb), (xc, zc) in zip(points, points[1:], points[2:]):
            if zb > za and zb > zc:
                left = (xb + (xa - xb) * min(1.0, cap / max(0.01, zb - za)), zb - cap)
                right = (xb + (xc - xb) * min(1.0, cap / max(0.01, zb - zc)), zb - cap)
                mid = ((left[0] + right[0]) / 2, zb - cap * 0.55)
                caps.append([left, (xb, zb), right, ((mid[0] + right[0]) / 2, zb - cap * 0.8), mid,
                             ((mid[0] + left[0]) / 2, zb - cap * 0.75)])
        if caps:
            paper(name + " caps", caps, depth - 0.05, cap_role, 0.02, self_light=0.12)
    return body
