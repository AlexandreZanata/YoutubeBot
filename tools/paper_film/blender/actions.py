"""Actions: the verbs any asset or person can perform inside a native shot.

A shot runs them with the native ``act``:

    "native": {"name": "act", "state": {"fire": 1.0}, "actions": [
        {"do": "appear", "who": "bread", "at": 1.0, "over": 0.5, "stagger": 0.25},   # the loaves multiply
        {"do": "light", "key": "presence", "from": 0.0, "to": 1.0, "at": 0.5, "over": 2.0},
    ]}

``who`` is a name or a list of names: a cast member ("peter"), an extra by its name or by the start of its
name ("bread" reaches "bread 0", "bread 1" ...), a thing the set itself made ("boat", "tomb", "ark"), or one
part of a thing ("tomb.stone", "veil.left", "tower.levels"). ``at`` is the second the action starts inside
the shot, ``over`` how long it takes, ``stagger`` the delay between one object and the next.

Every frame starts from the untouched scene and every verb adds its own change, so verbs combine freely:
walk + rise, shake + collapse, move + bob. Before ``at`` a verb shows its starting state; after
``at`` + ``over`` it holds its end state.
"""

import math

import props
from stage import CATALOG, depth_scale, lerp, smooth, wobble


def action(summary, options, uses):
    """Register a verb. ``uses`` lists Bible moments it fits, for the story guide."""
    def register(function):
        CATALOG.setdefault("actions", {})[function.__name__] = {"summary": summary, "options": options, "uses": uses,
                                                                 "function": function}
        return function
    return register


# ----------------------------------------------------------------------------- finding things

def roots(ctx, who):
    """The root objects named by ``who``. ``"name.part"`` reaches one part of a thing ("tomb.stone", "veil.left")."""
    import bpy

    def unwrap(value):
        if isinstance(value, dict):
            return [value["root"]] if "root" in value else []
        if isinstance(value, bpy.types.Object):
            return [value]
        if isinstance(value, (list, tuple)):
            return [obj for item in value for obj in unwrap(item)]
        return []

    found = []
    for name in ([who] if isinstance(who, str) else list(who)):
        head, _, tail = name.partition(".")
        if head in ctx["people"]:
            candidates = [ctx["people"][head]]
        else:
            candidates = [made for label, made in ctx["extras"].items() if label == head or label.startswith(head)]
            if not candidates and isinstance(ctx.get(head), (dict, list, tuple, bpy.types.Object)):
                candidates = [ctx[head]]
        hits = []
        for made in candidates:
            if tail:
                if not isinstance(made, dict) or tail not in made:
                    raise KeyError(f"{head!r} has no part called {tail!r}")
                hits += unwrap(made[tail])
            else:
                hits += unwrap(made)
        if not hits:
            hits = [obj for obj in bpy.data.objects if obj.parent is None and obj.name.startswith(name)]
        if not hits:
            raise KeyError(f"action target {name!r} is not in this shot: use a cast name, an extra's name or a set part")
        found += hits
    return found


def parts_of(ctx, name):
    """The full part dictionary of a person or an extra (arms, head, wings ...)."""
    if name in ctx["people"]:
        return ctx["people"][name]
    for label, made in ctx["extras"].items():
        if label == name or label.startswith(name):
            return made
    value = ctx.get(name)
    return value if isinstance(value, dict) else {}


def touch(ctx, obj):
    """Remember an object's untouched place, size, turn and colour the first time a verb uses it."""
    store = ctx.setdefault("_home", {})
    if obj.name not in store:
        store[obj.name] = (obj, tuple(obj.location), tuple(obj.scale), tuple(obj.rotation_euler), tuple(obj.color))
    return obj


def family(obj):
    yield obj
    for child in obj.children:
        yield from family(child)


def progress(act, seconds, index=0):
    start = act.get("at", 0.0) + act.get("stagger", 0.0) * index
    return smooth((seconds - start) / max(1e-3, act.get("over", 1.0)))


