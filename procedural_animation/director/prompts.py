"""Prompts for a language-model director.

The model is the *director*, not the programmer: it never writes code, only a declarative storyboard.
The prompt is generated from the live catalogs (actions, assets, camera, styles), so it can never
describe a capability the engine does not have or hide one it does.
"""

from __future__ import annotations

import json

from .. import SCHEMA_VERSION, styles
from ..assets.registry import catalog as asset_catalog
from ..contracts import animation as actions
from ..library.composer import SACRED_LOOKS

EXAMPLE = {
    "schema_version": SCHEMA_VERSION, "title": "Example", "seed": 7, "style": "minimalist_ink",
    "characters": {"protagonist": {"type": "stickman", "appearance": {"body_scale": 1.0}}},
    "narration": {"segments": [{"id": "seg_001", "start": 0.0, "end": 3.2, "text": "He walked alone."},
                               {"id": "seg_002", "start": 3.6, "end": 7.0, "text": "Then he stopped to rest."}]},
    "scenes": [
        {"id": "scene_001", "narration": {"segments": ["seg_001"]}, "environment": "empty_landscape",
         "entities": [{"id": "hero", "character": "protagonist", "position": [0.2, 0.78], "emotion": "neutral"}],
         "actions": [{"target": "hero", "type": "walk", "to": [1.0, 0.78], "start": 0.2, "duration": 2.6}],
         "camera": [{"type": "follow", "target": "hero"}]},
        {"id": "scene_002", "narration": {"segments": ["seg_002"]}, "environment": "empty_landscape",
         "transition": {"type": "fade", "duration": 0.5},
         "entities": [{"id": "hero", "character": "protagonist", "from_previous": True},
                      {"id": "bench_1", "asset": "bench", "position": [1.2, 0.78]}],
         "actions": [{"target": "hero", "type": "walk", "to": [1.18, 0.78], "start": 0.0, "duration": 1.2},
                     {"target": "hero", "type": "sit", "on": "bench_1", "start": 1.4, "duration": 1.4},
                     {"target": "hero", "type": "emotion", "value": "tired", "start": 1.2}],
         "camera": [{"type": "follow", "target": "hero"}, {"type": "slow_zoom_in"}],
         "camera_start": "continue"},
    ],
}


def _catalog_text() -> str:
    a = actions.catalog()
    lines = ["ACTIONS (type: targets | required | optional | purpose):"]
    for name, spec in a.items():
        lines.append(f"- {name}: {'/'.join(spec['targets'])} | req: {', '.join(spec['required']) or '-'} | "
                     f"opt: {', '.join(spec['optional']) or '-'} | {spec['description']}")
    c = asset_catalog()
    lines.append("OBJECT ASSETS: " + "; ".join(
        f"{n} ({', '.join(f'{k}={v['default']}' for k, v in o['params'].items() if k != 'size') or 'no params'})"
        for n, o in c["objects"].items()))
    lines.append("ENVIRONMENTS: " + ", ".join(c["environments"]))
    lines.append("EMOTIONS: " + ", ".join(actions.EMOTIONS))
    lines.append("CAMERA: " + ", ".join(actions.CAMERA_TYPES))
    lines.append("EASING: " + ", ".join(actions.EASING_NAMES))
    lines.append("TRANSITIONS (scene `transition`, how it enters): " + ", ".join(actions.TRANSITION_TYPES))
    lines.append("STYLES: " + ", ".join(styles.available()))
    return "\n".join(lines)


def sacred_system_prompt(style: str) -> str:
    from ..library.catalog import load_index

    index = load_index()
    example = {
        "schema_version": SCHEMA_VERSION, "title": "A Patient Light", "style": style, "seed": 7,
        "scenes": [{"id": "first_light", "narration": {"segments": ["seg_001"]},
                    "composition": {"recipe": "lamp_in_darkness", "slots": {"lamp": {"strength": .3}}},
                    "camera": {"type": "slow_zoom_in", "amount": .07},
                    "transition": {"type": "cut", "duration": 0.0}}],
    }
    return "\n".join([
        f"Compose a reverent biblical Short using the {style} sacred look. Return one storyboard JSON object.",
        "Use schema_version 1.0 and the supplied title. Group the given narration ids into contiguous shots. "
        "Use every id in order exactly once. Keep Scripture and visible English faithful. Show divine presence as "
        "light or distant silhouettes with no visible face of God or Jesus.",
        "Every scene has composition, which takes a recipe and optional slots, focus and extra layers. "
        "A layer chooses a component id and may set x, y, scale, parallax, motion, strength, opacity, seed, "
        "rotation, mirror and params. The base is at x,y in frame fractions, with y increasing downward. "
        "Scale is in short-side fractions. Put the focus around x=.43, y=.40 and leave the caption area clear. "
        "Use subdued 0.05–0.10 camera pushes and fades of about one second.",
        "Pick recipe IDs by their tags, keep defaults where possible, and only override named slots from "
        "that recipe. Layers draw back to front. Use color roles, not hex colors. Omit fields to keep defaults.",
        "LOOKS: " + ", ".join(index["looks"]),
        "COMPONENT IDS: " + ", ".join(index["components"]),
        "MOTION PRESET IDS: " + ", ".join(index["presets"]),
        "RECIPES (id; slots): " + " | ".join(
            f"{name}; {', '.join(recipe['slots'])}" for name, recipe in index["recipes"].items()),
        "VALID SHAPE: " + json.dumps(example, separators=(",", ":")),
    ])


