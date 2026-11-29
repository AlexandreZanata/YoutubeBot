"""Native animations: shots where Blender itself moves the light, the shadows, the camera and the puppets.

A shot asks for one with ``"native": {"name": "sunrise", ...options}``. Every function receives the set's
context, the shot, the time inside the shot and the shot's duration, and is called once per frame.
Use them for the few moments where real moving light or real puppet motion tells the story; everything
else is cheaper and just as good as layers moved by the compositor.
"""

import math

import actions
import props
import sets
from stage import CATALOG, ease_out, lerp, move, ramp, set_camera, smooth, wobble


def native(summary, options):
    def register(function):
        CATALOG["natives"][function.__name__] = {"summary": summary, "options": options, "function": function}
        return function
    return register


def _camera(ctx, shot, u, ease=smooth, focus=1.5, fstop=0.45):
    (x0, z0, d0), (x1, z1, d1) = shot["cam"]
    options = shot.get("native", {})
    k = ease(u) if ease else u
    set_camera(ctx["scene"], lerp(x0, x1, k), lerp(z0, z1, k), d0 * (d1 / d0) ** k,
               focus=options.get("focus", focus), fstop=options.get("fstop", fstop))


def _tremble(ctx, seconds, amount=1.0):
    for i, parts in enumerate(ctx["people"].values()):
        parts["root"].rotation_euler = (0.0, 0.012 * amount * wobble(seconds, i * 2.3, 6.0), 0.0)


@native("Nothing changes but life goes on: stars twinkle, fires and lamps flicker, people breathe, while the real camera "
        "moves with depth of field. The safe choice for any set.",
        {"state": "dict of set state, e.g. {'glory': 1.0, 'fire': 0.5}", "focus": "depth in focus", "fstop": "smaller = blurrier"})
def hold(ctx, shot, seconds, duration):
    sets.apply_state(ctx, shot.get("native", {}).get("state", shot.get("state", {})), seconds)
    _camera(ctx, shot, seconds / duration, ease=None)


@native("The field already flooded with glory while people tremble on the ground (a flash-forward or the height of a vision).",
        {"from": "glory level at the start (default 0.8)", "to": "level at the end (default 1.0)"})
def glory_flash(ctx, shot, seconds, duration):
    options = shot.get("native", {})
    u = seconds / duration
    level = lerp(options.get("from", 0.80), options.get("to", 1.0), ramp(u, 0.0, 0.55)) + 0.03 * wobble(seconds, 0.3, 1.3)
    sets.apply_state(ctx, {"glory": level, "stars": 0.5}, seconds)
    _tremble(ctx, seconds)
    for i, animal in enumerate(ctx["sheep"]):
        animal["lift"] = -0.35 * ramp(u, 0.05 + 0.03 * (i % 5), 0.4 + 0.03 * (i % 5))
    _camera(ctx, shot, u, ease=None)


@native("Night, then heaven opens: the light swings every shadow, people throw up an arm, an angel unfolds out of the light "
        "if the set has one.",
        {"start": "seconds before the light begins (default 0.7)", "rise": "seconds the light takes (default 2.3)"})
def glory_arrives(ctx, shot, seconds, duration):
    options = shot.get("native", {})
    start, rise = options.get("start", 0.7), options.get("rise", 2.3)
    level = ease_out((seconds - start) / rise) if seconds > start else 0.0
    angel = ramp(seconds, start + 1.4, start + 3.3)
    sets.apply_state(ctx, {"glory": level, "angel": angel, "stars": 1.0 - 0.5 * level}, seconds)
    shield = ramp(seconds, start + 0.2, start + 1.2)
    for parts in ctx["people"].values():
        if "arm" in parts:
            props.set_arm(parts["arm"], lerp(parts["arm"]["rest"], 2.25, shield))
        if "head" in parts and parts["pose"] != "lie":
            parts["head"].rotation_euler = (0.0, lerp(0.0, 0.35, shield), 0.0)
        parts["root"].rotation_euler = (0.0, 0.07 * shield, 0.0)
    for i, animal in enumerate(ctx["sheep"]):
        animal["lift"] = -0.4 * ramp(seconds, start + 0.1 + 0.07 * (i % 6), start + 0.8 + 0.07 * (i % 6))
    _camera(ctx, shot, seconds / duration)