def unit(obj):
    """World units per canvas unit at the object's depth."""
    return depth_scale(obj["depth"] if "depth" in obj.keys() else obj.location.y)


def shift(ctx, obj, dx=0.0, dz=0.0):
    touch(ctx, obj)
    s = unit(obj)
    obj.location = (obj.location[0] + dx * s, obj.location[1], obj.location[2] + dz * s)


def resize(ctx, obj, kx, kz=None):
    touch(ctx, obj)
    kz = kx if kz is None else kz
    obj.scale = (obj.scale[0] * kx, obj.scale[1], obj.scale[2] * kz)


def rotate(ctx, obj, angle):
    touch(ctx, obj)
    obj.rotation_euler = (obj.rotation_euler[0], obj.rotation_euler[1] + angle, obj.rotation_euler[2])


def _pop(u):
    """A paper pop: grows a little past its size and settles."""
    if u <= 0.0:
        return 0.0001
    return 1.0 if u >= 1.0 else u * (1.0 + 0.9 * (1.0 - u) * math.sin(u * math.pi))


# ----------------------------------------------------------------------------- size

@action("Things pop into being one after another.",
        {"who": "names", "at": "start second", "over": "seconds per object", "stagger": "delay between objects"},
        ["loaves and fishes multiply", "the widow's oil jars fill the room", "manna on the ground", "stars at creation",
         "an angel appears", "a crowd gathers", "the risen Lord stands among them", "the fourth man in the fire"])
def appear(ctx, act, seconds, duration):
    for index, obj in enumerate(roots(ctx, act["who"])):
        resize(ctx, obj, _pop(progress(act, seconds, index)))


@action("Things shrink away to nothing.",
        {"who": "names", "at": "start", "over": "seconds", "stagger": "delay between objects"},
        ["the tempter departs", "Jesus vanishes from their sight at Emmaus", "the idol is gone", "the storm clouds leave",
         "the angel departs", "the hand that wrote is gone"])
def vanish(ctx, act, seconds, duration):
    for index, obj in enumerate(roots(ctx, act["who"])):
        resize(ctx, obj, max(0.0001, 1.0 - progress(act, seconds, index)))


@action("Things rise out of the ground from their base (or pour down, for a 'stream').",
        {"who": "names", "at": "start", "over": "seconds", "stagger": "delay"},
        ["the seed sprouts and the mustard tree grows", "Jonah's vine", "the wall of Jerusalem is rebuilt", "the tower of "
         "Babel rises", "the dry bones stand", "oil is poured", "water flows from the rock", "blood is brushed on the lintel"])
def grow(ctx, act, seconds, duration):
    for index, obj in enumerate(roots(ctx, act["who"])):
        u = progress(act, seconds, index)
        resize(ctx, obj, (0.55 + 0.45 * u) if u > 0 else 0.0001, max(0.0001, u))


# ----------------------------------------------------------------------------- place

@action("Slide to a new place.",
        {"who": "names", "by": "[dx, dz] in canvas units", "at": "start", "over": "seconds", "stagger": "delay"},
        ["the cloud moves on", "the veil is torn apart", "the lamp searches the house", "the basket drifts on the Nile",
         "the body is carried to the tomb", "someone sinks into the pit or the water", "the cross is carried"])
def move(ctx, act, seconds, duration):
    dx, dz = act.get("by", (0.0, 0.0))
    for index, obj in enumerate(roots(ctx, act["who"])):
        u = progress(act, seconds, index)
        shift(ctx, obj, dx * u, dz * u)


@action("Go up and, at the end, fade from sight.",
        {"who": "names", "height": "canvas units (default 6)", "fade": "False keeps it visible", "at": "start", "over": "seconds"},
        ["the ascension", "Elijah taken up", "smoke of the offering", "prayers like incense", "the angel returns to heaven"])
