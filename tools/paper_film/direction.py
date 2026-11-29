"""The film project: what a director writes, how it is checked and how it becomes a timed shot list.

A project is one Python file that defines ``FILM`` (a plain dict). Both sides read it: Blender, to build
and render the paper layers, and the compositor, to move the camera. This module uses only the standard
library so Blender's own Python can import it.

    from tools.paper_film.direction import A, E, P, FIRE, shot, walk
    from tools.paper_film.moments import moment

    FILM = {
        "slug": "the-lost-sheep", "title": "The Lost Sheep", "channel": "whispers-from-heaven", "format": "tall",
        "pauses": {"default": 0.3, "pre_roll": 0.6, "tail": 1.5, "after": {2: 1.0}},
        "shots": [
            shot("a01_flock", 0.0, ["hill", {"time": "dusk"}], [[0.0, 4.0, 18.0], [0.0, 3.8, 16.0]]),
            moment("lost_sheep", "a02_found", A(1, "he lays it on his shoulders")),
        ],
        "score": [{"mood": "peace", "at": 0.5, "until": E(2)}],
    }
"""

import hashlib
import json
import runpy
from pathlib import Path

FPS = 30
FORMATS = {"wide": (1920, 1080), "tall": (1080, 1920)}
# canvas half extents seen by the reference camera (distance 20): (half width, half height)
HALF = {"wide": (8.0, 4.5), "tall": (4.5, 8.0)}
TRANSITIONS = ("cut", "dissolve", "dip")
OVERLAYS = ("rain", "snow", "motes", "embers")
LIGHT_KEYS = ("glory", "angel", "host", "presence", "fire", "stars", "moon", "exposure")
# things sets build that actions may name even when the catalog preview of that set did not include them
COMMON_PARTS = {"glory", "angel", "host", "fire", "tomb", "water", "boat", "ark", "lightning", "rainbow", "presence", "tablets",
                "sun_disc", "sun_glow", "moon_disc", "manger", "donkey", "ox", "lions", "tents", "town", "table", "door", "well",
                "throne", "stairway", "sky", "stars",
                # people some sets place by themselves (the road's family, the hill's shepherds, the town's walkers)
                "joseph", "mary", "elder", "middle", "youth", "fourth", "traveller"}
EASES = ("linear", "smooth", "in", "out")
ROOT = Path(__file__).resolve().parents[2]
CATALOG_FILE = Path(__file__).resolve().parent / "catalog.json"


# ----------------------------------------------------------------------------- anchors

def P(paragraph, lead=0.3):
    """The moment paragraph ``paragraph`` (0-based) of the script starts, ``lead`` seconds early."""
    return {"p": paragraph, "lead": lead}


def A(paragraph, phrase, lead=0.25):
    """The moment the words ``phrase`` are spoken inside paragraph ``paragraph``."""
    return {"p": paragraph, "phrase": phrase, "lead": lead}


def E(paragraph, plus=0.3):
    """``plus`` seconds after the last word of paragraph ``paragraph`` (the start of the pause after it)."""
    return {"end": paragraph, "plus": plus}


# ----------------------------------------------------------------------------- authoring helpers

FIRE = {"fire_flicker": True, "state_b": {"fire": 0.5}, "blend": ["field", "front"]}


def shot(ident, at, scene, cam, **extra):
    """One shot. ``scene`` is [set name, {arguments}], ``cam`` is [[x, z, distance], [x, z, distance]]."""
    spec = {"id": ident, "at": at, "set": list(scene), "cam": [list(cam[0]), list(cam[1])]}
    spec.update(extra)
    return spec