@native("The sky fills with the heavenly host, wave after wave, while the camera lifts from the earth to the heavens.",
        {})
def host_appears(ctx, shot, seconds, duration):
    sets.apply_state(ctx, {"glory": 1.0, "angel": 1.0, "host": 0.0}, seconds)
    for being in ctx.get("host", []):
        start = 0.5 + being["delay"] * max(0.5, duration - 2.6)
        props.animate_angel(being, seconds, ramp(seconds, start, start + 1.1), being["seed"])
        root = being["root"]
        if "home" not in being:
            being["home"] = tuple(root.location)
        rise = (1 - ease_out((seconds - start) / 1.6)) if seconds > start else 1.0
        root.location = (being["home"][0], being["home"][1], being["home"][2] + 1.6 * rise)
    _camera(ctx, shot, seconds / duration, focus=8.0, fstop=0.9)


@native("The host rises and is gone, the glory closes, the old darkness and the same stars return.",
        {"seconds": "how long the light takes to leave (default 3.6)"})
def light_departs(ctx, shot, seconds, duration):
    span = shot.get("native", {}).get("seconds", 3.6)
    host = 1.0 - ramp(seconds, 0.0, span * 0.55)
    angel = 1.0 - ramp(seconds, span * 0.14, span * 0.72)
    level = 1.0 - ramp(seconds, span * 0.22, span)
    sets.apply_state(ctx, {"glory": level, "angel": 0.0, "host": 0.0, "stars": 1.0 - 0.5 * level}, seconds)
    if ctx.get("angel"):
        props.animate_angel(ctx["angel"], seconds, angel)
    for being in ctx.get("host", []):
        props.animate_angel(being, seconds, host, being["seed"])
        root = being["root"]
        if "home" not in being:
            being["home"] = tuple(root.location)
        root.location = (being["home"][0], being["home"][1], being["home"][2] + 2.2 * smooth(seconds / (span * 0.66)))
    _camera(ctx, shot, seconds / duration)


@native("The whole cast walks (or hurries) across the set like paper puppets while the camera travels with them.",
        {"speed": "canvas units per second, negative walks left (default 0.42)", "state": "set state while they walk",
         "ground": "fixed ground height; default follows the hill"})
def walk(ctx, shot, seconds, duration):
    options = shot.get("native", {})
    sets.apply_state(ctx, options.get("state", shot.get("state", {})), seconds)
    speed = options.get("speed", 0.42)
    for i, parts in enumerate(ctx["people"].values()):
        root = parts["root"]
        step = seconds * 6.0 + i * 1.9
        x = root["x"] + (speed + 0.03 * i * (1 if speed >= 0 else -1)) * seconds
        base = options["ground"] if "ground" in options else (sets.knoll_z(x) - 0.22 if ctx.get("ground") == "hill" else root["z"])
        move(root, x, base + 0.035 * abs(math.sin(step)))
        root.rotation_euler = (0.0, 0.09 + 0.045 * math.sin(step), 0.0)
        if "arm" in parts:
            props.set_arm(parts["arm"], 0.55 + 0.30 * math.sin(step))
        if "arm_back" in parts:
            props.set_arm(parts["arm_back"], -0.45 - 0.30 * math.sin(step))
        if "staff" in parts:
            parts["staff"].rotation_euler = (0.0, -0.10 - 0.10 * math.sin(step), 0.0)
    _camera(ctx, shot, seconds / duration, ease=None)


@native("A slow real move toward what matters (the manger, a face, a lamp) with the focus narrowing as the camera arrives.",
        {"focus": "depth to keep sharp (default 2.0)", "bow": "name of a cast member whose head slowly bows"})