def rise(ctx, act, seconds, duration):
    for index, obj in enumerate(roots(ctx, act["who"])):
        u = progress(act, seconds, index)
        shift(ctx, obj, 0.0, act.get("height", 6.0) * u * u)
        if act.get("fade", True):
            resize(ctx, obj, max(0.0001, 1.0 - smooth((u - 0.6) / 0.4)))


@action("Come down from above and land with a small bounce; 'tip' also turns it as it falls.",
        {"who": "names", "height": "canvas units it falls from (default 7)", "tip": "radians it turns while falling",
         "at": "start", "over": "seconds", "stagger": "delay"},
        ["manna and quail", "fire from heaven on the altar", "seeds from the sower's hand", "the paralytic lowered through "
         "the roof", "Elijah's mantle", "tongues of fire", "the holy city comes down", "the crown of thorns"])
def fall(ctx, act, seconds, duration):
    for index, obj in enumerate(roots(ctx, act["who"])):
        u = progress(act, seconds, index)
        drop = (1.0 - u) ** 2 if u < 1.0 else 0.0
        landed = (seconds - act.get("at", 0.0) - act.get("stagger", 0.0) * index - act.get("over", 1.0)) / 0.35
        bounce = 0.05 * math.sin(min(1.0, max(0.0, landed)) * math.pi)
        shift(ctx, obj, 0.0, act.get("height", 7.0) * drop + bounce)
        if "tip" in act:
            rotate(ctx, obj, act["tip"] * (1.0 - u))


@action("Turn around its own base; 'roll' also carries it sideways like a wheel.",
        {"who": "names", "angle": "radians (positive leans toward +x)", "roll": "canvas units to travel", "at": "start",
         "over": "seconds", "stagger": "delay"},
        ["the stone rolled from the tomb", "a door opens", "the tables overturned in the temple", "the sheaves bow down",
         "the staff strikes the rock", "the sceptre is held out", "a sword is raised"])
def turn(ctx, act, seconds, duration):
    for index, obj in enumerate(roots(ctx, act["who"])):
        u = progress(act, seconds, index)
        rotate(ctx, obj, act.get("angle", 1.0) * u)
        shift(ctx, obj, act.get("roll", 0.0) * u, 0.0)


@action("Tremble in place for a while.",
        {"who": "names", "amount": "canvas units (default 0.04)", "at": "start", "over": "seconds"},
        ["the walls before they fall", "the guards shake with fear", "the bones rattle", "the door is knocked",
         "Belshazzar's knees", "a frightened horse"])
def shake(ctx, act, seconds, duration):
    start, span = act.get("at", 0.0), act.get("over", 1.0)
    envelope = smooth((seconds - start) / 0.25) * (1.0 - smooth((seconds - start - span) / 0.4))
    for index, obj in enumerate(roots(ctx, act["who"])):
        amount = act.get("amount", 0.04) * envelope
        shift(ctx, obj, amount * wobble(seconds, index * 1.3, 11.0), amount * wobble(seconds, index * 2.1 + 5.0, 13.0))


@action("Walk like a paper puppet: steady travel, a small bounce, swinging arms. Animals and things travel with the "
        "same small bounce.",
        {"who": "cast names, animals or things", "by": "canvas units to travel (negative = left)", "at": "start",
         "over": "seconds", "stagger": "delay"},
        ["follow me", "the road to Emmaus", "the prodigal comes home", "walking on the water", "the women go to the tomb",
         "Israel crosses on dry ground", "the animals enter the ark two by two", "the donkey carries the king into "
         "Jerusalem", "the wise men follow the star", "the herd rushes down the slope"])
