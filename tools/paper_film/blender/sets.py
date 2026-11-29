"""Locations (sets): each builder returns a context dict with handles for staging and animation.

Every set is composed on the canvas described in ``stage.py`` and accepts:

* ``time``    night, dawn, day, dusk or storm (where it makes sense);
* ``cast``    who is there: {"name": {"kind": ..., "pose": ..., "x": ..., "flip": 1}} (see ``people.py``);
* ``extras``  any catalog asset dropped into the scene: [["sheep", {"x": 2, "z": 2.2, "depth": 1.5, "scale": 0.5}], ...].
"""

import math

import props
from stage import (CATALOG, adopt, area, blob, curve, empty, glow_card, new_scene, objects_in, oval, paper, place, point, ray, rect,
                   rng, stage_set, stroke, sun, wobble)

THEMES = {
    "night": {
        "sky": props.NIGHT_SKY, "world": ("night", 0.30), "exposure": 0.0,
        "ridges": ("dusk", "slate", "indigo", "deep", "earth_far", "earth_mid", "earth_near", "earth_dark"),
        "moon": (1.5, "moon"), "tree": ("bark", "olive", "olive_light"),
        "wall": ("stone_dark", "slate", "dusk"), "grass": ("grass", "grass_light"), "stars": 1.0,
        "water": ("sea_night", "sea_night_light", "indigo"), "foam": "haze", "cloud": ("cloud_night", "slate"),
        "city": ("jerusalem_night", "wall_dark", "door"), "sand": ("dusk", "slate", "indigo", "deep", "earth_far", "earth_mid", "earth_near"),
    },
    "dawn": {
        "sky": props.DAWN_SKY, "world": ("dawn_rose", 0.55), "exposure": 0.0,
        "ridges": ("dawn_hill_far", "dawn_hill_far", "dawn_hill_mid", "dawn_hill_mid", "dawn_hill_near",
                   "dawn_earth", "dawn_earth", "dawn_earth"),
        "moon": (2.6, "dawn_gold"), "tree": ("wood_dark", "dawn_grass", "sage"),
        "wall": ("dawn_hill_near", "dawn_hill_mid", "dawn_hill_far"), "grass": ("dawn_grass", "sage"), "stars": 0.0,
        "water": ("dawn_hill_near", "dawn_violet", "dawn_blue"), "foam": "dawn_gold", "cloud": ("dawn_rose", "dawn_gold"),
        "city": ("dawn_peach", "dawn_rose", "dawn_violet"),
        "sand": ("dawn_hill_far", "dawn_hill_mid", "dawn_peach", "dawn_rose", "dawn_hill_near", "dawn_earth", "dawn_earth"),
    },
    "day": {
        "sky": props.DAY_SKY, "world": ("day_horizon", 0.85), "exposure": -0.2,
        "ridges": ("day_hill_far", "day_hill_far", "day_hill_mid", "day_hill_mid", "day_hill_near", "day_earth",
                   "day_earth", "meadow_dark"),
        "moon": (3.2, "white"), "tree": ("wood_dark", "leaf", "leaf_light"),
        "wall": ("jerusalem_dark", "jerusalem", "marble_shade"), "grass": ("meadow", "meadow_dark"), "stars": 0.0,
        "water": ("sea_deep", "sea", "sea_light"), "foam": "foam", "cloud": ("cloud_shade", "cloud"),
        "city": ("jerusalem", "jerusalem_dark", "door"),
        "sand": ("day_hill_far", "sand_dark", "sand", "sand_light", "sand", "sand_dark", "sand_shadow"),
    },
    "dusk": {
        "sky": props.DUSK_SKY, "world": ("dusk_purple", 0.45), "exposure": 0.0,
        "ridges": ("dusk_purple", "dusk_hill", "dusk_hill", "deep", "earth_far", "earth_mid", "earth_near", "earth_dark"),
        "moon": (1.9, "dusk_orange"), "tree": ("bark", "olive", "olive_light"),
        "wall": ("stone_dark", "slate", "dusk"), "grass": ("grass", "grass_light"), "stars": 0.35,
        "water": ("dusk_hill", "dusk_purple", "deep"), "foam": "dusk_orange", "cloud": ("dusk_hill", "dusk_purple"),
        "city": ("dusk_hill", "deep", "door"),
        "sand": ("dusk_purple", "dusk_red", "dusk_hill", "deep", "earth_far", "earth_mid", "earth_near"),
    },
    "storm": {
        "sky": props.STORM_SKY, "world": ("storm", 0.35), "exposure": 0.0,
        "ridges": ("storm_light", "storm", "storm", "storm_dark", "earth_far", "earth_mid", "earth_near", "earth_dark"),
        "moon": (1.1, "moon"), "tree": ("bark", "olive", "olive_light"),
        "wall": ("stone_dark", "slate", "dusk"), "grass": ("grass", "grass_light"), "stars": 0.0,
        "water": ("storm_dark", "storm", "storm_light"), "foam": "cloud_shade", "cloud": ("storm_dark", "cloud_storm"),
        "city": ("storm_light", "storm", "door"),
        "sand": ("storm_light", "storm", "storm", "storm_dark", "earth_far", "earth_mid", "earth_near"),
    },
}


def _open(time, samples=16, stars_seed=7, world=None, sky=None):
    """Start a scene: sky, stars and the bookkeeping every set shares."""
    theme = THEMES[time]
    scene = new_scene(theme["exposure"], world or theme["world"], samples=samples)
    ctx = {"scene": scene, "time": time, "theme": theme, "people": {}, "sheep": [], "lamps": [], "glows": [],
           "walkers": [], "extras": {}}
    ctx["sky"] = props.sky(sky or theme["sky"])
    ctx["stars"] = props.stars(seed=stars_seed) if theme["stars"] else []
    return ctx, theme


def _close(ctx, direction=(0.30, 1.0, -0.42), gain=1.0, softness=0.32):
    """Finish a scene: the one key light (moon or sun) and the two lights that carry glory."""
    energy, role = ctx["theme"]["moon"]
    ctx["moon"] = sun("moon", direction, energy * gain, role, angle=softness)
    ctx["moon_energy"] = energy * gain
    ctx["glory_light"] = sun("glory light", (-0.05, 1.0, -0.55), 0.0, "glory", angle=0.25)
    ctx["glory_fill"] = sun("glory fill", (0.0, 1.0, 0.05), 0.0, "glory", angle=0.5)
    return ctx


def _cast(ctx, cast, ground, depth=1.0, size=0.62):
    """Place people. ``ground(x)`` gives the height of the floor at x when a member has no ``z``."""
    for index, (name, spec) in enumerate((cast or {}).items()):
        if not isinstance(spec, dict):          # short form: (pose, x, flip[, depth, size, z]) keyed by kind
            spec = dict(zip(("pose", "x", "flip", "depth", "size", "z"), spec), kind=name)
        kind = spec.get("kind", name)
        at_depth = spec.get("depth", depth - index * 0.12)
        z = spec["z"] if spec.get("z") is not None else ground(spec["x"]) - (depth - at_depth) * 0.02
        ctx["people"][name] = props.person(name, spec["x"], z, at_depth, spec.get("size", size), kind,
                                           spec.get("pose", "stand"), spec.get("flip", 1), spec.get("staff"),
                                           spec.get("silhouette"))
    return ctx


def _extras(ctx, extras):
    """Drop any catalog asset into the scene: [[asset name, {x, z, depth, scale, ...}], ...].

    Every extra ends up as {"root": ...}: actions (appear, fall, tint, fly ...) address it by its name.
    """
    for index, (kind, options) in enumerate(extras or []):
        options = dict(options)
        entry = CATALOG["assets"].get(kind)
        if entry is None:
            raise ValueError(f"unknown asset {kind!r}; see docs/paper-film/ASSETS.md")
        label = options.pop("name", f"{kind} {index}")
        x, z, depth = options.pop("x"), options.pop("z"), options.pop("depth")
        made = entry["function"](label, x, z, depth, **options)
        if not isinstance(made, dict):
            made = {"pieces": made}
        loose = [obj for obj in objects_in(made) if obj.parent is None and obj is not made.get("root")]
        if "root" not in made:
            made["root"] = adopt(label + " root", x, z, depth, loose)
        elif loose:
            adopt_root = made["root"]
            import bpy
            bpy.context.view_layer.update()
            inverse = adopt_root.matrix_world.inverted()
            for obj in loose:
                obj.parent = adopt_root
                obj.matrix_parent_inverse = inverse
        made["kind"] = kind
        ctx["extras"][label] = made
        if made.get("flames") is not None and "energy" in made:
            ctx["lamps"].append(made)
        if "head" in made and "lying" in made:
            ctx["sheep"].append(made)
    return ctx


RIDGES = [
    # depth, contour points
    (34.0, [(-19, 4.9), (-12, 5.25), (-7, 5.0), (-2, 5.45), (2, 5.2), (6, 5.55), (11, 5.15), (19, 5.35)]),
    (26.0, [(-19, 4.55), (-12, 4.8), (-7, 4.45), (-2, 4.7), (3, 4.95), (7, 4.75), (12, 4.5), (19, 4.8)]),
    (18.0, [(-19, 3.95), (-9, 4.15), (-3, 3.95), (1, 4.2), (4.2, 4.42), (7, 4.3), (12, 4.0), (19, 4.15)]),
    (12.0, [(-19, 3.6), (-10, 3.9), (-5, 3.55), (0, 3.35), (5, 3.6), (10, 3.42), (19, 3.7)]),
    (7.0, [(-19, 3.2), (-11, 3.42), (-6, 3.05), (-1, 2.78), (3, 2.95), (8, 3.22), (19, 3.0)]),
    (2.0, [(-19, 2.35), (-10, 2.72), (-5.5, 2.92), (-1.5, 2.66), (2, 2.38), (6, 2.52), (10, 2.82), (19, 2.6)]),
    (-1.5, [(-19, 1.25), (-9, 1.62), (-4, 1.34), (1, 1.12), (6, 1.42), (11, 1.66), (19, 1.3)]),
]


def knoll_z(x):
    """Height of the main field's edge at canvas x (the layer at depth 2)."""
    pts = RIDGES[5][1]
    for (x0, z0), (x1, z1) in zip(pts, pts[1:]):
        if x0 <= x <= x1:
            u = (x - x0) / (x1 - x0)
            return z0 + (z1 - z0) * u
    return pts[-1][1]


@stage_set("Open hill country with terraces, olive trees, a watch fire, a flock and a far town: the shepherds' field, "
           "David's pasture, the hill of a parable, Abraham under the stars.",
           {"time": "night | dawn | day | dusk | storm", "shepherds or cast": "people on the field (default: four shepherds)",
            "flock": "'rest', 'awake' or None", "fire": "True/False", "with_town": "True/False",
            "glory_at": "(x, z) to prepare the opening sky", "angel_at": "(x, z, scale)", "host": "True for the multitude",
            "sun_at": "(x, z) for a sun disc"},
           {"camera": (0.3, 3.6, 15.0)})