def push_in(ctx, shot, seconds, duration):
    options = shot.get("native", {})
    sets.apply_state(ctx, options.get("state", shot.get("state", {})), seconds)
    u = seconds / duration
    manger = ctx.get("manger")
    if manger and "light" in manger:
        manger["light"].color = (1, 1, 1, 0.9 + 0.5 * smooth(u) + 0.06 * wobble(seconds, 0.4, 0.9))
    bowing = ctx["people"].get(options.get("bow", "mary"))
    if bowing:
        bowing["head"].rotation_euler = (0.0, -0.22 + 0.30 * smooth(seconds / (duration * 0.8)), 0.0)
    (x0, z0, d0), (x1, z1, d1) = shot["cam"]
    k = smooth(u)
    set_camera(ctx["scene"], lerp(x0, x1, k), lerp(z0, z1, k), d0 * (d1 / d0) ** k, focus=options.get("focus", 2.0),
               fstop=lerp(0.55, 0.30, k))


@native("The sun clears the ridge: the light warms, shadows shorten and anyone in the 'praise' pose lifts their hands.",
        {"rise": "how far the sun climbs in canvas units (default 1.8)"})
def sunrise(ctx, shot, seconds, duration):
    u = seconds / duration
    sets.apply_state(ctx, shot.get("native", {}).get("state", {}), seconds)
    rise = smooth(u)
    climb = shot.get("native", {}).get("rise", 1.8) * 2.45
    disc, glow = ctx["sun_disc"], ctx["sun_glow"]
    if "home" not in ctx:
        ctx["home"] = (tuple(disc.location), tuple(glow.location))
    disc.location = (ctx["home"][0][0], ctx["home"][0][1], ctx["home"][0][2] - climb * 0.6 + climb * rise)
    glow.location = (ctx["home"][1][0], ctx["home"][1][1], ctx["home"][1][2] - climb * 0.6 + climb * rise)
    disc.color = (1, 1, 1, 0.7 + 0.5 * rise)
    glow.color = (1, 1, 1, 0.55 + 0.75 * rise)
    ctx["moon"].data.energy = ctx["moon_energy"] * (0.55 + 0.75 * rise)
    lift = 0.80 + 0.30 * rise
    ctx["sky"].color = (lift, lift, lift, 1)
    for parts in ctx["people"].values():
        if parts["pose"] == "praise":
            raised = ramp(u, 0.15, 0.75)
            props.set_arm(parts["arm"], lerp(0.5, 2.55, raised))
            if "arm_back" in parts:
                props.set_arm(parts["arm_back"], lerp(0.2, 2.95, raised))
            parts["head"].rotation_euler = (0.0, lerp(0.05, -0.25, raised), 0.0)
    _camera(ctx, shot, u)


def _waves(ctx, seconds, strength):
    for band in ctx.get("water", []):
        if "home" not in band.keys():
            band["home"] = tuple(band.location)
        row = band["wave"]
        home = band["home"]
        band.location = (home[0] + (0.35 + 0.25 * strength) * math.sin(seconds * (0.7 + 0.13 * row) + row * 1.3),
                         home[1], home[2] + (0.05 + 0.22 * strength) * math.sin(seconds * (1.3 + 0.21 * row) + row * 0.7))
    boat = ctx.get("boat")
    if boat:
        root = boat["root"]
        if "home" not in boat:
            boat["home"] = tuple(root.location)
        root.location = (boat["home"][0], boat["home"][1], boat["home"][2] + (0.05 + 0.28 * strength) * math.sin(seconds * 1.6))
        root.rotation_euler = (0.0, (0.03 + 0.20 * strength) * math.sin(seconds * 1.25 + 0.6), 0.0)


@native("The sea alive: every band of water sways, the boat rocks; with storm > 0 the waves grow and lightning flashes.",
        {"storm": "0 = calm lake, 1 = full storm (default 0)", "flashes": "list of seconds at which lightning strikes"})
def sea(ctx, shot, seconds, duration):
    options = shot.get("native", {})
    storm = options.get("storm", 0.0)
    sets.apply_state(ctx, options.get("state", shot.get("state", {})), seconds)
    _waves(ctx, seconds, storm)
    bolt = ctx.get("lightning")
    if bolt:
        flash = max((max(0.0, 1.0 - abs(seconds - at) / 0.22) for at in options.get("flashes", [])), default=0.0)
        props.strike(bolt, flash)
        ctx["glory_fill"].data.energy = 2.5 * flash
    _camera(ctx, shot, seconds / duration, ease=None)