def walk(ctx, act, seconds, duration):
    names = [act["who"]] if isinstance(act["who"], str) else list(act["who"])
    index = 0
    for name in names:
        parts = ctx["people"].get(name)
        for root in ([parts["root"]] if parts else roots(ctx, name)):
            start = act.get("at", 0.0) + act.get("stagger", 0.0) * index
            span = max(1e-3, act.get("over", duration))
            u = min(1.0, max(0.0, (seconds - start) / span))
            moving = 1.0 if 0.0 < u < 1.0 else 0.0
            step = (seconds - start) * 6.0 + index * 1.9
            shift(ctx, root, act.get("by", 2.0) * u, 0.035 * abs(math.sin(step)) * moving)
            if parts:
                lean = 0.09 if act.get("by", 2.0) * (1 if root.scale.x >= 0 else -1) >= 0 else -0.09
                rotate(ctx, root, (lean + 0.045 * math.sin(step)) * moving)
                if moving:
                    if "arm" in parts:
                        props.set_arm(parts["arm"], parts["arm"]["rest"] + 0.30 * math.sin(step))
                    if "arm_back" in parts:
                        props.set_arm(parts["arm_back"], parts["arm_back"]["rest"] - 0.30 * math.sin(step))
            else:
                rotate(ctx, root, 0.02 * math.sin(step) * moving)
            index += 1


@action("Fly along an arc from one point to another, beating wings if it has them.",
        {"who": "names", "from": "[x, z]", "to": "[x, z]", "arc": "extra height in the middle", "at": "start", "over": "seconds",
         "stagger": "delay"},
        ["the dove at the baptism", "the dove returns to the ark", "ravens bring bread", "the sling stone", "the eagle of "
         "Isaiah 40", "doves fly from the temple court", "birds nest in the mustard tree"])
def fly(ctx, act, seconds, duration):
    names = [act["who"]] if isinstance(act["who"], str) else list(act["who"])
    index = 0
    for name in names:
        made = parts_of(ctx, name)
        for obj in roots(ctx, name):
            u = progress(act, seconds, index)
            x0, z0 = act.get("from", (obj["x"], obj["z"] + 5.0))
            x1, z1 = act.get("to", (obj["x"], obj["z"]))
            x = lerp(x0, x1, u)
            z = lerp(z0, z1, u) + act.get("arc", 0.6) * math.sin(u * math.pi)
            shift(ctx, obj, x - obj["x"], z - obj["z"])
            index += 1
        beat = 0.5 * math.sin(seconds * 10.0 + index)
        for k, wing in enumerate((made.get("wings") or {}).values()):
            wing.rotation_euler = (0.0, beat * (1 if k == 0 else -0.8), 0.0)


@action("Break down: things drop, tip over and sink out of sight, one after another.",
        {"who": "names", "drop": "canvas units they fall (default 3)", "tip": "radians they tip (default 0.9)", "at": "start",
         "over": "seconds", "stagger": "delay"},
        ["the walls of Jericho", "the statue struck by the stone", "Dagon falls", "the house built on sand", "Samson brings "
         "down the pillars", "Babylon is fallen", "chains fall off", "the golden calf is thrown down", "the dragon is cast down"])
def collapse(ctx, act, seconds, duration):
    for index, obj in enumerate(roots(ctx, act["who"])):
        u = progress(act, seconds, index)
        side = 1 if index % 2 == 0 else -1
        shift(ctx, obj, side * 0.35 * u, -act.get("drop", 3.0) * u * u)
        rotate(ctx, obj, side * act.get("tip", 0.9) * u)


@action("Fly apart from a centre point, each thing along its own arc.",
        {"who": "names", "from": "x of the centre in canvas units (default: the middle of the group)",
         "reach": "canvas units (default 3)", "arc": "height of the hop (default 0.6)", "at": "start", "over": "seconds",
         "stagger": "delay"},
        ["the nations scattered at Babel", "coins fly from the money-changers' tables", "the sheep are scattered",
         "the disciples flee from the garden", "chaff driven by the wind"])