def system_prompt(language: str = "en", *, style: str | None = None) -> str:
    if language == "en" and style in SACRED_LOOKS:
        return sacred_system_prompt(style)
    lang = ("Todo texto visível (labels) deve estar em português do Brasil." if language == "pt"
            else "Any visible text (labels) must be in English.")
    return "\n".join([
        "You are the cinematic director of a procedural 2D stick-figure animation engine.",
        "You do NOT write code. You answer with ONE JSON object: a storyboard in DSL v" + SCHEMA_VERSION + ". No prose.",
        "",
        "RULES",
        "1. Reference narration by segment id (`scenes[].narration.segments`, or `{segment, edge, offset}` time refs). "
        "NEVER invent timestamps: the compiler converts segment ids to real seconds. Action `start`/`duration` are "
        "seconds relative to the scene start and must fit inside the scene.",
        "2. Scenes must cover the narration in order, using every segment exactly once.",
        "3. One persistent protagonist: define it once in `characters`, reuse the same id. From the second scene on, "
        "repeat entities with `from_previous: true` (plus `character`/`asset`/`label`) so position, posture, emotion "
        "and carried objects continue.",
        "4. Positions are stage coordinates [x, y]: x 0..1 is one screen width (travel beyond with a `follow` camera, "
        "x may reach -0.4..2.4), y 0.72..0.9 is the floor. Objects dropped from above start at y < 0.",
        "5. Sitting needs `stand` before `walk`/`run`. `sit` with `on` needs a chair/bench entity. An object can only be "
        "held by one character; `put_down` needs a previous `receive`/`carry`.",
        "6. Actions on the same target and channel must not overlap (walk/run/sit/stand/turn share one channel).",
        "7. The camera defaults to reset at each scene start. Prefer `camera_start: \"continue\"` after the first scene, "
        "and include `follow` whenever the protagonist travels; add zoom/pan for emotion.",
        "8. Animate declared numeric object parameters with `param` (for example door `open`, clock `time`, lamp `lit`). "
        "Persistent entities are drawn once through transitions; use `hesitate` and `step` for subtle movement.",
        "9. Use visual metaphors (stones for burdens, a lamp for an idea, a door for an opportunity, a clock for time). "
        "Never present the animation as documentary evidence.",
        "10. " + lang,
        "11. Keep every id unique per scene, ASCII `[A-Za-z0-9_-]`, at most 40 entities and 300 actions per scene.",
        "",
        _catalog_text(),
        "",
        "VALID EXAMPLE:",
        json.dumps(EXAMPLE, separators=(",", ":")),
    ])


def user_prompt(title: str, segments: list[dict], *, style: str, aspect: str, bible: dict | None = None,
                state: dict | None = None, chapter: tuple[int, int] | None = None) -> str:
    lines = [f"TITLE: {title}", f"STYLE: {style}", f"ASPECT: {aspect}"]
    if bible:
        lines.append("VISUAL BIBLE (keep identical across the whole video): " + json.dumps(bible, ensure_ascii=False))
    if chapter:
        lines.append(f"This is chapter {chapter[0]} of {chapter[1]}. Continue from the previous chapter's end state.")
    if state:
        lines.append("END STATE OF THE PREVIOUS CHAPTER (declare these entities with from_previous): "
                     + json.dumps(state, ensure_ascii=False))
    lines.append("NARRATION SEGMENTS (id | start-end seconds | text):")
    for s in segments:
        lines.append(f"{s['id']} | {s['start']:.2f}-{s['end']:.2f} | {s['text']}")
    lines.append("Return the storyboard JSON now.")
    return "\n".join(lines)


def repair_prompt(previous: str, issues: list[str]) -> str:
    shown = "\n".join(issues[:40])
    return ("Your storyboard failed validation. Fix every problem and return the COMPLETE corrected JSON only.\n"
            f"PROBLEMS:\n{shown}\n\nYOUR PREVIOUS JSON:\n{previous}")
