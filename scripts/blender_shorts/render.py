"""Render original portrait films' Blender plates and camera inserts."""

from __future__ import annotations

import argparse
import importlib
import sys
from pathlib import Path

import bpy
from mathutils import Vector


FILMS = {
    "fallem-etching": "fallem_etching",
    "fallem-shadows": "fallem_shadows",
    "fallem-graphite": "fallem_graphite",
}


def arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("film", choices=FILMS)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--shot", action="append", help="Render just the specified shot ID. Repeat to select several.")
    parser.add_argument("--width", type=int, default=1440)
    parser.add_argument("--height", type=int, default=2560)
    parser.add_argument("--samples", type=int, default=48)
    parser.add_argument("--motion-frames", type=int, default=0, help="Sample a native Blender camera move for selected shots.")
    return parser.parse_args(sys.argv[sys.argv.index("--") + 1:])


def setup(module, shot: str, args: argparse.Namespace):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    module.build_shot(shot)
    scene = bpy.context.scene
    if scene.camera is None:
        raise RuntimeError(f"Shot {shot!r} did not set a camera")
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.eevee.taa_render_samples = args.samples
    scene.render.resolution_x = args.width
    scene.render.resolution_y = args.height
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.compression = 25
    scene.render.use_file_extension = True
    return scene


def render_still(scene, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.stem + ".part.png")
    scene.render.filepath = str(temporary)
    bpy.ops.render.render(write_still=True)
    temporary.replace(target)


def render_camera_move(module, shot: str, scene, directory: Path, count: int) -> None:
    camera = scene.camera
    bpy.context.view_layer.update()
    origin = camera.location.copy()
    local_rotation = camera.matrix_world.to_quaternion()
    distance = camera.data.ortho_scale if camera.data.type == "ORTHO" else 8.0
    focus_distance = float(camera.get("review_focus_distance", distance * 2.5))
    pivot = origin + local_rotation @ Vector((0.0, 0.0, -focus_distance))
    displacement = local_rotation @ Vector((distance * 0.084, distance * 0.016, -distance * 0.028))
    camera.rotation_mode = "QUATERNION"
    animate = getattr(module, "animate_shot", None)
    for index in range(count):
        progress = index / (count - 1)
        smooth = progress ** 2 * (3 - 2 * progress)
        camera.location = origin + displacement * (smooth - 0.5)
        camera.rotation_quaternion = (pivot - camera.location).to_track_quat("-Z", "Y")
        if animate is not None:
            animate(scene, shot, progress)
        render_still(scene, directory / f"{index:03d}.png")


def main() -> None:
    args = arguments()
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    module = importlib.import_module(FILMS[args.film])
    shots = args.shot or module.SHOTS
    missing = set(shots).difference(module.SHOTS)
    if missing:
        raise ValueError(f"Unknown {args.film} shots: {', '.join(sorted(missing))}")
    destination = args.output.resolve()
    for shot in shots:
        scene = setup(module, shot, args)
        if args.motion_frames:
            if args.motion_frames < 2:
                raise ValueError("A native camera move needs at least two samples")
            render_camera_move(module, shot, scene, destination / "motion" / shot, args.motion_frames)
        else:
            render_still(scene, destination / f"{shot}.png")


if __name__ == "__main__":
    main()