def scatter(ctx, act, seconds, duration):
    found = roots(ctx, act["who"])
    place = lambda obj: obj["x"] if "x" in obj.keys() else 0.0
    centre = act["from"] if "from" in act else sum(place(obj) for obj in found) / max(1, len(found))
    for index, obj in enumerate(found):
        u = progress(act, seconds, index)
        direction = (place(obj) - centre) or (0.5 if index % 2 else -0.5)
        direction = math.copysign(0.4 + min(1.0, abs(direction)), direction) * (1.0 + 0.12 * ((index * 7) % 5 - 2))
        shift(ctx, obj, direction * act.get("reach", 3.0) * u, act.get("arc", 0.6) * math.sin(u * math.pi))


@action("Come together: things start away from their place and arrive, one after another.",
        {"who": "names", "from": "[dx, dz] where each starts, relative to its place (default [-9, 0]: from the left edge)",
         "arc": "height of the path (default 0)", "at": "start", "over": "seconds", "stagger": "delay"},
        ["fish fill the net", "the twelve baskets are collected", "quail come to the camp", "the cloud covers the tent",
         "the swarm of locusts arrives", "the great fish comes", "someone comes up out of the water", "the moon rises"])
def gather(ctx, act, seconds, duration):
    dx, dz = act.get("from", (-9.0, 0.0))
    for index, obj in enumerate(roots(ctx, act["who"])):
        u = progress(act, seconds, index)
        shift(ctx, obj, dx * (1.0 - u), dz * (1.0 - u) + act.get("arc", 0.0) * math.sin(u * math.pi))


@action("Change a person's pose (or one thing into another): the first folds away and the second unfolds in its place. "
        "Put both at the same spot in the cast; the second stays hidden until the swap.",
        {"from": "name that is there at the start", "to": "name that takes its place", "at": "start", "over": "seconds (default 0.6)"},
        ["the lame man stands and walks", "the girl gets up", "Saul falls to the ground", "the staff becomes a serpent",
         "the prodigal kneels", "Goliath falls", "Peter weeps", "Thomas kneels", "a heart of stone becomes a heart of flesh",
         "the mourner stands"])
def swap(ctx, act, seconds, duration):
    start, span = act.get("at", 0.0), max(0.1, act.get("over", 0.6))
    u = min(1.0, max(0.0, (seconds - start) / span))
    for obj in roots(ctx, act["from"]):
        k = max(0.0001, 1.0 - smooth(u * 2.0))
        resize(ctx, obj, k, 0.6 + 0.4 * k if k > 0.001 else 0.0001)
    for obj in roots(ctx, act["to"]):
        resize(ctx, obj, _pop(smooth(u * 2.0 - 1.0)))


# ----------------------------------------------------------------------------- loops (they run for the whole shot)

@action("Float: a slow rise and fall with a slight rock, for the whole shot.",
        {"who": "names", "amount": "canvas units (default 0.08)", "period": "seconds per swell (default 3)", "tilt": "radians"},
        ["the ark on the flood", "the basket among the reeds", "an angel hovering", "the axe head floats", "a dove hovering",
         "seraphim above the throne"])
def bob(ctx, act, seconds, duration):
    for index, obj in enumerate(roots(ctx, act["who"])):
        phase = seconds * math.tau / act.get("period", 3.0) + index * 1.7
        shift(ctx, obj, 0.0, act.get("amount", 0.08) * math.sin(phase))
        rotate(ctx, obj, act.get("tilt", 0.03) * math.sin(phase * 0.8 + 0.6))


@action("Sway from the base like a tree in the wind, for the whole shot (or from 'at' for 'over' seconds).",
        {"who": "names", "amount": "radians (default 0.05)", "period": "seconds (default 2.6)", "at": "start", "over": "seconds"},
        ["a mighty rushing wind", "the trees of the field clap their hands", "a reed shaken by the wind", "the bell rings",
         "palm branches wave", "wheat in the breeze", "the serpent sways", "dancing before the calf"])
