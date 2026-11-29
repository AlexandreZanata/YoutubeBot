"""Bible moments: ready-made, tested shots from Genesis to Revelation.

A moment is a whole shot that already works: the set, who stands where, the things on the ground, the timed
actions (the loaves multiply, the sea opens, the stone rolls) and the sound that belongs to it. A director
picks moments and orders them:

    from tools.paper_film.moments import moment
    from tools.paper_film.direction import A

    shots = [moment("loaves_multiply", "s02", A(1, "five loaves")),
             moment("red_sea_parts", "s05", 12.0, time="dawn")]

``moment(name, shot id, when, ...)`` returns an ordinary shot, so anything in it can still be changed by hand.
The table is plain data: ``MOMENTS[name]`` holds the title, the Bible reference, the story group, the nominal
length in seconds and everything Blender needs. docs/paper-film/STORIES.md is generated from it.
"""

import copy

# set name -> (ground height where people stand, depth of that acting plane, size of a person there)
STAGE = {
    "hill": (2.3, 1.0, 0.62), "desert": (2.36, 1.0, 0.62), "mountain": (2.82, 1.0, 0.62), "jerusalem": (1.95, 1.0, 0.62),
    "garden": (2.3, 1.0, 0.62), "golgotha": (1.9, 1.0, 0.56), "well_side": (2.25, 1.0, 0.62), "field": (2.3, 1.0, 0.62),
    "heaven": (2.35, 1.2, 0.62), "temple_court": (1.95, 2.0, 0.8), "upper_room": (2.35, 2.9, 0.95), "room": (2.1, 2.0, 1.0),
    "prison": (2.1, 2.0, 1.0), "den": (2.15, 2.2, 1.0), "river": (2.55, 6.5, 0.78), "sea": (1.75, 0.8, 0.7),
    "flood": (4.9, 10.3, 0.4), "street": (2.42, 3.0, 0.98), "stable": (1.98, 1.5, 1.1), "palace": (1.05, 3.0, 1.0),
    "road": (2.62, 1.0, 0.86), "bethlehem": (2.4, 1.9, 0.5),
    "river_bank": (1.4, 0.4, 0.7),     # the sand in front of the water in the river set
}
GROUPS = {
    "creation": "Creation and the first families (Genesis 1-11)",
    "patriarchs": "Abraham, Isaac, Jacob and Joseph (Genesis 12-50)",
    "exodus": "Moses, the Exodus and the wilderness (Exodus to Deuteronomy)",
    "judges": "The land, the judges and Ruth (Joshua to Ruth)",
    "kings": "Samuel, Saul, David, Solomon and the kings",
    "prophets": "Elijah, Elisha, Jonah, Daniel and the prophets",
    "wisdom": "Psalms, Job and the wisdom books",
    "nativity": "The birth and childhood of Jesus",
    "ministry": "The ministry and teaching of Jesus",
    "miracles": "The miracles of Jesus",
    "parables": "The parables",
    "passion": "The Passion: from the entry into Jerusalem to the tomb",
    "resurrection": "Resurrection, ascension and Pentecost",
    "acts": "The first church and Paul (Acts and the letters)",
    "revelation": "Revelation and the world to come",
    "devotion": "Prayer, comfort and church life",
}
MOMENTS = {}
UNSCALED = ("presence", "glory")     # light shafts are sized by length and width, not by scale


def _stage(name):
    """Two helpers that place things on the acting plane of a set: prop(kind, x, ...) and who(kind, x, ...)."""
    ground, depth, size = STAGE[name]

    def prop(kind, x, lift=0.0, back=0.0, scale=1.0, **options):
        placed = dict(options, x=x, z=round(ground + lift, 3), depth=round(depth + back, 3))
        if kind not in UNSCALED:
            placed["scale"] = round(scale * size, 3)
        return [kind, placed]

    def who(kind, x, pose="stand", flip=1, back=0.0, lift=0.0, scale=1.0, **options):
        return dict(options, kind=kind, pose=pose, x=x, flip=flip, z=round(ground + lift, 3), depth=round(depth + back, 3),
                    size=round(size * scale, 3))

    return prop, who


def _add(name, group, title, ref, scene, cam, actions=(), seconds=5.0, state=None, tall=None, bed=None, mood=None, sfx=(),
         note="", overlay=None):
    """Register one moment. ``cam`` is (x, z, distance[, push]) for the wide frame; push < 1 moves in."""
    x, z, distance = cam[:3]
    push = cam[3] if len(cam) > 3 else 0.92
    wide = [[x, z, distance], [x, z - 0.04, round(distance * push, 2)]]
    if tall is None:
        far = min(23.0, distance * 1.4)
        tall = (x, z + 0.075 * far, far)
    tx, tz, td = tall[:3]
    tall_cam = [[tx, round(tz, 2), round(td, 2)], [tx, round(tz - 0.05, 2), round(td * push, 2)]]
    MOMENTS[name] = {"group": group, "title": title, "ref": ref, "set": [scene[0], scene[1]], "cam": {"wide": wide, "tall": tall_cam},
                     "seconds": seconds, "actions": list(actions), "state": dict(state or {}),
                     "sound": {"bed": bed, "mood": mood, "sfx": [list(item) for item in sfx]}, "note": note, "overlay": overlay}


def moment(name, ident, at, layout="tall", pace=1.0, time=None, cast=None, extras=None, actions=None, cam=None, **extra):
    """A finished shot for the moment ``name``.

    ``layout`` must be the film's format ('tall' or 'wide'). ``pace`` stretches or squeezes every action time
    (2.0 = twice as slow). ``time`` swaps the hour of the set, ``cast`` adds or replaces people, ``extras`` and
    ``actions`` are appended, ``cam`` replaces the camera move. Any other keyword lands on the shot (trans=...).
    """
    if name not in MOMENTS:
        close = ", ".join(sorted(key for key in MOMENTS if name.split("_")[0] in key)[:8])
        raise KeyError(f"unknown moment {name!r}" + (f"; did you mean one of: {close}" if close else ""))
    data = copy.deepcopy(MOMENTS[name])
    arguments = data["set"][1]
    if time is not None:
        arguments["time"] = time
    if cast:
        arguments["cast"] = dict(arguments.get("cast") or {}, **cast)
    if extras:
        arguments["extras"] = list(arguments.get("extras") or []) + list(extras)
    script = data["actions"] + list(actions or [])
    for act in script:
        for key in ("at", "over", "stagger"):
            if key in act:
                act[key] = round(act[key] * pace, 3)
        if "times" in act:
            act["times"] = [round(value * pace, 3) for value in act["times"]]
    shot = {"id": ident, "at": at, "set": [data["set"][0], arguments], "cam": cam or data["cam"][layout],
            "native": {"name": "act", "state": data["state"], "actions": script}, "moment": name,
            "sound": {"bed": data["sound"]["bed"], "mood": data["sound"]["mood"],
                      "sfx": [[label, round(second * pace, 3)] for label, second in data["sound"]["sfx"]]}}
    if data["overlay"]:
        shot["overlay"] = data["overlay"]
    shot.update(extra)
    return shot


def _row(prop, kind, count, x0, dx, lift=0.0, back=0.0, scale=1.0, name=None, rows=1, dz=0.3, **options):
    """``count`` copies of one prop in a neat grid, named '<name> 0', '<name> 1' ... so one action can reach them all."""
    made = []
    for index in range(count):
        row, column = index % rows, index // rows
        made.append(prop(kind, round(x0 + dx * column + (dx / 2 if row % 2 else 0.0), 3), lift + dz * row, back + 0.06 * row, scale,
                         name=f"{name or kind} {index}", **options))
    return made


# ============================================================================== creation
P, W = _stage("heaven")
_add("let_there_be_light", "creation", "Let there be light", "Genesis 1:1-5",
     ["heaven", {"extras": [P("presence", 0.0, 6.5, 6.0, name="light", length=9.0, width=2.2, power=0.7)]}], (0.0, 4.6, 14.0),
     [{"do": "light", "key": "exposure", "from": -6.0, "to": 0.0, "at": 0.6, "over": 3.0},
      {"do": "glow", "who": "light", "from": 0.0, "to": 1.0, "at": 0.4, "over": 2.6}], 6.0, bed="heaven", mood="glory",
     sfx=[("swell", 0.4)], note="Starts in total darkness; the first light opens from above.")
P, W = _stage("sea")
_add("spirit_over_waters", "creation", "The Spirit moves over the waters", "Genesis 1:2",
     ["sea", {"time": "night", "boat": False, "shore": False, "extras": [P("dove", 0.0, 4.6, 6.0, 1.3, name="dove", glow=1.0)]}],
     (0.0, 4.6, 13.0), [{"do": "waves", "from": 0.5, "to": 0.3, "at": 0.0, "over": 5.0},
                        {"do": "fly", "who": "dove", "from": [-3.5, 7.2], "to": [1.5, 6.4], "arc": 0.5, "at": 0.3, "over": 4.4}],
     5.0, bed="sea", mood="mystery")
P, W = _stage("field")
_add("sun_moon_stars", "creation", "Lights in the sky: the fourth day", "Genesis 1:14-19",
     ["hill", {"time": "night", "cast": {}, "flock": None, "fire": False, "with_town": False,
               "extras": [P("moon", -2.4, 5.6, 30.0, 1.6, name="moonrise")]}], (0.0, 5.2, 15.0),
     [{"do": "light", "key": "stars", "from": 0.0, "to": 1.0, "at": 0.5, "over": 2.5},
      {"do": "gather", "who": "moonrise", "from": [0.0, -5.0], "at": 0.3, "over": 3.4}], 5.0, bed="night", mood="wonder",
     sfx=[("shimmer", 1.0)])
_add("animals_created", "creation", "Living creatures fill the earth", "Genesis 1:20-25",
     ["field", {"time": "day", "crop": "meadow", "extras": [
         P("deer", -1.7, 0.0, 0.3, 1.0, name="beast deer"), P("lion", 1.1, 0.0, 0.2, 1.0, name="beast lion", lying=False),
         P("sheep", -0.3, 0.0, -0.1, 1.0, name="beast sheep"), P("elephant", 2.5, 0.3, 1.6, 1.3, name="beast elephant", flip=-1),
         P("giraffe", -2.6, 0.3, 1.5, 1.0, name="beast giraffe"), P("eagle", 0.6, 4.2, 3.0, 1.0, name="bird eagle"),
         P("dove", -1.4, 3.4, 2.0, 1.0, name="bird dove")]}], (0.0, 3.9, 11.0),
     [{"do": "appear", "who": "beast", "at": 0.4, "over": 0.5, "stagger": 0.45},
      {"do": "fly", "who": ["bird eagle", "bird dove"], "from": [-5.0, 7.5], "to": [1.0, 6.4], "at": 2.2, "over": 2.6}], 5.5,
     bed="day", mood="joy", sfx=[("shimmer", 0.4)])
P, W = _stage("garden")
_add("eden_garden", "creation", "The man and the woman in the garden", "Genesis 2:8-25",
     ["garden", {"time": "day", "eden": True, "cast": {"adam": W("youth", -0.9, "stand"), "eve": W("woman", 0.2, "stand", -1)},
                 "extras": [P("deer", 2.2, 0.05, 0.4, 0.9, name="deer", flip=-1), P("dove", -2.6, 2.6, 1.5, 0.9, name="dove")]}],
     (0.2, 3.5, 10.0), [{"do": "bob", "who": "dove", "amount": 0.12, "period": 2.2},
                        {"do": "gesture", "who": "adam", "arm": 1.2, "at": 1.2, "over": 1.4}], 5.0, bed="day", mood="peace")
_add("forbidden_fruit", "creation", "The fruit is taken", "Genesis 3:1-7",
     ["garden", {"time": "dusk", "eden": True, "cast": {"eve": W("woman", -0.6, "reach")},
                 "extras": [P("leafy_tree", 1.1, 0.0, 0.6, 1.5, name="tree", fruit=True), P("fruit", 0.25, 1.55, -0.1, 1.2, name="fruit"),
                            P("serpent", 1.5, 1.2, 0.3, 0.8, name="serpent", flip=-1)]}], (0.3, 3.6, 8.0),
     [{"do": "sway", "who": "serpent", "amount": 0.08, "period": 2.0},
      {"do": "gesture", "who": "eve", "arm": 1.9, "at": 0.8, "over": 1.6},
      {"do": "move", "who": "fruit", "by": [-0.5, -0.6], "at": 2.4, "over": 1.2},
      {"do": "light", "key": "exposure", "from": 0.0, "to": -0.6, "at": 3.0, "over": 2.0}], 5.5, bed="wind", mood="tension")
_add("east_of_eden", "creation", "Driven out; the flaming sword guards the way", "Genesis 3:22-24",
     ["garden", {"time": "dusk", "eden": True, "cast": {"adam": W("youth", -2.6, "walk", -1), "eve": W("woman", -1.9, "bow", -1)},
                 "extras": [P("flaming_sword", 1.6, 0.4, 0.0, 1.6, name="sword"), P("angel", 2.7, 0.2, 1.0, 1.1, name="cherub")]}],
     (0.0, 3.7, 10.5), [{"do": "walk", "who": ["adam", "eve"], "by": -1.3, "at": 0.4, "over": 4.4, "stagger": 0.3},
                        {"do": "sway", "who": "sword", "amount": 0.5, "period": 1.6}], 5.0, bed="wind", mood="sorrow")
P, W = _stage("flood")
_add("animals_enter_ark", "creation", "Two by two into the ark", "Genesis 7:1-16",
     ["field", {"time": "day", "crop": "meadow", "extras": [
         ["ark", {"x": 2.6, "z": 2.7, "depth": 4.0, "scale": 0.7, "name": "ark"}]] + [
         _stage("field")[0](kind, -0.2 - 0.95 * i, 0.0, 0.2 + 0.05 * (i % 2), size, name=f"pair {i}")
         for i, (kind, size) in enumerate((("sheep", 0.9), ("sheep", 0.9), ("deer", 0.8), ("deer", 0.8), ("goat", 0.8),
                                           ("goat", 0.8), ("elephant", 1.1), ("elephant", 1.1)))]}], (0.4, 3.6, 11.5),
     [{"do": "walk", "who": "pair", "by": 2.6, "at": 0.2, "over": 5.0, "stagger": 0.12}], 6.0, bed="wind", mood="journey",
     sfx=[("rumble", 3.6)], note="The animals walk toward the ark; rain can be added with overlay='rain'.")
_add("flood_rises", "creation", "The flood: the ark on the waters", "Genesis 7:17-24",
     ["flood", {"time": "storm"}], (0.4, 4.6, 14.0),
     [{"do": "waves", "from": 0.5, "to": 1.0, "at": 0.0, "over": 4.0}, {"do": "flash", "times": [1.2, 3.4]}], 5.5,
     bed="storm", mood="tension", sfx=[("thunder", 1.2), ("thunder", 3.4)], overlay="rain")
_add("dove_returns", "creation", "The dove returns with an olive leaf", "Genesis 8:6-12",
     ["flood", {"time": "dawn", "extras": [P("dove", 0.3, 1.4, -2.0, 2.2, name="dove", sprig=True, flip=-1)]}], (0.3, 4.8, 12.0),
     [{"do": "waves", "from": 0.25, "to": 0.1, "at": 0.0, "over": 5.0},
      {"do": "fly", "who": "dove", "from": [5.6, 8.6], "to": [1.4, 6.2], "arc": 0.8, "at": 0.4, "over": 4.0}], 5.0, bed="sea",
     mood="peace", sfx=[("whoosh", 3.6)])
_add("rainbow_covenant", "creation", "The bow in the cloud", "Genesis 9:8-17",
     ["flood", {"time": "day", "rainbow": True}], (0.2, 5.2, 15.0),
     [{"do": "waves", "from": 0.15, "to": 0.05, "at": 0.0, "over": 5.0},
      {"do": "gather", "who": "rainbow", "from": [0.0, -7.0], "at": 0.5, "over": 3.2}], 5.5, bed="sea", mood="joy", sfx=[("shimmer", 0.8)],
     note="The bow rises out of the water into the clearing sky.")
P, W = _stage("desert")
_add("tower_of_babel", "creation", "The tower of Babel", "Genesis 11:1-9",
     ["desert", {"time": "day", "cast": {"builder": W("servant", -2.6, "carry"), "builder_b": W("middle", -3.4, "point")},
                 "extras": [P("tower", 0.6, 0.0, 3.0, 1.0, name="tower"), P("bricks", -1.7, 0.0, -0.2, 1.0, name="bricks")]}],
     (0.0, 4.6, 12.0), [{"do": "grow", "who": "tower.levels", "at": 0.3, "over": 0.6, "stagger": 0.45},
                        {"do": "scatter", "who": ["builder", "builder_b"], "reach": 2.4, "arc": 0.0, "at": 4.0, "over": 1.6}],
     6.0, bed="desert", mood="tension", note="The tiers rise one by one, then the builders are scattered.")

# ============================================================================== patriarchs
_add("abraham_stars", "patriarchs", "Count the stars: the promise to Abraham", "Genesis 15:1-6",
     ["desert", {"time": "night", "camp": True, "cast": {"abraham": W("prophet", -1.2, "stand")}}], (-0.6, 4.6, 12.0, 1.12),
     [{"do": "light", "key": "stars", "from": 0.15, "to": 1.0, "at": 0.6, "over": 3.0},
      {"do": "gesture", "who": "abraham", "head": -0.35, "arm": 2.2, "at": 0.8, "over": 1.8}], 6.0, bed="night", mood="wonder",
     sfx=[("shimmer", 1.4)])
_add("three_visitors", "patriarchs", "Three visitors at the tent of Abraham", "Genesis 18:1-15",
     ["desert", {"time": "day", "camp": True, "cast": {"abraham": W("prophet", -2.2, "bow"), "guest": W("shadow", 0.2, "stand", -1),
                                                      "guest_b": W("shadow", 0.9, "teach", -1), "guest_c": W("shadow", 1.6, "stand", -1)}}],
     (-0.3, 3.5, 9.5), [{"do": "walk", "who": ["guest", "guest_b", "guest_c"], "by": -0.9, "at": 0.2, "over": 2.4, "stagger": 0.2},
                        {"do": "gesture", "who": "guest_b", "arm": 1.6, "at": 3.0, "over": 1.2}], 5.0, bed="desert", mood="mystery")
P, W = _stage("mountain")
_add("isaac_ram", "patriarchs", "The Lord will provide: the ram in the thicket", "Genesis 22:1-14",
     ["mountain", {"time": "dawn", "summit": "altar", "cast": {"abraham": W("prophet", 0.3, "praise"), "isaac": W("child", 1.2, "kneel")},
                   "extras": [P("bush", -1.5, 0.0, 0.2, 1.0, name="thicket"), P("ram", -1.4, 0.0, 0.1, 0.9, name="ram"),
                              P("angel", -0.4, 3.0, 2.0, 0.9, name="angel")]}], (0.4, 4.0, 9.5),
     [{"do": "appear", "who": "angel", "at": 0.6, "over": 0.9}, {"do": "gesture", "who": "abraham", "arm": 0.4, "back": 0.2, "at": 1.4, "over": 1.2},
      {"do": "appear", "who": "ram", "at": 2.6, "over": 0.7}, {"do": "sway", "who": "thicket", "amount": 0.06, "at": 2.4, "over": 2.0}],
     5.5, bed="wind", mood="wonder", sfx=[("shimmer", 0.6)])