def hill(time="night", shepherds=None, flock="rest", fire=True, with_town=True, foreground=True, samples=16,
         glory_at=None, angel_at=None, host=False, fire_scale=0.55, cast=None, extras=None, sun_at=None):
    """The shepherds' field above Bethlehem."""
    ctx, theme = _open(time, samples)
    scene = ctx["scene"]
    if cast is not None:
        shepherds = cast
    ridge_roles = theme["ridges"]
    for i, (depth, points) in enumerate(RIDGES):
        props.ridge(f"ridge {i}", points, depth, ridge_roles[i])
    # Bethlehem in the valley, far below
    if with_town:
        ctx["town"] = props.town("bethlehem", 4.3, 4.30, 17.5, 0.36, seed=11, night=time in ("night", "dusk", "storm"),
                                 lit=0.5 if time in ("night", "dusk") else 0.0)
        ctx["town_haze"] = glow_card("town haze", 4.3, 4.6, 17.0, 2.2, "amber", power=0.16, falloff=2.2, aspect=1.9)
        if time not in ("night", "dusk"):
            ctx["town_haze"].color = (1, 1, 1, 0)
    # terraces
    props.stone_wall("wall far", [(-12, 3.78), (-8, 3.82), (-5, 3.52), (-2, 3.4), (1, 3.36)], 11.8, 0.10, 3,
                     theme["wall"])
    props.olive_tree("olive far a", -6.4, 3.62, 11.6, 0.42, 3, theme["tree"])
    props.olive_tree("olive far b", 8.6, 3.46, 11.6, 0.38, 5, theme["tree"], flip=-1)
    props.olive_tree("olive far c", 10.2, 3.44, 11.7, 0.30, 9, theme["tree"])
    props.stone_wall("wall mid", [(1.5, 2.86), (4, 3.0), (7, 3.18), (10, 3.14), (14, 3.02)], 6.8, 0.15, 6,
                     theme["wall"])
    props.olive_tree("olive mid", -7.6, 3.2, 6.7, 0.78, 2, theme["tree"])
    props.grass("grass mid", [-10 + i * 0.9 for i in range(24)], 3.0, 6.6, theme["grass"][0], 4, 0.16, per=3)
    # the field itself
    props.grass("grass field", [-12 + i * 0.75 for i in range(34)], 2.5, 1.9, theme["grass"][0], 8, 0.22, per=4)
    props.rocks("field rocks", [(-3.6, 2.62, 0.28), (5.4, 2.38, 0.22), (-8.2, 2.7, 0.2)], 1.6,
                theme["wall"][0], theme["wall"][1])
    if fire:
        dark = time in ("night", "dusk", "storm")
        ctx["fire"] = props.campfire("watch fire", 0.4, 2.36, 1.0, fire_scale,
                                     light_energy=300.0 if dark else 30.0, lift=1.5)
        if not dark:
            ctx["fire"]["level"] = 0.12
    # shepherds: {"elder": (pose, x, flip), ...}
    default = {"elder": ("stand", -1.55, 1), "middle": ("sit", 2.05, -1), "youth": ("lie", 4.1, 1),
               "fourth": ("stand", -5.6, 1)}
    _cast(ctx, default if shepherds is None else shepherds, lambda x: knoll_z(x) - 0.22)
    # the flock
    if flock:
        random = rng(21)
        spots = [(3.2, 1.72, True, -1), (4.5, 1.62, True, 1), (5.8, 1.78, False, -1), (6.9, 1.6, True, 1),
                 (5.2, 1.48, True, -1, True), (7.9, 1.84, True, -1), (-3.4, 1.74, True, 1), (-4.6, 1.6, False, 1),
                 (-6.6, 1.62, True, -1), (-7.9, 1.8, True, 1), (-5.6, 1.5, True, 1, True), (9.2, 1.7, False, 1),
                 (-9.4, 1.66, True, -1)]
        for i, spot in enumerate(spots):
            x, depth, lying, flip = spot[:4]
            lamb = len(spot) > 4
            if flock == "awake":
                lying = lying and i % 3 == 0
            z = knoll_z(x) - 0.30 - (2.0 - depth) * 0.25
            ctx["sheep"].append(props.sheep(f"sheep {i}", x, z, depth, 0.50 * random.uniform(0.9, 1.08), flip, lying,
                                            i, lamb))
    if foreground:
        props.grass("grass front", [-13 + i * 0.6 for i in range(46)], 1.25, -1.6, theme["ridges"][7], 12, 0.40, per=4)
        props.ridge("front left", [(-19, 2.6), (-12, 2.2), (-9, 1.2), (-7, 0.4), (-6, -0.4)], -5.0, "earth_dark")
        props.ridge("front right", [(6.5, -0.4), (8, 0.5), (10.5, 1.1), (13, 1.9), (19, 2.3)], -5.0, "earth_dark")
        props.grass("grass near l", [-14 + i * 0.55 for i in range(13)], 1.5, -5.1, "earth_dark", 14, 0.7, per=3)
        props.grass("grass near r", [8.5 + i * 0.55 for i in range(12)], 1.3, -5.1, "earth_dark", 15, 0.7, per=3)
    _extras(ctx, extras)
    _close(ctx)
    ctx["ground"] = "hill"
    if glory_at:
        ctx["glory"] = props.glory("glory", glory_at[0], glory_at[1], 20.0, radius=glory_at[2] if len(glory_at) > 2 else 6.5)
    if time == "dawn" or sun_at:
        # the sun, about to clear the far ridge
        where = sun_at or (-3.4, 5.15)
        made = props.sun_disc("sun disc", where[0], where[1], role="dawn_gold" if time in ("dawn", "dusk") else "white_gold")
        ctx["sun_disc"], ctx["sun_glow"] = made["disc"], made["glow"]
    if angel_at:
        ctx["angel"] = props.angel("angel", angel_at[0], angel_at[1], 3.2, angel_at[2] if len(angel_at) > 2 else 0.95)
        props.animate_angel(ctx["angel"], 0.0, 0.0)
    if host:
        random = rng(77)
        ctx["host"] = []
        for i in range(30):
            row = i % 5
            x = random.uniform(-10.5, 10.5)
            if abs(x - 0.6) < 2.6:
                x += 3.4 if x >= 0.6 else -3.4
            z = 5.5 + row * 0.8 + random.uniform(-0.25, 0.25)
            depth = 8.0 + row * 4.5 + random.uniform(0, 2)
            size = (0.50 - row * 0.06) * random.uniform(0.8, 1.15)
            being = props.angel(f"host {i}", x, z, depth, size, power=0.85)
            being["delay"] = random.uniform(0.0, 1.0) * (0.35 + 0.13 * row)
            being["seed"] = random.random() * 10
            props.animate_angel(being, 0.0, 0.0)
            ctx["host"].append(being)
    return ctx


def ambient(ctx, seconds, stars=1.0, fire=None, calm=1.0):
    """Life every hill shot has: twinkling stars, a breathing fire, people and sheep at rest."""
    if ctx.get("stars"):
        props.twinkle(ctx["stars"], seconds, stars)
    if ctx.get("fire"):
        props.animate_fire(ctx["fire"], seconds, fire)
    for lamp in ctx.get("lamps", []):
        props.animate_fire(lamp, seconds + 3.1, lamp.get("level", 1.0))
    for i, parts in enumerate(ctx["people"].values()):
        props.breathe(parts, seconds, i * 1.7, calm)
    for i, animal in enumerate(ctx["sheep"]):
        base = 0.55 if animal["lying"] else 0.15
        animal["head"].rotation_euler = (0.0, base + animal.get("lift", 0.0) + 0.04 * wobble(seconds, i * 0.9, 0.35), 0.0)
    town = ctx.get("town")
    if town and town.get("windows"):
        town["windows"].color = (1, 1, 1, 0.9 + 0.1 * wobble(seconds, 3.3, 0.7))


def set_glory(ctx, seconds, level, light=1.0, sky=1.0):
    """``level`` 0..1 opens heaven over the field: light card, rays, the flood of light and a paler sky."""
    if ctx.get("glory"):
        props.animate_glory(ctx["glory"], seconds, level)
    ctx["glory_light"].data.energy = 7.5 * level * light
    ctx["glory_fill"].data.energy = 1.6 * level * light
    lift = 1.0 + 2.2 * level * sky
    ctx["sky"].color = (lift, lift * (1 + 0.10 * level), lift * (1 - 0.08 * level), 1)
    ctx["moon"].data.energy = ctx["moon_energy"] * (1 - 0.5 * level)


def apply_state(ctx, state, seconds=1.0):
    """Freeze a moment of the set for a plate render (or drive it during a native animation)."""
    ambient(ctx, seconds, stars=state.get("stars", 1.0), fire=state.get("fire"))
    if "glory_light" in ctx:
        set_glory(ctx, seconds, state.get("glory", 0.0), light=state.get("glory_gain", 1.0),
                  sky=state.get("glory_sky", 1.0))
    if ctx.get("presence") and "presence" in state:
        props.animate_glory(ctx["presence"], seconds, state["presence"])
    if ctx.get("angel"):
        props.animate_angel(ctx["angel"], seconds, state.get("angel", 0.0))
    if "heaven_glory" not in ctx:
        for being in ctx.get("host", []):
            props.animate_angel(being, seconds, state.get("host", 0.0), being["seed"])
    if "exposure" in state:
        ctx["scene"].view_settings.exposure = state["exposure"]
    if "moon" in state and "moon" in ctx:
        ctx["moon"].data.energy = ctx["moon_energy"] * state["moon"]
    hook = ctx.get("apply")
    if hook:
        hook(ctx, state, seconds)


# ============================================================================== Bethlehem seen from the hills

@stage_set("A hill town seen from outside, with the road that climbs to it: Bethlehem, Nazareth, Bethany, Emmaus.",
           {"time": "night | dawn | day | dusk", "travellers": "True puts walkers and a pack donkey on the road",
            "shepherds": "True puts four shepherds on the road", "returning": "True turns them away from the town",
            "lit": "share of lit windows, 0..1"},
           {"camera": (0.2, 4.0, 16.0)})
def bethlehem(time="night", travellers=True, lit=0.55, samples=16, shepherds=False, returning=False, cast=None, extras=None):
    ctx, theme = _open(time, samples, stars_seed=12)
    scene = ctx["scene"]
    roles = theme["ridges"]
    props.ridge("far a", [(-19, 5.3), (-11, 5.7), (-5, 5.35), (0, 5.8), (6, 5.45), (12, 5.9), (19, 5.5)], 34, roles[0])
    props.ridge("far b", [(-19, 4.8), (-10, 5.05), (-4, 4.75), (2, 5.1), (8, 4.85), (19, 5.15)], 26, roles[1])
    props.ridge("town rise", [(-19, 3.2), (-10, 3.45), (-6, 3.75), (-3, 4.15), (0, 4.3), (3.5, 4.2), (6.5, 3.8),
                              (10, 3.5), (19, 3.3)], 7.0, roles[3])
    ctx["town"] = props.town("bethlehem", 0.2, 3.72, 6.2, 1.0, seed=23, rows=4, lit=lit if time == "night" else 0.0,
                             night=time == "night", wide=15)
    ctx["town_haze"] = glow_card("town haze", 0.2, 4.4, 5.6, 5.0, "amber", power=0.13 if time == "night" else 0.0,
                                 falloff=2.3, aspect=1.9)
    props.olive_tree("olive town l", -7.4, 3.45, 6.6, 0.75, 4, theme["tree"])
    props.olive_tree("olive town r", 8.6, 3.5, 6.6, 0.68, 6, theme["tree"], flip=-1)
    # the road winding up to the gate
    props.ridge("road rise", [(-19, 2.2), (-10, 2.5), (-4, 2.75), (0, 2.9), (5, 2.7), (11, 2.45), (19, 2.6)], 2.4,
                roles[4])
    road = stroke(curve([(-9.5, 0.9), (-6.5, 1.5), (-3.8, 2.0), (-1.6, 2.45), (-0.4, 2.86)], 10), 1.25, 0.34)
    paper("road", [road], 2.2, "path" if time == "night" else "dawn_gold", 0.02)
    props.stone_wall("road wall", [(1.2, 2.86), (4, 2.78), (7.5, 2.56), (11, 2.44)], 2.2, 0.16, 8, theme["wall"])
    if travellers:
        spots = [(-7.3, 1.28, 0.44, "fourth"), (-5.9, 1.56, 0.40, "middle"), (-4.3, 1.86, 0.36, "elder"),
                 (-2.7, 2.20, 0.31, "youth"), (-1.5, 2.50, 0.27, "joseph")]
        for i, (x, z, size, kind) in enumerate(spots):
            walker = props.person(f"traveller {i}", x, z, 2.0 - i * 0.02, size, kind, "walk", 1, staff=i % 2 == 0)
            ctx["walkers"].append(walker)
        ctx["pack"] = props.donkey("pack donkey", -6.7, 1.38, 1.95, 0.40, 1)
    if shepherds:
        spots = ([(-5.6, 1.62, 0.44, "fourth"), (-4.7, 1.80, 0.42, "elder"), (-3.9, 1.96, 0.40, "middle"),
                  (-3.2, 2.10, 0.36, "youth")] if not returning else
                 [(-1.9, 2.42, 0.33, "youth"), (-2.6, 2.28, 0.37, "middle"), (-3.4, 2.10, 0.40, "elder"),
                  (-4.2, 1.92, 0.42, "fourth")])
        for i, (x, z, size, kind) in enumerate(spots):
            ctx["walkers"].append(props.person(f"traveller {i}", x, z, 2.0 - i * 0.02, size, kind, "walk",
                                               -1 if returning else 1))
    props.ridge("near slope", [(-19, 1.5), (-11, 1.15), (-6, 0.6), (-1, 0.3), (4, 0.55), (9, 1.1), (19, 1.6)], -2.0,
                roles[6])
    props.olive_tree("olive near", 9.6, 0.9, -2.2, 1.5, 8, ("earth_dark", "earth_dark", roles[6]), flip=-1)
    props.grass("near grass", [-13 + i * 0.6 for i in range(44)], 0.9, -2.1, roles[7], 17, 0.5, per=3)
    _cast(ctx, cast, lambda x: 2.4, depth=1.9, size=0.5)
    _extras(ctx, extras)
    _close(ctx)
    ctx["warm"] = point("town warmth", 0.2, 4.2, 5.0, 260.0 if time == "night" else 0.0, "amber", radius=2.0, lift=3.5)
    return ctx


# ============================================================================== the road from Nazareth

@stage_set("A road over open country with a far town: the journey to Bethlehem, the road to Emmaus, Damascus, Jericho.",
           {"time": "night | dawn | day | dusk", "family": "True puts Joseph leading the donkey that carries Mary",
            "cast": "other travellers"},
           {"camera": (0.8, 3.6, 12.0)})
