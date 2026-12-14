"""Turn a Short spec into a Paper Diorama project folder (script.txt, metadata.json, film.py).

This is how the Whispers From Heaven and the word of reflection Shorts are directed: one compact spec per Short,
written from Scripture, picks ready-made moments and plain shots of their sets; this module writes the project
that `python3 -m tools.paper_film check|preview|voice|build` then works on.

A spec (a plain dict): ``slug``, ``title``, ``ref``, ``moments`` (names from STORIES.md; scene ``a`` is the first,
``b`` the second...), ``extra`` ({key: (set, options)} for places with no moment), ``script`` (one paragraph per
line, 6 to 10), ``plan`` (one row per paragraph), ``mood``, ``bed``, ``desc`` and ``tags``.

A plan row is one or more tokens: ``scene.FRAME[.focus][mods]`` or ``@moment[:time]``. Scene letters ``a``, ``b``..
keep the moment's cast; ``a_``, ``b_``.. remove it (use them for an establishing wide shot). FRAME is W (wide), G (group), M (medium), C (close), X (extreme
close); the optional focus picks who or what the camera looks at (people first, then props; it wraps around). Mods: ``-`` pull back, ``>`` or ``<`` drift, ``^`` rise, ``~`` dissolve in, ``|`` dip in. A Short opens on a
wide shot and changes shot every paragraph; never two shots in a row from the same distance.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

from .moments import MOMENTS

DIST = {"W": 19.0, "G": 12.5, "M": 8.6, "C": 5.4, "X": 3.9}
LOOK = {"W": 1.8, "G": 1.0, "M": 0.4, "C": 0.1, "X": 0.0}
DOF = {"M": 0.26, "C": 0.38, "X": 0.45}
HASHTAGS = "#shorts #faith #bible #prayer #hope #god"
ALTERNATE_POSES = ("_down", "_up", "_turns", "_kneel")


class SpecError(ValueError):
    """The spec cannot become a project."""


def _norm(word: str) -> str:
    return "".join(c for c in word.lower() if c.isalnum() or c == "'")


def anchors(text: str, count: int) -> list[str | None]:
    """Where each shot of a paragraph starts: the first at the paragraph, the second at a phrase near its middle."""
    if count == 1:
        return [None]
    keep = [(_norm(w), w) for w in text.split() if _norm(w)]
    words = [n for n, _ in keep]
    total = len(words)
    candidates = [i + 1 for i, (_n, w) in enumerate(keep[:-1]) if w[-1] in ".?!;:," and i > 2]
    pick = min(candidates or [total // 2], key=lambda c: abs(c - total / 2))
    sequence = words[pick:pick + 3]
    for length in range(3, 14):
        sequence = words[pick:pick + length]
        if next(i for i in range(total) if words[i:i + length] == sequence) == pick:
            break
    return [None, " ".join(sequence)]


def camera(frame: str, focus: tuple[float, float], mods: str) -> list[list[float]]:
    x, z = focus
    distance = DIST[frame]
    height = z + LOOK[frame]
    start, end = [x, height, distance], [x, height, round(distance * 0.92, 2)]
    if "-" in mods:
        end = [x, height, round(distance * 1.1, 2)]
    if ">" in mods:
        start, end = [x - 0.5, height, distance], [x + 0.5, height, round(distance * 0.96, 2)]
    if "<" in mods:
        start, end = [x + 0.5, height, distance], [x - 0.5, height, round(distance * 0.96, 2)]
    if "^" in mods:
        end = [x, round(height + 0.9, 2), distance]
    return [[round(v, 2) for v in start], [round(v, 2) for v in end]]


def chest(person: dict, set_name: str) -> float:
    """Camera height for a person: a figure placed with its own z and size (a riverbank), else the set's usual one."""
    if isinstance(person, dict) and "z" in person and "size" in person:
        return round(person["z"] + 1.2 * person["size"], 2)
    return 3.4 if set_name == "room" else 3.1


