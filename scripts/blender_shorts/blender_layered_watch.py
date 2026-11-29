"""Build a packed, animated Blender file with individually editable 2D planes."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from layered_watch_light import light_strength, sky_light
from layered_watch_motion import copies, get_pose


UNITS = .01


def material_for(image, title, period_light):
    material = bpy.data.materials.new(title)
    material.use_nodes = True
    material.surface_render_method = "BLENDED"
    tree = material.node_tree
    tree.nodes.clear()
    tex = tree.nodes.new("ShaderNodeTexImage")
    tex.image = image
    tex.extension = "CLIP"
    ink = tree.nodes.new("ShaderNodeEmission")
    ink.inputs["Strength"].default_value = 1.0
    color = tex.outputs["Color"]
    lights = None
    if period_light:
        gain = tree.nodes.new("ShaderNodeVectorMath")
        gain.operation = "MULTIPLY"
        gain.label = "Daylight gain"
        gain.inputs[1].default_value = (1, 1, 1)
        tree.links.new(color, gain.inputs[0])
        lift = tree.nodes.new("ShaderNodeVectorMath")
        lift.operation = "ADD"
        lift.label = "Sky tint"
        lift.inputs[1].default_value = (0, 0, 0)
        tree.links.new(gain.outputs["Vector"], lift.inputs[0])
        color = lift.outputs["Vector"]
        lights = (gain.inputs[1], lift.inputs[1])
    tree.links.new(color, ink.inputs["Color"])
    opacity = tree.nodes.new("ShaderNodeMath")
    opacity.name = "Layer Opacity"
    opacity.label = "Animatable layer opacity"
    opacity.operation = "MULTIPLY"
    opacity.inputs[1].default_value = 1.0
    tree.links.new(tex.outputs["Alpha"], opacity.inputs[0])
    transparent = tree.nodes.new("ShaderNodeBsdfTransparent")
    mix = tree.nodes.new("ShaderNodeMixShader")
    tree.links.new(opacity.outputs[0], mix.inputs[0])
    tree.links.new(transparent.outputs[0], mix.inputs[1])
    tree.links.new(ink.outputs[0], mix.inputs[2])
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    tree.links.new(mix.outputs[0], output.inputs["Surface"])
    return material, opacity.inputs[1], lights


def plane_for(layer, title, image, collection):
    x, y, width, height = (layer[key] for key in ("x", "y", "width", "height"))
    pivot_x, pivot_y = layer["pivot"]
    corners = [(x, y + height), (x + width, y + height), (x + width, y), (x, y)]
    mesh = bpy.data.meshes.new(title)
    mesh.from_pydata([((px - pivot_x) * UNITS, (pivot_y - py) * UNITS, 0)
                      for px, py in corners], [], [(0, 1, 2, 3)])
    mesh.update()
    uv = mesh.uv_layers.new(name="Artwork")
    for i, coord in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
        uv.data[i].uv = coord
    plane = bpy.data.objects.new(title, mesh)
    collection.objects.link(plane)
    material, opacity, lights = material_for(image, title, light_strength(layer))
    mesh.materials.append(material)
    return plane, opacity, lights


def animate(plane, opacity, layer, instance, z, frames):
    step = {
        "cloud": 10, "mist": 10, "smoke": 8, "pine": 5, "flame": 3, "ember": 3,
        "stars": 15, "sun": 10, "moon": 10, "horizon-glow": 12, "fire-glow": 5,
    }.get(layer["motion"])
    samples = [0] if step is None else list(range(0, frames, step)) + [frames]
    pivot_x, pivot_y = layer["pivot"]
    for tick in samples:
        state = get_pose(layer, instance, tick / frames)
        plane.location = ((pivot_x + state.x) * UNITS, -(pivot_y + state.y) * UNITS, z)
        plane.rotation_euler.z = -math.radians(state.angle)
        plane.scale = (state.scale_x, state.scale_y, 1.0)
        opacity.default_value = state.opacity
        if step is not None:
            for attribute in ("location", "rotation_euler", "scale"):
                plane.keyframe_insert(data_path=attribute, frame=tick + 1)
            opacity.keyframe_insert(data_path="default_value", frame=tick + 1)


def animate_light(lights, strength, frames):
    gain, lift = lights
    for tick in list(range(0, frames, 15)) + [frames]:
        state = sky_light(tick / frames).at_depth(strength)
        gain.default_value = state.gain
        lift.default_value = state.lift
        gain.keyframe_insert(data_path="default_value", frame=tick + 1)
        lift.keyframe_insert(data_path="default_value", frame=tick + 1)


def build(package: Path, output: Path) -> None:
    if output.exists():
        raise FileExistsError(output)
    artwork = json.loads((package / "scene.json").read_text(encoding="utf-8"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    day_night = any(layer.get("day_night") for layer in artwork["layers"])
    scene.name = "Ember Watch | Dia e noite" if day_night else "Ember Watch | Gravura em camadas"
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.eevee.taa_render_samples = 12
    scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.fps = artwork["fps"]
    frames = artwork["duration_seconds"] * artwork["fps"]
    scene.frame_start, scene.frame_end = 1, frames
    if day_night:
        for title, phase in (("Tarde", .27), ("Entardecer", .39), ("Noite", .58), ("Amanhecer", .90)):
            scene.timeline_markers.new(title, frame=round(phase * frames) + 1)
    scene.view_settings.view_transform = "Raw"
    scene.view_settings.look = "None"
    camera_data = bpy.data.cameras.new("Câmera 16:9")
    camera_data.type = "ORTHO"
    camera_data.sensor_fit = "HORIZONTAL"
    camera_data.ortho_scale = artwork["width"] * UNITS
    camera = bpy.data.objects.new("Câmera 16:9", camera_data)
    scene.collection.objects.link(camera)
    camera.location = (artwork["width"] * UNITS / 2, -artwork["height"] * UNITS / 2, 24.0)
    scene.camera = camera

    z = 0.0
    for index, layer in enumerate(artwork["layers"], 1):
        title = f"{index:02d} {layer['id'].replace('-', ' ').title()}"
        group = bpy.data.collections.new(title)
        scene.collection.children.link(group)
        image = bpy.data.images.load(str((package / layer["path"]).resolve()))
        image.colorspace_settings.name = "Non-Color"
        image.alpha_mode = "STRAIGHT"
        image.pack()
        for instance in range(copies(layer["motion"])):
            name = f"{title} {instance + 1}" if copies(layer["motion"]) > 1 else title
            plane, opacity, lights = plane_for(layer, name, image, group)
            animate(plane, opacity, layer, instance, z, frames)
            if lights:
                animate_light(lights, light_strength(layer), frames)
            z += .025
    scene.frame_set(1)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                area.spaces.active.region_3d.view_perspective = "CAMERA"
                area.spaces.active.shading.type = "MATERIAL"
    bpy.ops.wm.save_as_mainfile(filepath=str(output.resolve()), compress=True)
    print(f"Packed {len(artwork['layers'])} independent artwork layers", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scene", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    build(arguments.scene, arguments.output)