P, W = _stage("heaven")
_add("jacobs_ladder", "patriarchs", "Jacob's dream: the stairway to heaven", "Genesis 28:10-17",
     ["heaven", {"stairway": True, "cast": {"jacob": W("dreamer", -2.6, "lie")},
                 "extras": [P("angel", -0.9, 1.9, 2.0, 0.5, name="angel a"), P("angel", 0.4, 4.0, 2.6, 0.45, name="angel b"),
                            P("stones", -3.1, 0.0, 0.1, 0.8, name="pillow", count=2)]}], (-0.6, 4.8, 13.0, 1.1),
     [{"do": "rise", "who": "angel a", "height": 2.6, "fade": False, "at": 0.4, "over": 4.4},
      {"do": "move", "who": "angel b", "by": [-0.6, -1.9], "at": 0.4, "over": 4.4}], 6.0, bed="heaven", mood="glory",
     sfx=[("choir", 0.6)])
P, W = _stage("desert")
_add("joseph_dream_sheaves", "patriarchs", "Joseph's dream: the sheaves bow down", "Genesis 37:5-8",
     ["field", {"time": "dawn", "crop": "meadow", "extras": [P("sheaf", 0.0, 0.0, 0.2, 1.5, name="tall sheaf")] + [
         _stage("field")[0]("sheaf", x, 0.0, 0.0, 1.0, name=f"brother sheaf {i}") for i, x in enumerate((-2.4, -1.7, -1.0, 1.0, 1.7, 2.4))]}],
     (0.0, 3.4, 8.5), [{"do": "turn", "who": ["brother sheaf 0", "brother sheaf 1", "brother sheaf 2"], "angle": 0.7, "at": 1.0, "over": 1.6, "stagger": 0.2},
                       {"do": "turn", "who": ["brother sheaf 3", "brother sheaf 4", "brother sheaf 5"], "angle": -0.7, "at": 1.0, "over": 1.6, "stagger": 0.2}],
     5.0, bed="wind", mood="mystery")
_add("joseph_pit", "patriarchs", "Joseph thrown into the pit", "Genesis 37:18-28",
     ["desert", {"time": "dusk", "cast": {"joseph": W("dreamer", 0.0, "cower", 1, 0.15, 0.12), "brother": W("middle", -1.9, "point"),
                                         "brother_b": W("fourth", 2.0, "stand", -1)},
                 "extras": [P("pit", 0.0, -0.12, 0.0, 1.5, name="pit")]}], (0.0, 3.3, 8.5),
     [{"do": "move", "who": "joseph", "by": [0.0, -1.5], "at": 0.8, "over": 1.6}, {"do": "vanish", "who": "joseph", "at": 1.8, "over": 0.7}],
     5.0, bed="desert", mood="sorrow", sfx=[("drop", 2.2)])
_add("joseph_storehouses", "patriarchs", "Joseph fills the storehouses of Egypt", "Genesis 41:46-57",
     ["desert", {"time": "day", "cast": {"joseph": W("king", -2.6, "point")},
                 "extras": [P("pyramids", 3.5, 0.3, 12.0, 2.0, name="pyramids")] + _row(P, "sack", 8, -1.2, 0.62, 0.0, 0.2, 1.0, name="sack", rows=2, dz=0.5)}],
     (0.2, 3.5, 9.5), [{"do": "appear", "who": "sack", "at": 0.5, "over": 0.4, "stagger": 0.35}], 5.0, bed="desert", mood="journey")
P, W = _stage("room")
_add("joseph_forgives", "patriarchs", "Joseph forgives his brothers", "Genesis 45:1-15",
     ["palace", {"decree": False, "throne": True, "cast": {"joseph": _stage("palace")[1]("king", 1.4, "reach", -1),
                                                           "brother": _stage("palace")[1]("middle", -1.4, "kneel"),
                                                           "brother_b": _stage("palace")[1]("fourth", -2.5, "bow")}}],
     (0.0, 2.9, 9.0), [{"do": "walk", "who": "joseph", "by": -1.5, "at": 0.8, "over": 2.4},
                       {"do": "gesture", "who": "brother", "head": -0.2, "arm": 1.6, "at": 2.6, "over": 1.2}], 5.5, bed="room", mood="peace")

# ============================================================================== exodus
P, W = _stage("river")
_add("moses_basket", "exodus", "The baby in the basket among the reeds", "Exodus 2:1-10",
     ["river", {"time": "dawn", "extras": [P("moses_basket", -0.4, 0.5, -1.2, 1.3, name="basket"), P("reeds", -2.4, 0.2, -2.0, 1.4, name="reeds a"),
                                           P("reeds", 1.9, 0.2, -2.2, 1.2, name="reeds b", flip=-1)],
                "cast": {"miriam": _stage("river_bank")[1]("child", 2.2, "stand", -1)}}], (-0.2, 3.1, 8.5),
     [{"do": "bob", "who": "basket", "amount": 0.07, "period": 2.6}, {"do": "move", "who": "basket", "by": [1.0, 0.0], "at": 0.0, "over": 5.0},
      {"do": "sway", "who": "reeds", "amount": 0.05}], 5.0, bed="river", mood="peace")
P, W = _stage("mountain")
_add("burning_bush", "exodus", "The bush that burns and is not consumed", "Exodus 3:1-6",
     ["mountain", {"time": "dusk", "summit": "bush", "cast": {"moses": W("moses", -0.6, "stand"), "moses_down": W("moses", -0.6, "pray")},
                   "extras": [P("sheep", -2.2, 0.0, 0.2, 0.8, name="sheep a"), P("sheep", -2.9, 0.0, 0.0, 0.8, name="sheep b", lying=True)]}],
     (1.0, 3.9, 8.5), [{"do": "light", "key": "fire", "from": 0.15, "to": 1.0, "at": 0.4, "over": 1.8},
                       {"do": "gesture", "who": "moses", "arm": 2.3, "head": 0.3, "at": 1.6, "over": 1.2},
                       {"do": "swap", "from": "moses", "to": "moses_down", "at": 3.2, "over": 0.8}], 5.5, bed="fire", mood="wonder",
     sfx=[("swell", 0.3)], note="Moses hides his face, then kneels: the cast holds a second, kneeling Moses for the swap.")
P, W = _stage("palace")
_add("staff_to_serpent", "exodus", "The staff becomes a serpent before Pharaoh", "Exodus 7:8-13",
     ["palace", {"decree": False, "throne": True, "cast": {"moses": W("moses", -2.4, "point"), "pharaoh": W("king", 3.0, "stand", -1)},
                 "extras": [P("staff", -0.6, 0.0, -0.3, 1.0, name="staff", angle=1.35), P("serpent", -0.4, 0.0, -0.3, 1.0, name="serpent")]}],
     (0.0, 2.6, 8.5), [{"do": "swap", "from": "staff", "to": "serpent", "at": 1.6, "over": 0.9},
                       {"do": "sway", "who": "serpent", "amount": 0.07, "period": 1.4, "at": 2.6}], 5.0, state={},
     bed="room", mood="tension", sfx=[("shimmer", 1.6)])
P, W = _stage("river")
_add("nile_to_blood", "exodus", "The first plague: the river turns to blood", "Exodus 7:14-24",
     ["river", {"time": "day", "cast": {"moses": _stage("river_bank")[1]("moses", -2.0, "point")},
                "extras": [P("pyramids", 4.2, 1.4, 14.0, 2.6, name="pyramids")]}], (0.0, 3.3, 10.0),
     [{"do": "gesture", "who": "moses", "arm": 1.7, "at": 0.3, "over": 0.9},
      {"do": "tint", "who": "water", "to": [1.0, 0.16, 0.14], "at": 1.2, "over": 2.4, "stagger": 0.25}], 5.0, bed="river",
     mood="tension", sfx=[("rumble", 1.2)])
P, W = _stage("desert")
_add("plague_frogs", "exodus", "The plague of frogs", "Exodus 8:1-15",
     ["desert", {"time": "day", "extras": [P("house", 2.6, 0.2, 2.6, 0.9, name="house")] + _row(P, "frog", 14, -2.4, 0.7, 0.0, -0.3, 0.8, name="frog", rows=2, dz=0.3)}],
     (0.0, 3.1, 7.5), [{"do": "fall", "who": "frog", "height": 1.2, "at": 0.3, "over": 0.45, "stagger": 0.2}], 5.0, bed="desert", mood="tension")
_add("plague_locusts", "exodus", "The plague of locusts darkens the land", "Exodus 10:1-20",
     ["field", {"time": "day", "crop": "wheat", "extras": [_stage("field")[0]("swarm", -1.0, 3.4, 1.0, 2.2, name="swarm a", count=160),
                                                          _stage("field")[0]("swarm", 1.6, 4.2, 2.0, 2.4, name="swarm b", count=160, seed=4)]}],
     (0.0, 4.0, 10.0), [{"do": "gather", "who": "swarm", "from": [-10.0, 2.0], "at": 0.2, "over": 3.0, "stagger": 0.5},
                        {"do": "shake", "who": "swarm", "amount": 0.1, "at": 3.2, "over": 3.0},
                        {"do": "light", "key": "exposure", "from": 0.0, "to": -1.4, "at": 1.0, "over": 3.0}], 6.0, bed="wind", mood="tension")
_add("plague_darkness", "exodus", "Darkness that can be felt", "Exodus 10:21-29",
     ["desert", {"time": "day", "extras": [P("pyramids", 2.0, 0.4, 10.0, 2.2, name="pyramids"), P("house", -2.2, 0.0, 1.5, 0.9, name="goshen", lit=True)]}],
     (0.0, 3.8, 10.0), [{"do": "light", "key": "exposure", "from": 0.0, "to": -4.5, "at": 0.5, "over": 3.2}], 5.5, bed="wind",
     mood="tension", sfx=[("rumble", 0.6)], note="The lit window of the house in Goshen stays bright while everything else goes dark.")
P, W = _stage("street")
_add("passover_blood", "exodus", "The blood on the doorposts: the first Passover", "Exodus 12:1-13",
     ["street", {"cast": {"father": W("middle", -1.5, "reach")},
                 "extras": [P("passover_door", 0.6, 0.0, 0.6, 1.0, name="door"), P("sheep", -2.8, 0.0, -0.3, 0.7, name="lamb", lamb=True),
                            P("basin", -0.9, 0.0, -0.4, 0.7, name="basin")]}], (0.2, 3.9, 8.0),
     [{"do": "gesture", "who": "father", "arm": 2.2, "at": 0.4, "over": 1.0}, {"do": "grow", "who": "door.blood", "at": 1.2, "over": 2.0}],
     5.5, bed="night", mood="prayer", note="A night street: the father marks the lintel and the posts.")
_add("passover_passes_over", "exodus", "The destroyer passes over the marked house", "Exodus 12:21-30",
     ["street", {"cast": {}, "extras": [P("passover_door", 0.4, 0.0, 0.6, 1.0, name="door"),
                                        P("presence", -6.0, 6.0, -0.5, 1.0, name="shadow light", length=7.0, width=2.0, power=0.5)]}],
     (0.2, 4.0, 8.5), [{"do": "move", "who": "shadow light", "by": [12.0, 0.0], "at": 0.3, "over": 4.6},
                       {"do": "light", "key": "exposure", "from": -0.4, "to": -1.6, "at": 0.3, "over": 2.0}], 5.5, bed="wind",
     mood="mystery", sfx=[("whoosh", 1.6)])
_add("passover_meal", "exodus", "The Passover meal, eaten in haste", "Exodus 12:8-11",
     ["upper_room", {"window": "night", "served": True,
                     "cast": {"father": _stage("upper_room")[1]("middle", -0.9, "sit"), "mother": _stage("upper_room")[1]("woman", 0.2, "sit"),
                              "child": _stage("upper_room")[1]("child", 1.2, "sit", -1)},
                     "extras": [_stage("upper_room")[0]("staff", 3.2, -0.3, 0.3, 1.0, name="staff")]}], (0.2, 3.3, 8.0),
     [{"do": "gesture", "who": "father", "arm": 1.5, "at": 0.8, "over": 1.2}], 5.0, bed="room", mood="prayer")
P, W = _stage("sea")
_add("red_sea_parts", "exodus", "The sea opens: a road through the waters", "Exodus 14:21-22",
     ["sea", {"time": "dawn", "boat": False, "parted_at": 0.0, "shore": True, "cast": {"moses": W("moses", -0.4, "praise")}}],
     (0.0, 4.2, 13.0), [{"do": "part", "at": 0.6, "over": 2.8, "gap": 5.0}, {"do": "waves", "from": 0.6, "to": 0.2, "at": 0.0, "over": 3.0},
                        {"do": "quake", "at": 0.6, "over": 2.2, "amount": 0.03}], 6.0, bed="sea", mood="glory",
     sfx=[("rumble", 0.6), ("swell", 0.8)], tall=(0.0, 5.2, 15.0))
_add("red_sea_crossing", "exodus", "Israel walks through on dry ground", "Exodus 14:22",
     ["sea", {"time": "dawn", "boat": False, "parted_at": 0.0, "shore": True,
              "cast": {"moses": W("moses", 0.3, "walk", 1, 0.3, 0.1), "walker": W("woman", -0.5, "walk", 1, 0.2, 0.05),
                       "walker_b": W("middle", -1.2, "walk"), "walker_c": W("child", -1.8, "walk", 1, 0.1, 0.0)}}],
     (0.0, 4.2, 13.0), [{"do": "part", "at": -3.0, "over": 1.0, "gap": 5.0},
                        {"do": "walk", "who": ["moses", "walker", "walker_b", "walker_c"], "by": 1.3, "at": 0.0, "over": 6.0, "stagger": 0.1}],
     6.0, bed="sea", mood="journey", tall=(0.0, 5.2, 15.0), note="The sea is already open when the shot starts.")
_add("red_sea_closes", "exodus", "The waters return", "Exodus 14:26-31",
     ["sea", {"time": "day", "boat": False, "parted_at": 0.0, "shore": True, "cast": {"moses": W("moses", -0.4, "praise")}}],
     (0.0, 4.2, 13.0), [{"do": "part", "close": True, "at": 0.8, "over": 2.2, "gap": 5.0},
                        {"do": "waves", "from": 0.3, "to": 1.0, "at": 0.6, "over": 2.0}, {"do": "quake", "at": 0.8, "over": 2.0, "amount": 0.04}],
     5.5, bed="sea", mood="glory", sfx=[("rumble", 0.8), ("splash", 2.6)], tall=(0.0, 5.2, 15.0))
P, W = _stage("desert")
_add("pillar_of_fire", "exodus", "The pillar of fire leads by night", "Exodus 13:21-22",
     ["desert", {"time": "night", "camp": True, "extras": [P("pillar_of_fire", 1.4, 0.6, 5.0, 1.2, name="pillar")]}], (0.4, 4.6, 12.0, 1.08),
     [{"do": "glow", "who": "pillar", "from": 0.3, "to": 1.0, "at": 0.2, "over": 2.0}, {"do": "sway", "who": "pillar", "amount": 0.025, "period": 3.4}],
     5.5, bed="fire", mood="wonder")
_add("pillar_of_cloud", "exodus", "The pillar of cloud leads by day", "Exodus 13:21",
     ["desert", {"time": "day", "cast": {"moses": W("moses", -2.2, "walk"), "walker": W("woman", -3.0, "walk"), "walker_b": W("elder", -3.8, "walk")},
                 "extras": [P("pillar_of_cloud", 1.2, 0.5, 5.0, 1.2, name="pillar")]}], (0.0, 4.4, 12.0),
     [{"do": "walk", "who": ["moses", "walker", "walker_b"], "by": 1.6, "at": 0.0, "over": 6.0, "stagger": 0.1},
      {"do": "move", "who": "pillar", "by": [1.2, 0.0], "at": 0.0, "over": 6.0}], 6.0, bed="desert", mood="journey")
_add("manna_falls", "exodus", "Bread from heaven: the manna", "Exodus 16:13-18",
     ["desert", {"time": "dawn", "camp": True, "cast": {"gatherer": W("woman", -2.4, "bow")},
                 "extras": [P("scatter", -2.0 + 2.0 * i, 0.0, 0.2 + 0.1 * i, 1.6, name=f"manna {i}", role="white_robe", count=50, seed=i + 1) for i in range(3)]}],
     (0.0, 3.5, 11.0), [{"do": "fall", "who": "manna", "height": 9.0, "at": 0.3, "over": 1.6, "stagger": 0.5}], 5.5, bed="day",
     mood="wonder", sfx=[("shimmer", 0.5)])
_add("quail_come", "exodus", "Quail cover the camp in the evening", "Exodus 16:11-13",
     ["desert", {"time": "dusk", "camp": True, "extras": _row(P, "quail", 9, -2.8, 0.7, 0.0, -0.2, 1.2, name="quail", rows=1)}], (0.0, 3.3, 9.0),
     [{"do": "gather", "who": "quail", "from": [-8.0, 4.0], "arc": 1.0, "at": 0.2, "over": 1.4, "stagger": 0.3}], 5.0, bed="wind", mood="wonder",
     sfx=[("whoosh", 0.4)])
_add("water_from_rock", "exodus", "Water from the rock", "Exodus 17:1-7",
     ["desert", {"time": "day", "cast": {"moses": W("moses", -1.5, "point")},
                 "extras": [P("cave", 1.9, 0.0, 0.8, 0.55, name="rock", roles=("desert_rock", "stone_dark", "desert_rock")),
                            P("stream", 1.38, 0.72, 0.5, 1.0, name="water", length=1.15, width=0.2),
                            P("staff", -0.8, 0.0, -0.1, 1.0, name="staff", angle=-0.5)]}], (0.4, 3.4, 8.0),
     [{"do": "turn", "who": "staff", "angle": -0.5, "at": 0.5, "over": 0.5}, {"do": "grow", "who": "water", "at": 1.1, "over": 1.2},
      {"do": "quake", "at": 0.9, "over": 0.5, "amount": 0.03}], 5.0, bed="desert", mood="wonder", sfx=[("drop", 0.95), ("splash", 1.3)])
P, W = _stage("mountain")
_add("sinai_thunder", "exodus", "Sinai: thunder, fire and the voice", "Exodus 19:16-20",
     ["mountain", {"time": "storm", "glory_at": [0.5, 9.0], "cast": {"moses": W("moses", 0.6, "praise")}}], (0.2, 5.0, 14.0, 1.06),
     [{"do": "flash", "times": [0.9, 2.3, 3.9]}, {"do": "light", "key": "glory", "from": 0.0, "to": 0.7, "at": 0.5, "over": 3.0},
      {"do": "quake", "at": 0.8, "over": 3.4, "amount": 0.035}], 6.0, bed="storm", mood="glory",
     sfx=[("thunder", 0.9), ("thunder", 2.3), ("thunder", 3.9), ("shofar", 1.4)])