def road(samples=16, time="night", family=True, cast=None, extras=None):
    ctx, theme = _open(time, samples, stars_seed=31)
    scene = ctx["scene"]
    roles = theme["ridges"]
    props.ridge("far a", [(-19, 5.0), (-10, 5.5), (-4, 5.1), (2, 5.6), (9, 5.2), (19, 5.7)], 34, roles[0])
    props.ridge("far b", [(-19, 4.3), (-9, 4.7), (-2, 4.35), (5, 4.8), (12, 4.5), (19, 4.9)], 24, roles[1])
    ctx["town"] = props.town("far town", 6.6, 4.62, 23.5, 0.30, seed=5, rows=2, lit=0.6, wide=9)
    glow_card("town haze", 6.6, 4.9, 23.0, 1.6, "amber", power=0.16, falloff=2.2, aspect=1.8)
    props.ridge("mid", [(-19, 3.6), (-10, 3.3), (-3, 3.7), (4, 3.4), (11, 3.75), (19, 3.5)], 9.0, roles[3])
    props.olive_tree("olive", -6.8, 3.45, 8.8, 0.9, 12, theme["tree"])
    props.ridge("road ridge", [(-19, 2.3), (-10, 2.55), (-4, 2.8), (1, 2.95), (6, 2.85), (12, 2.6), (19, 2.75)], 2.0,
                roles[5])
    paper("road band", [stroke(curve([(-19, 2.05), (-10, 2.3), (-4, 2.55), (1, 2.7), (6, 2.6), (12, 2.35), (19, 2.5)], 8),
                               0.34)], 1.9, "path", 0.015)
    if family:
        ctx["donkey"] = props.donkey("donkey", -0.6, 2.62, 1.2, 0.95, 1)
        ctx["people"]["mary"] = props.person("mary", -0.75, 3.42, 1.1, 0.80, "mary", "sit", 1)
        ctx["people"]["joseph"] = props.person("joseph", 1.75, 2.62, 1.0, 0.86, "joseph", "walk", 1)
    _cast(ctx, cast, lambda x: 2.62, depth=1.0, size=0.86)
    _extras(ctx, extras)
    props.ridge("front", [(-19, 1.3), (-9, 1.6), (-3, 1.25), (3, 1.05), (9, 1.4), (19, 1.2)], -1.6, roles[6])
    props.grass("front grass", [-13 + i * 0.6 for i in range(44)], 1.2, -1.7, roles[7], 19, 0.45, per=3)
    props.rocks("near rocks", [(-9.5, 0.3, 1.2), (10.5, 0.1, 1.5)], -5.0, "earth_dark", "earth_near")
    return _close(ctx, gain=1.25)


# ============================================================================== Rome and the decree

ROME_SKY = [(0.0, "russet_dark"), (0.45, "plum_dark"), (0.8, "night"), (1.0, "zenith")]


@stage_set("A hall of power at night: columns, an eagle standard, a decree on a table. Rome, Herod's court, Pharaoh's house, "
           "Pilate's hall, Nebuchadnezzar's palace.",
           {"decree": "True shows the scroll on the table", "throne": "True adds a throne on the right", "cast": "people in the hall"},
           {"camera": (0.3, 4.4, 15.0)})
def palace(samples=16, decree=True, throne=False, cast=None, extras=None):
    scene = new_scene(0.0, ("plum_dark", 0.35), samples=samples)
    ctx = {"scene": scene, "time": "night", "theme": THEMES["night"], "people": {}, "sheep": [], "lamps": [], "glows": [],
           "walkers": [], "extras": {}}
    ctx["sky"] = props.sky(ROME_SKY)
    columns, flutes, caps = [], [], []
    for x in (-7.4, -4.4, 4.4, 7.4):
        columns.append(rect(x - 0.55, 1.4, x + 0.55, 8.3))
        for k in (-0.3, 0.0, 0.3):
            flutes.append(rect(x + k - 0.04, 1.6, x + k + 0.04, 8.1))
        caps += [rect(x - 0.8, 8.3, x + 0.8, 8.7), rect(x - 0.72, 1.05, x + 0.72, 1.4)]
    paper("columns", columns, 12.0, "wall", 0.08)
    paper("flutes", flutes, 11.9, "wall_dark", 0.02)
    paper("capitals", caps + [rect(-10, 8.7, 10, 9.6)], 11.85, "wall_light", 0.08)
    paper("steps", [rect(-11, 0.2, 11, 1.05), rect(-12, -3, 12, 0.2)], 11.8, "wall_dark", 0.08)
    # the eagle standard
    pole = stroke([(0.0, 1.0), (0.0, 7.2)], 0.09)
    wings = blob([(-1.5, 7.9), (-0.9, 7.5), (-0.3, 7.45), (0.0, 7.2), (0.3, 7.45), (0.9, 7.5), (1.5, 7.9), (0.7, 7.95),
                  (0.0, 8.25), (-0.7, 7.95)])
    paper("standard", [place(s, 5.9, 0.0) for s in (pole, wings, rect(-0.7, 6.3, 0.7, 6.9))], 8.0, "ochre", 0.05)
    paper("banner", [place([(-0.6, 6.3), (0.6, 6.3), (0.6, 4.6), (0.0, 4.2), (-0.6, 4.6)], 5.9, 0.0)], 7.95, "wax", 0.03)
    # the table and the decree
    if decree:
        paper("table", [rect(-5.2, 1.5, 5.2, 1.85), rect(-4.7, -3, -4.2, 1.5), rect(4.2, -3, 4.7, 1.5)], 2.0, "wood_dark",
              0.08)
        sheet = [(-2.2, 1.95), (2.2, 1.95), (2.3, 6.0), (-2.3, 6.0)]
        paper("decree", [sheet], 1.6, "parchment", 0.03)
        paper("scroll rods", [rect(-2.62, 5.93, 2.62, 6.13), rect(-2.58, 1.88, 2.58, 2.07)], 1.5, "wood", 0.06)
        paper("scroll knobs", [oval(-2.72, 6.03, 0.13, 0.2), oval(2.72, 6.03, 0.13, 0.2), oval(-2.68, 1.975, 0.13, 0.2),
                               oval(2.68, 1.975, 0.13, 0.2)], 1.45, "wood_dark", 0.06)
        random = rng(3)
        lines = []
        for row in range(10):
            z = 5.5 - row * 0.30
            x = -1.75
            while x < 1.5:
                w = random.uniform(0.25, 0.7)
                lines.append(stroke([(x, z), (min(1.75, x + w), z + random.uniform(-0.01, 0.01))], 0.045))
                x += w + 0.12
        paper("writing", lines, 1.55, "coal", 0.004)
        paper("ribbon", [stroke([(1.2, 2.5), (1.35, 1.9), (1.3, 1.3)], 0.16)], 1.5, "wax", 0.02)
        paper("seal", [oval(1.3, 1.3, 0.34, 0.33)], 1.45, "wax", 0.05)
        paper("seal mark", [oval(1.3, 1.3, 0.17, 0.16)], 1.40, "russet_dark", 0.02)
    lamp = props.oil_lamp("lamp", -4.0, 1.98, 1.4, 1.5, energy=700.0, hanging=False, lift=1.6)
    ctx["lamps"].append(lamp)
    if throne:
        ctx["throne"] = props.throne("throne", 4.6, 1.05, 6.0, 0.9)
    _cast(ctx, cast, lambda x: 1.05, depth=3.0, size=1.0)
    _extras(ctx, extras)
    ctx["moon"] = sun("fill", (0.2, 1.0, -0.3), 0.7, "moon", angle=0.2)
    ctx["moon_energy"] = 0.7
    ctx["glory_light"] = sun("glory light", (-0.05, 1.0, -0.55), 0.0, "glory", angle=0.25)
    ctx["glory_fill"] = sun("glory fill", (0.0, 1.0, 0.05), 0.0, "glory", angle=0.5)
    ctx["bands"] = [("sky", 40.0), ("far", 10.0), ("mid", 5.0), ("field", -0.5), ("front", -3.0), ("near", -1e9)]
    ctx["depths"] = {"far": 12.0, "mid": 8.0, "field": 1.7}
    return ctx


rome = palace


# ============================================================================== streets of Bethlehem

def _house(name, x0, x1, top, depth, tone, windows, lit, doors=(), dome=False, roof="roof", seed=1):
    random = rng(seed)
    paper(name, [rect(x0, -3.0, x1, top)], depth, tone, 0.08)
    paper(name + " parapet", [rect(x0 - 0.08, top - 0.05, x1 + 0.08, top + 0.14)], depth - 0.05, roof, 0.05)
    if dome:
        cx, r = (x0 + x1) / 2, (x1 - x0) * 0.24
        paper(name + " dome", [[(cx - r, top + 0.12)] + [(cx + math.cos(a) * r, top + 0.12 + math.sin(a) * r * 0.9)
                                                         for a in (math.pi - k * math.pi / 10 for k in range(11))]],
              depth - 0.03, roof, 0.05)
    dark, bright = [], []
    for wx, wz, size in windows:
        shape = [(wx - size * 0.5, wz - size * 0.7), (wx + size * 0.5, wz - size * 0.7), (wx + size * 0.5, wz + size * 0.4),
                 (wx, wz + size * 0.8), (wx - size * 0.5, wz + size * 0.4)]
        (bright if random.random() < lit else dark).append(shape)
    for dx, dz, size in doors:
        dark.append([(dx - size * 0.5, dz), (dx + size * 0.5, dz), (dx + size * 0.5, dz + size * 1.5),
                     (dx, dz + size * 1.95), (dx - size * 0.5, dz + size * 1.5)])
    if dark:
        paper(name + " openings", dark, depth - 0.07, "door", 0.02)
    if bright:
        return paper(name + " lamps", bright, depth - 0.08, "lamp", 0.01, glow=2.6, shadow=False)
    return None


@stage_set("A narrow town street at night: closed doors, a few lamps, an inn, or the lit stall at the end of it.",
           {"shepherds or cast": "people walking the street", "inn": "True: a lit inn window and Joseph and Mary at the door",
            "awake": "True: more lamps and one open, lit doorway with a listener", "stall": "True: the lit stable on the right",
            "family": "True: Joseph and Mary standing in the street"},
           {"camera": (0.5, 4.0, 14.0)})
