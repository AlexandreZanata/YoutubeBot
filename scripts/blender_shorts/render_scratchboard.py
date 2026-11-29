"""Build the scratchboard portrait sets and render review plates and native actions."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys

import bpy


def configure(scene, width, height, samples):
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.eevee.taa_render_samples = samples
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.fps = 30
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.compression = 11
    scene.render.image_settings.color_mode = "RGB"


def render(scene, destination):
    if destination.is_file():
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.stem + ".part.png")
    scene.render.filepath = str(temporary)
    bpy.ops.render.render(write_still=True)
    temporary.replace(destination)


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from fallem_scratchboard import NATIVE_SHOTS, PROFILES, SHOTS, Set

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--story", action="append", help="Only render this story ID from the manifest.")
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--native-frames", type=int, default=24)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    if args.native_frames < 12:
        parser.error("native action needs at least 12 render samples")
    profiles = {profile.name: index for index, profile in enumerate(PROFILES)}
    stories = json.loads(args.manifest.read_text(encoding="utf-8"))["stories"]
    names = [story["id"] for story in stories]
    if (not names or len(set(names)) != len(names)
            or any(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name) is None for name in names)):
        parser.error("the manifest needs unique hyphenated story IDs")
    if set(args.story or ()).difference(names):
        parser.error("each selected story must exist in the manifest")
    if any(story["set"] not in profiles for story in stories):
        parser.error(f"unknown set in manifest, choose from {', '.join(profiles)}")
    for story in stories:
        slug = story["id"]
        if args.story and slug not in args.story:
            continue
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        seed = Set(profiles[story["set"]])
        folder = args.output.resolve() / slug
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        if folder.is_symlink():
            raise ValueError("story output must be a private real directory")
        folder.chmod(0o700)
        if not args.preview:
            configure(scene, 1080, 1920, 28)
            filename = folder / "Silver-Scratchboard.blend"
            if not filename.is_file():
                seed.save_asset(filename)
        for shot in SHOTS:
            if args.preview:
                configure(scene, 405, 720, 12)
                seed.pose(shot, .52)
                render(scene, folder / "preview" / f"{shot}.png")
            elif shot not in NATIVE_SHOTS:
                configure(scene, 1080, 1920, 28)
                seed.pose(shot, .51)
                render(scene, folder / "plates" / f"{shot}.png")
            else:
                configure(scene, 810, 1440, 20)
                for frame in range(args.native_frames):
                    seed.pose(shot, frame / (args.native_frames - 1))
                    render(scene, folder / "plates" / "motion" / shot / f"{frame:03d}.png")
            print(f"SCRATCHBOARD {slug} {shot} ready", flush=True)


if __name__ == "__main__":
    main()