_add("ten_commandments", "exodus", "The tablets of the law", "Exodus 20:1-17; 31:18",
     ["mountain", {"time": "dawn", "summit": "tablets", "glory_at": [1.9, 8.6], "cast": {"moses": W("moses", 0.4, "kneel")}}],
     (1.3, 3.9, 8.0), [{"do": "light", "key": "glory", "from": 0.1, "to": 0.8, "at": 0.3, "over": 2.6},
                       {"do": "glow", "who": "tablets", "from": 0.2, "to": 1.0, "at": 0.8, "over": 2.4}], 5.5, bed="wind", mood="glory",
     sfx=[("swell", 0.3)])
P, W = _stage("desert")
_add("golden_calf", "exodus", "The golden calf", "Exodus 32:1-20",
     ["desert", {"time": "dusk", "camp": True, "cast": {"dancer": W("youth", -1.6, "praise"), "dancer_b": W("woman_b", 1.4, "praise", -1)},
                 "extras": [P("golden_calf", -0.1, 0.5, 0.3, 1.0, name="calf"), P("altar", -0.1, 0.0, 0.35, 0.8, name="plinth", fire=False)]}],
     (0.0, 3.4, 8.5), [{"do": "sway", "who": ["dancer", "dancer_b"], "amount": 0.09, "period": 1.2},
                       {"do": "collapse", "who": "calf", "drop": 1.4, "tip": 1.4, "at": 3.4, "over": 0.9},
                       {"do": "quake", "at": 3.4, "over": 0.6, "amount": 0.04}], 5.5, bed="fire", mood="tension", sfx=[("drum", 0.2), ("drop", 3.8)])
_add("tabernacle_glory", "exodus", "The glory fills the tabernacle", "Exodus 40:34-38",
     ["desert", {"time": "dusk", "extras": [P("tabernacle", 0.0, 0.1, 2.0, 1.2, name="tabernacle"),
                                           P("pillar_of_cloud", 0.0, 1.6, 2.4, 1.4, name="cloud"),
                                           P("presence", 0.0, 6.0, 2.2, 1.0, name="glory light", length=7.0, width=1.6, power=0.6)]}],
     (0.0, 4.2, 11.0), [{"do": "gather", "who": "cloud", "from": [0.0, 5.0], "at": 0.3, "over": 2.4},
                        {"do": "glow", "who": "glory light", "from": 0.0, "to": 1.0, "at": 1.6, "over": 2.2}], 5.5, bed="wind", mood="glory",
     sfx=[("swell", 1.4)])
_add("bronze_serpent", "exodus", "Look and live: the bronze serpent", "Numbers 21:4-9",
     ["desert", {"time": "day", "cast": {"moses": W("moses", -1.4, "point"), "bitten": W("woman", 1.5, "lie", -1), "bitten_up": W("woman", 1.5, "kneel", -1)},
                 "extras": [P("bronze_serpent", 0.0, 0.0, 0.2, 1.1, name="serpent")]}], (0.1, 3.5, 8.0),
     [{"do": "grow", "who": "serpent", "at": 0.3, "over": 1.2}, {"do": "swap", "from": "bitten", "to": "bitten_up", "at": 2.6, "over": 0.9}],
     5.0, bed="desert", mood="wonder", sfx=[("shimmer", 2.6)])
_add("spies_grapes", "exodus", "The spies carry the fruit of the land", "Numbers 13:21-27",
     ["field", {"time": "day", "crop": "vine", "cast": {"spy": _stage("field")[1]("youth", -1.5, "carry"), "spy_b": _stage("field")[1]("middle", 0.9, "carry")},
                "extras": [_stage("field")[0]("grapes", -0.3, -0.08, -0.1, 1.15, name="cluster", pole=True)]}], (0.0, 3.4, 8.5),
     [{"do": "walk", "who": ["spy", "spy_b"], "by": 1.4, "at": 0.0, "over": 5.0}, {"do": "move", "who": "cluster", "by": [1.4, 0.0], "at": 0.0, "over": 5.0}],
     5.0, bed="day", mood="journey")

# ============================================================================== judges
P, W = _stage("river")
_add("jordan_stops", "judges", "The Jordan stands still before the ark", "Joshua 3:14-17",
     ["sea", {"time": "day", "boat": False, "parted_at": 0.0, "shore": True,
              "extras": [_stage("sea")[0]("ark_of_covenant", -0.5, 0.0, 0.0, 0.9, name="covenant")],
              "cast": {"priest": _stage("sea")[1]("priest", -1.5, "carry"), "priest_b": _stage("sea")[1]("priest", 0.5, "carry", -1)}}],
     (0.0, 4.0, 12.0), [{"do": "part", "at": 0.8, "over": 2.4, "gap": 4.4}, {"do": "waves", "from": 0.3, "to": 0.1, "at": 0.0, "over": 3.0}],
     5.5, bed="river", mood="glory", sfx=[("rumble", 0.8)], tall=(0.0, 5.0, 14.5))
P, W = _stage("jerusalem")
_add("jericho_walls", "judges", "The walls of Jericho fall", "Joshua 6:1-20",
     ["desert", {"time": "day", "cast": {"priest": _stage("desert")[1]("priest", -2.6, "praise"), "priest_b": _stage("desert")[1]("priest", -3.3, "praise")},
                 "extras": [_stage("desert")[0]("city_wall", 1.2, 0.2, 3.0, 0.5, name=f"wall {i}", width=3.4, gate=i == 1) for i in range(1)]
                 + [_stage("desert")[0]("column", -0.2 + 0.7 * i, 0.2, 2.8, 0.42, name=f"stone {i}", height=3.2) for i in range(5)]
                 + [_stage("desert")[0]("shofar", -2.0, 1.2, -0.1, 1.0, name="horn")]}], (0.0, 3.8, 10.0),
     [{"do": "shake", "who": ["stone", "wall"], "amount": 0.04, "at": 0.6, "over": 1.4},
      {"do": "collapse", "who": "stone", "drop": 3.2, "tip": 1.1, "at": 2.0, "over": 1.2, "stagger": 0.16},
      {"do": "collapse", "who": "wall", "drop": 3.0, "tip": 0.3, "at": 2.3, "over": 1.5},
      {"do": "quake", "at": 1.8, "over": 2.0, "amount": 0.06}], 6.0, bed="desert", mood="glory",
     sfx=[("shofar", 0.2), ("rumble", 1.9), ("drop", 3.0)])
P, W = _stage("field")
_add("gideon_fleece", "judges", "Gideon's fleece", "Judges 6:36-40",
     ["field", {"time": "dawn", "crop": "meadow", "cast": {"gideon": W("youth", -1.6, "kneel")},
                "extras": [P("fleece", 0.6, 0.0, -0.1, 1.4, name="fleece", dew=True)]}], (0.0, 3.1, 7.0),
     [{"do": "appear", "who": "fleece.dew", "at": 0.8, "over": 1.6}, {"do": "gesture", "who": "gideon", "arm": 1.5, "at": 2.6, "over": 1.0}],
     5.0, bed="day", mood="wonder", sfx=[("shimmer", 0.8)])
_add("gideon_torches", "judges", "Gideon's three hundred: jars, torches and trumpets", "Judges 7:15-22",
     ["hill", {"time": "night", "cast": {}, "flock": None, "fire": False, "with_town": False,
               "extras": [_stage("hill")[0]("torch", -2.4 + 1.2 * i, 0.5, 0.2 * (i % 2), 1.0, name=f"torch {i}") for i in range(5)]
               + [_stage("hill")[0]("jar", -2.4 + 1.2 * i, 0.3, -0.1 + 0.2 * (i % 2), 0.9, name=f"jar {i}") for i in range(5)]}],
     (0.0, 3.6, 9.5), [{"do": "collapse", "who": "jar", "drop": 1.6, "tip": 1.0, "at": 1.4, "over": 0.5, "stagger": 0.08},
                       {"do": "glow", "who": "torch", "from": 0.0, "to": 1.0, "at": 1.5, "over": 0.4, "stagger": 0.08}], 5.0, bed="night",
     mood="tension", sfx=[("drop", 1.5), ("shofar", 1.8)])
P, W = _stage("temple_court")
_add("samson_pillars", "judges", "Samson brings down the pillars", "Judges 16:23-30",
     ["temple_court", {"time": "day", "cast": {"samson": W("giant", 0.0, "praise", 1, 0.0, 0.0, 0.85)},
                       "extras": [P("column", -0.9, 0.0, 0.1, 0.8, name="pillar 0", height=4.4), P("column", 0.9, 0.0, 0.1, 0.8, name="pillar 1", height=4.4)]}],
     (0.0, 3.8, 9.0), [{"do": "shake", "who": "pillar", "amount": 0.05, "at": 0.8, "over": 1.4},
                       {"do": "collapse", "who": "pillar", "drop": 4.0, "tip": 1.0, "at": 2.2, "over": 1.3, "stagger": 0.1},
                       {"do": "quake", "at": 2.0, "over": 1.8, "amount": 0.06},
                       {"do": "light", "key": "exposure", "from": 0.0, "to": -1.5, "at": 2.8, "over": 1.6}], 5.5, bed="crowd", mood="tension",
     sfx=[("rumble", 2.0), ("drop", 3.2)])
P, W = _stage("field")
_add("ruth_gleans", "judges", "Ruth gleans in the field of Boaz", "Ruth 2:1-12",
     ["field", {"time": "dusk", "crop": "wheat", "cast": {"ruth": W("woman", -0.6, "bow"), "boaz": W("rich_man", 2.2, "teach", -1)},
                "extras": [P("sheaf", -2.2, 0.0, 0.1, 1.0, name="sheaf a"), P("sheaf", 0.9, 0.0, -0.2, 0.9, name="sheaf b")]}],
     (0.2, 3.3, 8.0), [{"do": "sway", "who": "sheaf", "amount": 0.03}, {"do": "gesture", "who": "boaz", "arm": 1.5, "at": 1.4, "over": 1.4}],
     5.0, bed="day", mood="peace")

# ============================================================================== kings
P, W = _stage("room")
_add("samuel_called", "kings", "Speak, Lord: the boy Samuel hears his name", "1 Samuel 3:1-10",
     ["room", {"window": "night", "lamp": 0.6, "cast": {"samuel": W("child", -1.2, "lie", 1, 0.0, 0.35), "samuel_up": W("child", -1.2, "kneel", 1, 0.0, 0.3)},
               "extras": [P("presence", 1.6, 4.6, 0.6, 1.0, name="voice", length=5.0, width=1.2, power=0.5)]}], (0.0, 3.3, 8.0),
     [{"do": "glow", "who": "voice", "from": 0.0, "to": 1.0, "at": 0.6, "over": 1.6},
      {"do": "swap", "from": "samuel", "to": "samuel_up", "at": 2.4, "over": 0.9},
      {"do": "gesture", "who": "samuel_up", "head": -0.3, "at": 3.3, "over": 0.9}], 5.5, bed="room", mood="mystery", sfx=[("swell", 0.6)])
P, W = _stage("field")
_add("david_anointed", "kings", "The youngest son is anointed king", "1 Samuel 16:1-13",
     ["field", {"time": "day", "crop": "meadow", "cast": {"samuel": W("prophet", 0.9, "reach", -1), "david": W("david", -0.2, "kneel")},
                "extras": [P("shofar", 0.25, 1.2, -0.1, 0.9, name="horn", flip=-1), P("stream", -0.05, 1.15, -0.12, 0.8, name="oil", role="ochre", light="gold", length=0.75, width=0.12),
                           P("sheep", -2.4, 0.0, 0.3, 0.9, name="sheep")]}], (0.2, 3.3, 7.5),
     [{"do": "gesture", "who": "samuel", "arm": 2.0, "at": 0.3, "over": 0.9}, {"do": "grow", "who": "oil", "at": 1.3, "over": 1.3},
      {"do": "gesture", "who": "david", "head": 0.3, "at": 1.3, "over": 1.0}], 5.0, bed="day", mood="prayer", sfx=[("shimmer", 1.4)])
P, W = _stage("desert")
_add("david_goliath", "kings", "David and Goliath", "1 Samuel 17:40-50",
     ["desert", {"time": "day", "cast": {"david": W("david", -2.6, "point"), "goliath": W("giant", 2.2, "stand", -1), "goliath_down": W("giant", 2.4, "lie", -1)},
                 "extras": [P("stones", -1.9, 1.2, -0.1, 0.25, name="stone", count=1), P("spear", 1.3, 0.0, 0.1, 0.8, name="spear", angle=0.1),
                            P("shield", 1.5, 0.3, -0.2, 0.7, name="shield")]}], (0.0, 3.6, 9.0),
     [{"do": "gesture", "who": "david", "arm": 2.4, "at": 0.3, "over": 0.6},
      {"do": "fly", "who": "stone", "from": [-1.9, 3.6], "to": [2.2, 5.3], "arc": 0.5, "at": 1.0, "over": 0.7},
      {"do": "vanish", "who": "stone", "at": 1.7, "over": 0.15}, {"do": "swap", "from": "goliath", "to": "goliath_down", "at": 1.8, "over": 0.8},
      {"do": "collapse", "who": ["spear", "shield"], "drop": 0.5, "tip": 1.3, "at": 1.9, "over": 0.8},
      {"do": "quake", "at": 2.3, "over": 0.6, "amount": 0.05}], 5.0, bed="desert", mood="tension", sfx=[("whoosh", 1.0), ("drop", 2.4)])
P, W = _stage("hill")
_add("david_harp", "kings", "The shepherd sings: David and his harp", "1 Samuel 16:23; Psalm 23",
     ["hill", {"time": "dusk", "cast": {"david": W("david", -0.4, "sit")}, "flock": "rest", "fire": True, "with_town": False,
               "extras": [P("harp", 0.5, 0.05, -0.2, 0.9, name="harp")]}], (0.2, 3.3, 8.0),
     [{"do": "gesture", "who": "david", "arm": 1.4, "at": 0.5, "over": 1.0}, {"do": "sway", "who": "harp", "amount": 0.02, "period": 1.8}],
     5.0, state={"fire": 1.0}, bed="night", mood="peace", sfx=[("harp_gliss", 0.8)])
P, W = _stage("temple_court")
_add("solomon_temple", "kings", "The glory fills Solomon's temple", "1 Kings 8:1-11",
     ["temple_court", {"time": "day", "altar": True, "cast": {"solomon": W("king", -1.0, "praise")},
                       "extras": [P("pillar_of_cloud", 0.6, 2.6, 2.0, 1.2, name="cloud"),
                                  P("presence", 0.4, 6.4, 1.8, 1.0, name="glory light", length=7.4, width=1.8, power=0.6)]}], (0.0, 4.2, 11.0),
     [{"do": "gather", "who": "cloud", "from": [0.0, 5.5], "at": 0.3, "over": 2.6}, {"do": "glow", "who": "glory light", "from": 0.0, "to": 1.0, "at": 1.4, "over": 2.4}],
     5.5, bed="crowd", mood="glory", sfx=[("swell", 1.2), ("choir", 2.0)])
P, W = _stage("palace")
_add("solomon_wisdom", "kings", "Solomon's judgment: two mothers and one child", "1 Kings 3:16-28",
     ["palace", {"decree": False, "throne": True, "cast": {"solomon": W("king", 2.6, "teach", -1), "mother": W("woman", -1.6, "kneel"),
                                                          "other": W("woman_b", -2.8, "stand")},
                 "extras": [P("infant", -0.3, 0.3, -0.3, 0.8, name="child"), P("sword", 0.9, 0.2, -0.2, 0.8, name="sword", angle=0.4)]}],
     (0.0, 2.7, 8.5), [{"do": "gesture", "who": "mother", "arm": 2.0, "head": -0.3, "at": 1.0, "over": 1.0},
                       {"do": "turn", "who": "sword", "angle": 1.0, "at": 2.4, "over": 1.0}], 5.0, bed="room", mood="tension")

# ============================================================================== prophets
P, W = _stage("river")
_add("elijah_ravens", "prophets", "Ravens feed Elijah at the brook", "1 Kings 17:1-6",
     ["river", {"time": "dawn", "cast": {"elijah": _stage("river_bank")[1]("prophet", -1.6, "sit")},
                "extras": [P("raven", 2.0, 3.0, -3.0, 0.5, name="raven a", bread=True, flip=-1), P("raven", 3.0, 3.6, -2.6, 0.45, name="raven b", bread=True, flip=-1)]}],
     (-0.4, 2.9, 8.5), [{"do": "fly", "who": ["raven a", "raven b"], "from": [5.5, 7.4], "to": [-0.7, 3.0], "arc": 0.6, "at": 0.3, "over": 2.6, "stagger": 0.8}],
     5.0, bed="river", mood="peace", sfx=[("whoosh", 0.5)])
P, W = _stage("room")
_add("widow_oil", "prophets", "The jar of oil that did not run dry", "1 Kings 17:8-16; 2 Kings 4:1-7",
     ["room", {"bed": False, "cast": {"widow": W("widow", -2.7, "carry")},
               "extras": _row(P, "jar", 8, -1.5, 0.75, 0.0, 0.3, 0.55, name="jar", rows=2, dz=0.75, content="oil")}], (0.2, 3.2, 8.0),
     [{"do": "appear", "who": "jar", "at": 0.5, "over": 0.4, "stagger": 0.4}], 5.5, bed="room", mood="wonder", sfx=[("shimmer", 0.5)])
P, W = _stage("mountain")
_add("carmel_fire", "prophets", "Fire from heaven on Mount Carmel", "1 Kings 18:30-39",
     ["mountain", {"time": "dusk", "summit": "altar", "cast": {"elijah": W("prophet", 0.4, "praise")},
                   "extras": [P("pillar_of_fire", 2.5, 0.2, 0.6, 1.3, name="fire")]}], (1.4, 4.3, 10.0),
     [{"do": "fall", "who": "fire", "height": 9.0, "at": 1.5, "over": 0.5}, {"do": "light", "key": "fire", "from": 0.0, "to": 1.0, "at": 1.9, "over": 0.4},
      {"do": "quake", "at": 1.9, "over": 0.7, "amount": 0.05}], 5.5,
     bed="wind", mood="glory", sfx=[("thunder", 1.7), ("crackle", 2.1)])
P, W = _stage("den")
_add("still_small_voice", "prophets", "Not in the wind, not in the fire: a still small voice", "1 Kings 19:9-13",
     ["den", {"lions": 0, "cast": {"elijah": W("prophet", -0.8, "cower"), "elijah_up": W("prophet", -0.8, "stand")},
              "extras": [P("presence", 2.0, 5.2, 0.4, 1.0, name="voice", length=5.4, width=0.9, power=0.4)]}], (0.2, 3.4, 8.5),
     [{"do": "quake", "at": 0.3, "over": 1.2, "amount": 0.05}, {"do": "glow", "who": "voice", "from": 0.0, "to": 1.0, "at": 2.2, "over": 1.6},
      {"do": "swap", "from": "elijah", "to": "elijah_up", "at": 3.2, "over": 0.9}], 6.0, bed="wind", mood="mystery", sfx=[("rumble", 0.3)])