def walk(cast, speed, bob=0.02, ground=2.35):
    """Sprites and motion that make every member of ``cast`` walk: positive speed goes right.

    Returns {"sprites": ..., "move": ...} to merge into a shot: ``shot(..., **walk(CAST, 0.16))``.
    """
    sprites, move = {}, {}
    for index, (name, spec) in enumerate(cast.items()):
        if isinstance(spec, dict):
            x, z = spec["x"], spec.get("z")
        else:
            x, z = spec[1], spec[5] if len(spec) > 5 else None
        sprites[name] = [name]
        move[name] = {"kind": "walk", "speed": speed * (1 + 0.04 * index), "bob": bob, "phase": index * 1.7,
                      "pivot": [x, ground if z is None else z]}
    return {"sprites": sprites, "move": move}


def drift(names, dx=0.0, dz=0.0, sway=0.0, period=4.0, pivot=(0.0, 3.0)):
    """Sprites and motion for things that slide or bob: boats, clouds, water bands, a dove.

    ``names`` maps a sprite name to the object-name prefixes that belong to it.
    """
    move = {name: {"kind": "drift", "dx": dx, "dz": dz, "sway": sway * (1 if i % 2 == 0 else -1),
                   "period": period * (1 + 0.13 * i), "pivot": list(pivot)} for i, name in enumerate(names)}
    return {"sprites": {name: list(prefixes) for name, prefixes in names.items()}, "move": move}


# ----------------------------------------------------------------------------- shared layers

SUBJECT_DEPTH = 1.5      # where people stand
FRONT_DEPTH = -1.5       # the nearest sheet that still carries drawing that matters
NEAR_DEPTH = -5.0        # framing grass and rocks right at the lens
SHARE_LIMIT = 1.6        # a layer is rendered at most 3072 pixels long: 1.6 frames, so nothing is ever enlarged
NEAR_LIMIT = 2.2         # the framing sheet may be enlarged a little; it is out of focus anyway
LENS_REACH = 1.0         # a sheet closer than this to the lens is not drawn


def coverage(cams, layout, depth=SUBJECT_DEPTH):
    """The one camera that holds every position in ``cams`` for a sheet at ``depth``.

    ``margin`` is how many frames wide the sheet must be rendered, seen from the closest position, so that
    every camera of the list finds its whole view inside it. None when the sheet is never in front of the lens.
    """
    seen = [cam for cam in cams if cam[2] + depth >= LENS_REACH]
    if not seen:
        return None
    half_w, half_h = HALF[layout]
    xs, zs = [cam[0] for cam in seen], [cam[1] for cam in seen]
    cx, cz = (min(xs) + max(xs)) / 2, (min(zs) + max(zs)) / 2
    dist = min(cam[2] for cam in seen)
    reach = dist + depth
    margin = 1.0
    for x, z, d in seen:
        grow = (d + depth) / reach
        margin = max(margin, grow + 20.0 * abs(x - cx) / (half_w * reach), grow + 20.0 * abs(z - cz) / (half_h * reach))
    return {"x": cx, "z": cz, "dist": dist, "margin": margin}


def plate_key(spec):
    """Everything that decides what Blender draws for a layered shot (the camera is not part of it)."""
    scene = spec["set"]
    return json.dumps([scene[0], scene[1] if len(scene) > 1 else {}, spec.get("state"), spec.get("state_b"), spec.get("blend"),
                       spec.get("still"), spec.get("samples"), spec.get("sprites"), bool(spec.get("fire_flicker"))],
                      sort_keys=True, default=str)


def _fits(cams, layout):
    front = coverage(cams, layout, FRONT_DEPTH)
    near = coverage(cams, layout, NEAR_DEPTH)
    subject = coverage(cams, layout, SUBJECT_DEPTH)
    return all(cover is None or cover["margin"] <= limit
               for cover, limit in ((subject, SHARE_LIMIT), (front, SHARE_LIMIT), (near, NEAR_LIMIT)))