def street(shepherds=None, inn=False, awake=False, stall=False, family=False, samples=16, cast=None, extras=None):
    """A narrow street of Bethlehem at night. ``stall`` opens the lit stable at the right."""
    ctx, theme = _open("night", samples, stars_seed=18)
    scene = ctx["scene"]
    if cast is not None:
        shepherds = cast
    lit = 0.75 if awake else 0.28
    # far end of the street
    _house("back a", -6.5, -2.4, 6.6, 16.0, "wall_dark", [(-5.4, 5.4, 0.3), (-3.6, 5.0, 0.3)], lit, seed=2, dome=True)
    _house("back b", -2.6, 1.4, 7.4, 16.5, "wall_dark", [(-1.6, 6.2, 0.3), (0.2, 5.6, 0.3), (-0.6, 4.4, 0.3)], lit, seed=3)
    _house("back c", 1.2, 5.6, 6.2, 16.0, "wall_dark", [(2.4, 5.1, 0.3), (4.2, 4.7, 0.3)], lit, seed=4, dome=True)
    props.ridge("street floor far", [(-19, 3.3), (-6, 3.3), (0, 3.4), (6, 3.3), (19, 3.3)], 15.5, "earth_far")
    # middle houses
    _house("mid left", -13.0, -3.4, 7.9, 8.0, "wall", [(-9.6, 6.2, 0.5), (-5.6, 6.5, 0.5), (-7.6, 4.2, 0.45)], lit,
           doors=[(-5.3, 2.5, 0.95)], seed=5)
    paper("mid left stair", [rect(-9.6, 2.5, -7.4, 2.9), rect(-9.6, 2.9, -8.1, 3.3), rect(-9.6, 3.3, -8.8, 3.7)], 7.8,
          "wall_light", 0.08)
    right_edge = 3.6
    if not stall:
        _house("mid right", right_edge, 13.0, 7.2, 8.0, "wall", [(5.6, 5.7, 0.5), (8.6, 5.9, 0.5), (10.8, 4.4, 0.45)],
               0.95 if inn else lit, doors=[(6.4, 2.5, 1.05)] if not awake else [], seed=6, dome=True)
        if awake:
            door = [(5.85, 2.5), (6.95, 2.5), (6.95, 4.1), (6.4, 4.55), (5.85, 4.1)]
            paper("open door", [door], 7.9, "lamp", 0.01, glow=1.6, shadow=False)
            ctx["glows"].append(glow_card("door glow", 6.4, 3.4, 7.6, 2.6, "lamp", power=0.5, falloff=2.4))
            props.person("listener", 6.45, 2.5, 7.7, 0.74, "fourth", "stand", -1, staff=False, silhouette="door")
            ctx["door_light"] = point("door light", 6.0, 3.2, 7.0, 500.0, "lamp", radius=0.6, lift=1.2)
        if inn:
            ctx["glows"].append(glow_card("inn glow", 5.6, 5.7, 7.6, 1.8, "lamp", power=0.45, falloff=2.4))
    else:
        # the stall: rough stone around a wide arch, warm inside
        paper("stall interior", [rect(3.2, 2.2, 10.6, 6.4)], 9.4, "cave_light", 0.02, self_light=0.10)
        paper("stall floor", [rect(3.2, 0.0, 10.6, 2.5)], 9.3, "straw_dark", 0.02, self_light=0.08)
        paper("stall hay", [blob([(4.4, 2.45), (4.7, 3.3), (5.4, 3.6), (6.0, 3.1), (6.1, 2.45)])], 9.0, "straw", 0.04)
        props.ox("far ox", 5.35, 2.42, 8.95, 0.62, 1)
        ctx["lamps"].append(props.oil_lamp("stall lamp", 7.9, 5.2, 8.8, 0.62, energy=700.0, hanging=True, lift=0.9))
        arch = [(right_edge - 0.4, -3.0), (right_edge - 0.4, 7.6), (13.0, 7.6), (13.0, -3.0), (10.2, -3.0), (10.2, 4.2),
                (9.7, 5.3), (8.6, 6.0), (7.0, 6.2), (5.6, 5.9), (4.6, 5.2), (4.2, 4.1), (4.2, -3.0)]
        paper("stall wall", [arch], 8.0, "stone_dark", 0.12)
        stones = [oval(4.0 + 0.2 * math.sin(k), 2.6 + k * 0.42, 0.34, 0.17, 0.2 * math.sin(k * 2.0), 10) for k in range(7)]
        stones += [oval(10.45 + 0.15 * math.sin(k), 2.6 + k * 0.42, 0.34, 0.17, 0.2 * math.cos(k * 2.0), 10) for k in range(5)]
        paper("stall stones", stones, 7.9, "stone", 0.04)
        paper("stall beam", [stroke([(3.9, 6.55), (10.6, 6.75)], 0.34)], 7.85, "wood_dark", 0.08)
        ctx["manger"] = props.manger("far manger", 7.0, 2.42, 8.6, 0.72, glow=1.6)
        props.person("far mary", 8.25, 2.42, 8.5, 0.72, "mary", "kneel", -1)
        props.person("far joseph", 9.2, 2.45, 8.7, 0.76, "joseph", "stand", -1)
        ctx["glows"].append(glow_card("stall glow", 7.2, 3.6, 7.4, 5.2, "lamp", power=0.30, falloff=2.4))
        ctx["door_light"] = point("stall light", 6.6, 3.4, 7.2, 900.0, "lamp", radius=0.8, lift=2.4)
        ctx["stall_fill"] = point("stall inner", 7.4, 4.4, 8.6, 260.0, "lamp", radius=0.8, lift=1.0)
    # ground
    props.ridge("street floor", [(-19, 2.5), (-6, 2.52), (0, 2.6), (6, 2.52), (19, 2.5)], 7.5, "earth_mid")
    random = rng(9)
    cobbles = [oval(random.uniform(-11, 11), random.uniform(1.2, 2.4), random.uniform(0.16, 0.3), random.uniform(0.05, 0.08),
                    steps=10) for _ in range(46)]
    paper("cobbles", cobbles, 7.4, "earth_far", 0.01)
    if inn or family:
        ctx["people"]["joseph"] = props.person("joseph", 4.15, 2.42, 3.0, 0.98, "joseph", "stand", 1)
        ctx["people"]["mary"] = props.person("mary", 2.75, 2.42, 2.9, 0.98, "mary", "stand", 1, staff=False)
    _cast(ctx, shepherds, lambda x: 2.42, depth=3.0, size=0.98)
    _extras(ctx, extras)
    # foreground framing
    paper("near wall", [rect(-19, -4, -8.4, 12)], -3.0, "earth_dark", 0.1, shadow=False)
    jar = blob([(9.3, 0.0), (9.0, 0.6), (9.2, 1.3), (9.5, 1.55), (9.45, 1.8), (10.15, 1.8), (10.1, 1.55), (10.4, 1.3),
                (10.6, 0.6), (10.3, 0.0)])
    paper("near jar", [jar], -2.6, "earth_dark", 0.08, shadow=False)
    props.ridge("near floor", [(-19, 0.7), (0, 0.55), (19, 0.7)], -2.5, "earth_dark").visible_shadow = False
    _close(ctx, direction=(0.34, 1.0, -0.5), gain=2.6 / 1.5, softness=0.34)
    ctx["bands"] = [("sky", 40.0), ("far", 12.0), ("mid", 5.0), ("field", -0.5), ("front", -3.5), ("near", -1e9)]
    ctx["depths"] = {"far": 16.0, "mid": 8.0, "field": 2.9, "front": -2.8}
    return ctx


# ============================================================================== the stable

@stage_set("The stable: a cave stall with beams, hay, ox and donkey, the manger under a hanging lamp, night outside the entrance.",
           {"shepherds": "'none', 'door', 'near', 'kneel' or 'tell'", "child": "False leaves the manger empty",
            "mary": "pose name or None", "joseph": "True/False", "lamp": "lamp strength", "cast": "extra people"},
           {"camera": (0.0, 3.6, 13.0)})
def stable(shepherds="none", lamp=1.0, child=True, mary="kneel", joseph=True, samples=16, cast=None, extras=None):
    scene = new_scene(0.0, ("cave", 0.40), samples=samples)
    ctx = {"scene": scene, "time": "night", "theme": THEMES["night"], "people": {}, "sheep": [], "lamps": [], "glows": [],
           "walkers": [], "extras": {}}
    ctx["sky"] = props.sky(props.NIGHT_SKY)
    ctx["stars"] = props.stars(count=200, seed=44, zmin=3.4, zmax=8.5, spread=13.0)
    props.ridge("outside hills", [(-19, 3.3), (-13, 3.7), (-9.5, 3.35), (-6.5, 3.6), (-2, 3.3)], 41.0, "indigo")
    # rock wall with the entrance at the left
    wall = [(19, -6), (19, 16), (-19, 16), (-19, -6), (-9.2, -6), (-9.2, 2.2), (-9.0, 4.6), (-8.3, 6.0), (-6.9, 6.75),
            (-5.5, 6.3), (-4.8, 4.9), (-4.6, 2.4), (-4.6, -6)]
    paper("rock wall", [wall], 9.0, "cave", 0.15, self_light=0.06)
    random = rng(14)
    patches = [blob([(x, z), (x + w * 0.5, z + h * 0.6), (x + w, z + h * 0.2), (x + w * 0.8, z - h * 0.4),
                     (x + w * 0.2, z - h * 0.5)]) for x, z, w, h in
               [(random.uniform(-4, 9), random.uniform(3.2, 8.2), random.uniform(1.0, 2.4), random.uniform(0.4, 0.9))
                for _ in range(11)]]
    paper("rock patches", patches, 8.9, "cave_mid", 0.02, self_light=0.05)
    props.ridge("floor", [(-19, 2.55), (-9, 2.5), (-4, 2.58), (2, 2.52), (9, 2.6), (19, 2.55)], 8.6, "cave_light")
    # timber
    paper("posts", [rect(-3.9, 2.4, -3.5, 8.0), rect(7.3, 2.4, 7.7, 8.0)], 6.0, "wood_dark", 0.1)
    paper("beam", [stroke([(-5.4, 7.55), (9.6, 7.85)], 0.42), stroke([(-3.7, 6.3), (-2.3, 7.6)], 0.2),
                   stroke([(7.5, 6.4), (6.1, 7.7)], 0.2)], 5.9, "wood", 0.1)
    hay = blob([(3.4, 2.4), (3.8, 3.6), (5.4, 4.3), (7.2, 4.1), (8.4, 3.2), (8.8, 2.4)])
    paper("hay", [hay], 6.4, "straw_dark", 0.08)
    strands = [stroke(curve([(x, 3.0 + 1.0 * math.sin((x - 3.4) / 5.4 * math.pi)),
                             (x + random.uniform(-0.2, 0.2), 3.5 + 1.0 * math.sin((x - 3.4) / 5.4 * math.pi)),
                             (x + random.uniform(-0.4, 0.4), 3.75 + 1.0 * math.sin((x - 3.4) / 5.4 * math.pi))]), 0.05, 0.01)
               for x in [3.7 + i * 0.3 for i in range(16)]]
    paper("hay strands", strands, 6.3, "straw", 0.02)
    ctx["ox"] = props.ox("ox", -2.1, 2.5, 5.6, 1.25, 1)
    ctx["donkey"] = props.donkey("donkey", 5.6, 2.5, 5.2, 1.22, -1)
    ctx["manger"] = props.manger("manger", 0.3, 1.95, 2.0, 1.12, child=child)
    if mary:
        ctx["people"]["mary"] = props.person("mary", 2.35, 1.98, 1.8, 1.12, "mary", mary, -1, staff=False)
    if joseph:
        ctx["people"]["joseph"] = props.person("joseph", 3.75, 2.05, 2.5, 1.14, "joseph", "stand", -1)
    arrangements = {
        "none": {},
        "door": {"elder": ("stand", -6.3, 1, 1.7), "middle": ("stand", -7.5, 1, 1.5), "youth": ("stand", -5.3, 1, 1.3)},
        "near": {"elder": ("stand", -3.3, 1, 1.7), "middle": ("stand", -4.6, 1, 1.5), "youth": ("kneel", -2.2, 1, 1.3)},
        "kneel": {"elder": ("kneel", -2.9, 1, 1.7), "middle": ("kneel", -4.3, 1, 1.5), "youth": ("kneel", -1.75, 1, 1.3)},
        "tell": {"elder": ("point", -2.9, 1, 1.7), "middle": ("praise", -4.4, 1, 1.5), "youth": ("kneel", -1.75, 1, 1.3)},
    }
    for i, (kind, (pose, x, flip, depth)) in enumerate(arrangements[shepherds].items()):
        ctx["people"][kind] = props.person(kind, x, 1.98 + (depth - 1.5) * 0.1, depth, 1.10, kind, pose, flip,
                                           staff=pose == "stand")
    lamp_parts = props.oil_lamp("lamp", 1.6, 5.75, 3.0, 1.0, energy=1500.0 * lamp, hanging=True, lift=1.4)
    ctx["lamps"].append(lamp_parts)
    ctx["fill"] = area("warm fill", 0.5, 4.6, 2.0, 520.0 * lamp, "lamp", size=8.0, lift=7.0)
    _cast(ctx, cast, lambda x: 1.98, depth=1.5, size=1.10)
    _extras(ctx, extras)
    ctx["moon"] = sun("moon", (0.45, 1.0, -0.35), 0.9, "moon", angle=0.12)
    ctx["moon_energy"] = 0.9
    ctx["glory_light"] = sun("glory light", (-0.05, 1.0, -0.55), 0.0, "glory", angle=0.25)
    ctx["glory_fill"] = sun("glory fill", (0.0, 1.0, 0.05), 0.0, "glory", angle=0.5)
    # foreground
    props.ridge("near floor", [(-19, 1.0), (-8, 1.15), (0, 0.95), (8, 1.15), (19, 1.0)], -1.6, "cave_dark")
    near_straw = [stroke([(x, 0.9), (x + random.uniform(-0.25, 0.25), 1.05 + random.uniform(0.15, 0.5))], 0.07, 0.012)
                  for x in [-12 + i * 0.27 + random.uniform(-0.1, 0.1) for i in range(90)]]
    paper("near straw", near_straw, -1.7, "wood_dark", 0.02)
    paper("near posts", [rect(-19, -4, -10.6, 13), rect(10.9, -4, 19, 13)], -4.0, "cave_dark", 0.12, shadow=False)
    paper("near beam", [stroke([(-12, 8.75), (12, 8.95)], 0.6)], -4.0, "cave_dark", 0.1, shadow=False)
    ctx["bands"] = [("sky", 40.0), ("far", 7.5), ("mid", 3.6), ("field", -0.5), ("front", -3.0), ("near", -1e9)]
    ctx["depths"] = {"far": 9.0, "mid": 5.6, "field": 1.9, "front": -1.6, "near": -4.0}
    return ctx


# ============================================================================== shared pieces of the new sets

def _far_hills(theme, low=0.0):
    roles = theme["ridges"]
    props.ridge("far a", [(-19, 5.3 + low), (-11, 5.7 + low), (-5, 5.35 + low), (0, 5.8 + low), (6, 5.45 + low),
                          (12, 5.9 + low), (19, 5.5 + low)], 34, roles[0])
    props.ridge("far b", [(-19, 4.8 + low), (-10, 5.05 + low), (-4, 4.75 + low), (2, 5.1 + low), (8, 4.85 + low),
                          (19, 5.15 + low)], 26, roles[1])


def _sun_or_moon(ctx, time, sun_at=None, moon_at=(-4.6, 7.7)):
    if time in ("day", "dawn", "dusk") and sun_at:
        made = props.sun_disc("sun disc", sun_at[0], sun_at[1], role="white_gold" if time == "day" else "dawn_gold",
                              glow=1.9 if time == "day" else 1.6, halo=5.0 if time == "day" else 7.5,
                              power=0.34 if time == "day" else 0.55)
        ctx["sun_disc"], ctx["sun_glow"] = made["disc"], made["glow"]
    elif time == "night" and moon_at:
        ctx["moon_disc"] = props.moon("moon disc", moon_at[0], moon_at[1])


def _clouds(theme, spots, depth=30.0):
    for index, (x, z, scale) in enumerate(spots):
        props.cloud(f"cloud {index}", x, z, depth - index * 1.5, scale, seed=index + 1, roles=theme["cloud"],
                    flip=1 if index % 2 == 0 else -1)