def sway(ctx, act, seconds, duration):
    start = act.get("at", 0.0)
    envelope = smooth((seconds - start) / 0.5)
    if "over" in act:
        envelope *= 1.0 - smooth((seconds - start - act["over"]) / 0.6)
    for index, obj in enumerate(roots(ctx, act["who"])):
        rotate(ctx, obj, act.get("amount", 0.05) * envelope * math.sin(seconds * math.tau / act.get("period", 2.6) + index * 1.1))


@action("Turn round and round, for the whole shot.",
        {"who": "names", "speed": "turns per second (default 0.25; negative turns the other way)", "counter": "True makes "
         "every second object turn the other way"},
        ["the potter's wheel", "Ezekiel's wheels", "the millstone", "chariot wheels", "the whirlwind", "the stone that "
         "struck the statue"])
def spin(ctx, act, seconds, duration):
    for index, obj in enumerate(roots(ctx, act["who"])):
        way = -1 if act.get("counter") and index % 2 else 1
        rotate(ctx, obj, way * seconds * act.get("speed", 0.25) * math.tau)


@action("Breathe: grow and shrink a little, for the whole shot.",
        {"who": "names", "amount": "share of its size (default 0.06)", "period": "seconds (default 2.4)"},
        ["the star over the house", "a heart made new", "the glory in the cloud", "the pearl", "a halo", "the found coin"])
def pulse(ctx, act, seconds, duration):
    for index, obj in enumerate(roots(ctx, act["who"])):
        resize(ctx, obj, 1.0 + act.get("amount", 0.06) * math.sin(seconds * math.tau / act.get("period", 2.4) + index * 0.9))


# ----------------------------------------------------------------------------- body

@action("Move a puppet's arms and head to a new position.",
        {"who": "cast name", "arm": "front arm angle (0 down, 1.5 forward, 2.6 up)", "back": "back arm angle",
         "head": "tilt (negative looks up, positive bows)", "at": "start", "over": "seconds"},
        ["hands lifted in praise", "a hand stretched out to heal", "bowing the head in prayer", "looking up to heaven",
         "breaking the bread", "blessing the children", "pointing to the Lamb", "hiding the face"])
def gesture(ctx, act, seconds, duration):
    parts = ctx["people"][act["who"]]
    u = progress(act, seconds)
    if "arm" in act and "arm" in parts:
        props.set_arm(parts["arm"], lerp(parts["arm"]["rest"], act["arm"], u))
    if "back" in act and "arm_back" in parts:
        props.set_arm(parts["arm_back"], lerp(parts["arm_back"]["rest"], act["back"], u))
    if "head" in act and "head" in parts:
        rest = props.POSES[parts["pose"]][3]
        parts["head"].rotation_euler = (0.0, lerp(rest, act["head"], u), 0.0)


# ----------------------------------------------------------------------------- colour and light

@action("Change colour by multiplying it: [1, 1, 1] is unchanged, [0.72, 0.1, 0.22] turns pale things wine red.",
        {"who": "names", "to": "[r, g, b] multipliers at the end", "from": "[r, g, b] multipliers at the start (default "
         "[1, 1, 1]); start pale and end at [1, 1, 1] for a healing", "at": "start", "over": "seconds", "stagger": "delay"},
        ["water into wine", "the Nile turned to blood", "the fig tree withers", "the leper is made clean", "Naaman's skin "
         "restored", "Jonah's vine dries up", "the woman is healed"])
def tint(ctx, act, seconds, duration):
    target, first = tuple(act.get("to", (1.0, 1.0, 1.0))), tuple(act.get("from", (1.0, 1.0, 1.0)))
    for index, root in enumerate(roots(ctx, act["who"])):
        u = progress(act, seconds, index)
        for obj in family(root):
            if obj.type == "MESH":
                touch(ctx, obj)
                obj.color = (obj.color[0] * lerp(first[0], target[0], u), obj.color[1] * lerp(first[1], target[1], u),
                             obj.color[2] * lerp(first[2], target[2], u), obj.color[3])