def share_plates(ordered, layout):
    """Let shots that show the same scene use one set of rendered layers.

    Two layered shots share when their set, options, lights and sprites are identical and their cameras are
    close enough that one render holds both views at full sharpness. The earliest shot of each group owns the
    layers: it gets ``plate_cams`` (every camera position the render must cover) and the others get
    ``plates`` = its id. A ``plates`` written by hand is kept, and the owner's render is widened to cover it.
    """
    layered = [spec for spec in ordered if not spec.get("native")]
    by_id = {spec["id"]: spec for spec in ordered}
    named = {spec["plates"] for spec in layered if "plates" in spec}
    groups = {}
    for spec in layered:
        if "plates" in spec:
            groups.setdefault(spec["plates"], []).append(spec)
    for owner in named:
        if owner in by_id and not by_id[owner].get("native"):
            groups.setdefault(owner, []).insert(0, by_id[owner])
    clusters = {}
    free = [spec for spec in layered if "plates" not in spec and spec["id"] not in named]
    for spec in sorted(free, key=lambda item: (min(item["cam"][0][2], item["cam"][1][2]), item["start"])):
        key = plate_key(spec)
        for cluster in clusters.setdefault(key, []):
            if _fits([cam for member in cluster for cam in member["cam"]] + list(spec["cam"]), layout):
                cluster.append(spec)
                break
        else:
            clusters[key].append([spec])
    for cluster in (cluster for found in clusters.values() for cluster in found):
        owner = min(cluster, key=lambda item: item["start"])
        groups[owner["id"]] = [owner] + [spec for spec in cluster if spec is not owner]
    for owner_id, members in groups.items():
        owner = by_id.get(owner_id)
        if owner is None:
            continue
        owner["plate_cams"] = [[round(float(value), 4) for value in cam] for member in members for cam in member["cam"]]
        for member in members:
            if member is not owner:
                member["plates"] = owner_id
    return ordered


# ----------------------------------------------------------------------------- narration timeline

class Timeline:
    """The untouched narration with breathing room: silence is added only inside the narrator's own pauses."""

    def __init__(self, timing=None, pauses=None, duration=None):
        pauses = pauses or {}
        self.pre_roll = float(pauses.get("pre_roll", 3.0))
        self.tail = float(pauses.get("tail", 6.0))
        default = float(pauses.get("default", 0.6))
        after = {int(k): float(v) for k, v in (pauses.get("after") or {}).items()}
        self.paragraphs = (timing or {}).get("paragraphs", [])
        self.sentences = (timing or {}).get("sentences", [])
        self.words = (timing or {}).get("words", [])
        self.source_duration = float((timing or {}).get("duration", 0.0))
        self.cuts = []
        for row in self.paragraphs[:-1]:
            extra = after.get(row["p"], default)
            if row["gap_after"] < 0.12:
                extra = 0.0       # the voice does not pause here: never cut into running speech
            if extra > 0:
                self.cuts.append((row["cut_after"], extra))
        self.segments = []
        cursor, film = 0.0, self.pre_roll
        for cut, extra in self.cuts:
            self.segments.append((cursor, cut, film))
            film += cut - cursor + extra
            cursor = cut
        self.segments.append((cursor, self.source_duration, film))
        self.voice_end = film + self.source_duration - cursor
        self.duration = float(duration) if duration else self.voice_end + self.tail
        self.frames = int(round(self.duration * FPS))

    def film(self, source_time):
        for start, end, film_start in self.segments:
            if source_time <= end:
                return film_start + max(0.0, source_time - start)
        return self.voice_end

    def _own_side(self, p, source_time):
        if p > 0:
            source_time = max(source_time, self.paragraphs[p - 1]["cut_after"] + 0.03)
        return min(source_time, self.paragraphs[p]["cut_after"] - 0.03)

    def start(self, p, lead=0.0):
        return self.film(self._own_side(p, self.paragraphs[p]["start"])) - lead

    def end(self, p):
        return self.film(self._own_side(p, self.paragraphs[p]["end"]))

    def phrase(self, p, phrase, lead=0.25):
        wanted = ["".join(ch for ch in word.lower() if ch.isalnum() or ch == "'") for word in phrase.split()]
        mine = [(w, start) for q, w, start in self.words if q == p]
        for i in range(len(mine) - len(wanted) + 1):
            if [w for w, _ in mine[i:i + len(wanted)]] == wanted:
                return self.film(self._own_side(p, mine[i][1])) - lead
        raise KeyError(f"the words {phrase!r} are not in paragraph {p} of the narration")

    def resolve(self, anchor):
        """Seconds on the film for a number or an anchor made by P(), A() or E()."""
        if isinstance(anchor, (int, float)):
            return float(anchor)
        if not self.paragraphs:
            raise ValueError("this anchor needs the narration timing; run the 'time' step first or use seconds")
        if "end" in anchor:
            return self.end(anchor["end"]) + anchor.get("plus", 0.0)
        if "phrase" in anchor:
            return self.phrase(anchor["p"], anchor["phrase"], anchor.get("lead", 0.25))
        return self.start(anchor["p"], anchor.get("lead", 0.3))