def _indoors(world, samples, sky=None):
    scene = new_scene(0.0, world, samples=samples)
    ctx = {"scene": scene, "time": "night", "theme": THEMES["night"], "people": {}, "sheep": [], "lamps": [], "glows": [],
           "walkers": [], "extras": {}}
    ctx["sky"] = props.sky(sky or props.NIGHT_SKY)
    return ctx


def _indoor_light(ctx, moon=0.9):
    ctx["moon"] = sun("moon", (0.45, 1.0, -0.35), moon, "moon", angle=0.3)
    ctx["moon_energy"] = moon
    ctx["glory_light"] = sun("glory light", (-0.05, 1.0, -0.55), 0.0, "glory", angle=0.25)
    ctx["glory_fill"] = sun("glory fill", (0.0, 1.0, 0.05), 0.0, "glory", angle=0.5)
    ctx["bands"] = [("sky", 40.0), ("far", 7.5), ("mid", 3.6), ("field", -0.5), ("front", -3.0), ("near", -1e9)]
    ctx["depths"] = {"far": 9.0, "mid": 5.6, "field": 1.9, "front": -1.6, "near": -4.0}
    return ctx


# ============================================================================== wilderness

@stage_set("Wilderness: dunes, a far mesa, thorn bushes and rocks under a hard sun or a cold night. The forty years, "
           "the temptation, Elijah's flight, Hagar, the Exodus camp.",
           {"time": "day | night | dawn | dusk | storm", "camp": "True pitches three tents and a fire",
            "sun_at": "(x, z) of the sun disc", "cast": "people", "extras": "any assets"},
           {"camera": (0.0, 4.2, 17.0), "variants": {"night_camp": {"time": "night", "camp": True}}})
def desert(time="day", cast=None, extras=None, camp=False, samples=16, sun_at=(5.2, 7.4)):
    ctx, theme = _open(time, samples, stars_seed=41)
    sand = theme["sand"]
    props.mountain("mesa", [(-19, 4.9), (-9.5, 5.0), (-8.0, 6.2), (-4.6, 6.45), (-3.4, 5.15), (3.0, 5.0), (4.8, 5.85),
                            (8.6, 6.05), (10.0, 5.05), (19, 5.0)], 34, sand[0])
    props.ridge("dune far", [(-19, 4.4), (-10, 4.9), (-4, 4.5), (2, 4.95), (9, 4.5), (19, 4.8)], 24, sand[1])
    props.ridge("dune mid", [(-19, 3.9), (-11, 3.6), (-5, 4.1), (1, 3.7), (7, 4.2), (13, 3.8), (19, 4.0)], 12, sand[2])
    props.ridge("dune near", [(-19, 3.1), (-9, 3.4), (-3, 3.0), (3, 3.35), (9, 3.0), (19, 3.3)], 7, sand[3])
    props.ridge("ground", [(-19, 2.5), (-8, 2.75), (-2, 2.55), (4, 2.7), (10, 2.5), (19, 2.7)], 2, sand[4])
    shrub = ("bark", "olive_light") if time != "day" else ("wood_dark", "sage")
    props.bush("bush a", -5.4, 2.5, 1.8, 0.9, 2, shrub)
    props.bush("bush b", 6.3, 2.48, 1.7, 0.7, 5, shrub, flip=-1)
    props.bush("bush far", 2.6, 3.2, 6.8, 0.5, 7, shrub)
    props.rocks("rocks", [(-3.0, 2.42, 0.3), (4.6, 2.5, 0.36), (7.6, 2.4, 0.22)], 1.6, sand[5], sand[3])
    if camp:
        ctx["tents"] = [props.tent(f"tent {i}", x, 3.0, 6.6 - i * 0.2, 0.62, flip=flip)
                        for i, (x, flip) in enumerate(((-4.6, 1), (-1.6, -1), (5.0, 1)))]
        ctx["fire"] = props.campfire("camp fire", 1.6, 2.36, 1.0, 0.55,
                                     light_energy=300.0 if time in ("night", "dusk", "storm") else 30.0, lift=1.5)
    _cast(ctx, cast, lambda x: 2.36)
    _extras(ctx, extras)
    props.ridge("front dune", [(-19, 1.3), (-9, 1.65), (-3, 1.3), (3, 1.1), (9, 1.5), (19, 1.3)], -1.6, sand[5])
    props.rocks("near rocks", [(-9.6, 0.4, 1.1), (10.4, 0.2, 1.4)], -5.0, sand[6], sand[5])
    _sun_or_moon(ctx, time, sun_at)
    return _close(ctx)


# ============================================================================== the lake and the sea

@stage_set("Open water with far hills, a fishing boat and a strip of shore: Galilee calm or in a storm, the catch of fish, "
           "Jonah's sea, Paul's voyage, breakfast on the beach.",
           {"time": "day | night | dawn | dusk | storm", "boat": "True/False", "sail": "True/False", "shore": "True/False",
            "parted_at": "canvas x where the water is cut in two so the action 'part' can open it (the Red Sea, the Jordan)",
            "cast": "people; without 'z' they stand in the boat", "extras": "any assets"},
           {"camera": (0.3, 4.2, 17.0), "variants": {"storm": {"time": "storm"}, "dawn": {"time": "dawn"}}})
def sea(time="day", boat=True, cast=None, extras=None, shore=True, sail=True, parted_at=None, samples=16):
    ctx, theme = _open(time, samples, stars_seed=52)
    _far_hills(theme, low=0.1)
    if time in ("day", "storm", "dusk", "dawn"):
        _clouds(theme, [(-5.5, 7.4, 1.0), (4.6, 7.9, 0.8), (0.4, 6.9, 0.6)] if time != "storm" else
                [(-6.0, 7.2, 1.7), (0.0, 7.8, 1.9), (5.8, 7.0, 1.6), (-2.5, 6.4, 1.2)])
    ctx["water"] = props.water("sea", 4.5, 20.0, rows=6, drop=0.5, gap=3.2, roles=theme["water"], foam=theme["foam"],
                               wave=0.16 if time == "storm" else 0.07, length=2.6 if time == "storm" else 1.4,
                               split=parted_at)
    if parted_at is not None:
        # the dry ground that appears when the waters stand apart
        bed = theme["sand"]
        paper("sea bed", [[(parted_at - 5.5, -7), (parted_at + 5.5, -7), (parted_at + 0.9, 4.3), (parted_at - 0.9, 4.3)]],
              20.6, bed[3] if time == "day" else bed[5], 0.02, self_light=0.06)
    if boat:
        ctx["boat"] = props.boat("boat", 0.5, 3.0, 8.8, 0.78, sail=sail)
    _cast(ctx, cast, lambda x: 3.42, depth=8.6, size=0.5)
    _extras(ctx, extras)
    if shore:
        land = theme["sand"]
        props.ridge("shore", [(-19, 1.9), (-9, 2.2), (-3, 1.7), (3, 1.5), (9, 1.9), (19, 2.1)], 1.0, land[4])
        props.rocks("shore rocks", [(-6.2, 1.9, 0.4), (6.6, 1.72, 0.3), (8.0, 1.8, 0.2)], 0.8, land[5], land[3])
        props.ridge("near shore", [(-19, 0.9), (-6, 0.6), (4, 0.75), (19, 1.0)], -2.0, land[6])
    if time == "storm":
        ctx["lightning"] = props.lightning("bolt", 3.6, 9.6, 30.0, 1.3)
        props.strike(ctx["lightning"], 0.0)
    _sun_or_moon(ctx, time, (-5.0, 5.6) if time in ("dawn", "dusk") else (5.4, 7.6))
    ctx["depths"] = {"far": 30.0, "mid": 11.0, "field": 2.0}
    return _close(ctx)


# ============================================================================== the mountain of God

@stage_set("A great mountain with a rock ledge in front: Sinai, Horeb, Carmel, Moriah, the mount of the sermon or of the "
           "transfiguration.",
           {"time": "day | night | dawn | dusk | storm", "summit": "None, 'tablets', 'bush' or 'altar' on the ledge",
            "glory_at": "(x, z) to prepare light over the peak", "cast": "people on the ledge", "extras": "any assets"},
           {"camera": (0.0, 4.6, 18.0), "variants": {"sinai": {"time": "storm", "summit": "tablets"}}})
def mountain(time="day", summit=None, cast=None, extras=None, glory_at=None, samples=16):
    ctx, theme = _open(time, samples, stars_seed=63)
    roles = theme["ridges"]
    props.ridge("range", [(-19, 4.6), (-12, 5.2), (-6, 4.7), (2, 5.1), (9, 4.6), (19, 5.0)], 36, roles[0])
    props.mountain("peak", [(-19, 3.6), (-9, 4.2), (-5.2, 5.6), (-2.6, 7.2), (-0.5, 8.5), (1.2, 7.5), (2.5, 7.9),
                            (4.8, 6.0), (8, 4.6), (12, 4.0), (19, 3.8)], 20, roles[1],
                   cap_role="cloud" if time == "day" else "haze", cap=0.9)
    props.mountain("shoulder", [(-19, 3.2), (-10, 3.9), (-7, 4.8), (-4.5, 4.1), (1.0, 3.7), (5.5, 4.6), (8.5, 3.8),
                                (19, 3.3)], 12, roles[3])
    _clouds(theme, [(-4.8, 6.3, 1.1), (4.2, 6.9, 0.9), (0.6, 5.6, 0.7)], depth=17.0)
    props.ridge("ledge", [(-19, 2.2), (-8, 2.6), (-3, 3.0), (0, 3.1), (3, 2.9), (7, 2.5), (19, 2.2)], 2.0, roles[5])
    props.rocks("ledge rocks", [(-5.2, 2.75, 0.4), (5.0, 2.62, 0.5), (-1.6, 2.95, 0.22)], 1.7, theme["wall"][0],
                theme["wall"][1])
    if summit == "tablets":
        ctx["tablets"] = props.tablets("tablets", 1.9, 2.9, 1.5, 0.62, glow=1.0)
    elif summit == "bush":
        ctx["fire"] = props.burning_bush("burning bush", 2.6, 2.85, 1.5, 0.8)
    elif summit == "altar":
        ctx["fire"] = props.altar("altar", 2.5, 2.85, 1.5, 0.62)
    _cast(ctx, cast, lambda x: 2.82)
    _extras(ctx, extras)
    props.rocks("near rocks", [(-9.4, 0.5, 1.3), (9.8, 0.3, 1.5)], -4.5, "earth_dark" if time != "day" else roles[6],
                roles[5])
    if time == "storm":
        ctx["lightning"] = props.lightning("bolt", -3.2, 9.6, 30.0, 1.2)
        props.strike(ctx["lightning"], 0.0)
    _close(ctx)
    if glory_at:
        ctx["glory"] = props.glory("glory", glory_at[0], glory_at[1], 22.0, radius=6.0)
    return ctx


# ============================================================================== the holy city

@stage_set("Jerusalem seen from the Mount of Olives: walls, towers, the temple above them, olive trees in front. "
           "Palm Sunday, Jesus weeping over the city, Nehemiah's walls, pilgrims going up.",
           {"time": "day | night | dawn | dusk | storm", "golgotha": "True puts three far crosses outside the wall",
            "cast": "people on the near slope", "extras": "any assets"},
           {"camera": (0.0, 4.2, 17.0), "variants": {"night": {"time": "night"}}})
def jerusalem(time="day", cast=None, extras=None, golgotha=False, samples=16):
    ctx, theme = _open(time, samples, stars_seed=74)
    roles, city = theme["ridges"], theme["city"]
    dark = time in ("night", "dusk", "storm")
    _far_hills(theme, low=0.3)
    props.ridge("city hill", [(-19, 3.4), (-9, 3.6), (-4.5, 4.25), (0, 4.5), (4.5, 4.3), (9, 3.7), (19, 3.4)], 12.6, roles[3])
    ctx["town"] = props.town("city houses", 0.2, 4.95, 12.2, 0.58, seed=31, rows=3, lit=0.45 if dark else 0.0, night=dark,
                             wide=17)
    props.temple("temple", 1.4, 5.05, 11.6, 0.40,
                 roles=("jerusalem_night", "wall_dark", "temple_gold_dark", "door") if dark else
                 ("marble", "marble_shade", "temple_gold", "door"))
    props.city_wall("wall", 0.0, 4.0, 10.8, 0.66, roles=city, width=14.0)
    props.ridge("wall foot", [(-19, 3.3), (-9, 3.55), (-4.5, 4.08), (0, 4.22), (4.5, 4.1), (9, 3.6), (19, 3.3)], 10.2, roles[3])
    if golgotha:
        props.crosses("golgotha", -6.8, 4.05, 14.0, 0.34)
    props.ridge("valley", [(-19, 3.1), (-8, 2.85), (0, 2.55), (8, 2.9), (19, 3.1)], 5.0, roles[4])
    paper("road", [stroke(curve([(-1.6, 1.9), (-0.9, 2.6), (-0.3, 3.3), (0.0, 4.0)], 8), 0.9, 0.3)], 4.8,
          "path" if dark else "sand", 0.02)
    props.olive_tree("olive l", -6.6, 2.75, 4.6, 0.95, 3, theme["tree"])
    props.olive_tree("olive r", 6.3, 2.8, 4.5, 0.85, 6, theme["tree"], flip=-1)
    props.olive_tree("olive far", 3.6, 2.7, 4.7, 0.5, 9, theme["tree"])
    props.ridge("slope", [(-19, 2.0), (-7, 2.3), (0, 2.0), (7, 2.35), (19, 2.1)], 1.5, roles[5])
    _cast(ctx, cast, lambda x: 1.95)
    _extras(ctx, extras)
    props.grass("front grass", [-13 + i * 0.6 for i in range(46)], 1.1, -1.7, roles[7], 21, 0.4, per=3)
    props.ridge("front", [(-19, 1.1), (-8, 1.4), (0, 1.0), (8, 1.35), (19, 1.1)], -1.6, roles[6])
    _sun_or_moon(ctx, time, (-5.4, 5.7) if time in ("dawn", "dusk") else (5.6, 7.6))
    if dark:
        ctx["town_haze"] = glow_card("city haze", 0.2, 5.2, 10.0, 3.6, "amber", power=0.12, falloff=2.3, aspect=2.0)
    return _close(ctx)