@action("Brighten or dim everything that shines in an object (flames, lamps, glowing paper, light cards).",
        {"who": "names", "from": "level at the start (default 0)", "to": "level at the end (default 1)", "at": "start",
         "over": "seconds", "stagger": "delay"},
        ["a lamp is lit", "a shaft of light opens", "the tablets shine", "a lamp goes out", "the glory fills the temple",
         "the tomb fills with light", "the open Bible shines", "torches flare"])
def glow(ctx, act, seconds, duration):
    for index, root in enumerate(roots(ctx, act["who"])):
        level = lerp(act.get("from", 0.0), act.get("to", 1.0), progress(act, seconds, index))
        for obj in family(root):
            if obj.type == "MESH":
                touch(ctx, obj)
                obj.color = (obj.color[0], obj.color[1], obj.color[2], obj.color[3] * level)
            elif obj.type == "LIGHT":
                store = ctx.setdefault("_energy", {})
                if obj.name not in store:
                    store[obj.name] = (obj, obj.data.energy)
                obj.data.energy = obj.data.energy * level


@action("Change the set's own light over time. Keys: glory, angel, host, presence, fire, stars, moon (levels 0..1) and "
        "exposure (stops brighter or darker than the set's normal light: -2 is dusk-dark, -6 is black, +1.5 is blinding).",
        {"key": "which light", "from": "level at the start", "to": "level at the end", "at": "start", "over": "seconds"},
        ["let there be light (exposure from -6 to 0)", "heaven opens (glory)", "darkness over the land (exposure 0 to -2)",
         "the fire catches (fire)", "the stars come out (stars)", "the host of heaven (host)", "the Spirit descends (presence)"])
def light(ctx, act, seconds, duration):
    """Handled by ``run`` before the set state is applied; kept here so it is listed with the other verbs."""


@action("Lightning: one flash at each listed second.",
        {"times": "list of seconds"},
        ["Sinai", "the storm on the lake", "the flood begins", "the whirlwind", "the four horsemen"])
def flash(ctx, act, seconds, duration):
    bolt = ctx.get("lightning")
    level = max((max(0.0, 1.0 - abs(seconds - at) / 0.22) for at in act.get("times", [])), default=0.0)
    if bolt:
        props.strike(bolt, level)
    if ctx.get("glory_fill") is not None:
        ctx["glory_fill"].data.energy = max(ctx["glory_fill"].data.energy, 2.5 * level)
    elif level > 0:
        ctx["scene"].view_settings.exposure += 0.9 * level


# ----------------------------------------------------------------------------- water

def swell(ctx, seconds, strength, opening=0.0, gap=5.0):
    """Sway every band of water; ``opening`` 0..1 pulls the two halves of a parted sea apart."""
    for band in ctx.get("water", []):
        touch(ctx, band)
        row, side = band["wave"], band["side"] if "side" in band.keys() else 0
        s = depth_scale(band.location.y)
        slide = (0.35 + 0.25 * strength) * math.sin(seconds * (0.7 + 0.13 * row) + row * 1.3) * (1.0 - opening)
        lift = (0.05 + 0.22 * strength) * math.sin(seconds * (1.3 + 0.21 * row) + row * 0.7)
        apart = side * gap * 0.5 * opening          # every sheet opens by the same amount: two clean walls of water
        band.location = (band.location[0] + (slide + apart) * s, band.location[1],
                         band.location[2] + (lift * (1.0 - 0.7 * opening) + 0.3 * opening * abs(side)) * s)
    boat = ctx.get("boat")
    if boat:
        root = touch(ctx, boat["root"])
        root.location = (root.location[0], root.location[1], root.location[2] + (0.05 + 0.28 * strength) * math.sin(seconds * 1.6))
        root.rotation_euler = (root.rotation_euler[0], root.rotation_euler[1] + (0.03 + 0.20 * strength) * math.sin(seconds * 1.25 + 0.6),
                               root.rotation_euler[2])