P, W = _stage("desert")
_add("elijah_chariot", "prophets", "Elijah taken up in a whirlwind", "2 Kings 2:1-12",
     ["desert", {"time": "dusk", "cast": {"elisha": W("prophet", -2.4, "praise")},
                 "extras": [P("chariot_of_fire", 0.8, 0.5, 0.6, 1.0, name="chariot"), P("whirlwind", 0.8, 0.0, 1.2, 1.0, name="whirlwind"),
                            P("linen", 0.2, 3.2, -0.2, 0.7, name="mantle")]}], (0.0, 4.4, 11.5, 1.05),
     [{"do": "spin", "who": "whirlwind.rings", "speed": 0.2, "counter": True},
      {"do": "rise", "who": ["chariot", "whirlwind"], "height": 7.0, "at": 0.8, "over": 3.4},
      {"do": "fall", "who": "mantle", "height": 5.0, "at": 2.8, "over": 1.8}], 6.0, bed="wind", mood="glory", sfx=[("whoosh", 0.8), ("swell", 1.0)])
P, W = _stage("river")
_add("naaman_washes", "prophets", "Naaman washes seven times and is made clean", "2 Kings 5:1-14",
     ["river", {"time": "day", "cast": {"naaman": W("soldier", 0.0, "stand", 1, 0.0, 0.2), "servant": _stage("river_bank")[1]("servant", -2.2, "stand")}}],
     (0.0, 3.1, 8.5), [{"do": "move", "who": "naaman", "by": [0.0, -1.4], "at": 0.4, "over": 1.0},
                       {"do": "move", "who": "naaman", "by": [0.0, 1.4], "at": 1.8, "over": 1.2},
                       {"do": "tint", "who": "naaman", "from": [0.7, 0.7, 0.68], "to": [1.0, 1.0, 1.0], "at": 1.9, "over": 0.6}],
     5.0, bed="river", mood="wonder", sfx=[("splash", 0.8), ("shimmer", 2.2)],
     note="He goes under grey and comes up clean. For the seven dips, repeat the two 'move' actions.")
P, W = _stage("sea")
_add("jonah_storm", "prophets", "Jonah's ship in the storm", "Jonah 1:4-15",
     ["sea", {"time": "storm", "boat": True, "shore": False}], (0.4, 4.3, 12.0),
     [{"do": "waves", "from": 0.6, "to": 1.0, "at": 0.0, "over": 3.0}, {"do": "flash", "times": [1.0, 2.8, 4.2]}], 5.5, bed="storm",
     mood="tension", sfx=[("thunder", 1.0), ("thunder", 2.8), ("thunder", 4.2)], overlay="rain")
_add("jonah_fish", "prophets", "The great fish", "Jonah 1:17 - 2:10",
     ["sea", {"time": "dusk", "boat": False, "shore": False, "extras": [["great_fish", {"x": 0.2, "z": 2.9, "depth": 6.0, "scale": 1.3, "name": "fish"}]]}],
     (0.2, 3.8, 11.0), [{"do": "waves", "from": 0.5, "to": 0.3, "at": 0.0, "over": 5.0},
                        {"do": "gather", "who": "fish", "from": [-9.0, -1.0], "arc": 0.9, "at": 0.3, "over": 4.2}], 5.5, bed="sea", mood="mystery",
     sfx=[("splash", 2.6)])
P, W = _stage("desert")
_add("jonah_vine", "prophets", "The vine that grew and withered", "Jonah 4:5-11",
     ["desert", {"time": "day", "cast": {"jonah": W("prophet", -0.4, "sit")},
                 "extras": [P("vine", 0.5, 0.0, 0.3, 1.6, name="vine"), P("city_wall", 4.5, 0.6, 14.0, 0.5, name="nineveh", width=8.0)]}],
     (0.0, 3.5, 8.5), [{"do": "grow", "who": "vine", "at": 0.3, "over": 1.6},
                       {"do": "tint", "who": "vine", "to": [0.75, 0.5, 0.25], "at": 2.8, "over": 1.0},
                       {"do": "collapse", "who": "vine", "drop": 0.7, "tip": 0.6, "at": 3.4, "over": 1.2}], 5.5, bed="desert", mood="sorrow")
P, W = _stage("room")
_add("writing_on_wall", "prophets", "The writing on the wall", "Daniel 5:1-9",
     ["palace", {"decree": False, "throne": False, "cast": {"king": _stage("palace")[1]("king", -1.7, "cower")},
                 "extras": [_stage("palace")[0]("writing", 0.9, 2.4, 2.0, 1.2, name="writing"), _stage("palace")[0]("hand", 2.9, 3.1, 1.6, 1.1, name="hand", glow=1.0, angle=1.2)]}],
     (0.4, 3.4, 9.0), [{"do": "appear", "who": "hand", "at": 0.3, "over": 0.6}, {"do": "appear", "who": "writing.marks", "at": 0.9, "over": 0.25, "stagger": 0.12},
                       {"do": "move", "who": "hand", "by": [-2.6, -0.5], "at": 0.9, "over": 2.6}, {"do": "vanish", "who": "hand", "at": 3.8, "over": 0.6}],
     5.5, bed="room", mood="mystery", sfx=[("swell", 0.3)])
P, W = _stage("temple_court")
_add("fiery_furnace", "prophets", "Four men walking in the fire", "Daniel 3:19-27",
     ["temple_court", {"time": "night", "extras": [P("furnace", 0.0, 0.0, 0.3, 1.15, name="furnace")],
                       "cast": {"shadrach": W("youth", -0.7, "praise", 1, 0.1, 0.25, 0.5), "meshach": W("middle", -0.2, "praise", 1, 0.1, 0.25, 0.5),
                                "abednego": W("fourth", 0.3, "praise", -1, 0.1, 0.25, 0.5), "fourth_man": W("shadow", 0.75, "teach", -1, 0.1, 0.25, 0.52, silhouette="white_gold"),
                                "king": W("king", -3.2, "point")}}], (0.0, 3.4, 8.5),
     [{"do": "appear", "who": "fourth_man", "at": 1.6, "over": 0.9}, {"do": "sway", "who": ["shadrach", "meshach", "abednego"], "amount": 0.03}],
     5.5, bed="fire", mood="wonder", sfx=[("crackle", 0.2), ("shimmer", 1.6)])
P, W = _stage("den")
_add("daniel_lions", "prophets", "Daniel in the lions' den", "Daniel 6:16-23",
     ["den", {"lions": 3, "cast": {"daniel": W("prophet", 0.2, "pray")},
              "extras": [P("angel", 2.0, 2.4, 0.6, 0.8, name="angel")]}], (0.2, 3.5, 9.0),
     [{"do": "appear", "who": "angel", "at": 0.8, "over": 1.2}, {"do": "sway", "who": "lions", "amount": 0.012, "period": 3.6}], 5.5,
     bed="room", mood="peace", sfx=[("swell", 0.8)])
P, W = _stage("desert")
_add("daniel_statue", "prophets", "The statue and the stone not cut by hands", "Daniel 2:31-45",
     ["desert", {"time": "night", "extras": [P("statue", 0.6, 0.0, 0.6, 1.3, name="statue"), P("stones", -5.0, 0.4, 0.3, 0.9, name="rock", count=1)]}],
     (0.2, 4.2, 10.5), [{"do": "move", "who": "rock", "by": [5.4, 0.0], "at": 0.6, "over": 1.2}, {"do": "spin", "who": "rock", "speed": -0.9},
                        {"do": "collapse", "who": "statue.parts", "drop": 2.4, "tip": 0.8, "at": 1.8, "over": 1.0, "stagger": 0.14},
                        {"do": "quake", "at": 1.8, "over": 1.4, "amount": 0.05}], 5.5, bed="wind", mood="tension", sfx=[("rumble", 1.7), ("drop", 2.6)])
_add("dry_bones", "prophets", "Can these bones live? The valley of dry bones", "Ezekiel 37:1-14",
     ["desert", {"time": "dusk", "cast": {"ezekiel": W("prophet", -2.8, "teach"), "risen": W("middle", 0.6, "stand"), "risen_b": W("woman", 1.5, "stand", -1)},
                 "extras": [P("bones", 0.9, 0.0, -0.2, 1.3, name="bones")]}], (0.2, 3.4, 8.5),
     [{"do": "shake", "who": "bones.pieces", "amount": 0.05, "at": 0.6, "over": 1.4},
      {"do": "vanish", "who": "bones", "at": 2.0, "over": 0.7}, {"do": "grow", "who": ["risen", "risen_b"], "at": 2.2, "over": 1.2, "stagger": 0.3}],
     5.5, bed="wind", mood="wonder", sfx=[("rumble", 0.6), ("whoosh", 2.2)])
P, W = _stage("heaven")
_add("ezekiel_wheels", "prophets", "The wheels within wheels", "Ezekiel 1:15-21",
     ["heaven", {"extras": [P("wheel", -1.4, 1.4, 1.0, 1.5, name="wheel a"), P("wheel", 1.6, 2.6, 2.0, 1.2, name="wheel b")]}], (0.0, 4.8, 11.0),
     [{"do": "spin", "who": ["wheel a.rings", "wheel b.rings"], "speed": 0.18, "counter": True}, {"do": "bob", "who": "wheel", "amount": 0.2, "period": 3.4}],
     5.5, bed="heaven", mood="mystery", sfx=[("swell", 0.4)])
_add("isaiah_vision", "prophets", "Holy, holy, holy: Isaiah sees the Lord", "Isaiah 6:1-8",
     ["heaven", {"throne": True, "cast": {"isaiah": W("prophet", -2.4, "prostrate")},
                 "extras": [P("angel", -1.6, 3.6, 3.0, 0.7, name="seraph a"), P("angel", 1.8, 3.9, 3.2, 0.7, name="seraph b"),
                            P("smoke", 0.0, 1.6, 4.0, 1.4, name="smoke")]}], (0.0, 4.8, 13.0),
     [{"do": "bob", "who": "seraph", "amount": 0.18, "period": 2.8}, {"do": "rise", "who": "smoke", "height": 2.0, "fade": False, "at": 0.3, "over": 5.0},
      {"do": "quake", "at": 1.6, "over": 1.4, "amount": 0.025}], 6.0, bed="heaven", mood="glory", sfx=[("choir", 0.4), ("rumble", 1.6)])
P, W = _stage("room")
_add("potter_and_clay", "prophets", "The potter and the clay", "Jeremiah 18:1-6",
     ["room", {"bed": False, "window": "day", "cast": {"potter": W("middle", -1.5, "reach")},
               "extras": [P("potters_wheel", 0.2, 0.0, -0.2, 1.2, name="work")]}], (0.0, 3.0, 6.5),
     [{"do": "grow", "who": "work.pot", "at": 0.4, "over": 2.6}, {"do": "gesture", "who": "potter", "arm": 1.25, "at": 0.3, "over": 1.0}],
     5.0, bed="room", mood="prayer")
P, W = _stage("jerusalem")
_add("nehemiah_wall", "prophets", "The wall of Jerusalem is rebuilt", "Nehemiah 2:17 - 6:16",
     ["desert", {"time": "dawn", "cast": {"nehemiah": _stage("desert")[1]("rich_man", -2.8, "point")},
                 "extras": [_stage("desert")[0]("column", -1.4 + 0.62 * i, 0.0, 0.8, 0.85, name=f"course {i}", height=2.6 + 0.3 * (i % 2),
                                                roles=("jerusalem", "jerusalem_dark", "wall_light")) for i in range(7)]
                 + [_stage("desert")[0]("bricks", -2.0, 0.0, -0.2, 0.9, name="bricks")]}], (0.0, 3.7, 9.5),
     [{"do": "grow", "who": "course", "at": 0.3, "over": 0.7, "stagger": 0.4}], 5.5, bed="day", mood="journey", sfx=[("drop", 0.8)])
P, W = _stage("palace")
_add("esther_scepter", "prophets", "For such a time as this: Esther before the king", "Esther 5:1-3",
     ["palace", {"decree": False, "throne": True, "cast": {"esther": W("queen", -1.6, "bow"), "king": W("king", 2.0, "stand", -1)},
                 "extras": [P("scepter", 1.2, 0.6, -0.2, 0.6, name="scepter", angle=0.2)]}], (0.2, 2.7, 8.5),
     [{"do": "walk", "who": "esther", "by": 1.2, "at": 0.3, "over": 2.2}, {"do": "turn", "who": "scepter", "angle": 1.0, "at": 2.4, "over": 1.2}],
     5.0, bed="room", mood="tension")

# ============================================================================== wisdom
P, W = _stage("hill")
_add("psalm_23", "wisdom", "The Lord is my shepherd: green pastures, still waters", "Psalm 23",
     ["river", {"time": "day", "cast": {"shepherd": _stage("river_bank")[1]("david", -2.0, "stand", staff=True)},
                "extras": [_stage("river_bank")[0]("sheep", -0.9 + 0.85 * i, 0.0, 0.05 * (i % 2), 0.8, name=f"sheep {i}", lying=i == 1) for i in range(4)]}],
     (0.0, 3.0, 8.5), [{"do": "sway", "who": "sheep", "amount": 0.015, "period": 3.0}], 5.5, bed="river", mood="peace")
P, W = _stage("mountain")
_add("valley_of_shadow", "wisdom", "Through the valley of the shadow of death", "Psalm 23:4",
     ["mountain", {"time": "night", "cast": {"walker": W("dreamer", -2.0, "walk")},
                   "extras": [P("presence", -1.6, 5.2, 0.4, 1.0, name="light", length=5.6, width=1.0, power=0.45)]}], (0.0, 4.0, 10.0),
     [{"do": "walk", "who": "walker", "by": 2.8, "at": 0.0, "over": 6.0}, {"do": "move", "who": "light", "by": [2.8, 0.0], "at": 0.0, "over": 6.0}],
     6.0, bed="wind", mood="prayer")
P, W = _stage("river")
_add("deer_pants", "wisdom", "As the deer pants for streams of water", "Psalm 42:1-2",
     ["river", {"time": "dawn", "extras": [_stage("river_bank")[0]("deer", -1.2, 0.0, 0.0, 1.0, name="deer")]}], (0.0, 2.9, 8.0),
     [{"do": "walk", "who": "deer", "by": 1.0, "at": 0.3, "over": 2.6}], 5.0, bed="river", mood="prayer")
P, W = _stage("heaven")
_add("eagles_wings", "wisdom", "They shall mount up with wings like eagles", "Isaiah 40:28-31",
     ["mountain", {"time": "dawn", "extras": [_stage("mountain")[0]("eagle", 0.0, 2.6, 2.0, 1.6, name="eagle")]}], (0.0, 5.2, 12.0, 1.06),
     [{"do": "fly", "who": "eagle", "from": [-4.0, 4.6], "to": [2.4, 8.2], "arc": 0.8, "at": 0.2, "over": 5.0}], 5.5, bed="wind", mood="joy",
     sfx=[("whoosh", 0.4)])
P, W = _stage("desert")
_add("job_whirlwind", "wisdom", "The Lord answers Job out of the whirlwind", "Job 38:1-7",
     ["desert", {"time": "storm", "cast": {"job": W("widow", -2.0, "kneel")},
                 "extras": [P("whirlwind", 1.4, 0.0, 1.5, 1.5, name="whirlwind")]}], (0.0, 4.4, 11.0),
     [{"do": "spin", "who": "whirlwind.rings", "speed": 0.22, "counter": True}, {"do": "sway", "who": "whirlwind", "amount": 0.05, "period": 3.0},
      {"do": "flash", "times": [1.6, 3.8]}, {"do": "gesture", "who": "job", "head": -0.35, "at": 1.0, "over": 1.2}], 6.0, bed="storm", mood="glory",
     sfx=[("thunder", 1.6), ("thunder", 3.8)])
P, W = _stage("room")
_add("lamp_to_my_feet", "wisdom", "Your word is a lamp to my feet", "Psalm 119:105",
     ["room", {"window": "night", "bed": False, "lamp": 0.25, "cast": {"reader": W("dreamer", -0.9, "sit")},
               "extras": [P("book", 0.5, 0.0, -0.2, 0.42, name="book", glow=1.0), P("candle", 1.7, 0.0, -0.1, 0.8, name="candle")]}], (0.2, 3.0, 6.5),
     [{"do": "glow", "who": "book", "from": 0.1, "to": 1.0, "at": 0.6, "over": 2.6}], 5.0, bed="room", mood="prayer", sfx=[("shimmer", 0.8)])

# ============================================================================== nativity
P, W = _stage("room")
_add("annunciation", "nativity", "The angel Gabriel comes to Mary", "Luke 1:26-38",
     ["room", {"window": "night", "bed": False, "cast": {"mary": W("mary", -1.4, "kneel")},
               "extras": [P("angel", 1.5, 0.5, 0.2, 1.0, name="gabriel")]}], (0.0, 3.4, 8.0),
     [{"do": "appear", "who": "gabriel", "at": 0.6, "over": 1.2}, {"do": "gesture", "who": "mary", "head": -0.25, "arm": 1.5, "at": 1.4, "over": 1.4}],
     5.5, bed="room", mood="wonder", sfx=[("swell", 0.5)])
P, W = _stage("road")
_add("journey_to_bethlehem", "nativity", "The road to Bethlehem", "Luke 2:1-5",
     ["road", {"time": "night", "family": True}], (0.4, 3.6, 10.0),
     [{"do": "walk", "who": ["joseph", "donkey"], "by": 1.2, "at": 0.0, "over": 6.0}, {"do": "move", "who": "mary", "by": [1.2, 0.0], "at": 0.0, "over": 6.0}],
     6.0, bed="night", mood="journey")
P, W = _stage("stable")
_add("manger_birth", "nativity", "She laid him in a manger", "Luke 2:6-7",
     ["stable", {"mary": "kneel", "joseph": True, "child": True}], (0.3, 3.1, 8.0),
     [{"do": "glow", "who": "manger", "from": 0.4, "to": 1.0, "at": 0.4, "over": 3.0}], 5.5, bed="room", mood="peace", sfx=[("shimmer", 1.0)])
P, W = _stage("hill")
_add("shepherds_glory", "nativity", "Glory shines around the shepherds", "Luke 2:8-14",
     ["hill", {"time": "night", "glory_at": [0.0, 9.0], "angel_at": [0.6, 5.6, 0.95], "flock": "awake"}], (0.0, 4.2, 12.0),
     [{"do": "light", "key": "glory", "from": 0.0, "to": 1.0, "at": 0.6, "over": 2.2},
      {"do": "light", "key": "angel", "from": 0.0, "to": 1.0, "at": 1.8, "over": 1.8}], 6.0, bed="night", mood="glory",
     sfx=[("swell", 0.5), ("choir", 2.0)])