@stage_set("The temple court: the sanctuary front, two colonnades, a paved floor. The boy Jesus among the teachers, "
           "Simeon and Anna, the widow's offering, Isaiah's vision, Hannah at Shiloh.",
           {"time": "day | night | dawn | dusk", "menorah": "True stands the lampstand on the left",
            "altar": "True builds the altar with fire on the right", "cast": "people on the floor", "extras": "any assets"},
           {"camera": (0.0, 4.4, 17.0), "variants": {"night": {"time": "night", "menorah": True}}})
def temple_court(time="day", cast=None, extras=None, menorah=False, altar=False, samples=16):
    ctx, theme = _open(time, samples, stars_seed=85)
    dark = time in ("night", "dusk")
    stone = ("jerusalem_night", "wall_dark", "temple_gold_dark", "door") if dark else ("marble", "marble_shade", "temple_gold", "door")
    props.ridge("court wall", [(-19, 4.6), (19, 4.6)], 16.0, stone[1], resolution=1)
    paper("battlement", [rect(-19 + i * 1.2, 4.6, -19 + i * 1.2 + 0.7, 4.95) for i in range(32)], 15.9, stone[1], 0.05)
    props.temple("sanctuary", 0.0, 2.2, 12.0, 0.98, roles=stone)
    props.ridge("pavement", [(-19, 2.25), (19, 2.25)], 11.0, stone[1] if not dark else "tomb_night", resolution=1)
    tiles = [stroke([(-12 + k * 1.6, 2.2), (-15 + k * 2.0, 0.0)], 0.03) for k in range(16)]
    tiles += [stroke([(-19, 2.2 - j * 0.42), (19, 2.2 - j * 0.42)], 0.025) for j in range(1, 5)]
    paper("pavement lines", tiles, 10.9, stone[0] if not dark else "wall_dark", 0.004)
    for index, x in enumerate((-7.2, -5.4, 5.4, 7.2)):
        props.column(f"court column {index}", x, 2.0, 6.0, 1.15, height=4.6, roles=(stone[0], stone[1], stone[0]))
    paper("colonnade roof", [rect(-8.6, 7.25, -4.4, 7.7), rect(4.4, 7.25, 8.6, 7.7)], 5.9, stone[1], 0.08)
    if menorah:
        ctx["lamps"].append(props.menorah("menorah", -3.3, 2.0, 3.0, 0.8))
    if altar:
        ctx["fire"] = props.altar("altar", 3.4, 2.0, 4.2, 0.78, light_energy=300.0 if dark else 60.0)
    _cast(ctx, cast, lambda x: 1.95, depth=2.0, size=0.8)
    _extras(ctx, extras)
    paper("near columns", [rect(-19, -4, -9.6, 13), rect(9.6, -4, 19, 13)], -4.0, "earth_dark" if dark else "jerusalem_dark",
          0.12, shadow=False)
    _sun_or_moon(ctx, time, None)
    ctx["bands"] = [("sky", 40.0), ("far", 10.0), ("mid", 5.0), ("field", -0.5), ("front", -3.0), ("near", -1e9)]
    ctx["depths"] = {"far": 13.0, "mid": 6.0, "field": 2.4, "near": -4.0}
    return _close(ctx, gain=1.2)


# ============================================================================== gardens and the tomb

@stage_set("A garden of old olive trees. Gethsemane by night, Eden by day, the garden of the tomb at dawn.",
           {"time": "night | dawn | day | dusk", "tomb": "None, 'closed', 'open' (glows from inside) or 'rising' (closed, with "
            "the light ready behind the stone: only for the stone_rolls native or an act script)",
            "eden": "True swaps olives for fruit trees, lilies and a palm", "cast": "people", "extras": "any assets"},
           {"camera": (0.0, 4.0, 16.0), "variants": {"easter": {"time": "dawn", "tomb": "open"}, "eden": {"time": "day", "eden": True}}})
def garden(time="night", cast=None, extras=None, tomb=None, eden=False, samples=16):
    ctx, theme = _open(time, samples, stars_seed=96)
    roles, tree = theme["ridges"], theme["tree"]
    _far_hills(theme)
    props.ridge("garden far", [(-19, 3.9), (-9, 4.2), (-2, 3.9), (5, 4.25), (12, 3.95), (19, 4.1)], 12.0, roles[3])
    props.ridge("garden mid", [(-19, 3.2), (-10, 3.45), (-4, 3.1), (2, 3.35), (9, 3.1), (19, 3.3)], 7.0, roles[4])
    if eden:
        props.leafy_tree("tree far l", -7.4, 4.0, 11.6, 0.9, 2, tree, fruit=True)
        props.palm_tree("palm", 7.2, 4.05, 11.5, 0.9, 3, ("wood_dark", "palm", "leaf_light"))
        props.leafy_tree("tree of life", 3.6, 3.2, 6.6, 1.25, 5, tree, fruit=True, fruit_role="gold")
        props.leafy_tree("tree l", -4.6, 3.2, 6.7, 1.0, 8, tree, fruit=True)
        props.lilies("lilies a", -1.8, 2.42, 1.7, 1.2, 2)
        props.lilies("lilies b", 5.4, 2.4, 1.6, 1.0, 4)
    else:
        props.olive_tree("olive far l", -7.6, 4.0, 11.6, 0.8, 2, tree)
        props.olive_tree("olive far r", 6.8, 4.05, 11.5, 0.75, 4, tree, flip=-1)
        props.olive_tree("olive mid l", -4.8, 3.15, 6.7, 1.25, 7, tree)
        props.olive_tree("olive mid r", 2.2 if tomb else 4.6, 3.2, 6.6, 1.1, 9, tree, flip=-1)
    props.ridge("garden floor", [(-19, 2.4), (-9, 2.65), (-3, 2.45), (3, 2.6), (9, 2.4), (19, 2.6)], 2.0, roles[5])
    paper("garden path", [stroke(curve([(-7.5, 1.3), (-4.0, 1.9), (-0.5, 2.2), (2.6, 2.4)], 8), 0.9, 0.5)], 1.9,
          "path" if time in ("night", "dusk") else "dawn_peach" if time == "dawn" else "sand", 0.02)
    props.rocks("garden rocks", [(-2.6, 2.38, 0.34), (6.9, 2.42, 0.3)], 1.6, theme["wall"][0], theme["wall"][1])
    if tomb:
        stone = ("tomb_night", "earth_near", "door") if time in ("night", "dusk") else ("tomb_stone", "tomb_dark", "door")
        ctx["tomb"] = props.tomb("tomb", 4.9, 2.3, 3.0, 0.92, opened=tomb == "open", roles=stone,
                                 glow=1.0 if tomb in ("open", "rising") else 0.0)
        if tomb in ("open", "rising"):
            ctx["tomb_light"] = point("tomb light", 4.9, 3.1, 3.0, 700.0, "glory", radius=0.6, lift=1.6)
    _cast(ctx, cast, lambda x: 2.3)
    _extras(ctx, extras)
    props.grass("garden grass", [-13 + i * 0.6 for i in range(46)], 1.2, -1.7, roles[7], 31, 0.42, per=3)
    props.ridge("garden front", [(-19, 1.2), (-8, 1.5), (0, 1.15), (8, 1.45), (19, 1.2)], -1.6, roles[6])
    crown = [oval(-8.6 + i * 0.8, 8.3 + 0.4 * math.sin(i * 1.7), 1.0, 0.7, 0.2 * math.sin(i), 16) for i in range(6)]
    paper("near branch", crown, -4.0, "earth_dark" if time in ("night", "dusk") else roles[6], 0.05, shadow=False)
    _sun_or_moon(ctx, time, (-4.8, 5.6) if time in ("dawn", "dusk") else (5.6, 7.7), moon_at=(-1.2, 7.6))
    return _close(ctx, gain=1.25 if time == "night" else 1.0)


@stage_set("The hill of the three crosses under a dark sky, seen from far away. Told with restraint: no figures on the crosses.",
           {"time": "dusk | storm | night | dawn", "cast": "watchers standing far off", "extras": "any assets"},
           {"camera": (0.0, 4.2, 17.0)})
def golgotha(time="dusk", cast=None, extras=None, samples=16):
    ctx, theme = _open(time, samples, stars_seed=107)
    roles = theme["ridges"]
    _far_hills(theme, low=-0.2)
    _clouds(theme, [(-5.6, 7.3, 1.6), (0.6, 7.9, 1.9), (6.0, 7.1, 1.5), (-1.8, 6.4, 1.1)])
    props.city_wall("far wall", 6.4, 4.5, 22.0, 0.3, roles=theme["city"], width=10.0)
    props.ridge("place", [(-19, 3.5), (-9, 3.7), (-4, 3.5), (4, 3.6), (10, 3.4), (19, 3.6)], 12.0, roles[3])
    props.crosses("skull hill", 0.2, 3.35, 9.0, 1.18, role="earth_dark", hill_role=roles[4])
    props.ridge("low ground", [(-19, 2.7), (-8, 2.5), (0, 2.35), (8, 2.55), (19, 2.75)], 4.5, roles[5])
    props.rocks("stones", [(-5.6, 2.3, 0.4), (5.2, 2.32, 0.5), (2.2, 2.2, 0.22)], 1.8, theme["wall"][0], theme["wall"][1])
    props.ridge("watching place", [(-19, 1.9), (-7, 2.15), (0, 1.9), (7, 2.2), (19, 1.95)], 1.5, roles[6])
    _cast(ctx, cast, lambda x: 1.9, size=0.56)
    _extras(ctx, extras)
    props.ridge("front", [(-19, 1.0), (-8, 1.3), (0, 0.95), (8, 1.25), (19, 1.0)], -1.6, roles[7])
    if time == "storm":
        ctx["lightning"] = props.lightning("bolt", -4.2, 9.6, 30.0, 1.2)
        props.strike(ctx["lightning"], 0.0)
    _sun_or_moon(ctx, time, (-5.6, 5.3), moon_at=None)
    return _close(ctx, gain=0.8)


# ============================================================================== rooms

@stage_set("The upper room: a lamp-lit hall with two windows and a long table. The last supper, Pentecost, the locked room "
           "on Easter night, a wedding table, a house meal.",
           {"window": "'night' or 'day' sky in the windows", "served": "False clears the table", "lamp": "lamp strength",
            "cast": "people (use pose 'sit' behind the table at z about 2.35, depth 2.9)", "extras": "any assets"},
           {"camera": (0.0, 4.2, 15.0)})
def upper_room(cast=None, extras=None, window="night", lamp=1.0, served=True, samples=16):
    ctx = _indoors(("cave", 0.45), samples, props.SKIES["night" if window == "night" else "day"])
    if window == "night":
        ctx["stars"] = props.stars(count=160, seed=118, zmin=3.6, zmax=7.0, spread=7.5)
    wall = [rect(-19, -6, -5.6, 16), rect(-3.2, -6, 3.2, 16), rect(5.6, -6, 19, 16), rect(-5.6, 6.5, -3.2, 16),
            rect(5.6 - 2.4, 6.5, 5.6, 16), rect(-5.6, -6, -3.2, 3.6), rect(3.2, -6, 5.6, 3.6)]
    paper("room wall", wall, 9.0, "wall_warm_dark", 0.15, self_light=0.07)
    arches = []
    for cx in (-4.4, 4.4):
        arches.append([(cx - 1.2, 6.5)] + [(cx + 1.2 * math.cos(a), 5.6 + 0.9 * math.sin(a))
                                           for a in (math.pi - k * math.pi / 12 for k in range(13))] + [(cx + 1.2, 6.5)])
    paper("window arches", arches, 8.9, "wall_warm_dark", 0.1, self_light=0.07)
    paper("window sills", [rect(-5.8, 3.45, -3.0, 3.65), rect(3.0, 3.45, 5.8, 3.65)], 8.8, "wall_warm", 0.08)
    props.ridge("room floor", [(-19, 2.5), (19, 2.5)], 8.6, "wood_dark", resolution=1)
    paper("beams", [stroke([(-12, 8.0), (12, 8.15)], 0.5)] + [rect(x - 0.18, 7.4, x + 0.18, 8.0) for x in (-6.8, 0.0, 6.8)], 6.0,
          "wood", 0.1)
    ctx["table"] = props.table("table", 0.0, 1.95, 2.4, 1.25, served=served)
    paper("cushions", [oval(x, 2.05, 0.7, 0.2) for x in (-5.2, 5.2)], 2.6, "crimson_dark", 0.06)
    lamp_parts = props.oil_lamp("lamp", 0.0, 6.0, 3.0, 1.0, energy=1500.0 * lamp, hanging=True, lift=1.4)
    ctx["lamps"].append(lamp_parts)
    ctx["fill"] = area("warm fill", 0.0, 4.6, 2.0, 520.0 * lamp, "lamp", size=8.0, lift=7.0)
    _cast(ctx, cast, lambda x: 2.35, depth=2.9, size=0.95)
    _extras(ctx, extras)
    props.ridge("near floor", [(-19, 0.9), (19, 0.9)], -1.6, "cave_dark", resolution=1).visible_shadow = False
    paper("near frame", [rect(-19, -4, -10.8, 13), rect(10.8, -4, 19, 13), rect(-12, 8.6, 12, 13)], -4.0, "cave_dark", 0.12,
          shadow=False)
    return _indoor_light(ctx)


