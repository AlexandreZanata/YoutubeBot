"""Build the reusable Fallem Prince collections for Blender's Asset Browser."""

from __future__ import annotations

import argparse
import importlib
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import NAMESPACE_URL, uuid5

import bpy
from mathutils import Quaternion, Vector


LOOKS = (
    ("fallem_etching", "Silver Scratchboard"),
    ("fallem_shadows", "Shadow Theatre"),
    ("fallem_graphite", "Graphite Miniatures"),
)


def make_asset(scene, key, description, factory, look, catalog):
    before = set(bpy.data.objects)
    factory()
    objects = sorted(set(bpy.data.objects) - before, key=lambda obj: obj.name)
    if not objects or not any(obj.type in {"MESH", "CURVE", "FONT"} for obj in objects):
        raise ValueError(f"Asset {key} did not create any geometry")
    name = key.replace("_", " ").title()
    asset = bpy.data.collections.new(f"{look} | {name}")
    scene.collection.children.link(asset)
    for obj in objects:
        asset.objects.link(obj)
        for collection in tuple(obj.users_collection):
            if collection != asset:
                collection.objects.unlink(obj)
    asset.asset_mark()
    asset.use_fake_user = True
    asset.asset_data.author = "Fallem Prince"
    asset.asset_data.description = description
    asset.asset_data.catalog_id = str(catalog)
    asset.asset_data.tags.new(look)
    bpy.context.view_layer.update()
    bounds = [obj.matrix_world @ Vector(corner) for obj in objects
              if obj.type in {"MESH", "CURVE", "FONT"} for corner in obj.bound_box]
    lower = Vector(min(point[axis] for point in bounds) for axis in range(3))
    upper = Vector(max(point[axis] for point in bounds) for axis in range(3))
    asset.instance_offset = (upper + lower) / 2
    scene.collection.children.unlink(asset)
    return asset, max(.01, max(upper - lower)), bounds


def show_asset(scene, asset, span, column, row):
    instance = bpy.data.objects.new(asset.name, None)
    instance.instance_type = "COLLECTION"
    instance.instance_collection = asset
    instance.location = (column * 2.5, 0, -row * 2.8)
    instance.scale = (1.9 / span,) * 3
    scene.collection.objects.link(instance)


def add_previews(assets) -> None:
    """Render isolated collection thumbnails and embed them in the asset data."""
    scene = bpy.data.scenes.new("Temporary asset preview stage")
    world = bpy.data.worlds.new("Temporary charcoal background")
    camera_data = bpy.data.cameras.new("Temporary asset preview lens")
    camera = bpy.data.objects.new("Temporary asset preview camera", camera_data)
    instance = bpy.data.objects.new("Temporary collection instance", None)
    try:
        scene.world = world
        world.color = (.10, .082, .097)
        scene.collection.objects.link(camera)
        scene.collection.objects.link(instance)
        scene.camera = camera
        camera_data.type = "ORTHO"
        camera_data.clip_start = .001
        scene.render.engine = "BLENDER_WORKBENCH"
        scene.render.resolution_x = 256
        scene.render.resolution_y = 256
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_mode = "RGB"
        shading = scene.display.shading
        shading.light = "STUDIO"
        shading.color_type = "MATERIAL"
        shading.background_type = "WORLD"
        shading.show_shadows = False
        shading.show_cavity = True
        shading.cavity_type = "BOTH"
        instance.instance_type = "COLLECTION"
        with TemporaryDirectory(prefix="fallem-asset-previews-") as cache:
            scene.render.filepath = str(Path(cache) / "preview.png")
            for asset, look, span, corners in assets:
                instance.instance_collection = asset
                frame_preview(camera, asset, look, span, corners)
                bpy.ops.render.render(scene=scene.name, write_still=True)
                with bpy.context.temp_override(id=asset):
                    result = bpy.ops.ed.lib_id_load_custom_preview(filepath=scene.render.filepath)
                if "FINISHED" not in result or asset.preview is None or not all(asset.preview.image_size):
                    raise RuntimeError(f"Could not embed the preview for {asset.name}")
    finally:
        bpy.data.objects.remove(instance, do_unlink=True)
        bpy.data.objects.remove(camera, do_unlink=True)
        bpy.data.cameras.remove(camera_data)
        bpy.data.scenes.remove(scene)
        bpy.data.worlds.remove(world)


def frame_preview(camera, asset, look, span, corners) -> None:
    ground_asset = max(point.z for point in corners) - min(point.z for point in corners) < .24 * span
    if look == "Shadow Theatre":
        eye = Vector((.06, -1.0, .15))
    elif ground_asset:
        eye = Vector((.23, -.50, 1.0))
    else:
        eye = Vector((.48, -1.0, .39))
    rotation = (-eye).to_track_quat("-Z", "Y")
    inverse = rotation.inverted()
    projected = [inverse @ (point - asset.instance_offset) for point in corners]
    x_min, x_max = min(point.x for point in projected), max(point.x for point in projected)
    y_min, y_max = min(point.y for point in projected), max(point.y for point in projected)
    camera.rotation_mode = "QUATERNION"
    camera.rotation_quaternion = rotation
    camera.location = rotation @ Vector(((x_min + x_max) / 2, (y_min + y_max) / 2, 4 * span))
    camera.data.ortho_scale = 1.24 * max(x_max - x_min, y_max - y_min, .01)


def write_library(output: Path, *, previews: bool = False) -> None:
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    catalog_path = output.with_name("blender_assets.cats.txt")
    index_path = output.with_name("fallem-prince-assets.json")
    if catalog_path.exists() or index_path.exists():
        raise FileExistsError("Choose a new library folder for export")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = "Fallem Prince Asset Library"
    definitions = []
    preview_assets = []
    catalog_rows = ["# Blender Asset Catalog Definition File", "VERSION 1", ""]
    for row, (module_name, look) in enumerate(LOOKS):
        module = importlib.import_module(module_name)
        if not module.ASSET_FACTORIES.keys() <= module.ASSETS.keys():
            raise ValueError(f"A collection is missing its asset description for {look}")
        catalog = uuid5(NAMESPACE_URL, f"fallem-prince/assets/{module_name}")
        catalog_rows.append(f"{catalog}:{look}:{look}")
        for column, (key, factory) in enumerate(module.ASSET_FACTORIES.items()):
            description = module.ASSETS[key]
            asset, span, corners = make_asset(scene, key, description, factory, look, catalog)
            show_asset(scene, asset, span, column, row)
            if previews:
                preview_assets.append((asset, look, span, corners))
            definitions.append({"id": key, "collection": asset.name, "look": look,
                                "description": description})
    columns = max(sum(item["look"] == look for item in definitions) for _, look in LOOKS)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                space = area.spaces.active
                space.shading.color_type = "MATERIAL"
                space.region_3d.view_rotation = Quaternion((.7071068, .7071068, 0, 0))
                space.region_3d.view_location = ((columns - 1) * 1.25, 0, -2.8)
                space.region_3d.view_distance = columns * 3
                space.region_3d.view_perspective = "ORTHO"
    if previews:
        add_previews(preview_assets)
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(output), compress=True)
    catalog_path.write_text("\n".join(catalog_rows) + "\n", encoding="utf-8")
    index_path.write_text(json.dumps(definitions, indent=2) + "\n", encoding="utf-8")
    print(f"Saved {len(definitions)} marked Blender collections with {len(preview_assets)} previews in {output}",
          flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--previews", action="store_true", help="Render and embed Asset Browser thumbnails.")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    write_library(args.output.resolve(), previews=args.previews)


if __name__ == "__main__":
    main()