# ----------------------------------------------------------------------------- project

def load_catalog():
    return json.loads(CATALOG_FILE.read_text(encoding="utf-8")) if CATALOG_FILE.is_file() else {}


class Project:
    def __init__(self, path, work=None):
        self.path = Path(path).resolve()
        self.film = runpy.run_path(str(self.path))["FILM"]
        self.slug = self.film["slug"]
        self.format = self.film.get("format", "wide")
        self.work = Path(work).resolve() if work else ROOT / ".local" / "paper_film" / self.slug
        timing = self.work / "narration" / "timing.json"
        self.timing = json.loads(timing.read_text(encoding="utf-8")) if timing.is_file() else None
        self.line = Timeline(self.timing, self.film.get("pauses"), self.film.get("duration"))
        self.size = FORMATS.get(self.format, FORMATS["wide"])

    def shots(self):
        """Shots in film order with ``start``, ``length`` and ``frames`` filled in."""
        ordered = sorted((dict(spec, start=self.line.resolve(spec["at"])) for spec in self.film["shots"]),
                         key=lambda spec: spec["start"])
        if not ordered:
            return ordered
        ordered[0]["start"] = 0.0
        for spec, following in zip(ordered, ordered[1:] + [None]):
            end = following["start"] if following else self.line.duration
            spec["length"] = end - spec["start"]
            overlap = 0.0
            if following and following.get("trans", ["cut"])[0] == "dissolve":
                overlap = following["trans"][1]
            spec["frames"] = int(round((spec["length"] + overlap) * FPS)) + 3
        share_plates(ordered, self.format)
        return ordered

    def cut_signature(self):
        """A short hash of everything the picture depends on: the cut, and when each shot was last rendered."""
        parts = []
        for spec in self.shots():
            source = (self.work / "native" / f"{spec['id']}.done") if spec.get("native") else \
                (self.work / "plates" / spec.get("plates", spec["id"]) / "meta.json")
            stamp = int(source.stat().st_mtime) if source.is_file() else 0
            parts.append([{key: value for key, value in spec.items() if key != "sound"}, stamp])
        blob = json.dumps([parts, self.line.duration, self.film.get("fade_in"), self.film.get("fade_out"), self.film.get("crf"),
                           self.film.get("preset")], sort_keys=True, default=str)
        return hashlib.sha1(blob.encode("utf-8")).hexdigest()[:16]

    def plates_current(self, spec):
        """True when the rendered layers of this (owning) shot still match its scene and cover every camera that uses them."""
        meta = self.work / "plates" / spec["id"] / "meta.json"
        if not meta.is_file():
            return False
        saved = json.loads(meta.read_text(encoding="utf-8"))
        if "key" not in saved:
            return True                       # layers rendered before sharing existed: trusted as they are
        return saved["key"] == plate_key(spec) and saved.get("cams") == spec.get("plate_cams")

    def validate(self, catalog=None):
        """Every problem found in the project, as sentences a director can act on. Empty list = ready."""
        catalog = load_catalog() if catalog is None else catalog
        problems = []
        film = self.film
        for key in ("slug", "title", "shots"):
            if not film.get(key):
                problems.append(f"FILM needs '{key}'.")
        if self.format not in FORMATS:
            problems.append(f"format is {self.format!r}; use 'wide' (16:9 long video) or 'tall' (9:16 Short).")
        seen = set()
        sets, assets = catalog.get("sets", {}), catalog.get("assets", {})
        natives = catalog.get("natives", {})
        kinds, poses = set(catalog.get("kinds", [])), set(catalog.get("poses", []))
        ids = {spec.get("id") for spec in film.get("shots", [])}
        owners = {spec.get("id") for spec in film.get("shots", []) if "plates" not in spec and not spec.get("native")}
        for spec in film.get("shots", []):
            ident = spec.get("id", "?")
            where = f"shot {ident}: "
            if ident in seen:
                problems.append(where + "this id is used twice; every shot needs its own id.")
            seen.add(ident)
            scene = spec.get("set") or [None, {}]
            if sets and scene[0] not in sets:
                problems.append(where + f"unknown set {scene[0]!r}; choose one of {', '.join(sorted(sets))}.")
            arguments = scene[1] if len(scene) > 1 else {}
            for kind, _options in arguments.get("extras") or []:
                if assets and kind not in assets:
                    problems.append(where + f"unknown asset {kind!r} in extras; see docs/paper-film/ASSETS.md.")
            for name, member in (arguments.get("cast") or arguments.get("shepherds") or {}).items() \
                    if isinstance(arguments.get("cast") or arguments.get("shepherds"), dict) else []:
                kind = member.get("kind", name) if isinstance(member, dict) else name
                pose = member.get("pose", "stand") if isinstance(member, dict) else member[0]
                if kinds and kind not in kinds:
                    problems.append(where + f"unknown person kind {kind!r}; see the people table in ASSETS.md.")
                if poses and pose not in poses:
                    problems.append(where + f"unknown pose {pose!r}; see the pose table in ASSETS.md.")
            cam = spec.get("cam") or []
            if len(cam) != 2 or any(len(point) != 3 for point in cam):
                problems.append(where + "cam must be [[x, z, distance], [x, z, distance]] (start and end).")
            else:
                for x, z, distance in cam:
                    if not 2.0 <= distance <= 26.0:
                        problems.append(where + f"camera distance {distance} is outside 2..26 (20 shows the whole canvas).")
                ratio = max(cam[0][2], cam[1][2]) / max(0.1, min(cam[0][2], cam[1][2]))
                if ratio > 1.8 and not spec.get("native"):
                    problems.append(where + f"the camera travels from {cam[0][2]} to {cam[1][2]}: keep the two distances "
                                            "within a factor of 1.8 or make it a native shot.")
            trans = spec.get("trans", ["cut", 0.0])
            if trans[0] not in TRANSITIONS:
                problems.append(where + f"transition {trans[0]!r} is not one of {TRANSITIONS}.")
            if spec.get("ease", "linear") not in EASES:
                problems.append(where + f"ease {spec.get('ease')!r} is not one of {EASES}.")
            if "plates" in spec and spec["plates"] not in owners:
                problems.append(where + f"borrows the layers of {spec['plates']!r}, which is not a rendered shot of this film.")
            if "plates" in spec and spec["plates"] not in ids:
                problems.append(where + f"borrows unknown shot {spec['plates']!r}.")
            native = spec.get("native")
            if native and natives and native.get("name") not in natives:
                problems.append(where + f"unknown native animation {native.get('name')!r}; choose one of "
                                        f"{', '.join(sorted(natives))}.")
            for index, (kind, options) in enumerate(arguments.get("extras") or []):
                lacking = [key for key in ("x", "z", "depth") if key not in options]
                if lacking:
                    problems.append(where + f"extra {kind!r} needs {', '.join(lacking)} (canvas position and depth).")
            if native and native.get("name") == "act":
                problems += [where + text for text in self._check_actions(native.get("actions") or [], arguments, catalog)]
            overlay = spec.get("overlay")
            kind = overlay.get("kind") if isinstance(overlay, dict) else overlay
            if kind and kind not in OVERLAYS:
                problems.append(where + f"overlay {kind!r} is not one of {OVERLAYS}.")
            for sprite in spec.get("move", {}):
                if sprite not in spec.get("sprites", {}):
                    problems.append(where + f"move names the sprite {sprite!r} but 'sprites' does not define it.")
            try:
                self.line.resolve(spec.get("at", 0.0))
            except (KeyError, ValueError, IndexError) as error:
                problems.append(where + f"cannot place 'at': {error}")
        if not problems:
            ordered = self.shots()
            for spec in ordered:
                if spec["length"] < 0.7:
                    problems.append(f"shot {spec['id']}: lasts only {spec['length']:.2f}s; a shot needs at least 0.7s.")
            if ordered and ordered[-1]["start"] >= self.line.duration:
                problems.append("the last shot starts after the film ends.")
        return problems