def build_scenes(spec: dict) -> dict[str, dict]:
    scenes: dict[str, dict] = {}
    for index, name in enumerate(spec["moments"]):
        if name not in MOMENTS:
            raise SpecError(f"{spec['slug']}: unknown moment {name!r}")
        key = chr(97 + index)
        set_name, options = copy.deepcopy(MOMENTS[name]["set"])
        if spec.get("time") and "time" in options:
            options["time"] = spec["time"]
        cast = options.get("cast") or {}
        for person in list(cast):   # alternate poses used by the moment's actions: the layered shot shows the base figure
            if any(person == base + suffix and base in cast for base in cast for suffix in ALTERNATE_POSES):
                del cast[person]
        people = sorted((c for c in cast.values() if isinstance(c, dict)), key=lambda c: c["x"])
        xs = [c["x"] for c in people]
        mid = round(sum(chest(c, set_name) for c in people) / len(people), 2) + 0.1 if people else 3.2
        foci = [(c["x"], chest(c, set_name)) for c in people] + [(round(sum(xs) / len(xs), 2) if xs else 0.0, mid)]
        foci += [(e[1]["x"], round(e[1].get("z", 2.3) + 0.8, 2)) for e in (options.get("extras") or [])
                 if isinstance(e, (list, tuple)) and len(e) > 1 and isinstance(e[1], dict) and "x" in e[1]]
        sound = MOMENTS[name]["sound"]
        scenes[key] = dict(set=set_name, opts=options, foci=foci, bed=sound["bed"], mood=sound["mood"])
        empty = copy.deepcopy(options)
        empty["cast"] = {}
        scenes[key + "_"] = dict(set=set_name, opts=empty,
                                 foci=[(0.0, 3.4), (-1.5, 3.4), (1.5, 3.4)] + scenes[key]["foci"][len(xs) + 1:],
                                 bed=scenes[key]["bed"], mood=scenes[key]["mood"])
    for key, (set_name, options) in spec.get("extra", {}).items():
        cast = options.get("cast") or {}
        people = sorted((c for c in cast.values() if isinstance(c, dict) and "x" in c), key=lambda c: c["x"])
        xs = [c["x"] for c in people]
        mid = round(sum(chest(c, set_name) for c in people) / len(people), 2) + 0.1 if people else 3.4
        foci = [(c["x"], chest(c, set_name)) for c in people] + [(round(sum(xs) / len(xs), 2) if xs else 0.0, mid)]
        foci += [(e[1]["x"], round(e[1].get("z", 2.3) + 0.8, 2)) for e in (options.get("extras") or [])
                 if isinstance(e, (list, tuple)) and len(e) > 1 and isinstance(e[1], dict) and "x" in e[1]]
        scenes[key] = dict(set=set_name, opts=options, foci=foci,
                           bed=spec.get("bed", "day"), mood=spec.get("mood", "peace"))
    return scenes


def shot_lines(spec: dict) -> tuple[list[str], int]:
    paragraphs, plan = spec["script"], spec["plan"]
    if len(plan) != len(paragraphs):
        raise SpecError(f"{spec['slug']}: plan has {len(plan)} rows for {len(paragraphs)} paragraphs")
    scenes = build_scenes(spec)
    lines: list[str] = []
    count = 0
    for paragraph, (text, row) in enumerate(zip(paragraphs, plan)):
        tokens = row.split()
        marks = anchors(text, len(tokens))
        for position, (token, phrase) in enumerate(zip(tokens, marks)):
            count += 1
            ident = f"s{count:02d}_p{paragraph}{chr(97 + position)}"
            at = "0.0" if count == 1 else (f"P({paragraph}, 0.25)" if phrase is None else f'A({paragraph}, "{phrase}")')
            transition = ""
            if token.endswith("~"):
                transition, token = ', trans=["dissolve", 1.0]', token[:-1]
            elif token.endswith("|"):
                transition, token = ', trans=["dip", 1.4]', token[:-1]
            if token.startswith("@"):
                name, _, hour = token[1:].partition(":")
                if name not in MOMENTS:
                    raise SpecError(f"{spec['slug']}: unknown moment {name!r} in the plan")
                extra = f', time="{hour}"' if hour else ""
                lines.append(f'        moment("{name}", "{ident}", {at}{extra}{transition}),')
                continue
            core = token.rstrip("-<>^")
            mods = token[len(core):]
            parts = core.split(".")
            if parts[0] not in scenes or len(parts) < 2 or parts[1] not in DIST:
                raise SpecError(f"{spec['slug']}: bad plan token {token!r}")
            scene = scenes[parts[0]]
            focus = (int(parts[2]) if len(parts) > 2 else 0) % len(scene["foci"])      # focus numbers wrap around
            cam = camera(parts[1], scene["foci"][focus], mods)
            args = [f'shot("{ident}", {at}, ["{scene["set"]}", {scene["opts"]!r}], {cam!r}']
            if parts[1] in DOF:
                args.append(f"dof=[1.5, {DOF[parts[1]]}]")
            args.append(f'sound={{"bed": "{scene["bed"]}", "mood": "{scene["mood"]}"}}')
            lines.append("        " + ", ".join(args) + transition + "),")
    return lines, count


def generate(spec: dict, folder: Path, channel: str, hashtags: str = HASHTAGS) -> dict:
    """Write script.txt, metadata.json and film.py for one Short into ``folder``."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    paragraphs = spec["script"]
    lines, shots = shot_lines(spec)
    (folder / "script.txt").write_text("\n".join(paragraphs) + "\n", encoding="utf-8")
    metadata = {"title": spec["title"], "description": spec["desc"].strip() + "\n\n" + hashtags, "tags": spec["tags"]}
    (folder / "metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    body = f'''"""{spec["title"]} ({spec["ref"]}); generated by tools/paper_film/shorts_gen.py from its spec."""

from tools.paper_film.direction import A, E, P, shot
from tools.paper_film.moments import moment

FILM = {{
    "slug": "{spec["slug"]}",
    "title": {spec["title"]!r},
    "channel": "{channel}",
    "format": "tall",
    "language": "en",
    "pauses": {{"default": 0.3, "pre_roll": 0.6, "tail": 2.0}},
    "voice_gain_db": 0.8,
    "shots": [
{chr(10).join(lines)}
    ],
}}
'''
    (folder / "film.py").write_text(body, encoding="utf-8")
    return {"paragraphs": len(paragraphs), "words": len(" ".join(paragraphs).split()), "shots": shots}