@stage_set("A plain house room with a window, a door, a sleeping mat, a jar and a lamp in a niche. Healings, Mary and Martha, "
           "the widow's oil, a prayer in secret, the annunciation.",
           {"window": "'night' or 'day'", "door": "'closed' or 'open'", "bed": "True/False", "lamp": "lamp strength",
            "cast": "people", "extras": "any assets"},
           {"camera": (0.0, 4.0, 14.5)})
def room(cast=None, extras=None, window="night", door="closed", bed=True, lamp=1.0, samples=16):
    ctx = _indoors(("cave", 0.45), samples, props.SKIES["night" if window == "night" else "day"])
    if window == "night":
        ctx["stars"] = props.stars(count=120, seed=129, zmin=4.0, zmax=7.0, spread=7.0)
    wall = [rect(-19, -6, -6.4, 16), rect(-3.6, -6, 19, 16), rect(-6.4, 6.6, -3.6, 16), rect(-6.4, -6, -3.6, 4.0)]
    paper("room wall", wall, 9.0, "wall_warm_dark", 0.15, self_light=0.07)
    paper("window sill", [rect(-6.6, 3.85, -3.4, 4.05)], 8.8, "wall_warm", 0.08)
    props.ridge("room floor", [(-19, 2.5), (19, 2.5)], 8.6, "wood_dark", resolution=1)
    ctx["door"] = props.door("door", 5.4, 2.5, 8.7, 1.5, opened=door == "open", frame_role="wood_dark")
    paper("niche", [rect(0.6, 5.0, 2.2, 6.3)], 8.8, "cave", 0.04)
    lamp_parts = props.oil_lamp("lamp", 1.2, 5.12, 8.5, 0.8, energy=1300.0 * lamp, hanging=False, lift=3.0)
    ctx["lamps"].append(lamp_parts)
    if bed:
        paper("mat", [blob([(-6.6, 2.3), (-6.4, 2.75), (-3.0, 2.8), (-2.6, 2.3)], 4)], 5.0, "camel_dark", 0.08)
        paper("blanket", [blob([(-5.6, 2.4), (-5.4, 2.95), (-3.2, 2.9), (-2.8, 2.4)], 4)], 4.9, "russet", 0.06)
        paper("pillow", [oval(-6.1, 2.95, 0.45, 0.2)], 4.85, "linen", 0.06)
    props.jar("jar", 3.2, 2.45, 5.0, 0.7)
    ctx["fill"] = area("warm fill", 0.5, 4.6, 2.0, 480.0 * lamp, "lamp", size=8.0, lift=7.0)
    _cast(ctx, cast, lambda x: 2.1, depth=2.0, size=1.0)
    _extras(ctx, extras)
    props.ridge("near floor", [(-19, 0.9), (19, 0.9)], -1.6, "cave_dark", resolution=1).visible_shadow = False
    paper("near frame", [rect(-19, -4, -10.8, 13), rect(10.8, -4, 19, 13), rect(-12, 8.6, 12, 13)], -4.0, "cave_dark", 0.12,
          shadow=False)
    return _indoor_light(ctx)


@stage_set("A prison cell: block wall, barred window with moonlight, chains, straw. Joseph, Jeremiah, John the Baptist, "
           "Peter, Paul and Silas at midnight.",
           {"moonlight": "strength of the shaft from the window", "cast": "people", "extras": "any assets"},
           {"camera": (0.0, 4.0, 14.5)})
def prison(cast=None, extras=None, moonlight=1.0, samples=16):
    ctx = _indoors(("night", 0.42), samples)
    ctx["wall"] = props.prison_wall("cell", 0.0, 0.6, 7.0, 2.3, window_glow=moonlight)
    props.ridge("cell floor", [(-19, 2.45), (19, 2.45)], 6.6, "earth_near", resolution=1)
    chains = [stroke(curve([(-5.2, 4.6), (-5.0, 3.6), (-4.4, 3.0), (-3.6, 2.7)], 8), 0.07),
              stroke(curve([(5.4, 4.8), (5.1, 3.7), (4.4, 3.0), (3.8, 2.7)], 8), 0.07)]
    paper("chains", chains, 6.4, "iron", 0.03)
    random = rng(140)
    straw = [stroke([(x, 2.2), (x + random.uniform(-0.3, 0.3), 2.2 + random.uniform(0.15, 0.4))], 0.05, 0.01)
             for x in [-7 + i * 0.35 + random.uniform(-0.1, 0.1) for i in range(40)]]
    paper("straw", straw, 4.0, "straw_dark", 0.02)
    ctx["shaft"] = ray("moon shaft", 0.0, 7.6, 5.0, 6.4, 2.6, 0.32, "moon", power=0.32 * moonlight, falloff=1.4)
    ctx["pool"] = glow_card("moon pool", -1.9, 2.3, 4.6, 2.2, "moon", power=0.20 * moonlight, falloff=2.2, aspect=1.8)
    _cast(ctx, cast, lambda x: 2.1, depth=2.0, size=1.0)
    _extras(ctx, extras)
    props.ridge("near floor", [(-19, 0.9), (19, 0.9)], -1.6, "earth_dark", resolution=1).visible_shadow = False
    paper("near frame", [rect(-19, -4, -10.8, 13), rect(10.8, -4, 19, 13), rect(-12, 8.6, 12, 13)], -4.0, "earth_dark", 0.12,
          shadow=False)
    _indoor_light(ctx, moon=1.6)
    ctx["moon"].rotation_euler = sun("aim", (0.5, 1.0, -0.5), 0.0).rotation_euler
    return ctx


@stage_set("The lions' den: a rock pit with a round opening far above and a shaft of light. Daniel, and any story of a "
           "pit or a cave (Joseph's cistern, Jeremiah, David at Adullam, Elijah's cave).",
           {"lions": "0 to 4 lions lying around", "cast": "people (default: nobody)", "extras": "any assets"},
           {"camera": (0.0, 4.2, 15.0)})
def den(cast=None, extras=None, lions=3, samples=16):
    ctx = _indoors(("cave_dark", 0.5), samples)
    ctx["stars"] = props.stars(count=90, seed=151, zmin=6.6, zmax=9.0, spread=3.0)
    rock = [(19, -6), (19, 16), (-19, 16), (-19, -6)]
    hole = [(1.3 * math.cos(a), 8.0 + 0.9 * math.sin(a)) for a in (math.tau * k / 24 for k in range(24))]
    paper("den wall", [rect(-19, -6, 19, 7.1), rect(-19, 7.1, -1.3, 16), rect(1.3, 7.1, 19, 16), rect(-1.3, 8.9, 1.3, 16)],
          9.0, "cave", 0.15, self_light=0.06)
    paper("den rim", [stroke(hole + [hole[0]], 0.34)], 8.9, "cave_light", 0.1, self_light=0.06)
    random = rng(152)
    patches = [blob([(x, z), (x + w * 0.5, z + h * 0.6), (x + w, z + h * 0.2), (x + w * 0.8, z - h * 0.4), (x + w * 0.2, z - h * 0.5)])
               for x, z, w, h in [(random.uniform(-9, 8), random.uniform(3.0, 6.6), random.uniform(1.2, 2.6),
                                   random.uniform(0.4, 0.9)) for _ in range(12)]]
    paper("den patches", patches, 8.85, "cave_mid", 0.02, self_light=0.05)
    props.ridge("den floor", [(-19, 2.6), (-9, 2.4), (-3, 2.55), (3, 2.45), (9, 2.6), (19, 2.5)], 8.4, "cave_light")
    props.rocks("den rocks", [(-6.6, 2.4, 0.6), (7.0, 2.42, 0.7), (-2.2, 2.3, 0.3)], 5.0, "cave_mid", "cave_light")
    ctx["presence"] = props.presence("shaft", 0.0, 8.2, 6.0, length=6.2, width=1.5, power=0.5)
    props.animate_glory(ctx["presence"], 1.0, 1.0)
    ctx["shaft_light"] = point("shaft light", 0.0, 3.6, 3.0, 900.0, "moon", radius=1.2, lift=3.0)
    spots = [(-4.6, 2.2, 4.2, 1, 1.0), (4.4, 2.25, 4.0, -1, 1.05), (6.6, 2.1, 2.6, -1, 0.9), (-6.8, 2.1, 2.8, 1, 0.85)]
    ctx["lions"] = [props.lion(f"lion {i}", x, z, depth, size, flip=flip, lying=True)
                    for i, (x, z, depth, flip, size) in enumerate(spots[:lions])]
    _cast(ctx, cast, lambda x: 2.15, depth=2.2, size=1.0)
    _extras(ctx, extras)
    props.ridge("near floor", [(-19, 1.0), (-8, 1.2), (0, 0.95), (8, 1.2), (19, 1.0)], -1.6, "cave_dark").visible_shadow = False
    paper("near frame", [rect(-19, -4, -10.8, 13), rect(10.8, -4, 19, 13)], -4.0, "cave_dark", 0.12, shadow=False)
    return _indoor_light(ctx, moon=0.5)


# ============================================================================== water stories

@stage_set("A river between green banks with reeds: the Jordan (baptism, Naaman, the crossing), the Nile (the basket in "
           "the reeds), the brook Cherith.",
           {"time": "day | dawn | dusk | night", "presence_at": "x of a column of light over the water",
            "cast": "people; without 'z' they stand in the water", "extras": "any assets (a dove, a basket)"},
           {"camera": (0.0, 4.0, 16.0), "state": {"presence": 1.0}, "variants": {"baptism": {"presence_at": 0.3}}})
def river(time="day", cast=None, extras=None, presence_at=None, samples=16):
    ctx, theme = _open(time, samples, stars_seed=162)
    roles, tree = theme["ridges"], theme["tree"]
    _far_hills(theme, low=0.2)
    props.ridge("far bank", [(-19, 4.3), (-9, 4.5), (-3, 4.25), (4, 4.45), (11, 4.3), (19, 4.5)], 14.5, roles[3])
    props.palm_tree("palm a", -6.6, 4.3, 14.0, 0.7, 2, ("wood_dark" if time != "night" else "bark", tree[1], tree[2]))
    props.palm_tree("palm b", 7.4, 4.35, 14.0, 0.6, 5, ("wood_dark" if time != "night" else "bark", tree[1], tree[2]), flip=-1)
    props.cypress("cypress", 3.4, 4.35, 14.1, 0.55, roles=("bark", tree[1], tree[2]))
    props.reeds("far reeds", -2.4, 4.2, 13.6, 0.7, 3, roles=(tree[1], "wood_dark"))
    water = ("river", "sea_light", "river_light") if time == "day" else theme["water"]
    ctx["water"] = props.water("river", 3.95, 12.0, rows=5, drop=0.42, gap=2.2, roles=water, foam=theme["foam"], wave=0.05,
                               length=1.0)
    _cast(ctx, cast, lambda x: 2.55, depth=6.5, size=0.78)
    _extras(ctx, extras)
    props.ridge("near bank", [(-19, 2.3), (-9, 2.0), (-3, 1.7), (2, 1.5), (8, 1.9), (19, 2.2)], 1.5, roles[5])
    props.reeds("reeds l", -6.6, 1.9, 1.2, 1.2, 7, roles=(tree[1], "wood_dark"))
    props.reeds("reeds r", 6.9, 1.8, 1.1, 1.1, 9, roles=(tree[1], "wood_dark"), flip=-1)
    props.rocks("bank rocks", [(-2.6, 1.65, 0.36), (4.6, 1.62, 0.3)], 1.3, theme["wall"][0], theme["wall"][1])
    props.ridge("front bank", [(-19, 1.0), (-8, 0.8), (0, 0.6), (8, 0.85), (19, 1.0)], -1.6, roles[6])
    _sun_or_moon(ctx, time, (5.4, 7.6))
    _close(ctx)
    if presence_at is not None:
        ctx["presence"] = props.presence("presence", presence_at, 10.6, 7.0, length=7.6, width=1.4, power=0.5)
    ctx["depths"] = {"far": 22.0, "mid": 8.0, "field": 1.4}
    return ctx