def _check_actions(self, script, arguments, catalog):
    """Problems in an action script: unknown verbs, missing fields, names that are not in the shot."""
    verbs = catalog.get("actions", {})
    cast = arguments.get("cast") or arguments.get("shepherds") or {}
    people = set(cast) if isinstance(cast, dict) else set()
    labels = [options.get("name", f"{kind} {index}") for index, (kind, options) in enumerate(arguments.get("extras") or [])]
    set_parts = {part for entry in catalog.get("sets", {}).values() for part in entry.get("parts", [])}
    if set_parts:
        set_parts |= COMMON_PARTS
    found = []
    for act in script:
        verb = act.get("do")
        if verbs and verb not in verbs:
            found.append(f"unknown action {verb!r}; choose one of {', '.join(sorted(verbs))}.")
            continue
        if verb == "light":
            if act.get("key") not in LIGHT_KEYS:
                found.append(f"action 'light' has key {act.get('key')!r}; use one of {', '.join(LIGHT_KEYS)}.")
            continue
        if verb == "flash" and not act.get("times"):
            found.append("action 'flash' needs times=[seconds, ...].")
        names = []
        for key in ("from", "to") if verb == "swap" else ("who",):
            value = act.get(key)
            if verb in ("waves", "part", "quake", "flash") and key == "who":
                continue
            if value is None:
                found.append(f"action {verb!r} needs '{key}'.")
            elif isinstance(value, str):
                names.append(value)
            else:
                names += [name for name in value if isinstance(name, str)]
        for name in names:
            head = name.split(".")[0]
            known = head in people or any(label == head or label.startswith(head) for label in labels) or head in set_parts
            if not known and set_parts:
                found.append(f"action {verb!r} names {name!r}, which is not a cast member, an extra or a part of a set in this "
                             f"shot (cast: {', '.join(sorted(people)) or 'nobody'}; extras: {', '.join(labels) or 'none'}).")
            if verb in ("gesture",) and head not in people:
                found.append(f"action 'gesture' works on cast members only; {name!r} is not in the cast.")
    return found


Project._check_actions = _check_actions


def act(*actions, state=None, **options):
    """The native block of an action shot: ``shot(..., native=act({"do": "appear", "who": "bread", "at": 1.0}))``."""
    return dict(options, name="act", state=dict(state or {}), actions=list(actions))


def describe(project):
    """A short text summary of the cut for logs and reviews."""
    ordered = project.shots()
    lines = [f"{project.film['title']} ({project.format}, {project.size[0]}x{project.size[1]}): "
             f"{project.line.duration:.1f}s, {len(ordered)} shots"]
    for spec in ordered:
        kind = "native" if spec.get("native") else ("borrowed" if "plates" in spec else "layers")
        lines.append(f"  {spec['start']:7.2f}s {spec['length']:5.1f}s  {spec['id']:28s} {spec['set'][0]:12s} {kind}")
    return "\n".join(lines)
