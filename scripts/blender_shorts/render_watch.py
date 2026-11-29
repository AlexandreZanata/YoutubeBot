"""Render the periodic Fallem Prince mountain watch in Blender."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
import sys
from bisect import bisect_right
from dataclasses import dataclass
from pathlib import Path

import bpy


FPS = 30
SECONDS = 120
FRAME_COUNT = FPS * SECONDS
MANIFEST = "samples.json"


@dataclass(frozen=True)
class Cue:
    second: float
    position: tuple[float, float]
    yaw: float
    seated: float = 0.0
    reach: float = 0.0


def heading(origin, destination) -> float:
    return math.atan2(destination[0] - origin[0], origin[1] - destination[1])


def choreography(seat, brazier, lookout) -> tuple[Cue, ...]:
    tend = (.29, -.08)
    seated_yaw = heading(seat, brazier)
    outbound_yaw = heading(seat, lookout)
    approach_yaw = heading(lookout, tend)
    fire_yaw = heading(tend, brazier)
    return_yaw = heading(tend, seat)
    return (
        Cue(0, seat, seated_yaw, seated=1),
        Cue(15, seat, seated_yaw, seated=1),
        Cue(20, seat, seated_yaw),
        Cue(23, seat, outbound_yaw),
        Cue(34, lookout, outbound_yaw),
        Cue(37, lookout, math.pi - .13),
        Cue(53, lookout, math.pi - .13),
        Cue(57, lookout, approach_yaw),
        Cue(66, tend, approach_yaw),
        Cue(68, tend, fire_yaw),
        Cue(72, tend, fire_yaw, reach=1),
        Cue(75, tend, fire_yaw, reach=.8),
        Cue(79, tend, fire_yaw),
        Cue(83, tend, return_yaw),
        Cue(94, seat, return_yaw),
        Cue(98, seat, seated_yaw),
        Cue(104, seat, seated_yaw, seated=1),
        Cue(120, seat, seated_yaw, seated=1),
    )


def blend(a: float, b: float, weight: float) -> float:
    return a + (b - a) * weight


def set_pose(stage, rig, cues: tuple[Cue, ...], tick: int) -> None:
    phase = (tick % FRAME_COUNT) / FRAME_COUNT
    second = phase * SECONDS
    index = bisect_right(cues, second, key=lambda cue: cue.second)
    before, after = cues[index - 1:index + 1]
    progress = (second - before.second) / (after.second - before.second)
    ease = progress * progress * (3 - 2 * progress)
    x, y = (blend(a, b, ease) for a, b in zip(before.position, after.position))
    rotation = (after.yaw - before.yaw + math.pi) % math.tau - math.pi
    distance = math.dist(before.position, after.position)
    travel = ease * distance
    stage.pose_warrior(
        rig.warrior, x, y, before.yaw + rotation * ease,
        sit=blend(before.seated, after.seated, ease),
        gait=math.tau * travel / .49,
        walk=4 * progress * (1 - progress) if distance else 0.0,
        reach=blend(before.reach, after.reach, ease),
        gaze=.26 * math.sin(math.tau * phase * 3),
        breathe=.5 + .5 * math.sin(math.tau * phase * 20),
    )
    stage.pose_atmosphere(rig, phase)


def sample_ticks(cues: tuple[Cue, ...]) -> list[int]:
    ticks = []
    for before, after in zip(cues, cues[1:]):
        moving = before.position != after.position or (before.yaw, before.seated, before.reach) != (
            after.yaw, after.seated, after.reach)
        stride = 3 if moving else 8
        ticks.extend(range(round(before.second * FPS), round(after.second * FPS), stride))
    return ticks + [FRAME_COUNT]


def configuration(args: argparse.Namespace, ticks: list[int]) -> dict:
    source_dir = Path(__file__).resolve().parent
    sources = ("render_watch.py", "fallem_watch_set.py", "fallem_etching.py")
    fingerprint = hashlib.sha256()
    for name in sources:
        fingerprint.update((source_dir / name).read_bytes())
    return {"frames": FRAME_COUNT, "fps": FPS, "width": args.width, "height": args.height,
            "samples": args.samples, "blender": bpy.app.version_string,
            "source_sha256": fingerprint.hexdigest(), "ticks": ticks}


def arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--width", type=int, default=1920)
    parser.add_argument("--height", type=int, default=1080)
    parser.add_argument("--samples", type=int, default=18, help="Eevee samples per rendered frame")
    parser.add_argument("--frame", type=int, action="append", help="Render just these 30 fps ticks for review")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    if min(args.width, args.height, args.samples) < 1 or args.width % 2 or args.height % 2:
        parser.error("use positive even image dimensions and a positive sample count")
    if args.width * 9 != args.height * 16:
        parser.error("the long-form watch set uses a 16:9 frame")
    if args.frame and any(not 0 <= tick <= FRAME_COUNT for tick in args.frame):
        parser.error(f"frame ticks must be between 0 and {FRAME_COUNT}")
    return args


def main() -> None:
    args = arguments()
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import fallem_watch_set as stage
    from render import render_still

    cues = choreography(stage.SEAT_XY, stage.BRAZIER_XY, stage.LOOKOUT_XY)
    ticks = sample_ticks(cues)
    config = configuration(args, ticks)
    destination = args.output.resolve()
    destination.mkdir(parents=True, exist_ok=True)
    manifest = destination / MANIFEST
    if manifest.exists():
        if json.loads(manifest.read_text(encoding="utf-8")) != config:
            raise ValueError("this render folder belongs to different source or settings")
    else:
        with manifest.open("x", encoding="utf-8") as handle:
            json.dump(config, handle, indent=2)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig = stage.build_watch()
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.eevee.taa_render_samples = args.samples
    scene.render.resolution_x = args.width
    scene.render.resolution_y = args.height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.compression = 4
    if scene.camera is None:
        raise RuntimeError("the mountain watch set did not supply a camera")
    requested = sorted(set(args.frame)) if args.frame else ticks
    first = destination / "000000.png"
    for index, tick in enumerate(requested, 1):
        target = destination / f"{tick:06d}.png"
        if not target.is_file():
            if tick == FRAME_COUNT and first.is_file():
                temporary = target.with_suffix(".part.png")
                shutil.copyfile(first, temporary)
                temporary.replace(target)
            else:
                set_pose(stage, rig, cues, tick)
                render_still(scene, target)
        if index == len(requested) or index % 25 == 0:
            print(f"Watch ticks {index}/{len(requested)} at {tick / FPS:.2f} s", flush=True)


if __name__ == "__main__":
    main()