P, W = _stage("desert")
_add("magi_star", "nativity", "Wise men follow the star", "Matthew 2:1-10",
     ["desert", {"time": "night", "cast": {"magus": W("magus", -1.2, "point"), "magus_b": W("magus", -2.0, "walk"), "magus_c": W("magus", -2.8, "walk")},
                 "extras": [P("camel", -3.8, 0.0, 0.3, 1.0, name="camel"), P("star", 2.2, 5.6, 20.0, 1.3, name="star")]}], (-0.4, 4.6, 12.0),
     [{"do": "walk", "who": ["magus", "magus_b", "magus_c", "camel"], "by": 1.4, "at": 0.0, "over": 6.0, "stagger": 0.1},
      {"do": "pulse", "who": "star", "amount": 0.1, "period": 2.0}], 6.0, bed="night", mood="journey", sfx=[("shimmer", 0.6)])
P, W = _stage("stable")
_add("magi_gifts", "nativity", "Gold, frankincense and myrrh", "Matthew 2:11",
     ["stable", {"mary": "sit", "joseph": True, "child": True, "cast": {"magus": W("magus", -2.6, "kneel"), "magus_b": W("magus", -3.6, "bow", 1, 0.1)},
                 "extras": [P("gifts", -1.5, 0.0, -0.2, 0.7, name="gifts")]}], (-0.6, 3.1, 8.5),
     [{"do": "appear", "who": "gifts", "at": 1.0, "over": 0.8}, {"do": "gesture", "who": "magus", "arm": 1.5, "at": 0.4, "over": 1.0}],
     5.0, bed="room", mood="peace", sfx=[("shimmer", 1.0)])
_add("flight_to_egypt", "nativity", "The flight into Egypt", "Matthew 2:13-15",
     ["road", {"time": "night", "family": True, "extras": [_stage("road")[0]("pyramids", 4.4, 1.2, 16.0, 2.4, name="pyramids")]}], (0.6, 3.7, 10.5),
     [{"do": "walk", "who": ["joseph", "donkey"], "by": 1.3, "at": 0.0, "over": 6.0}, {"do": "move", "who": "mary", "by": [1.3, 0.0], "at": 0.0, "over": 6.0}],
     6.0, bed="night", mood="journey")
P, W = _stage("temple_court")
_add("boy_in_temple", "nativity", "The boy Jesus among the teachers", "Luke 2:41-50",
     ["temple_court", {"time": "day", "cast": {"jesus": W("child", 0.0, "teach"), "teacher": W("pharisee", -1.6, "sit"), "teacher_b": W("priest", 1.6, "sit", -1),
                                              "mary": W("mary", 3.4, "reach", -1)}}], (0.2, 3.1, 8.5),
     [{"do": "gesture", "who": "jesus", "arm": 1.6, "at": 0.6, "over": 1.2}, {"do": "walk", "who": "mary", "by": -0.8, "at": 2.6, "over": 1.8}],
     5.0, bed="crowd", mood="wonder")

# ============================================================================== ministry
P, W = _stage("river")
_add("baptism_of_jesus", "ministry", "The baptism: heaven opens and the Spirit descends", "Matthew 3:13-17",
     ["river", {"time": "day", "presence_at": 0.3, "cast": {"jesus": W("jesus", 0.3, "pray", 1, 0.0, -0.2), "john": W("baptist", -0.9, "reach")},
                "extras": [P("dove", 0.3, 2.6, -0.5, 1.2, name="dove", glow=1.0, flip=-1)]}], (0.0, 4.0, 9.5),
     [{"do": "light", "key": "presence", "from": 0.0, "to": 1.0, "at": 0.8, "over": 2.0},
      {"do": "fly", "who": "dove", "from": [1.6, 8.4], "to": [0.4, 5.3], "arc": 0.4, "at": 1.4, "over": 2.6}], 5.5, bed="river", mood="glory",
     sfx=[("swell", 0.8), ("whoosh", 1.6)])
P, W = _stage("desert")
_add("temptation", "ministry", "Forty days in the wilderness: stones are not made bread", "Matthew 4:1-11",
     ["desert", {"time": "dusk", "cast": {"jesus": W("jesus", -1.0, "stand"), "tempter": W("shadow", 1.8, "point", -1, 0.1, 0.0, 1.0, silhouette="black")},
                 "extras": [P("stones", 0.4, 0.0, -0.2, 1.0, name="stones", count=4)]}], (0.2, 3.4, 8.5),
     [{"do": "gesture", "who": "tempter", "arm": 1.0, "at": 0.4, "over": 1.0}, {"do": "gesture", "who": "jesus", "arm": 1.5, "at": 2.0, "over": 1.0},
      {"do": "vanish", "who": "tempter", "at": 3.2, "over": 1.0}], 5.5, bed="desert", mood="tension")
P, W = _stage("sea")
_add("follow_me", "ministry", "Follow me: the fishermen leave their nets", "Matthew 4:18-22",
     ["sea", {"time": "dawn", "boat": True, "shore": True, "cast": {"jesus": W("jesus", 2.2, "teach", -1), "peter": W("peter", -0.4, "stand"),
                                                                  "andrew": W("disciple", -1.3, "stand")},
              "extras": [P("net", -1.9, 0.0, -0.2, 1.0, name="net")]}], (0.4, 3.6, 10.0),
     [{"do": "gesture", "who": "jesus", "arm": 1.6, "at": 0.4, "over": 1.0}, {"do": "walk", "who": ["peter", "andrew"], "by": 1.3, "at": 1.8, "over": 3.0, "stagger": 0.3}],
     5.5, bed="sea", mood="journey", tall=(0.4, 4.4, 12.5))
P, W = _stage("mountain")
_add("sermon_on_mount", "ministry", "Blessed are the poor in spirit: the sermon on the mount", "Matthew 5:1-12",
     ["mountain", {"time": "day", "cast": {"jesus": W("jesus", 0.6, "teach", -1), "listener": W("woman", -1.2, "sit"), "listener_b": W("youth", -2.0, "sit"),
                                          "listener_c": W("elder", -2.9, "sit", 1, 0.2)},
                   "extras": [P("crowd", -1.6, -0.5, -1.6, 0.7, name="crowd", width=6.0)]}], (-0.4, 3.9, 9.5),
     [{"do": "gesture", "who": "jesus", "arm": 1.7, "back": 0.9, "at": 0.6, "over": 1.4}], 5.5, bed="day", mood="peace")
P, W = _stage("field")
_add("lilies_and_birds", "ministry", "Consider the lilies; look at the birds", "Matthew 6:25-34",
     ["field", {"time": "day", "crop": "lilies", "extras": [P("sparrow", -1.0, 2.4, 0.5, 1.2, name="sparrow a"), P("sparrow", 1.2, 3.0, 1.0, 1.0, name="sparrow b", flip=-1)]}],
     (0.0, 3.4, 8.0), [{"do": "fly", "who": "sparrow a", "from": [-4.0, 5.6], "to": [0.8, 4.4], "at": 0.2, "over": 2.8},
                       {"do": "bob", "who": "sparrow b", "amount": 0.14, "period": 1.8}], 5.0, bed="day", mood="peace")
P, W = _stage("well_side")
_add("woman_at_well", "ministry", "Living water: the woman at the well", "John 4:5-26",
     ["well_side", {"time": "day", "cast": {"jesus": W("jesus", -1.4, "sit"), "woman": W("woman_b", 1.9, "carry", -1)},
                    "extras": [P("jar", 1.2, 0.0, -0.2, 0.6, name="jar")]}], (0.2, 3.3, 8.0),
     [{"do": "gesture", "who": "jesus", "arm": 1.4, "at": 0.8, "over": 1.2}, {"do": "gesture", "who": "woman", "head": -0.2, "at": 2.2, "over": 1.0}],
     5.0, bed="day", mood="peace")
P, W = _stage("room")
_add("nicodemus_night", "ministry", "Born again: Nicodemus comes by night", "John 3:1-17",
     ["room", {"window": "night", "bed": False, "cast": {"jesus": W("jesus", -1.2, "teach"), "nicodemus": W("pharisee", 1.3, "sit", -1)}}], (0.0, 3.1, 7.0),
     [{"do": "gesture", "who": "jesus", "arm": 1.8, "at": 0.8, "over": 1.4}], 5.0, bed="room", mood="prayer")
P, W = _stage("field")
_add("children_blessed", "ministry", "Let the little children come to me", "Mark 10:13-16",
     ["field", {"time": "day", "crop": "meadow", "cast": {"jesus": W("jesus", 0.6, "sit", -1), "child": W("child", -0.5, "stand"), "child_b": W("child", -1.3, "walk"),
                                                         "mother": W("woman", -2.4, "stand")}}], (0.0, 3.2, 7.5),
     [{"do": "walk", "who": ["child", "child_b"], "by": 0.6, "at": 0.4, "over": 1.8, "stagger": 0.4}, {"do": "gesture", "who": "jesus", "arm": 1.3, "at": 2.0, "over": 1.2}],
     5.0, bed="day", mood="joy")
P, W = _stage("jerusalem")
_add("zacchaeus_tree", "ministry", "Zacchaeus, come down", "Luke 19:1-10",
     ["field", {"time": "day", "crop": "meadow", "cast": {"jesus": _stage("field")[1]("jesus", -1.6, "point"), "zacchaeus": _stage("field")[1]("rich_man", 1.3, "sit", -1, 0.5, 1.5, 0.7)},
                "extras": [_stage("field")[0]("leafy_tree", 1.4, 0.0, 0.4, 1.3, name="sycamore")]}], (0.0, 3.8, 8.5),
     [{"do": "gesture", "who": "jesus", "arm": 2.0, "head": -0.3, "at": 0.5, "over": 1.0}, {"do": "move", "who": "zacchaeus", "by": [-0.9, -1.5], "at": 2.2, "over": 1.4}],
     5.0, bed="day", mood="joy")
P, W = _stage("mountain")
_add("transfiguration", "ministry", "His face shone like the sun: the transfiguration", "Matthew 17:1-8",
     ["mountain", {"time": "day", "glory_at": [0.6, 6.0, 4.5], "cast": {"jesus": W("jesus", 0.6, "praise"), "moses": W("moses", -0.6, "stand"),
                                                                       "elijah": W("prophet", 1.8, "stand", -1), "peter": W("peter", -2.6, "cower")}}],
     (0.2, 4.2, 10.0), [{"do": "light", "key": "glory", "from": 0.0, "to": 1.0, "at": 0.6, "over": 2.4},
                        {"do": "appear", "who": ["moses", "elijah"], "at": 1.6, "over": 1.0, "stagger": 0.4}], 6.0, bed="wind", mood="glory",
     sfx=[("swell", 0.6), ("choir", 1.8)])
P, W = _stage("temple_court")
_add("widows_mite", "ministry", "Two small coins: the widow's offering", "Mark 12:41-44",
     ["temple_court", {"time": "day", "cast": {"widow": W("widow", -1.2, "reach"), "jesus": W("jesus", 2.6, "sit", -1)},
                       "extras": [P("treasure_chest", 0.3, 0.0, -0.2, 0.9, name="treasury", opened=False), P("coins", -0.3, 1.4, -0.3, 0.5, name="mite", purse=False)]}],
     (0.2, 3.1, 7.5), [{"do": "move", "who": "mite", "by": [0.6, -0.75], "at": 1.0, "over": 0.9},
                       {"do": "vanish", "who": "mite", "at": 1.8, "over": 0.25}], 5.0, bed="crowd", mood="prayer", sfx=[("drop", 1.9)])
_add("cleansing_temple", "ministry", "My house shall be a house of prayer: the tables overturned", "Matthew 21:12-13",
     ["temple_court", {"time": "day", "cast": {"jesus": W("jesus", -2.2, "point"), "seller": W("rich_man", 1.9, "cower", -1)},
                       "extras": [P("table", 0.3, 0.0, -0.2, 0.6, name="stall", served=False)] + _row(P, "coins", 4, -0.3, 0.3, 0.75, -0.25, 0.4, name="coin", purse=False)
                       + [P("dove", 0.9, 1.1, -0.2, 0.9, name="dove", perched=True)]}], (0.0, 3.2, 8.0),
     [{"do": "turn", "who": "stall", "angle": 1.5, "at": 1.0, "over": 0.6}, {"do": "scatter", "who": "coin", "reach": 2.4, "arc": 1.2, "at": 1.0, "over": 1.0},
      {"do": "fly", "who": "dove", "from": [0.9, 3.1], "to": [4.5, 8.0], "at": 1.0, "over": 1.8}], 5.0, bed="crowd", mood="tension",
     sfx=[("drop", 1.2), ("whoosh", 1.1)])

# ============================================================================== miracles
P, W = _stage("room")
_add("water_to_wine", "miracles", "Water becomes wine at Cana", "John 2:1-11",
     ["room", {"bed": False, "cast": {"servant": W("servant", -2.9, "carry")},
               "extras": [P("jar", -1.6 + 1.05 * i, 0.0, 0.0, 0.62, name=f"jar {i}", content="water") for i in range(4)]}], (0.0, 3.1, 7.0),
     [{"do": "tint", "who": [f"jar {i}.content" for i in range(4)], "to": [0.72, 0.1, 0.22], "at": 0.9, "over": 0.7, "stagger": 0.45}],
     5.0, bed="room", mood="wonder", sfx=[("shimmer", 0.9)])
