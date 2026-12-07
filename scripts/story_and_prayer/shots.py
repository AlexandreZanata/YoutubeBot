"""Timing and camera planning for the stills renderer (pure Python, no drawing).

Times come from timeline.json. A scene starts 0.25 s before its first sentence and ends where the
next scene starts; a shot starts 0.25 s before the sentence it illustrates. Scenes dissolve over
1.2 s centred on the boundary and shots over 0.4 s. A camera is a crop rectangle in source pixels
that moves continuously (linear with a short ease at both ends) over the whole life of a shot.
"""

from __future__ import annotations

import zlib

from common import flatten, items, load_json

LEAD = 0.25
SCENE_DISSOLVE = 1.2
SHOT_DISSOLVE = 0.4
FADE_IN = 0.8
ASPECT = 16 / 9
MIN_FOCUS_WIDTH = 0.42
FOCUS_PUSH = 0.04
WIDE_MOVES = ("push_in", "pull_out", "drift_left", "drift_right")


def smoothstep(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def ease(u: float, ramp: float = 0.12) -> float:
    """Position along a path: linear speed with a short acceleration and deceleration."""
    u = max(0.0, min(1.0, u))
    speed = 1 / (1 - ramp)
    if u < ramp:
        return speed * u * u / (2 * ramp)
    if u > 1 - ramp:
        return 1 - speed * (1 - u) ** 2 / (2 * ramp)
    return speed * (u - ramp / 2)


def full_crop(width: float, height: float, scale: float = 1.0, cx: float | None = None,
              cy: float | None = None) -> tuple[float, float, float, float]:
    """A 16:9 crop of the whole image, scaled in by `scale`, centred on (cx, cy) and kept inside."""
    crop_w = min(width, height * ASPECT)
    crop_h = crop_w / ASPECT
    crop_w, crop_h = crop_w / scale, crop_h / scale
    cx = width / 2 if cx is None else cx
    cy = height / 2 if cy is None else cy
    x = min(max(cx - crop_w / 2, 0), width - crop_w)
    y = min(max(cy - crop_h / 2, 0), height - crop_h)
    return (x, y, x + crop_w, y + crop_h)


def expand_focus(box: list[float], width: float, height: float) -> tuple[float, float, float, float]:
    """The 16:9 crop around a normalized focus box: centred on it, clamped, at least 42% wide."""
    x0, y0, x1, y1 = box
    bw, bh = (x1 - x0) * width, (y1 - y0) * height
    crop_w = max(bw, bh * ASPECT, MIN_FOCUS_WIDTH * width)
    crop_w = min(crop_w, width, height * ASPECT)
    crop_h = crop_w / ASPECT
    cx, cy = (x0 + x1) / 2 * width, (y0 + y1) / 2 * height
    x = min(max(cx - crop_w / 2, 0), width - crop_w)
    y = min(max(cy - crop_h / 2, 0), height - crop_h)
    return (x, y, x + crop_w, y + crop_h)


def _grow(crop, factor, anchor, width, height):
    """Scale a crop about an anchor point (kept at the same place in the frame), staying inside."""
    x0, y0, x1, y1 = crop
    cw, ch = (x1 - x0) * factor, (y1 - y0) * factor
    cw, ch = min(cw, width, height * ASPECT), min(cw, width, height * ASPECT) / ASPECT
    rx, ry = (anchor[0] - x0) / (x1 - x0), (anchor[1] - y0) / (y1 - y0)
    x = min(max(anchor[0] - rx * cw, 0), width - cw)
    y = min(max(anchor[1] - ry * ch, 0), height - ch)
    return (x, y, x + cw, y + ch)


def wide_path(move: str, width: float, height: float):
    """(start crop, end crop) of a wide shot."""
    if move == "push_in":
        return full_crop(width, height, 1.0), full_crop(width, height, 1.06)
    if move == "pull_out":
        return full_crop(width, height, 1.06), full_crop(width, height, 1.0)
    scale = 1.08
    left, right = full_crop(width, height, scale, cx=0), full_crop(width, height, scale, cx=width)
    return (right, left) if move == "drift_left" else (left, right)


def detail_path(box: list[float], width: float, height: float):
    """(start crop, end crop) of a named frame: it ends on the nominal crop after a 4% push."""
    end = expand_focus(box, width, height)
    centre = ((box[0] + box[2]) / 2 * width, (box[1] + box[3]) / 2 * height)
    return _grow(end, 1 + FOCUS_PUSH, centre, width, height), end


def lerp_crop(a, b, p):
    return tuple(a[i] + (b[i] - a[i]) * p for i in range(4))


def pick_move(scene_id: str, number: int, previous: str | None) -> str:
    move = WIDE_MOVES[(zlib.crc32(scene_id.encode()) + number) % 4]
    if move == previous:
        move = WIDE_MOVES[(WIDE_MOVES.index(move) + 1) % 4]
    return move


def plan(episode: dict, timeline: dict) -> dict:
    """Real times for every scene, shot and sentence: the single source of the renderer."""
    by_id = {s["id"]: s for s in timeline["sentences"]}
    flat = flatten(episode)
    missing = [s["id"] for s in flat if s["id"] not in by_id]
    if missing:
        raise ValueError(f"{len(missing)} sentences are not in the timeline (first: {missing[0]})")
    scenes, previous_move, number = [], None, 0
    for position, scene in enumerate(episode["scenes"]):
        mine = [s for s in flat if s["scene"] == scene["id"]]
        first = by_id[mine[0]["id"]]["start"] if mine else (scenes[-1]["end"] if scenes else 0.0)
        scenes.append({"id": scene["id"], "type": scene["type"], "segment": scene.get("segment"),
                       "start": 0.0 if position == 0 else max(0.0, first - LEAD), "end": 0.0,
                       "sentences": [{**s, "start": by_id[s["id"]]["start"], "end": by_id[s["id"]]["end"]}
                                     for s in mine], "shots": [], "scene": scene})
    last_end = max((s["end"] for s in timeline["sentences"]), default=0.0)
    total = last_end + float(episode["scenes"][-1].get("hold", 0.0))
    for position, scene in enumerate(scenes):
        scene["end"] = scenes[position + 1]["start"] if position + 1 < len(scenes) else total
    for scene in scenes:
        raw, sentences = scene["scene"], scene["sentences"]
        declared = raw.get("shots") or [{"frame": "wide", "at": 0}]
        if scene["type"] in ("title_card", "prayer", "end_card"):
            declared = [{"frame": "wide", "at": 0}]
        for index, shot in enumerate(declared):
            start = scene["start"] if index == 0 else max(scene["start"], sentences[shot["at"]]["start"] - LEAD)
            end = scene["end"]
            if index + 1 < len(declared):
                end = max(start, sentences[declared[index + 1]["at"]]["start"] - LEAD)
            move = None
            if scene["type"] in ("prayer", "end_card"):
                move = "push_in"
            elif shot["frame"] == "wide":
                number += 1
                move = pick_move(scene["id"], number, previous_move)
                previous_move = move
            else:
                previous_move = None
            scene["shots"].append({"frame": shot["frame"], "start": start, "end": end, "move": move})
    return {"duration": total, "scenes": scenes, "sentences": by_id}


def scene_alpha(scenes: list[dict], index: int, t: float) -> float:
    """How much of scene `index` shows at time t (0 before its dissolve, 1 after it)."""
    if index == 0:
        return 1.0
    boundary = scenes[index]["start"]
    return smoothstep((t - (boundary - SCENE_DISSOLVE / 2)) / SCENE_DISSOLVE)


def scene_visible(scenes: list[dict], index: int, t: float) -> bool:
    start = scenes[index]["start"] - (SCENE_DISSOLVE / 2 if index else 0)
    end = scenes[index]["end"] + (SCENE_DISSOLVE / 2 if index + 1 < len(scenes) else 0)
    return start <= t <= end


def shot_state(scene: dict, t: float) -> list[tuple[int, float, float, float]]:
    """[(shot index, alpha, progress 0..1, seconds alive)] to draw, lowest first (alpha = dissolve weight)."""
    shots = scene["shots"]
    pad = SHOT_DISSOLVE / 2
    out = []
    for index, shot in enumerate(shots):
        lo = shot["start"] - (pad if index else SCENE_DISSOLVE / 2)
        hi = shot["end"] + (pad if index + 1 < len(shots) else SCENE_DISSOLVE / 2)
        if not lo <= t <= hi:
            continue
        alpha = 1.0 if index == 0 else smoothstep((t - (shot["start"] - pad)) / SHOT_DISSOLVE)
        out.append((index, alpha, (t - lo) / max(hi - lo, 1e-6), hi - lo))
    if not out:
        index = 0 if t < shots[0]["start"] else len(shots) - 1
        out = [(index, 1.0, 0.0 if index == 0 else 1.0, 1.0)]
    return out


def real_shot_seconds(planned: dict) -> list[tuple[str, str, float]]:
    return [(s["id"], shot["frame"], shot["end"] - shot["start"]) for s in planned["scenes"] for shot in s["shots"]]


def sentence_lines(scene: dict) -> list[str]:
    return [i["text"] for i in items(scene["scene"])]


def load_plan(run, timeline_name: str = "timeline.json") -> dict:
    return plan(load_json(run / "episode.json"), load_json(run / timeline_name))