@action("The water moves: gentle lapping (0) up to a full storm (1), changing over time.",
        {"from": "strength at the start", "to": "strength at the end", "at": "start", "over": "seconds"},
        ["peace, be still", "the storm rises on Jonah's ship", "the flood swells", "the lake at dawn", "Paul's shipwreck"])
def waves(ctx, act, seconds, duration):
    strength = lerp(act.get("from", 0.0), act.get("to", 0.0), progress(act, seconds))
    ctx["_swell"] = (strength, ctx.get("_swell", (0.0, 0.0))[1])


@action("The waters stand apart and dry ground shows (the set must be built with parted_at).",
        {"gap": "canvas units between the walls of water (default 5)", "at": "start (a negative value means it is already "
         "open when the shot begins)", "over": "seconds", "close": "True runs it backwards: the sea returns"},
        ["the Red Sea", "the Jordan stops before the ark", "Elijah and Elisha strike the river", "the sea returns on Pharaoh"])
def part(ctx, act, seconds, duration):
    u = progress(act, seconds)
    ctx["_swell"] = (ctx.get("_swell", (0.0, 0.0))[0], (1.0 - u) if act.get("close") else u)
    ctx["_gap"] = act.get("gap", 5.0)


@action("The camera itself trembles (an earthquake, a blow, a great sound).",
        {"amount": "canvas units (default 0.05)", "at": "start", "over": "seconds"},
        ["the earthquake at the cross", "the stone and the guards", "the prison doors at Philippi", "Sinai", "Jericho falls"])
def quake(ctx, act, seconds, duration):
    start, span = act.get("at", 0.0), act.get("over", 1.0)
    envelope = smooth((seconds - start) / 0.2) * (1.0 - smooth((seconds - start - span) / 0.5))
    amount = act.get("amount", 0.05) * envelope
    before = ctx.get("_quake", (0.0, 0.0))
    ctx["_quake"] = (before[0] + amount * wobble(seconds, 0.7, 14.0), before[1] + amount * wobble(seconds, 3.1, 17.0))


def run(ctx, script, state, seconds, duration, apply_state):
    """Run a whole action script for one frame, starting from the untouched scene."""
    for obj, location, scale, rotation, color in ctx.get("_home", {}).values():
        obj.location, obj.scale, obj.rotation_euler, obj.color = location, scale, rotation, color
    for obj, energy in ctx.get("_energy", {}).values():
        obj.data.energy = energy
    for parts in ctx["people"].values():      # arms go back to the pose before walks and gestures are applied
        for key in ("arm", "arm_back"):
            if key in parts:
                props.set_arm(parts[key], parts[key]["rest"])
    state = dict(state)
    normal = ctx.setdefault("_exposure", ctx["scene"].view_settings.exposure)
    ctx["scene"].view_settings.exposure = normal
    for act in script:
        if act["do"] == "light":
            level = lerp(act.get("from", 0.0), act.get("to", 1.0), progress(act, seconds))
            # exposure is given in stops brighter (+) or darker (-) than the set's own light
            state[act["key"]] = normal + level if act["key"] == "exposure" else level
    apply_state(ctx, state, seconds)
    ctx["_swell"], ctx["_quake"] = (0.0, 0.0), (0.0, 0.0)
    verbs = CATALOG["actions"]
    for act in script:
        if act["do"] == "light":
            continue
        if act["do"] not in verbs:
            raise KeyError(f"unknown action {act['do']!r}; choose one of {', '.join(sorted(verbs))}")
        verbs[act["do"]]["function"](ctx, act, seconds, duration)
    if ctx.get("water"):
        swell(ctx, seconds, ctx["_swell"][0], ctx["_swell"][1], ctx.get("_gap", 5.0))