P, W = _stage("sea")
_add("catch_of_fish", "miracles", "Nets full to breaking: the great catch", "Luke 5:1-11; John 21:1-11",
     ["sea", {"time": "dawn", "boat": True, "shore": True, "sail": False,
              "extras": [["net", {"x": 2.2, "z": 2.5, "depth": 8.4, "scale": 0.8, "name": "net"}]] + [
                  ["fish", {"x": 1.5 + 0.34 * (i % 5), "z": 2.55 + 0.2 * (i // 5), "depth": 8.3 - 0.02 * i, "scale": 0.32, "name": f"fish {i}", "flip": 1 if i % 2 else -1}]
                  for i in range(15)]}], (1.0, 3.6, 8.0),
     [{"do": "waves", "from": 0.15, "to": 0.3, "at": 0.0, "over": 4.0}, {"do": "gather", "who": "fish", "from": [2.5, -1.6], "arc": 0.5, "at": 0.4, "over": 0.6, "stagger": 0.16}],
     5.5, bed="sea", mood="wonder", sfx=[("splash", 0.6), ("shimmer", 1.4)], tall=(1.4, 4.2, 9.0))
_add("storm_calmed", "miracles", "Peace, be still", "Mark 4:35-41",
     ["sea", {"time": "storm", "boat": True, "shore": False, "cast": {"jesus": {"kind": "jesus", "pose": "praise", "x": 0.6}}}], (0.5, 4.2, 11.0),
     [{"do": "waves", "from": 1.0, "to": 0.0, "at": 1.6, "over": 2.6}, {"do": "flash", "times": [0.7]},
      {"do": "light", "key": "exposure", "from": -0.3, "to": 0.9, "at": 1.8, "over": 2.8}], 6.0, bed="storm", mood="peace",
     sfx=[("thunder", 0.7), ("swell", 2.2)], note="The storm bed should fade at 1.6s; use a 'sea' bed on the next shot.")
_add("walking_on_water", "miracles", "Jesus walks on the sea", "Matthew 14:22-33",
     ["sea", {"time": "night", "boat": True, "shore": False,
              "cast": {"jesus": {"kind": "jesus", "pose": "reach", "x": -3.6, "z": 3.3, "depth": 7.6, "size": 0.5},
                       "peter": {"kind": "peter", "pose": "reach", "x": -0.4, "flip": -1}}}], (-1.0, 4.0, 9.5),
     [{"do": "waves", "from": 0.7, "to": 0.4, "at": 0.0, "over": 5.0}, {"do": "walk", "who": "jesus", "by": 1.7, "at": 0.3, "over": 4.4}],
     5.5, bed="sea", mood="wonder", sfx=[("swell", 1.0)])
P, W = _stage("field")
_add("loaves_multiply", "miracles", "Five loaves and two fish feed the multitude", "John 6:1-14",
     ["field", {"time": "day", "crop": "meadow", "extras": [P("basket", 0.0, 0.0, 0.5, 1.4, name="basket", filled="both")]
                + _row(P, "bread", 12, -2.3, 0.82, 0.0, -0.1, 1.15, name="bread", rows=2, dz=0.36)
                + _row(P, "fish", 6, -2.1, 0.84, 0.82, 0.0, 1.0, name="fish")}], (0.0, 3.2, 8.0),
     [{"do": "appear", "who": "bread", "at": 0.5, "over": 0.35, "stagger": 0.14}, {"do": "appear", "who": "fish", "at": 1.6, "over": 0.35, "stagger": 0.18}],
     5.0, bed="day", mood="wonder", sfx=[("shimmer", 0.5), ("shimmer", 1.6)])
_add("twelve_baskets", "miracles", "Twelve baskets left over", "John 6:12-13",
     ["field", {"time": "dusk", "crop": "meadow", "extras": _row(P, "basket", 12, -2.6, 0.95, 0.0, 0.0, 0.75, name="basket", rows=2, dz=0.62, filled="bread")}],
     (0.0, 3.2, 8.5), [{"do": "gather", "who": "basket", "from": [-9.0, 0.0], "at": 0.2, "over": 0.9, "stagger": 0.25}], 5.5, bed="day", mood="joy")
P, W = _stage("room")
_add("paralytic_roof", "miracles", "Lowered through the roof: your sins are forgiven", "Mark 2:1-12",
     ["room", {"bed": False, "window": "day", "cast": {"jesus": W("jesus", -2.0, "reach"), "sick": W("wrapped", 0.6, "lie", -1, 0.0, 0.12), "healed": W("youth", 0.6, "stand", -1)},
               "extras": [P("mat", 0.6, 0.0, 0.05, 1.0, name="mat"), P("presence", 0.6, 5.4, 0.3, 1.0, name="roof light", length=5.0, width=1.5, power=0.5)]}],
     (0.0, 3.5, 8.0), [{"do": "fall", "who": ["sick", "mat"], "height": 4.0, "at": 0.3, "over": 1.6},
                       {"do": "gesture", "who": "jesus", "arm": 1.6, "at": 2.0, "over": 0.8}, {"do": "swap", "from": "sick", "to": "healed", "at": 2.9, "over": 0.9}],
     5.5, bed="crowd", mood="wonder", sfx=[("shimmer", 2.9)])
P, W = _stage("field")
_add("leper_cleansed", "miracles", "I am willing; be clean", "Mark 1:40-45",
     ["field", {"time": "day", "crop": "meadow", "cast": {"jesus": W("jesus", -1.0, "reach"), "leper": W("wrapped", 0.4, "kneel", -1)}}], (-0.2, 3.2, 7.0),
     [{"do": "tint", "who": "leper", "from": [0.62, 0.64, 0.6], "to": [1.0, 1.0, 1.0], "at": 1.6, "over": 1.4},
      {"do": "gesture", "who": "jesus", "arm": 1.45, "at": 0.5, "over": 1.0}], 5.0, bed="day", mood="wonder", sfx=[("shimmer", 1.6)])
_add("blind_man_sees", "miracles", "I was blind, now I see", "John 9:1-11; Mark 10:46-52",
     ["field", {"time": "day", "crop": "meadow", "cast": {"jesus": W("jesus", -1.0, "reach"), "blind": W("widow", 0.4, "sit", -1), "seeing": W("middle", 0.4, "praise", -1)}}],
     (-0.2, 3.3, 7.0), [{"do": "gesture", "who": "jesus", "arm": 1.5, "at": 0.4, "over": 1.0}, {"do": "swap", "from": "blind", "to": "seeing", "at": 2.0, "over": 0.9},
                        {"do": "light", "key": "exposure", "from": -0.5, "to": 0.4, "at": 1.8, "over": 1.6}], 5.0, bed="day", mood="joy", sfx=[("shimmer", 2.0)])
_add("hem_of_garment", "miracles", "If I only touch his cloak", "Mark 5:25-34",
     ["street", {"cast": {"jesus": _stage("street")[1]("jesus", 0.8, "walk"), "woman": _stage("street")[1]("woman_b", -0.9, "kneel"),
                         "onlooker": _stage("street")[1]("disciple", 2.3, "walk", 1, 0.3)}}], (0.0, 3.6, 8.0),
     [{"do": "gesture", "who": "woman", "arm": 1.5, "at": 0.4, "over": 1.0}, {"do": "tint", "who": "woman", "from": [0.75, 0.75, 0.78], "to": [1, 1, 1], "at": 1.6, "over": 1.0},
      {"do": "gesture", "who": "jesus", "head": 0.25, "at": 2.2, "over": 0.9}], 5.0, bed="crowd", mood="wonder", sfx=[("shimmer", 1.6)])
P, W = _stage("room")
_add("jairus_daughter", "miracles", "Little girl, get up", "Mark 5:35-43",
     ["room", {"window": "day", "bed": True, "cast": {"jesus": W("jesus", -0.6, "reach"), "girl_up": W("child", 1.9, "stand", -1), "father": W("rich_man", -2.6, "pray")}}],
     (0.4, 3.1, 7.5), [{"do": "gesture", "who": "jesus", "arm": 1.3, "at": 0.5, "over": 1.0}, {"do": "grow", "who": "girl_up", "at": 2.0, "over": 1.0}],
     5.0, bed="room", mood="joy", sfx=[("shimmer", 2.0)])
P, W = _stage("garden")
_add("lazarus_come_out", "miracles", "Lazarus, come out", "John 11:38-44",
     ["garden", {"time": "day", "tomb": "open", "cast": {"jesus": W("jesus", 1.6, "point"), "lazarus": W("wrapped", 4.15, "stand", -1, 1.2, 0.05), "mary": W("woman", 0.4, "kneel")}}],
     (3.2, 3.5, 8.5), [{"do": "gesture", "who": "jesus", "arm": 1.7, "at": 0.4, "over": 0.9}, {"do": "grow", "who": "lazarus", "at": 1.6, "over": 1.2},
                       {"do": "walk", "who": "lazarus", "by": -0.7, "at": 2.8, "over": 2.0}], 5.5, bed="wind", mood="wonder", sfx=[("swell", 1.4)])
P, W = _stage("sea")
_add("demoniac_freed", "miracles", "The man among the tombs is set free", "Mark 5:1-20",
     ["garden", {"time": "dusk", "tomb": "closed", "cast": {"jesus": _stage("garden")[1]("jesus", -0.2, "teach"), "man": _stage("garden")[1]("wrapped", 1.9, "cower", -1),
                                                           "man_free": _stage("garden")[1]("middle", 1.9, "sit", -1)},
                 "extras": [_stage("garden")[0]("chains", 1.9, 0.0, -0.2, 1.0, name="chains")] + [
                     _stage("garden")[0]("pig", -2.4 - 0.8 * i, 0.3, 1.4 + 0.2 * i, 0.8, name=f"pig {i}", flip=-1) for i in range(3)]}], (0.4, 3.4, 9.0),
     [{"do": "collapse", "who": ["chains.left", "chains.right"], "drop": 0.3, "tip": 0.8, "at": 1.4, "over": 0.6},
      {"do": "swap", "from": "man", "to": "man_free", "at": 1.6, "over": 0.9}, {"do": "walk", "who": "pig", "by": -5.0, "at": 2.0, "over": 2.4, "stagger": 0.15}],
     5.5, bed="wind", mood="wonder", sfx=[("chains", 1.4)])
P, W = _stage("field")
_add("fig_tree_withers", "miracles", "The fig tree withers", "Mark 11:12-21",
     ["field", {"time": "day", "crop": "meadow", "cast": {"jesus": W("jesus", -1.8, "point")},
                "extras": [P("leafy_tree", 0.8, 0.0, 0.3, 1.4, name="fig", roles=("bark", "fig", "leaf_light"))]}], (0.0, 3.6, 8.0),
     [{"do": "tint", "who": "fig", "to": [0.62, 0.42, 0.22], "at": 1.2, "over": 2.2}, {"do": "sway", "who": "fig", "amount": 0.03, "at": 1.2, "over": 2.4}],
     5.0, bed="wind", mood="tension")

# ============================================================================== parables
_add("sower_seed", "parables", "A sower went out to sow", "Matthew 13:1-9",
     ["field", {"time": "day", "crop": "meadow", "cast": {"sower": W("middle", -2.0, "reach")},
                "extras": [P("scatter", -0.2 + 1.2 * i, 0.0, -0.1, 1.0, name=f"seed {i}", count=24, width=1.6, height=0.3, role="wheat") for i in range(3)]
                + [P("wheat", 2.2, 0.0, 0.4, 1.0, name="harvest")]}], (0.2, 3.2, 7.5),
     [{"do": "walk", "who": "sower", "by": 1.0, "at": 0.0, "over": 3.0}, {"do": "fall", "who": "seed", "height": 1.6, "at": 0.5, "over": 0.7, "stagger": 0.7},
      {"do": "grow", "who": "harvest", "at": 3.0, "over": 1.6}], 5.5, bed="day", mood="peace")
_add("mustard_seed", "parables", "The smallest seed becomes a tree", "Matthew 13:31-32",
     ["field", {"time": "day", "crop": "meadow", "extras": [P("leafy_tree", 0.0, 0.0, 0.3, 1.7, name="tree"), P("sparrow", 0.6, 2.9, 0.1, 1.0, name="sparrow a"),
                                                           P("sparrow", -0.7, 3.4, 0.2, 0.9, name="sparrow b", flip=-1)]}], (0.0, 3.9, 9.0),
     [{"do": "grow", "who": "tree", "at": 0.4, "over": 2.6}, {"do": "gather", "who": "sparrow", "from": [-6.0, 3.0], "arc": 0.8, "at": 2.8, "over": 1.2, "stagger": 0.5}],
     5.5, bed="day", mood="wonder")
P, W = _stage("hill")
_add("lost_sheep", "parables", "The shepherd leaves the ninety-nine", "Luke 15:1-7",
     ["hill", {"time": "dusk", "cast": {"shepherd": W("jesus", -2.8, "carry")}, "flock": None, "fire": False, "with_town": False,
               "extras": [P("sheep", -2.5, 0.72, -0.1, 0.7, name="lost", lamb=True), P("bush", 2.4, 0.0, 0.2, 1.0, name="thorn")]}], (0.0, 3.4, 8.5),
     [{"do": "walk", "who": "shepherd", "by": 2.4, "at": 0.0, "over": 5.5}, {"do": "move", "who": "lost", "by": [2.4, 0.0], "at": 0.0, "over": 5.5}],
     5.5, bed="night", mood="peace", note="The shepherd carries the found lamb home on his shoulders.")
P, W = _stage("room")
_add("lost_coin", "parables", "The woman who swept the house for one coin", "Luke 15:8-10",
     ["room", {"window": "night", "bed": False, "lamp": 0.5, "cast": {"woman": W("woman", -1.2, "bow")},
               "extras": [P("coins", 1.1, 0.0, -0.3, 0.5, name="coin", purse=False), P("oil_lamp", -0.2, 0.9, -0.2, 0.8, name="lamp", hanging=False)]}],
     (0.0, 2.9, 6.5), [{"do": "move", "who": "lamp", "by": [0.9, -0.5], "at": 0.4, "over": 2.2}, {"do": "glow", "who": "coin", "from": 0.2, "to": 1.0, "at": 2.2, "over": 1.0},
                       {"do": "pulse", "who": "coin", "amount": 0.12, "period": 1.2}], 5.0, bed="room", mood="joy", sfx=[("shimmer", 2.4)])
P, W = _stage("road")
_add("prodigal_returns", "parables", "While he was still a long way off: the father runs", "Luke 15:11-24",
     ["road", {"time": "dusk", "family": False, "cast": {"father": W("elder", 2.4, "reach", -1), "son": W("wrapped", -2.6, "bow"), "son_kneel": W("wrapped", -0.5, "kneel")},
               "extras": [P("house", 4.4, 0.3, 4.0, 0.9, name="home", lit=True)]}], (0.2, 3.7, 9.5),
     [{"do": "walk", "who": "father", "by": -2.2, "at": 0.3, "over": 2.2}, {"do": "walk", "who": "son", "by": 2.1, "at": 0.3, "over": 2.2},
      {"do": "swap", "from": "son", "to": "son_kneel", "at": 2.5, "over": 0.7}, {"do": "gesture", "who": "father", "arm": 1.2, "back": 1.0, "at": 2.8, "over": 0.9}],
     5.5, bed="wind", mood="joy", sfx=[("swell", 2.6)])
_add("prodigal_pigs", "parables", "The far country: feeding the pigs", "Luke 15:13-19",
     ["field", {"time": "dusk", "crop": "meadow", "cast": {"son": _stage("field")[1]("wrapped", -1.4, "sit")},
                "extras": [_stage("field")[0]("pig", 0.4 + 0.9 * i, 0.0, 0.1 * i, 0.9, name=f"pig {i}", flip=-1) for i in range(3)]}], (0.2, 3.1, 7.0),
     [{"do": "sway", "who": "pig", "amount": 0.03, "period": 1.6}, {"do": "gesture", "who": "son", "head": 0.5, "at": 1.0, "over": 1.6}], 5.0, bed="wind", mood="sorrow")
_add("good_samaritan", "parables", "He bandaged his wounds: the good Samaritan", "Luke 10:25-37",
     ["road", {"time": "day", "family": False, "cast": {"wounded": W("wrapped", 0.6, "lie", -1), "samaritan": W("magus", -2.6, "walk")},
               "extras": [P("donkey", -3.8, 0.0, 0.2, 0.9, name="donkey"), P("jar", 0.0, 0.0, -0.2, 0.4, name="oil")]}], (-0.4, 3.6, 9.0),
     [{"do": "walk", "who": ["samaritan", "donkey"], "by": 1.9, "at": 0.2, "over": 2.6}, {"do": "gesture", "who": "samaritan", "arm": 1.0, "head": 0.4, "at": 3.0, "over": 1.0}],
     5.5, bed="desert", mood="peace")
P, W = _stage("field")
_add("house_on_rock", "parables", "The house on the rock and the house on the sand", "Matthew 7:24-27",
     ["sea", {"time": "storm", "boat": False, "shore": True,
              "extras": [_stage("sea")[0]("cave", -2.2, 0.0, 0.6, 0.5, name="rock", roles=("stone", "stone_dark", "stone")),
                         _stage("sea")[0]("house", -2.2, 1.35, 0.5, 0.7, name="rock house"), _stage("sea")[0]("house", 2.0, 0.0, 0.4, 0.7, name="sand house")]}],
     (0.0, 3.6, 10.0), [{"do": "waves", "from": 0.4, "to": 1.0, "at": 0.0, "over": 2.4}, {"do": "flash", "times": [1.0, 2.9]},
                        {"do": "shake", "who": "sand house", "amount": 0.05, "at": 1.6, "over": 1.2},
                        {"do": "collapse", "who": "sand house", "drop": 2.2, "tip": 0.7, "at": 2.8, "over": 1.3}], 5.5, bed="storm", mood="tension",
     sfx=[("thunder", 1.0), ("thunder", 2.9), ("drop", 3.4)], overlay="rain", tall=(0.0, 4.6, 12.5))
_add("hidden_treasure", "parables", "Treasure hidden in a field", "Matthew 13:44",
     ["field", {"time": "day", "crop": "wheat", "cast": {"finder": W("youth", -1.3, "kneel")},
                "extras": [P("treasure_chest", 0.5, 0.0, -0.2, 1.0, name="chest", opened=True)]}], (0.0, 3.1, 7.0),
     [{"do": "grow", "who": "chest", "at": 0.4, "over": 1.6}, {"do": "glow", "who": "chest", "from": 0.0, "to": 1.0, "at": 1.4, "over": 1.4},
      {"do": "gesture", "who": "finder", "arm": 2.0, "head": -0.2, "at": 2.2, "over": 1.0}], 5.0, bed="day", mood="joy", sfx=[("shimmer", 1.6)])
_add("pearl_of_great_price", "parables", "One pearl of great value", "Matthew 13:45-46",
     ["room", {"window": "day", "bed": False, "cast": {"merchant": _stage("room")[1]("rich_man", -1.3, "reach")},
               "extras": [_stage("room")[0]("pearl", 0.5, 0.9, -0.3, 1.2, name="pearl"), _stage("room")[0]("table", 0.6, 0.0, 0.0, 0.5, name="bench", served=False)]}],
     (0.0, 3.0, 6.5), [{"do": "pulse", "who": "pearl", "amount": 0.1, "period": 2.0}, {"do": "glow", "who": "pearl", "from": 0.3, "to": 1.0, "at": 0.5, "over": 2.0}],
     5.0, bed="room", mood="wonder", sfx=[("shimmer", 0.8)])
_add("ten_virgins", "parables", "Keep your lamps burning", "Matthew 25:1-13",
     ["street", {"cast": {"wise": _stage("street")[1]("woman", -2.0, "carry"), "wise_b": _stage("street")[1]("woman_b", -1.0, "carry"),
                         "foolish": _stage("street")[1]("woman", 1.6, "bow", -1)},
                 "extras": [_stage("street")[0]("oil_lamp", -1.6, 0.9, -0.2, 0.7, name="lamp a", hanging=False), _stage("street")[0]("oil_lamp", -0.6, 0.9, -0.2, 0.7, name="lamp b", hanging=False),
                            _stage("street")[0]("oil_lamp", 1.2, 0.5, -0.2, 0.7, name="lamp c", hanging=False)]}], (0.0, 3.5, 8.0),
     [{"do": "glow", "who": "lamp c", "from": 1.0, "to": 0.0, "at": 1.0, "over": 2.0}], 5.0, bed="night", mood="tension")
_add("vine_and_branches", "parables", "I am the vine; you are the branches", "John 15:1-8",
     ["field", {"time": "day", "crop": "vine", "extras": [P("vine", 0.0, 0.0, -0.1, 1.5, name="vine"), P("grapes", -0.6, 0.9, -0.2, 0.7, name="fruit a"),
                                                        P("grapes", 0.7, 1.1, -0.2, 0.7, name="fruit b")]}], (0.0, 3.3, 7.0),
     [{"do": "grow", "who": "vine", "at": 0.3, "over": 2.0}, {"do": "appear", "who": "fruit", "at": 2.2, "over": 0.7, "stagger": 0.5}], 5.0, bed="day", mood="peace")
_add("good_shepherd", "parables", "The good shepherd and the wolf", "John 10:11-15",
     ["hill", {"time": "night", "cast": {"shepherd": _stage("hill")[1]("jesus", -0.4, "point", 1, 0.0, 0.0, 1.0, staff=True)}, "flock": "awake", "fire": False, "with_town": False,
               "extras": [_stage("hill")[0]("dog", 3.4, 0.0, 0.2, 1.0, name="wolf", wolf=True, flip=-1)]}], (0.6, 3.4, 9.0),
     [{"do": "walk", "who": "shepherd", "by": 1.2, "at": 0.3, "over": 1.8}, {"do": "walk", "who": "wolf", "by": 3.5, "at": 2.0, "over": 1.8}], 5.0,
     bed="night", mood="tension")

# ============================================================================== passion
P, W = _stage("jerusalem")
_add("triumphal_entry", "passion", "Hosanna: the king comes on a donkey", "Matthew 21:1-11",
     ["jerusalem", {"time": "day", "cast": {"jesus": W("jesus", -1.9, "sit", 1, 0.05, 0.62), "walker": W("disciple", -3.4, "walk"),
                                           "greeter": W("woman", 1.6, "praise", -1), "greeter_b": W("child", 2.5, "praise", -1)},
                    "extras": [P("donkey", -1.8, 0.0, 0.1, 0.9, name="donkey"), P("palm_branch", 1.2, 1.2, -0.1, 0.9, name="palm a", angle=0.3),
                               P("palm_branch", 2.9, 1.0, -0.1, 0.9, name="palm b", angle=-0.3, flip=-1), P("linen", 0.2, 0.0, -0.2, 0.9, name="cloak")]}],
     (0.0, 3.3, 9.0), [{"do": "walk", "who": ["donkey", "walker"], "by": 1.5, "at": 0.0, "over": 5.5}, {"do": "move", "who": "jesus", "by": [1.5, 0.0], "at": 0.0, "over": 5.5},
                       {"do": "sway", "who": "palm", "amount": 0.25, "period": 1.2}], 5.5, bed="crowd", mood="joy")
P, W = _stage("upper_room")
_add("last_supper", "passion", "This is my body: the last supper", "Luke 22:14-20",
     ["upper_room", {"window": "night", "served": True, "cast": {"jesus": W("jesus", 0.0, "teach"), "john": W("john", -1.0, "sit"), "peter": W("peter", 1.0, "sit", -1),
                                                                "disciple": W("disciple", -2.0, "sit"), "disciple_b": W("disciple_b", 2.0, "sit", -1)}}],
     (0.0, 3.3, 8.0), [{"do": "gesture", "who": "jesus", "arm": 1.9, "back": 1.9, "head": -0.2, "at": 0.6, "over": 1.6}], 5.5, bed="room", mood="prayer",
     tall=(0.0, 3.9, 9.5))
P, W = _stage("room")
_add("washing_feet", "passion", "He washed his disciples' feet", "John 13:1-17",
     ["room", {"window": "night", "bed": False, "cast": {"jesus": W("jesus", -0.8, "kneel"), "peter": W("peter", 1.0, "sit", -1)},
               "extras": [P("basin", 0.2, 0.0, -0.2, 0.7, name="basin"), P("linen", -1.7, 0.0, -0.2, 0.6, name="towel")]}], (0.0, 3.0, 6.5),
     [{"do": "gesture", "who": "jesus", "arm": 0.8, "head": 0.4, "at": 0.6, "over": 1.4}], 5.0, bed="room", mood="prayer", sfx=[("splash", 1.4)])
P, W = _stage("garden")
_add("gethsemane", "passion", "Not my will, but yours: Gethsemane", "Luke 22:39-46",
     ["garden", {"time": "night", "cast": {"jesus": W("jesus", 0.4, "pray"), "peter": W("peter", -2.6, "lie"), "john": W("john", -3.5, "lie", 1, 0.2)},
                 "extras": [P("presence", 0.4, 5.6, 0.4, 1.0, name="light", length=5.6, width=1.1, power=0.4), P("angel", 1.9, 1.3, 0.8, 0.8, name="angel")]}],
     (0.2, 3.6, 9.0), [{"do": "glow", "who": "light", "from": 0.0, "to": 1.0, "at": 1.0, "over": 2.4}, {"do": "appear", "who": "angel", "at": 2.4, "over": 1.2}],
     6.0, bed="night", mood="prayer", sfx=[("swell", 1.0)])
_add("betrayal_arrest", "passion", "Torches in the garden: the arrest", "John 18:1-12",
     ["garden", {"time": "night", "cast": {"jesus": W("jesus", -1.4, "stand"), "soldier": W("soldier", 1.4, "point", -1), "soldier_b": W("soldier", 2.4, "stand", -1)},
                 "extras": [P("torch", 1.0, 0.6, -0.1, 0.9, name="torch a"), P("torch", 3.0, 0.7, 0.2, 0.9, name="torch b")]}], (0.4, 3.5, 9.0),
     [{"do": "walk", "who": ["soldier", "soldier_b"], "by": -1.0, "at": 0.3, "over": 2.2}, {"do": "move", "who": "torch", "by": [-1.0, 0.0], "at": 0.3, "over": 2.2}],
     5.0, bed="night", mood="tension")
P, W = _stage("street")
_add("peter_denies", "passion", "Before the rooster crows", "Luke 22:54-62",
     ["street", {"cast": {"peter": W("peter", -0.9, "sit"), "peter_weeps": W("peter", -0.9, "bow"), "servant": W("woman_b", 1.6, "point", -1)},
                 "extras": [P("campfire", 0.4, 0.0, -0.3, 0.6, name="fire"), P("rooster", 3.2, 1.9, 0.4, 0.5, name="rooster", flip=-1)]}], (0.4, 3.6, 8.0),
     [{"do": "gesture", "who": "servant", "arm": 1.6, "at": 0.3, "over": 0.8}, {"do": "appear", "who": "rooster", "at": 2.2, "over": 0.5},
      {"do": "swap", "from": "peter", "to": "peter_weeps", "at": 3.0, "over": 0.8}], 5.5, bed="fire", mood="sorrow", sfx=[("crackle", 0.2)])
P, W = _stage("palace")
_add("trial_pilate", "passion", "Behold the man: before Pilate", "John 19:1-16",
     ["palace", {"decree": False, "throne": True, "cast": {"jesus": W("jesus", -0.8, "stand"), "pilate": W("rich_man", 2.8, "point", -1), "soldier": W("soldier", -2.4, "stand")},
                 "extras": [P("crown_of_thorns", -0.8, 1.62, -0.15, 0.36, name="thorns"), P("basin", 1.5, 0.0, -0.3, 0.7, name="basin")]}], (0.2, 2.8, 8.5),
     [{"do": "fall", "who": "thorns", "height": 1.4, "at": 0.6, "over": 1.0}, {"do": "gesture", "who": "pilate", "arm": 0.7, "head": 0.3, "at": 2.6, "over": 1.2}],
     5.5, bed="crowd", mood="sorrow")
P, W = _stage("jerusalem")
_add("carrying_cross", "passion", "The way of the cross", "John 19:16-17",
     ["jerusalem", {"time": "day", "cast": {"jesus": W("jesus", -1.6, "bow"), "soldier": W("soldier", -3.2, "walk"), "woman": W("mary", 1.9, "pray", -1)},
                    "extras": [P("cross", -1.9, 0.1, 0.1, 0.62, name="cross", tilt=-0.9)]}], (0.0, 3.2, 9.0),
     [{"do": "walk", "who": ["jesus", "soldier"], "by": 1.2, "at": 0.0, "over": 6.0}, {"do": "move", "who": "cross", "by": [1.2, 0.0], "at": 0.0, "over": 6.0}],
     6.0, bed="crowd", mood="sorrow")
P, W = _stage("golgotha")
_add("crucifixion", "passion", "It is finished: darkness over the land", "Luke 23:44-46",
     ["golgotha", {"time": "dusk", "cast": {"mary": W("mary", -1.9, "pray"), "john": W("john", -2.7, "stand")}}], (0.0, 4.0, 11.0, 1.05),
     [{"do": "light", "key": "exposure", "from": 0.6, "to": -0.9, "at": 0.8, "over": 3.4}, {"do": "quake", "at": 3.6, "over": 1.4, "amount": 0.05}],
     6.5, bed="wind", mood="sorrow", sfx=[("rumble", 3.6), ("thunder", 4.0)])
P, W = _stage("temple_court")
_add("veil_torn", "passion", "The curtain of the temple is torn in two", "Matthew 27:51",
     ["temple_court", {"time": "night", "cast": {}, "extras": [P("veil", 0.0, 0.0, 0.3, 1.0, name="veil"),
                                                               P("presence", 0.0, 5.6, 0.5, 1.0, name="holy light", length=6.4, width=1.4, power=0.6)]}],
     (0.0, 3.9, 9.0), [{"do": "quake", "at": 0.5, "over": 1.4, "amount": 0.05}, {"do": "move", "who": "veil.left", "by": [-1.5, 0.0], "at": 0.9, "over": 1.6},
                       {"do": "move", "who": "veil.right", "by": [1.5, 0.0], "at": 0.9, "over": 1.6},
                       {"do": "glow", "who": "holy light", "from": 0.0, "to": 1.0, "at": 1.2, "over": 2.0}], 5.5, bed="wind", mood="glory",
     sfx=[("rumble", 0.5), ("swell", 1.2)])
P, W = _stage("garden")
_add("burial", "passion", "Laid in a new tomb", "John 19:38-42",
     ["garden", {"time": "dusk", "tomb": "open", "cast": {"joseph": W("rich_man", 2.8, "carry"), "nicodemus": W("pharisee", 1.6, "carry"), "mary": W("woman", 0.2, "pray")},
                 "extras": [P("linen", 2.3, 0.75, -0.1, 0.9, name="body")]}], (2.8, 3.5, 9.0),
     [{"do": "walk", "who": ["joseph", "nicodemus"], "by": 1.4, "at": 0.3, "over": 3.4}, {"do": "move", "who": "body", "by": [1.4, 0.0], "at": 0.3, "over": 3.4},
      {"do": "glow", "who": "tomb.light", "from": 0.0, "to": 0.0, "at": 0.0, "over": 0.1}], 5.5, bed="wind", mood="sorrow")

# ============================================================================== resurrection
_add("stone_rolled_away", "resurrection", "The stone is rolled away", "Matthew 28:1-4",
     ["garden", {"time": "dawn", "tomb": "rising"}], (4.0, 3.6, 8.5, 0.85),
     [{"do": "glow", "who": "tomb.light", "from": 0.0, "to": 1.0, "at": 0.8, "over": 2.2},
      {"do": "turn", "who": "tomb.stone", "angle": -1.8, "roll": 1.6, "at": 0.8, "over": 2.2}, {"do": "quake", "at": 0.6, "over": 1.4, "amount": 0.045}],
     5.5, bed="day", mood="glory", sfx=[("rumble", 0.6), ("stone", 0.8), ("swell", 1.4)])
_add("empty_tomb_women", "resurrection", "He is not here; he is risen", "Luke 24:1-8",
     ["garden", {"time": "dawn", "tomb": "open", "cast": {"mary": W("woman", 0.6, "walk"), "salome": W("woman_b", -0.4, "carry")},
                 "extras": [P("angel", 3.4, 0.5, 1.4, 0.9, name="angel")]}], (2.6, 3.5, 9.0),
     [{"do": "walk", "who": ["mary", "salome"], "by": 1.3, "at": 0.0, "over": 2.6}, {"do": "appear", "who": "angel", "at": 2.4, "over": 1.0}],
     5.5, bed="day", mood="wonder", sfx=[("swell", 2.4)])
_add("mary_magdalene_garden", "resurrection", "Mary! Rabboni!", "John 20:11-18",
     ["garden", {"time": "dawn", "tomb": "open", "cast": {"mary": W("woman", 0.2, "bow"), "mary_turns": W("woman", 0.2, "kneel", -1), "jesus": W("jesus", -1.8, "teach")}}],
     (-0.4, 3.4, 8.5), [{"do": "appear", "who": "jesus", "at": 0.6, "over": 1.2}, {"do": "swap", "from": "mary", "to": "mary_turns", "at": 2.4, "over": 0.8}],
     5.5, bed="day", mood="joy", sfx=[("shimmer", 2.4)])
P, W = _stage("road")
_add("emmaus_road", "resurrection", "Did not our hearts burn within us: the road to Emmaus", "Luke 24:13-32",
     ["road", {"time": "dusk", "family": False, "cast": {"jesus": W("jesus", -0.6, "teach"), "cleopas": W("disciple", -1.6, "walk"), "friend": W("disciple_b", 0.5, "walk")}}],
     (0.0, 3.7, 9.0), [{"do": "walk", "who": ["jesus", "cleopas", "friend"], "by": 1.5, "at": 0.0, "over": 6.0}], 6.0, bed="wind", mood="journey")
P, W = _stage("upper_room")
_add("emmaus_bread", "resurrection", "Known in the breaking of the bread", "Luke 24:28-35",
     ["upper_room", {"window": "night", "served": True, "cast": {"jesus": W("jesus", 0.0, "teach"), "cleopas": W("disciple", -1.4, "sit"), "friend": W("disciple_b", 1.4, "sit", -1)}}],
     (0.0, 3.3, 7.5), [{"do": "gesture", "who": "jesus", "arm": 1.8, "back": 1.8, "at": 0.4, "over": 1.2}, {"do": "vanish", "who": "jesus", "at": 2.6, "over": 0.8}],
     5.0, bed="room", mood="wonder", sfx=[("shimmer", 2.6)], tall=(0.0, 3.9, 9.0))
_add("thomas_believes", "resurrection", "My Lord and my God", "John 20:24-29",
     ["upper_room", {"window": "night", "served": False, "cast": {"jesus": W("jesus", 0.6, "reach", -1, -1.0, -0.3), "thomas": W("disciple_c", -0.9, "stand", 1, -1.0, -0.3),
                                                                 "thomas_kneels": W("disciple_c", -0.9, "kneel", 1, -1.0, -0.3)}}], (0.0, 3.2, 7.5),
     [{"do": "appear", "who": "jesus", "at": 0.4, "over": 1.0}, {"do": "swap", "from": "thomas", "to": "thomas_kneels", "at": 2.6, "over": 0.8}],
     5.0, bed="room", mood="wonder", sfx=[("swell", 0.4)])
P, W = _stage("sea")
_add("breakfast_on_shore", "resurrection", "Come and have breakfast", "John 21:1-14",
     ["sea", {"time": "dawn", "boat": True, "shore": True, "sail": False, "cast": {"jesus": W("jesus", -1.6, "sit"), "peter": W("peter", 0.9, "walk", -1)},
              "extras": [P("campfire", -0.6, 0.0, -0.1, 0.7, name="fire"), P("fish", -0.5, 0.75, -0.15, 0.5, name="fish"), P("bread", 0.1, 0.0, -0.2, 0.7, name="bread")]}],
     (-0.2, 3.3, 8.5), [{"do": "walk", "who": "peter", "by": -0.6, "at": 0.4, "over": 2.0}, {"do": "gesture", "who": "jesus", "arm": 1.3, "at": 2.2, "over": 1.0}],
     5.0, bed="sea", mood="peace", sfx=[("crackle", 0.2)], tall=(-0.2, 4.1, 10.5))
P, W = _stage("mountain")
_add("great_commission", "resurrection", "Go and make disciples of all nations", "Matthew 28:16-20",
     ["mountain", {"time": "day", "cast": {"jesus": W("jesus", 0.8, "teach", -1), "peter": W("peter", -0.8, "kneel"), "john": W("john", -1.7, "stand"),
                                          "disciple": W("disciple", -2.6, "kneel", 1, 0.2)}}], (-0.4, 3.9, 9.0),
     [{"do": "gesture", "who": "jesus", "arm": 2.0, "back": 1.4, "at": 0.6, "over": 1.4}], 5.5, bed="wind", mood="glory")
_add("ascension", "resurrection", "Taken up, and a cloud hid him from their sight", "Acts 1:6-11",
     ["mountain", {"time": "day", "glory_at": [0.0, 9.5], "cast": {"jesus": W("jesus", 0.0, "praise"), "peter": W("peter", -1.9, "praise"), "john": W("john", 1.8, "praise", -1)},
                   "extras": [P("cloud", 0.0, 4.9, 3.0, 1.6, name="cloud")]}], (0.0, 4.6, 11.0, 1.12),
     [{"do": "rise", "who": "jesus", "height": 4.6, "at": 0.8, "over": 3.2}, {"do": "light", "key": "glory", "from": 0.0, "to": 0.8, "at": 0.4, "over": 2.6},
      {"do": "gather", "who": "cloud", "from": [5.0, 0.0], "at": 1.4, "over": 2.4}], 6.0, bed="wind", mood="glory", sfx=[("swell", 0.6), ("choir", 1.6)])
P, W = _stage("upper_room")
_add("pentecost", "resurrection", "Tongues as of fire: Pentecost", "Acts 2:1-4",
     ["upper_room", {"window": "day", "served": False, "cast": {"peter": W("peter", 0.0, "praise"), "john": W("john", -1.1, "praise"), "mary": W("mary", 1.1, "pray", -1),
                                                               "disciple": W("disciple", -2.2, "praise"), "disciple_b": W("disciple_b", 2.2, "praise", -1)},
                     "extras": [P("tongues_of_fire", 0.0, 2.2, 0.0, 1.0, name="flames", count=5, spacing=1.1)]}], (0.0, 3.6, 8.5),
     [{"do": "fall", "who": "flames", "height": 3.0, "at": 0.8, "over": 1.6}, {"do": "glow", "who": "flames", "from": 0.0, "to": 1.0, "at": 0.8, "over": 1.4},
      {"do": "quake", "at": 0.3, "over": 1.2, "amount": 0.02}], 5.5, bed="wind", mood="glory", sfx=[("whoosh", 0.3), ("swell", 1.0)],
     tall=(0.0, 4.2, 10.0))

# ============================================================================== acts
P, W = _stage("temple_court")
_add("lame_man_walks", "acts", "Silver and gold I do not have: rise and walk", "Acts 3:1-10",
     ["temple_court", {"time": "day", "cast": {"peter": W("peter", -1.2, "reach"), "john": W("john", -2.2, "stand"), "lame": W("wrapped", 0.4, "sit", -1),
                                              "walking": W("middle", 0.4, "praise", -1)}}], (-0.2, 3.1, 7.5),
     [{"do": "gesture", "who": "peter", "arm": 1.3, "at": 0.4, "over": 0.9}, {"do": "swap", "from": "lame", "to": "walking", "at": 1.8, "over": 0.9},
      {"do": "walk", "who": "walking", "by": 1.2, "at": 2.9, "over": 1.8}], 5.0, bed="crowd", mood="joy", sfx=[("shimmer", 1.8)])
P, W = _stage("jerusalem")
_add("stephen_stoned", "acts", "I see heaven opened: Stephen", "Acts 7:54-60",
     ["jerusalem", {"time": "day", "cast": {"stephen": W("youth", 0.0, "kneel"), "saul": W("pharisee", 3.0, "stand", -1)},
                    "extras": [P("stones", -2.6, 0.0, -0.2, 0.8, name="rocks", count=5), P("presence", 0.0, 6.0, 0.4, 1.0, name="open heaven", length=6.6, width=1.3, power=0.55)]}],
     (0.2, 3.7, 9.0), [{"do": "glow", "who": "open heaven", "from": 0.0, "to": 1.0, "at": 0.5, "over": 2.0}, {"do": "gesture", "who": "stephen", "head": -0.4, "arm": 2.2, "at": 1.0, "over": 1.2}],
     5.5, bed="crowd", mood="glory", sfx=[("swell", 0.5)])
P, W = _stage("road")
_add("damascus_road", "acts", "Saul, Saul: the light on the road to Damascus", "Acts 9:1-9",
     ["road", {"time": "day", "family": False, "cast": {"saul": W("pharisee", -0.4, "walk"), "saul_down": W("pharisee", 0.2, "prostrate")},
               "extras": [P("presence", 0.2, 6.0, 0.3, 1.0, name="light", length=6.8, width=2.2, power=0.9), P("horse", -1.7, 0.0, 0.2, 0.9, name="horse")]}],
     (0.0, 4.0, 9.5), [{"do": "glow", "who": "light", "from": 0.0, "to": 1.0, "at": 1.0, "over": 0.35}, {"do": "swap", "from": "saul", "to": "saul_down", "at": 1.1, "over": 0.6},
                       {"do": "light", "key": "exposure", "from": 0.0, "to": 0.9, "at": 1.0, "over": 0.5}, {"do": "shake", "who": "horse", "amount": 0.05, "at": 1.0, "over": 1.0}],
     5.5, bed="desert", mood="glory", sfx=[("swell", 0.9), ("thunder", 1.0)])
P, W = _stage("river")
_add("philip_ethiopian", "acts", "Here is water: Philip and the Ethiopian", "Acts 8:26-39",
     ["river", {"time": "day", "cast": {"philip": _stage("river_bank")[1]("disciple", -1.2, "teach"), "official": _stage("river_bank")[1]("magus", 0.1, "stand", -1)},
                "extras": [_stage("river_bank")[0]("chariot", 2.0, 0.0, 0.1, 0.8, name="chariot", flip=-1), _stage("river_bank")[0]("scroll", -0.55, 0.55, -0.1, 0.16, name="scroll")]}],
     (0.4, 3.0, 8.5), [{"do": "gesture", "who": "philip", "arm": 1.5, "at": 0.5, "over": 1.0}, {"do": "gesture", "who": "official", "arm": 1.6, "at": 2.0, "over": 1.0}],
     5.0, bed="river", mood="joy")
P, W = _stage("prison")
_add("peter_freed", "acts", "The chains fall off: an angel frees Peter", "Acts 12:5-11",
     ["prison", {"cast": {"peter": W("peter", -0.6, "lie"), "peter_up": W("peter", -0.6, "stand")},
                 "extras": [P("chains", -0.6, 0.0, -0.2, 0.8, name="chains"), P("angel", 1.6, 0.6, 0.2, 0.9, name="angel")]}], (0.2, 3.3, 8.0),
     [{"do": "appear", "who": "angel", "at": 0.5, "over": 1.0}, {"do": "collapse", "who": ["chains.left", "chains.right"], "drop": 0.2, "tip": 0.9, "at": 1.8, "over": 0.5},
      {"do": "swap", "from": "peter", "to": "peter_up", "at": 2.2, "over": 0.8}], 5.5, bed="room", mood="wonder", sfx=[("swell", 0.5), ("chains", 1.8)])
_add("paul_silas_prison", "acts", "Singing at midnight: the prison shakes", "Acts 16:25-34",
     ["prison", {"cast": {"paul": W("prophet", -0.9, "praise"), "silas": W("disciple", 0.5, "praise", -1)},
                 "extras": [P("chains", -0.2, 0.0, -0.2, 0.9, name="chains")]}], (0.0, 3.3, 8.0),
     [{"do": "quake", "at": 1.4, "over": 2.0, "amount": 0.07}, {"do": "collapse", "who": ["chains.left", "chains.right"], "drop": 0.2, "tip": 1.0, "at": 2.2, "over": 0.6}],
     5.5, bed="room", mood="glory", sfx=[("rumble", 1.4), ("chains", 2.3)])
P, W = _stage("sea")
_add("paul_shipwreck", "acts", "Not one of you will be lost: the shipwreck", "Acts 27:13-44",
     ["sea", {"time": "storm", "boat": True, "shore": False, "cast": {"paul": {"kind": "prophet", "pose": "praise", "x": 0.6}}}], (0.5, 4.2, 11.5),
     [{"do": "waves", "from": 0.8, "to": 1.0, "at": 0.0, "over": 4.0}, {"do": "flash", "times": [0.9, 2.6, 4.4]}], 6.0, bed="storm", mood="tension",
     sfx=[("thunder", 0.9), ("thunder", 2.6), ("thunder", 4.4)], overlay="rain")
P, W = _stage("room")
_add("paul_writes", "acts", "Paul writes from prison", "Philippians 1:12-14; 2 Timothy 4:6-8",
     ["prison", {"cast": {"paul": _stage("prison")[1]("prophet", -0.6, "sit")},
                 "extras": [_stage("prison")[0]("scroll", 0.9, 0.0, -0.2, 0.3, name="letter"), _stage("prison")[0]("candle", 1.7, 0.0, -0.1, 0.7, name="candle")]}],
     (0.2, 3.0, 6.5), [{"do": "gesture", "who": "paul", "arm": 1.0, "head": 0.3, "at": 0.5, "over": 1.4}, {"do": "grow", "who": "letter", "at": 1.0, "over": 2.4}],
     5.0, bed="room", mood="prayer")
P, W = _stage("field")
_add("armor_of_god", "acts", "Put on the full armour of God", "Ephesians 6:10-17",
     ["field", {"time": "dawn", "crop": "meadow", "cast": {"believer": W("soldier", 0.0, "stand")},
                "extras": [P("shield", -1.1, 0.3, -0.1, 1.0, name="armor shield"), P("sword", 1.2, 0.2, -0.1, 1.0, name="armor sword", angle=0.0)]}], (0.0, 3.3, 7.0),
     [{"do": "appear", "who": "armor", "at": 0.6, "over": 0.7, "stagger": 0.8}, {"do": "light", "key": "exposure", "from": -0.4, "to": 0.3, "at": 0.4, "over": 3.0}],
     5.0, bed="wind", mood="glory", sfx=[("shimmer", 0.6)])

# ============================================================================== revelation
P, W = _stage("heaven")
_add("door_knock", "revelation", "Behold, I stand at the door and knock", "Revelation 3:20",
     ["street", {"cast": {"jesus": _stage("street")[1]("jesus", -1.0, "reach")},
                 "extras": [_stage("street")[0]("door", 0.5, 0.0, 0.3, 1.0, name="door"),
                            _stage("street")[0]("presence", -1.0, 5.4, 0.2, 1.0, name="light", length=5.2, width=1.2, power=0.45)]}], (0.0, 3.8, 8.0),
     [{"do": "gesture", "who": "jesus", "arm": 1.7, "at": 0.4, "over": 0.5}, {"do": "shake", "who": "door", "amount": 0.012, "at": 1.0, "over": 0.5},
      {"do": "glow", "who": "light", "from": 0.2, "to": 1.0, "at": 1.4, "over": 2.4}], 5.0, bed="night", mood="prayer", sfx=[("door", 1.0), ("door", 1.35)])
_add("throne_room", "revelation", "A throne stood in heaven", "Revelation 4:1-11",
     ["heaven", {"throne": True, "host": True}], (0.0, 5.0, 14.0), [{"do": "light", "key": "host", "from": 0.0, "to": 1.0, "at": 0.6, "over": 3.0}],
     6.0, bed="heaven", mood="glory", sfx=[("choir", 0.5)])
_add("lamb_and_scroll", "revelation", "Worthy is the Lamb: the sealed scroll", "Revelation 5:1-10",
     ["heaven", {"throne": True, "extras": [P("sheep", -0.4, 0.0, 0.0, 1.3, name="lamb", lamb=True), P("scroll", 1.3, 0.1, 0.0, 0.3, name="scroll", sealed=True),
                                            P("halo", 0.05, 0.7, 0.1, 1.0, name="halo")]}], (0.3, 3.5, 8.0),
     [{"do": "pulse", "who": "halo", "amount": 0.08}, {"do": "glow", "who": "halo", "from": 0.2, "to": 1.0, "at": 0.4, "over": 2.4},
      {"do": "move", "who": "scroll", "by": [-0.7, 0.0], "at": 2.0, "over": 1.8}], 5.5, bed="heaven", mood="glory", sfx=[("choir", 0.4)])
_add("four_horsemen", "revelation", "The four horsemen", "Revelation 6:1-8",
     ["desert", {"time": "dusk", "extras": [_stage("desert")[0]("horse", -4.6 + 1.5 * i, 0.0, 0.5 - 0.15 * i, 1.0, name=f"horse {i}", roles=roles)
                                            for i, roles in enumerate((("white_robe", "white_robe_shade", "wool_dark"), ("crimson", "crimson_dark", "hair"),
                                                                       ("ink", "storm_dark", "hair"), ("sage", "sage_dark", "wool_dark")))]}], (0.0, 3.6, 10.0),
     [{"do": "walk", "who": "horse", "by": 2.4, "at": 0.0, "over": 5.5, "stagger": 0.1}, {"do": "flash", "times": [1.4, 3.6]}], 5.5, bed="storm", mood="tension",
     sfx=[("thunder", 1.4), ("thunder", 3.6), ("drum", 0.2)])
_add("seven_trumpets", "revelation", "The seventh trumpet", "Revelation 8:1-6; 11:15",
     ["heaven", {"extras": [P("angel", -2.0 + 2.0 * i, 1.0 + 0.5 * (i % 2), 1.0 + 0.4 * i, 0.7, name=f"herald {i}") for i in range(3)]
                 + [P("trumpet", -1.6 + 2.0 * i, 2.5 + 0.5 * (i % 2), 0.8 + 0.4 * i, 0.6, name=f"horn {i}") for i in range(3)]}], (0.0, 4.4, 10.5),
     [{"do": "appear", "who": "herald", "at": 0.3, "over": 0.8, "stagger": 0.5}, {"do": "appear", "who": "horn", "at": 0.9, "over": 0.5, "stagger": 0.5},
      {"do": "quake", "at": 2.6, "over": 1.6, "amount": 0.02}], 5.5, bed="heaven", mood="glory", sfx=[("shofar", 1.0), ("shofar", 2.6)])
_add("woman_and_dragon", "revelation", "The great sign: the woman and the dragon", "Revelation 12:1-9",
     ["heaven", {"cast": {"woman": W("mary", -1.6, "praise")}, "extras": [P("halo", -1.57, 1.0, 0.3, 1.6, name="crown of stars"), P("dragon", 2.2, 2.2, 1.6, 0.9, name="dragon", flip=-1)]}],
     (0.2, 4.4, 10.5), [{"do": "gather", "who": "dragon", "from": [7.0, 2.0], "at": 0.3, "over": 2.0}, {"do": "collapse", "who": "dragon", "drop": 8.0, "tip": 1.2, "at": 3.2, "over": 1.6},
                        {"do": "pulse", "who": "crown of stars", "amount": 0.08}], 5.5, bed="heaven", mood="tension", sfx=[("thunder", 3.2)])
_add("babylon_falls", "revelation", "Fallen, fallen is Babylon the great", "Revelation 18:1-10",
     ["desert", {"time": "dusk", "extras": [P("tower", -0.8, 0.0, 2.0, 0.8, name="babylon tower")] + [
         P("column", 0.8 + 0.7 * i, 0.0, 1.6, 0.5, name=f"babylon hall {i}", height=3.0 + 0.4 * (i % 2)) for i in range(4)]}], (0.4, 3.9, 10.5),
     [{"do": "shake", "who": "babylon", "amount": 0.04, "at": 0.5, "over": 1.2}, {"do": "collapse", "who": ["babylon tower.levels", "babylon hall"], "drop": 4.0, "tip": 0.7, "at": 1.6, "over": 1.3, "stagger": 0.14},
      {"do": "quake", "at": 1.4, "over": 2.2, "amount": 0.06}], 5.5, bed="wind", mood="tension", sfx=[("rumble", 1.4), ("drop", 2.6)])
_add("new_jerusalem", "revelation", "The holy city coming down out of heaven", "Revelation 21:1-5",
     ["heaven", {"extras": [P("new_jerusalem", 0.0, 1.2, 4.0, 1.5, name="city")]}], (0.0, 4.6, 12.0),
     [{"do": "fall", "who": "city", "height": 6.0, "at": 0.4, "over": 3.6}, {"do": "glow", "who": "city", "from": 0.3, "to": 1.0, "at": 0.4, "over": 3.4}],
     6.0, bed="heaven", mood="glory", sfx=[("swell", 0.4), ("choir", 1.4)])
_add("river_of_life", "revelation", "The river of the water of life and the tree of life", "Revelation 22:1-5",
     ["river", {"time": "day", "extras": [_stage("river_bank")[0]("leafy_tree", -2.0, 0.0, 0.0, 1.3, name="tree of life", fruit=True, fruit_role="gold"),
                                         _stage("river_bank")[0]("leafy_tree", 2.1, 0.0, 0.1, 1.1, name="tree b", fruit=True, fruit_role="gold", flip=-1),
                                         P("presence", 0.0, 6.4, 2.0, 1.0, name="throne light", length=7.0, width=2.0, power=0.5)]}], (0.0, 3.2, 9.5),
     [{"do": "glow", "who": "throne light", "from": 0.2, "to": 1.0, "at": 0.4, "over": 3.0}, {"do": "sway", "who": "tree", "amount": 0.015}], 5.5, bed="river", mood="peace")
_add("no_more_tears", "revelation", "He will wipe away every tear", "Revelation 21:3-4",
     ["heaven", {"cast": {"jesus": W("jesus", 0.6, "reach", -1), "weeper": W("woman", -0.8, "bow"), "comforted": W("woman", -0.8, "stand")}}], (0.0, 3.7, 8.0),
     [{"do": "walk", "who": "jesus", "by": -0.5, "at": 0.3, "over": 1.6}, {"do": "swap", "from": "weeper", "to": "comforted", "at": 2.4, "over": 0.9}],
     5.5, bed="heaven", mood="peace", sfx=[("shimmer", 2.4)])

# ============================================================================== devotion
P, W = _stage("room")
_add("prayer_at_night", "devotion", "A prayer in the night", "Psalm 4:8; Matthew 6:6",
     ["room", {"window": "night", "bed": True, "lamp": 0.5, "cast": {"believer": W("dreamer", -1.0, "pray")},
               "extras": [P("candle", 0.6, 0.0, -0.2, 0.8, name="candle"), P("presence", -1.0, 5.2, 0.3, 1.0, name="light", length=5.0, width=1.0, power=0.35)]}],
     (0.0, 3.1, 7.0), [{"do": "glow", "who": "light", "from": 0.0, "to": 1.0, "at": 1.0, "over": 3.0}], 5.5, bed="room", mood="prayer")
_add("open_bible", "devotion", "The word that gives light", "Psalm 119:130",
     ["room", {"window": "day", "bed": False, "extras": [P("book", 0.0, 0.82, -0.2, 0.62, name="book", glow=1.0), P("table", 0.0, 0.0, 0.0, 0.6, name="desk", served=False),
                                                        P("candle", 1.7, 0.0, -0.1, 0.9, name="candle")]}], (0.0, 3.2, 6.0),
     [{"do": "glow", "who": "book", "from": 0.15, "to": 1.0, "at": 0.5, "over": 2.6}], 5.0, bed="room", mood="prayer", sfx=[("shimmer", 0.6)])
_add("clean_heart", "devotion", "Create in me a clean heart", "Psalm 51:10; Ezekiel 36:26",
     ["heaven", {"extras": [P("heart", 0.0, 1.9, -0.6, 1.8, name="stone heart", role="tomb_stone"), P("heart", 0.0, 1.9, -0.6, 1.8, name="new heart", glow=1.0)]}],
     (0.0, 4.6, 7.5), [{"do": "swap", "from": "stone heart", "to": "new heart", "at": 1.4, "over": 1.2}, {"do": "pulse", "who": "new heart", "amount": 0.06, "period": 1.6}],
     5.0, bed="heaven", mood="prayer", sfx=[("heartbeat", 2.4), ("shimmer", 1.6)])
P, W = _stage("sea")
_add("anchor_of_hope", "devotion", "Hope as an anchor for the soul", "Hebrews 6:19",
     ["sea", {"time": "storm", "boat": True, "shore": False, "extras": [["anchor", {"x": -0.6, "z": -0.6, "depth": -1.0, "scale": 1.0, "name": "anchor"}],
                                                                       ["stream", {"x": -0.6, "z": 3.1, "depth": -0.9, "scale": 1.0, "name": "rope", "role": "wood_light", "light": "straw", "length": 2.1, "width": 0.07}]]}],
     (0.2, 3.2, 10.0), [{"do": "waves", "from": 1.0, "to": 0.5, "at": 0.0, "over": 5.0}, {"do": "flash", "times": [1.2]}], 5.5, bed="storm", mood="peace",
     sfx=[("thunder", 1.2)], tall=(0.0, 2.6, 12.5))
P, W = _stage("hill")
_add("church_at_dawn", "devotion", "Sunday morning: the bell calls to worship", "Psalm 122:1",
     ["hill", {"time": "dawn", "cast": {}, "flock": None, "fire": False, "with_town": False, "sun_at": [3.4, 6.0],
               "extras": [P("church", 0.2, 0.0, 1.4, 1.1, name="church"), P("bell", -0.79, 1.45, 1.2, 0.3, name="bell")]}], (0.0, 4.2, 10.5),
     [{"do": "sway", "who": "bell.bell", "amount": 0.5, "period": 1.5}], 5.5, bed="day", mood="dawn", sfx=[("bell", 0.4), ("bell", 1.9), ("bell", 3.4)])
P, W = _stage("room")
_add("candle_and_cross", "devotion", "A light shines in the darkness", "John 1:5",
     ["room", {"window": "night", "bed": False, "lamp": 0.1, "extras": [P("cross", 0.0, 0.2, 0.6, 0.5, name="cross"), P("candle", -1.1, 0.0, -0.2, 0.9, name="candle a"),
                                                                       P("candle", 1.1, 0.0, -0.2, 0.75, name="candle b")]}], (0.0, 3.2, 6.5),
     [{"do": "glow", "who": "candle", "from": 0.0, "to": 1.0, "at": 0.6, "over": 1.4, "stagger": 0.9}], 5.0, bed="room", mood="prayer")
_add("stained_glass_light", "devotion", "Morning light through the church window", "Psalm 27:4",
     ["room", {"window": "day", "bed": False, "lamp": 0.3, "cast": {"believer": W("woman", -1.6, "pray")},
               "extras": [P("stained_glass", 0.9, 0.9, 0.9, 1.0, name="window", lit=1.0)]}], (0.0, 3.5, 7.5),
     [{"do": "glow", "who": "window", "from": 0.15, "to": 1.0, "at": 0.5, "over": 3.0}], 5.5, bed="room", mood="dawn", sfx=[("choir", 1.0)])
P, W = _stage("garden")
_add("grave_and_hope", "devotion", "Where, O death, is your sting?", "1 Corinthians 15:54-57",
     ["garden", {"time": "dawn", "cast": {"mourner": W("widow", -1.2, "kneel"), "mourner_up": W("widow", -1.2, "stand")},
                 "extras": [P("gravestone", 0.5, 0.0, 0.1, 1.0, name="stone"), P("lilies", 1.4, 0.0, -0.1, 1.0, name="lilies"),
                            P("presence", 0.5, 5.6, 0.4, 1.0, name="light", length=5.6, width=1.4, power=0.5)]}], (0.0, 3.4, 8.0),
     [{"do": "glow", "who": "light", "from": 0.0, "to": 1.0, "at": 0.8, "over": 2.6}, {"do": "grow", "who": "lilies", "at": 1.6, "over": 1.6},
      {"do": "swap", "from": "mourner", "to": "mourner_up", "at": 3.4, "over": 0.9}], 6.0, bed="day", mood="dawn", sfx=[("swell", 0.8)])
P, W = _stage("field")
_add("wedding_blessing", "devotion", "What God has joined together", "Mark 10:6-9; Ruth 1:16-17",
     ["field", {"time": "day", "crop": "lilies", "cast": {"groom": W("youth", -0.7, "reach"), "bride": W("queen", 0.7, "reach", -1)},
                "extras": [P("rings", 0.0, 1.5, 0.2, 1.7, name="rings")]}], (0.0, 3.5, 7.5),
     [{"do": "fall", "who": "rings", "height": 3.0, "at": 0.6, "over": 1.8}, {"do": "pulse", "who": "rings", "amount": 0.05}], 5.0, bed="day", mood="joy",
     sfx=[("bell", 2.2)])
P, W = _stage("river")
_add("believers_baptism", "devotion", "Buried with him in baptism, raised to new life", "Romans 6:3-4",
     ["river", {"time": "dawn", "presence_at": 0.2, "cast": {"pastor": W("disciple", -0.8, "reach"), "believer": W("youth", 0.3, "stand", -1)}}], (0.0, 3.8, 9.0),
     [{"do": "gather", "who": "believer", "from": [0.0, -1.3], "at": 1.0, "over": 1.6}, {"do": "light", "key": "presence", "from": 0.0, "to": 0.9, "at": 1.6, "over": 2.0}],
     5.5, bed="river", mood="joy", sfx=[("splash", 1.2), ("swell", 1.8)])


def story_index():
    """The moments grouped for the story guide: [(group title, [(name, title, reference)])]."""
    return [(GROUPS[key], [(name, data["title"], data["ref"]) for name, data in MOMENTS.items() if data["group"] == key])
            for key in GROUPS]