@stage_set("A well outside a village at noon, with palms: the woman of Samaria, Rebekah, Jacob and Rachel, Moses in Midian.",
           {"time": "day | dawn | dusk | night", "cast": "people beside the well", "extras": "any assets"},
           {"camera": (0.2, 3.8, 14.0)})
def well_side(time="day", cast=None, extras=None, samples=16):
    ctx, theme = _open(time, samples, stars_seed=173)
    roles, tree = theme["ridges"], theme["tree"]
    dark = time in ("night", "dusk")
    _far_hills(theme)
    props.ridge("village rise", [(-19, 3.9), (-9, 4.05), (-3, 3.85), (3, 4.2), (6, 4.45), (9, 4.25), (19, 3.95)], 18.0, roles[2])
    ctx["town"] = props.town("village", 6.0, 4.4, 17.5, 0.38, seed=44, rows=2, lit=0.4 if dark else 0.0, night=dark, wide=9)
    props.ridge("field", [(-19, 3.3), (-10, 3.5), (-4, 3.2), (2, 3.35), (9, 3.15), (19, 3.4)], 9.0, roles[4])
    trunk = "bark" if dark else "wood_dark"
    props.palm_tree("palm l", -5.6, 3.2, 8.6, 1.0, 3, (trunk, tree[1], tree[2]))
    props.palm_tree("palm r", 6.8, 3.1, 8.5, 0.85, 6, (trunk, tree[1], tree[2]), flip=-1)
    props.ridge("well ground", [(-19, 2.5), (-9, 2.65), (-3, 2.45), (3, 2.55), (9, 2.4), (19, 2.6)], 2.0, roles[5])
    paper("well path", [stroke(curve([(-8.0, 1.4), (-4.5, 2.0), (-1.4, 2.3)], 8), 1.0, 0.5)], 1.9,
          "path" if dark else "sand", 0.02)
    ctx["well"] = props.well("well", 0.3, 2.25, 1.6, 0.95)
    _cast(ctx, cast, lambda x: 2.25)
    _extras(ctx, extras)
    props.grass("front grass", [-13 + i * 0.6 for i in range(46)], 1.2, -1.7, roles[7], 51, 0.4, per=3)
    props.ridge("front", [(-19, 1.2), (-8, 1.5), (0, 1.15), (8, 1.45), (19, 1.2)], -1.6, roles[6])
    _sun_or_moon(ctx, time, (-4.6, 7.7) if time == "day" else (-5.2, 5.6))
    return _close(ctx)


@stage_set("The flood: water to the horizon, the ark riding it under rain clouds, or resting under the rainbow.",
           {"time": "storm | dawn | day | night", "rainbow": "True draws the bow", "cast": "people", "extras": "any assets (a dove)"},
           {"camera": (0.2, 4.4, 18.0), "variants": {"covenant": {"time": "dawn", "rainbow": True}}})
def flood(time="storm", cast=None, extras=None, rainbow=False, samples=16):
    ctx, theme = _open(time, samples, stars_seed=184)
    _clouds(theme, [(-6.0, 7.4, 1.8), (0.4, 8.0, 2.0), (6.0, 7.2, 1.7), (-2.4, 6.4, 1.3), (3.4, 6.2, 1.1)] if time == "storm"
            else [(-6.2, 7.6, 1.2), (5.6, 7.9, 1.0)])
    if rainbow:
        ctx["rainbow"] = props.rainbow("rainbow", 0.2, 4.2, 30.0, 1.0, radius=5.4, band=0.2)
    if time != "storm":
        props.mountain("ararat", [(-19, 4.4), (-9, 4.6), (-7, 5.4), (-5.6, 6.2), (-4.2, 5.3), (-1, 4.6), (19, 4.5)], 30.0,
                       theme["ridges"][0], cap_role="cloud", cap=0.5)
    ctx["water"] = props.water("flood", 4.7, 22.0, rows=7, drop=0.5, gap=3.2, roles=theme["water"], foam=theme["foam"],
                               wave=0.16 if time == "storm" else 0.07, length=2.6 if time == "storm" else 1.4)
    ctx["ark"] = props.ark("ark", 0.4, 3.45, 10.4, 0.74)
    ctx["boat"] = ctx["ark"]
    _cast(ctx, cast, lambda x: 4.9, depth=10.3, size=0.4)
    _extras(ctx, extras)
    if time == "storm":
        ctx["lightning"] = props.lightning("bolt", 4.6, 9.6, 30.0, 1.3)
        props.strike(ctx["lightning"], 0.0)
    _sun_or_moon(ctx, time, (5.6, 5.4) if time == "dawn" else (5.6, 7.6))
    ctx["depths"] = {"far": 30.0, "mid": 11.0, "field": 2.0}
    return _close(ctx)


# ============================================================================== farmland

@stage_set("Farmland with a path and a far village: the sower, wheat and weeds, Ruth gleaning, the lilies of the field, "
           "the workers in the vineyard, the true vine.",
           {"time": "day | dawn | dusk | night", "crop": "'wheat', 'vine', 'lilies' or 'meadow'", "cast": "people on the path",
            "extras": "any assets"},
           {"camera": (0.0, 3.9, 15.0), "variants": {"vineyard": {"crop": "vine"}}})
def field(time="day", crop="wheat", cast=None, extras=None, samples=16):
    ctx, theme = _open(time, samples, stars_seed=195)
    roles, tree = theme["ridges"], theme["tree"]
    dark = time in ("night", "dusk")
    _far_hills(theme)
    props.ridge("village rise", [(-19, 4.0), (-8, 4.2), (-4.8, 4.5), (-2, 4.25), (5, 4.05), (19, 4.15)], 18.0, roles[2])
    ctx["town"] = props.town("village", -5.0, 4.5, 17.5, 0.36, seed=55, rows=2, lit=0.4 if dark else 0.0, night=dark, wide=9)
    props.ridge("far field", [(-19, 3.5), (-9, 3.65), (-2, 3.4), (5, 3.6), (12, 3.4), (19, 3.6)], 9.0, roles[4])
    props.leafy_tree("field tree", 6.4, 3.4, 8.6, 1.1, 4, tree)
    props.ridge("field ground", [(-19, 2.55), (-9, 2.7), (-3, 2.5), (3, 2.62), (9, 2.45), (19, 2.65)], 2.0, roles[5])
    paper("field path", [stroke(curve([(-1.2, 0.6), (-0.4, 1.6), (0.3, 2.3), (0.6, 2.62)], 8), 1.5, 0.5)], 1.9,
          "path" if dark else "sand", 0.02)
    ears = ("wheat_dark", "wheat", "straw_light") if not dark else ("camel_dark", "camel", "linen")
    if crop == "wheat":
        for i, x in enumerate((-8.4, -6.4, -4.4, -2.5, 2.6, 4.5, 6.5, 8.4)):
            props.wheat(f"wheat far {i}", x, 3.3, 8.2, 0.55, i + 1, count=18, width=2.2, roles=ears)
        for i, x in enumerate((-7.6, -5.2, -2.9, 3.0, 5.4, 7.8)):
            props.wheat(f"wheat {i}", x, 2.25, 1.4, 1.0, i + 11, count=18, width=2.4, roles=ears)
    elif crop == "vine":
        for i, x in enumerate((-7.8, -5.6, -3.4, 3.2, 5.4, 7.6)):
            props.vine(f"vine far {i}", x, 3.3, 8.2, 0.6, i + 1)
        for i, x in enumerate((-6.8, -3.9, 3.9, 6.8)):
            props.vine(f"vine {i}", x, 2.3, 1.4, 1.0, i + 11)
    elif crop == "lilies":
        for i, x in enumerate((-7.2, -5.2, -3.2, 2.9, 4.9, 6.9)):
            props.lilies(f"lilies {i}", x, 2.35, 1.4, 1.5, i + 1)
    props.grass("field grass", [-13 + i * 0.55 for i in range(48)], 2.4, 1.8, theme["grass"][0], 61, 0.22, per=3)
    _cast(ctx, cast, lambda x: 2.3)
    _extras(ctx, extras)
    props.grass("front grass", [-13 + i * 0.6 for i in range(46)], 1.2, -1.7, roles[7], 62, 0.4, per=3)
    props.ridge("front", [(-19, 1.2), (-8, 1.5), (0, 1.1), (8, 1.45), (19, 1.2)], -1.6, roles[6])
    _sun_or_moon(ctx, time, (5.4, 7.6) if time == "day" else (-5.2, 5.6))
    return _close(ctx)


# ============================================================================== heaven

HEAVEN_SKY = [(0.0, "white_gold"), (0.38, "glory"), (0.55, "dawn_gold"), (0.74, "dawn_peach"), (1.0, "dawn_blue")]


@stage_set("Heaven opened: cloud floors, a great light, and optionally the throne with the rainbow, a stairway of light or "
           "the multitude. Isaiah 6, Jacob's dream, Stephen's vision, Revelation, any prayer that looks up.",
           {"throne": "True shows the far throne with the rainbow around it", "stairway": "True raises the stairway of light",
            "host": "True fills the sky with angels", "cast": "people on the near cloud", "extras": "any assets"},
           {"camera": (0.0, 4.6, 18.0), "variants": {"throne": {"throne": True}, "bethel": {"stairway": True}}})
def heaven(cast=None, extras=None, throne=False, stairway=False, host=False, samples=16):
    scene = new_scene(0.0, ("dawn_gold", 0.9), samples=samples)
    ctx = {"scene": scene, "time": "day", "theme": THEMES["dawn"], "people": {}, "sheep": [], "lamps": [], "glows": [],
           "walkers": [], "extras": {}, "stars": []}
    ctx["sky"] = props.sky(HEAVEN_SKY)
    bright = ("dawn_peach", "cream")
    for index, (x, z, scale, depth) in enumerate(((-6.4, 6.6, 1.9, 34.0), (5.8, 7.2, 1.7, 32.0), (0.2, 7.9, 1.3, 30.0),
                                                  (-4.6, 4.4, 2.2, 22.0), (5.0, 4.1, 2.4, 20.0), (0.0, 2.6, 2.6, 13.0),
                                                  (-6.6, 2.3, 2.6, 6.0), (6.4, 2.2, 2.8, 5.0), (0.0, 1.5, 3.2, 1.5))):
        props.cloud(f"heaven cloud {index}", x, z, depth, scale, seed=index + 3, roles=bright, flip=1 if index % 2 else -1)
    ctx["heaven_glory"] = props.glory("heaven light", 0.0, 7.4, 26.0, radius=6.5, rays=13, spread=1.5, length=11.0)
    props.animate_glory(ctx["heaven_glory"], 1.0, 0.9)
    if throne:
        ctx["rainbow"] = props.rainbow("throne bow", 0.0, 4.5, 12.6, 0.7, radius=4.0, band=0.3)
        ctx["throne"] = props.throne("throne", 0.0, 4.3, 12.0, 0.66, roles=("white_gold", "temple_gold", "glory"))
        props.cloud("throne cloud", 0.0, 3.5, 11.0, 2.4, seed=23, roles=bright)
    if stairway:
        ctx["stairway"] = props.stairway("stairway", -0.4, 1.9, 4.0, 0.95)
    if host:
        random = rng(206)
        ctx["host"] = []
        for i in range(22):
            row = i % 4
            x = random.uniform(-9.5, 9.5)
            if abs(x) < 2.4:
                x += 3.2 if x >= 0 else -3.2
            being = props.angel(f"host {i}", x, 4.6 + row * 0.85 + random.uniform(-0.2, 0.2), 9.0 + row * 4.0,
                                (0.5 - row * 0.07) * random.uniform(0.85, 1.1), power=0.85)
            being["delay"] = random.uniform(0.0, 1.0) * (0.35 + 0.13 * row)
            being["seed"] = random.random() * 10
            props.animate_angel(being, 0.0, 1.0)
            ctx["host"].append(being)
    _cast(ctx, cast, lambda x: 2.35, depth=1.2, size=0.62)
    _extras(ctx, extras)
    props.cloud("near cloud l", -7.4, 0.2, -3.0, 3.0, seed=17, roles=("dawn_rose", "dawn_peach"))
    props.cloud("near cloud r", 7.2, 0.0, -3.4, 3.2, seed=19, roles=("dawn_rose", "dawn_peach"), flip=-1)
    ctx["moon"] = sun("heaven sun", (0.0, 1.0, -0.6), 2.6, "glory", angle=0.4)
    ctx["moon_energy"] = 2.6
    ctx["glory_light"] = sun("glory light", (-0.05, 1.0, -0.55), 0.0, "glory", angle=0.25)
    ctx["glory_fill"] = sun("glory fill", (0.0, 1.0, 0.05), 0.0, "glory", angle=0.5)

    def keep_light(ctx, state, seconds):
        props.animate_glory(ctx["heaven_glory"], seconds, state.get("heaven", 0.9))
        for being in ctx.get("host", []):
            props.animate_angel(being, seconds, state.get("host", 1.0), being["seed"])

    ctx["apply"] = keep_light
    return ctx