@native("Peace, be still: a storm that dies away. Waves flatten, the sky lightens, the boat steadies.",
        {"at": "second at which the calm begins (default 1.0)", "over": "seconds the calming takes (default 3.0)"})
def calm(ctx, shot, seconds, duration):
    options = shot.get("native", {})
    storm = 1.0 - ramp(seconds, options.get("at", 1.0), options.get("at", 1.0) + options.get("over", 3.0))
    sets.apply_state(ctx, options.get("state", shot.get("state", {})), seconds)
    _waves(ctx, seconds, storm)
    lift = 1.0 + 0.9 * (1.0 - storm)
    ctx["sky"].color = (lift, lift, lift * 1.03, 1)
    ctx["moon"].data.energy = ctx["moon_energy"] * (1.0 + 1.2 * (1.0 - storm))
    _camera(ctx, shot, seconds / duration)


@native("The stone rolls away from the tomb and light pours out of it (Easter morning).",
        {"at": "second at which the stone starts to move (default 1.0)", "over": "seconds it takes (default 3.0)"})
def stone_rolls(ctx, shot, seconds, duration):
    options = shot.get("native", {})
    sets.apply_state(ctx, options.get("state", shot.get("state", {})), seconds)
    u = ramp(seconds, options.get("at", 1.0), options.get("at", 1.0) + options.get("over", 3.0))
    tomb = ctx["tomb"]
    stone = tomb["stone"]
    stone.location = (1.75 * u, stone.location[1], 1.0)
    stone.rotation_euler = (0.0, -1.75 * u / 0.98, 0.0)
    if "light" in tomb:
        tomb["light"].color = (1, 1, 1, u * (1.0 + 0.05 * wobble(seconds, 0.3, 0.9)))
    _camera(ctx, shot, seconds / duration)


@native("Something comes down from heaven along a gentle curve: a dove at the Jordan, fire on the altar, a light on a person.",
        {"who": "name of an extra (default 'dove')", "from": "[x, z] start", "to": "[x, z] landing",
         "light": "True grows the column of light as it descends"})
def descends(ctx, shot, seconds, duration):
    options = shot.get("native", {})
    sets.apply_state(ctx, options.get("state", shot.get("state", {})), seconds)
    u = smooth(seconds / max(0.1, duration * 0.8))
    being = ctx["extras"].get(options.get("who", "dove"))
    if being:
        root = being["root"]
        (x0, z0), (x1, z1) = options.get("from", (root["x"], root["z"] + 4.0)), options.get("to", (root["x"], root["z"]))
        move(root, lerp(x0, x1, u) + 0.5 * math.sin(u * math.pi) , lerp(z0, z1, u))
        for i, wing in enumerate(being.get("wings", {}).values()):
            wing.rotation_euler = (0.0, 0.45 * math.sin(seconds * 9.0 + i * 1.2), 0.0)
    if options.get("light", True) and ctx.get("presence"):
        props.animate_glory(ctx["presence"], seconds, u)
    _camera(ctx, shot, seconds / duration)


@native("The action script: any list of timed actions (appear, fall, rise, grow, turn, tint, glow, walk, fly, gesture, "
        "light, waves, part, flash, shake, quake) played over the living set while the real camera moves. "
        "This is how miracles and events are staged.",
        {"actions": "list of {'do': verb, 'who': names, 'at': second, 'over': seconds, ...}; see docs/paper-film/ACTIONS.md",
         "state": "set state at the start, e.g. {'fire': 1.0}", "focus": "depth in focus", "fstop": "smaller = blurrier",
         "ease": "'linear' (default) or 'smooth' camera"})
def act(ctx, shot, seconds, duration):
    options = shot.get("native", {})
    actions.run(ctx, options.get("actions", []), options.get("state", shot.get("state", {})), seconds, duration,
                sets.apply_state)
    _camera(ctx, shot, seconds / duration, ease=smooth if options.get("ease") == "smooth" else None)
    dx, dz = ctx.get("_quake", (0.0, 0.0))
    camera = ctx["scene"].camera
    camera.location = (camera.location[0] + dx, camera.location[1], camera.location[2] + dz)
