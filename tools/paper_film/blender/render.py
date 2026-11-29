"""Blender side of the Paper Diorama pipeline. Never run it by hand: use ``python3 -m tools.paper_film``.

blender -b --factory-startup --python render.py -- plates  --project FILM.py --work DIR [--shot ID ...] [--force] [--part i/n]
blender -b --factory-startup --python render.py -- native  --project FILM.py --work DIR [--shot ID ...] [--force]
blender -b --factory-startup --python render.py -- catalog --out DIR [--only assets|sets|data]
blender -b --factory-startup --python render.py -- still   --set NAME [--args JSON] [--cam x,z,d] [--format tall] --out FILE
blender -b --factory-startup --python render.py -- sheet   --spec JOBS.json [--part i/n]
"""

import inspect
import json
import math
import sys
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[2]))

import bpy  # noqa: E402

import natives  # noqa: E402
import props  # noqa: E402
import sets  # noqa: E402
import stage  # noqa: E402
from tools.paper_film import direction  # noqa: E402

BANDS = [("sky", 40.0), ("far", 13.5), ("mid", 4.0), ("field", -0.5), ("front", -3.0), ("near", -1e9)]
DEPTHS = {"sky": 46.0, "far": 25.0, "mid": 9.0, "field": 1.5, "front": -1.5, "near": -5.0}
FLAME_PHASES = 6
GLOW_SCALE = 34      # soft light cards are rendered small and enlarged by the compositor
LONG_SIDE = 1920
MAX_LONG = 3072
MAX_MARGIN = 4.0     # widest view a single layer render may take (beyond 1.6 frames it is enlarged later)


def option(args, name, default=None):
    return args[args.index(name) + 1] if name in args else default


def options(args, name):
    return [args[i + 1] for i, a in enumerate(args) if a == name]


def band_of(y, bands):
    for name, floor in bands:
        if y >= floor:
            return name
    return bands[-1][0]


def classify(shot, ctx):
    """Map every mesh to a layer: depth band, plus separate flame, glow and sprite layers."""
    bpy.context.view_layer.update()
    bands = ctx.get("bands", BANDS)
    sprites = list((shot.get("sprites") or {}).items())
    groups = {}
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        y = obj.matrix_world.translation.y
        material = obj.data.materials[0].name if obj.data.materials else ""
        base = band_of(y, bands)
        sprite = next((name for name, prefixes in sprites if any(obj.name.startswith(p) for p in prefixes)), None)
        if obj.name == "sky" or obj.name.startswith("stars"):
            key = "sky"
        elif sprite:
            key = "sprite." + sprite + (".glow" if material.startswith("glow:") else "")
            obj.visible_shadow = False
            obj["band"] = base
        elif " flame" in obj.name or " spark" in obj.name:
            key = base + ".flame"
        elif material.startswith("glow:"):
            key = base + ".glow"
        else:
            key = base
        groups.setdefault(key, []).append((obj, y))
    return groups


def layer_camera(cams, depth, layout):
    """The render camera of one layer: wide enough to hold every camera move that uses it, sharp at the closest one.

    Every layer gets its own: far sheets need little extra view and near sheets need much, so sizing all of
    them by the neediest one (as a single shared camera would) wastes pixels on the far ones and starves the
    sheet the people stand on. None when the layer is behind the lens for every camera.
    """
    cover = direction.coverage(cams, layout, depth)
    if cover is None:
        return None
    margin = min(MAX_MARGIN, cover["margin"] * 1.03 + 0.02)
    long_side = min(MAX_LONG, int(math.ceil(LONG_SIDE * margin / 2) * 2))
    short_side = int(round(long_side * 9 / 16 / 2) * 2)
    width, height = (long_side, short_side) if layout == "wide" else (short_side, long_side)
    return {"x": cover["x"], "z": cover["z"], "dist": cover["dist"], "margin": margin, "width": width, "height": height,
            "format": layout}


def aim(scene, camera):
    scene.render.resolution_x, scene.render.resolution_y = camera["width"], camera["height"]
    scene.camera.data.lens = stage.LENS / camera["margin"]
    stage.set_camera(scene, camera["x"], camera["z"], camera["dist"])


def render_png(scene, path, transparent, percent=100, border=None):
    scene.render.film_transparent = transparent
    scene.render.resolution_percentage = percent
    scene.render.use_border = border is not None
    scene.render.use_crop_to_border = border is not None
    if border:
        (scene.render.border_min_x, scene.render.border_max_x, scene.render.border_min_y,
         scene.render.border_max_y) = border
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.render.image_settings.compression = 1
    temporary = path.with_name(path.stem + ".part.png")
    scene.render.filepath = str(temporary)
    bpy.ops.render.render(write_still=True)
    temporary.replace(path)


def screen_box(scene, members, pad=0.03):
    """Normalized camera-view rectangle that holds the given objects (for small cropped renders)."""
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector

    xs, ys = [], []
    for obj, _ in members:
        for corner in obj.bound_box:
            view = world_to_camera_view(scene, scene.camera, obj.matrix_world @ Vector(corner))
            xs.append(view.x)
            ys.append(view.y)
    box = (max(0.0, min(xs) - pad), min(1.0, max(xs) + pad), max(0.0, min(ys) - pad), min(1.0, max(ys) + pad * 2.5))
    return box if box[1] - box[0] > 0.004 and box[3] - box[2] > 0.004 else None


def show_only(groups, key, glow=False):
    for name, members in groups.items():
        for obj, _ in members:
            visible = name == key
            obj.hide_render = (not visible) and glow
            obj.visible_camera = visible


def build(shot, project):
    stage.set_format(project.format)
    name, arguments = shot["set"][0], (shot["set"][1] if len(shot["set"]) > 1 else {})
    entry = stage.CATALOG["sets"].get(name)
    builder = entry["function"] if entry else getattr(sets, name)
    return builder(**arguments)


def render_plates(shot, project, force=False):
    out = project.work / "plates" / shot["id"]
    if not force and project.plates_current(shot):
        return False
    out.mkdir(parents=True, exist_ok=True)
    started = time.time()
    ctx = build(shot, project)
    scene = ctx["scene"]
    scene.eevee.taa_render_samples = shot.get("samples", 16)
    still = shot.get("still", 1.0)
    sets.apply_state(ctx, shot.get("state", {}), still)
    groups = classify(shot, ctx)
    named = dict(DEPTHS)
    named.update(ctx.get("depths", {}))
    band_order = {name: index for index, (name, _) in enumerate(ctx.get("bands", BANDS))}
    depth, rank = {}, {}
    for key, members in groups.items():
        base = key.split(".")[0]
        if base == "sprite":
            base = members[0][0]["band"]
            rank[key] = (band_order[base], 1, -sum(y for _, y in members) / len(members))
        else:
            rank[key] = (band_order[base], 2 if key.endswith(".flame") else 3 if key.endswith(".glow") else 0, 0.0)
        depth[key] = named[base]
    cams = shot.get("plate_cams") or [list(cam) for cam in shot["cam"]]
    world = scene.world.node_tree.nodes.get("Background")
    ambient = world.inputs["Strength"].default_value
    layers = []
    order = sorted(groups, key=lambda key: rank[key])
    blend_groups = shot.get("blend")
    state_b = shot.get("state_b")
    for key in order:
        camera = layer_camera(cams, depth[key], project.format)
        if camera is None:
            continue                      # behind the lens for every camera that uses these layers
        aim(scene, camera)
        glow = key.endswith(".glow")
        show_only(groups, key, glow)
        world.inputs["Strength"].default_value = 0.0 if glow else ambient
        entry = {"name": key, "depth": depth[key], "kind": "add" if glow else "over", "file": f"{key}.png", "camera": camera}
        if key.endswith(".flame"):
            bpy.context.view_layer.update()
            box = screen_box(scene, groups[key])
            if box is None:
                continue
            entry["phases"] = []
            entry["box"] = box
            for phase in range(FLAME_PHASES):
                sets.apply_state(ctx, shot.get("state", {}), still + phase * 0.13)
                name = f"{key}.{phase}.png"
                render_png(scene, out / name, True, border=box)
                entry["phases"].append(name)
            sets.apply_state(ctx, shot.get("state", {}), still)
            entry["file"] = entry["phases"][0]
        else:
            render_png(scene, out / entry["file"], not glow and key != "sky", GLOW_SCALE if glow else 100)
        layers.append(entry)
    if state_b is not None:
        sets.apply_state(ctx, state_b, still)
        for entry in layers:
            key = entry["name"]
            if key.endswith(".flame") or (blend_groups and key.split(".")[0] not in blend_groups and key not in blend_groups):
                continue
            aim(scene, entry["camera"])
            glow = key.endswith(".glow")
            show_only(groups, key, glow)
            world.inputs["Strength"].default_value = 0.0 if glow else ambient
            entry["file_b"] = f"{key}__b.png"
            render_png(scene, out / entry["file_b"], not glow and key != "sky", GLOW_SCALE if glow else 100)
    subject = layer_camera(cams, direction.SUBJECT_DEPTH, project.format) or layers[0]["camera"]
    meta = {"id": shot["id"], "camera": subject, "layers": layers, "seconds": round(time.time() - started, 1),
            "key": direction.plate_key(shot), "cams": shot.get("plate_cams")}
    (out / "meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    print(f"PLATES {shot['id']}: {len(layers)} layers for {len(cams) // 2} shot(s) in {meta['seconds']}s", flush=True)
    return True


def render_native(shot, project, force=False):
    folder = project.work / "native"
    out = folder / f"{shot['id']}.mkv"
    frames = shot["frames"]
    done = folder / f"{shot['id']}.done"
    if out.is_file() and done.is_file() and not force:
        return False
    folder.mkdir(parents=True, exist_ok=True)
    done.unlink(missing_ok=True)
    started = time.time()
    ctx = build(shot, project)
    scene = ctx["scene"]
    scene.eevee.taa_render_samples = shot.get("samples", 20)
    scene.render.resolution_x, scene.render.resolution_y = project.size
    animate = stage.CATALOG["natives"][shot["native"]["name"]]["function"]
    duration = frames / stage.FPS

    def tick(scene, depsgraph=None):
        animate(ctx, shot, scene.frame_current / stage.FPS, duration)

    bpy.app.handlers.frame_change_pre.clear()
    bpy.app.handlers.frame_change_pre.append(tick)
    scene.frame_start, scene.frame_end = 0, frames - 1
    render = scene.render
    render.film_transparent = False
    render.image_settings.file_format = "FFMPEG"
    render.ffmpeg.format = "MKV"
    render.ffmpeg.codec = "H264"
    render.ffmpeg.constant_rate_factor = "PERC_LOSSLESS"
    render.ffmpeg.ffmpeg_preset = "GOOD"
    render.ffmpeg.gopsize = 12
    render.ffmpeg.audio_codec = "NONE"
    temporary = folder / f"{shot['id']}.part.mkv"
    render.filepath = str(temporary)
    scene.frame_set(0)
    bpy.ops.render.render(animation=True)
    produced = temporary if temporary.is_file() else next(folder.glob(f"{shot['id']}.part*.mkv"))
    produced.replace(out)
    done.write_text(str(frames))
    print(f"NATIVE {shot['id']}: {frames} frames in {time.time() - started:.0f}s", flush=True)
    return True


def render_frame(shot, layout, at, out, percent=50, samples=12):
    """One still of a shot at ``at`` seconds: the quick look a director takes before rendering a film."""
    from types import SimpleNamespace

    ctx = build(shot, SimpleNamespace(format=layout))
    scene = ctx["scene"]
    scene.eevee.taa_render_samples = samples
    duration = float(shot.get("seconds") or shot.get("length") or 5.0)
    native = shot.get("native")
    if native:
        stage.CATALOG["natives"][native["name"]]["function"](ctx, shot, at, duration)
    else:
        sets.apply_state(ctx, shot.get("state", {}), at)
        (x0, z0, d0), (x1, z1, d1) = shot["cam"]
        u = min(1.0, max(0.0, at / duration))
        stage.set_camera(scene, x0 + (x1 - x0) * u, z0 + (z1 - z0) * u, d0 * (d1 / d0) ** u)
    scene.render.resolution_x, scene.render.resolution_y = direction.FORMATS[layout]
    scene.render.resolution_percentage = percent
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.filepath = str(out)
    bpy.ops.render.render(write_still=True)


def render_sheet(spec_file, part=None):
    """Batch of stills: a JSON list of {"name", "shot", "format", "at", "out", "percent"}."""
    jobs = json.loads(Path(spec_file).read_text(encoding="utf-8"))
    if part:
        index, count = (int(v) for v in part.split("/"))
        jobs = [job for i, job in enumerate(jobs) if i % count == index]
    for job in jobs:
        try:
            Path(job["out"]).parent.mkdir(parents=True, exist_ok=True)
            render_frame(job["shot"], job.get("format", "tall"), job.get("at", 2.0), job["out"], job.get("percent", 50))
            print(f"SHEET ok {job['name']}", flush=True)
        except Exception as error:
            traceback.print_exc()
            print(f"SHEET FAILED {job['name']}: {type(error).__name__}: {error}", flush=True)


# ----------------------------------------------------------------------------- catalog

def _signature(function):
    out = []
    for name, parameter in inspect.signature(function).parameters.items():
        out.append(name if parameter.default is inspect.Parameter.empty else f"{name}={parameter.default!r}")
    return ", ".join(out)


def catalog_data():
    data = {"assets": {}, "sets": {}, "natives": {}, "kinds": sorted(props.KINDS), "poses": sorted(props.POSES),
            "palette": dict(stage.PALETTE), "themes": sorted(sets.THEMES)}
    for name, entry in stage.CATALOG["assets"].items():
        data["assets"][name] = {"category": entry["category"], "summary": entry["summary"], "recipe": entry["recipe"],
                                "call": f"{name}({_signature(entry['function'])})",
                                "standard": entry["preview"].get("standard", True)}
    for name, entry in stage.CATALOG["sets"].items():
        data["sets"][name] = {"summary": entry["summary"], "options": entry["variants"],
                              "call": f"{name}({_signature(entry['function'])})",
                              "camera": list(entry["preview"].get("camera", (0.0, 4.5, 20.0)))}
    for name, entry in stage.CATALOG["natives"].items():
        data["natives"][name] = {"summary": entry["summary"], "options": entry["options"]}
    data["actions"] = {name: {"summary": entry["summary"], "options": entry["options"], "uses": entry["uses"]}
                       for name, entry in stage.CATALOG.get("actions", {}).items()}
    return data


BUILT = {}       # asset name -> what its builder returned, described for the guides
SET_PARTS = {}   # set name -> names of the things it builds that actions can address


def describe_made(made):
    """Parts an action can address in a built asset, and whether it shines or has wings."""
    objects = stage.objects_in(made)
    shines = any(obj.type == "LIGHT" or (obj.type == "MESH" and obj.data.materials and (
        obj.data.materials[0].name.startswith("glow:") or (obj.data.materials[0].name.startswith("paper:")
                                                             and float(obj.data.materials[0].name.split(":")[2]) > 0)))
                 for obj in objects)
    parts = sorted(key for key in made if key not in ("root", "kind", "pieces", "energy", "level")) if isinstance(made, dict) else []
    return {"parts": parts, "shines": bool(shines), "wings": isinstance(made, dict) and bool(made.get("wings"))}


def _preview_scene(samples=24):
    scene = stage.new_scene(0.0, ("haze", 0.9), samples=samples)
    stage.paper("backdrop", [stage.rect(-20, -8, 20, 20)], 6.0, "slate", 0, self_light=0.22)
    stage.paper("floor line", [stage.rect(-20, -8, 20, 0.0)], 5.9, "indigo", 0, self_light=0.2)
    stage.sun("key", (0.25, 1.0, -0.45), 3.0, "white", angle=0.4)
    return scene


def catalog_assets(out, only=None):
    """Contact sheets: eight assets per sheet, grouped by category, on a neutral paper wall."""
    stage.set_format("wide")
    by_category = {}
    for name, entry in stage.CATALOG["assets"].items():
        if entry["preview"].get("standard", True):
            by_category.setdefault(entry["category"], []).append(name)
    sheets = []
    for category, names in sorted(by_category.items()):
        for page in range(0, len(names), 8):
            group = names[page:page + 8]
            scene = _preview_scene()
            cells = []
            for index, name in enumerate(group):
                column, row = index % 4, index // 4
                cx, base = -6.0 + column * 4.0, 5.1 - row * 4.35
                entry = stage.CATALOG["assets"][name]
                preview = entry["preview"]
                stage.paper(f"shelf {index}", [stage.rect(cx - 1.85, base - 0.12, cx + 1.85, base)], 5.5, "indigo", 0.05)
                try:
                    made = entry["function"](name, cx, base + preview.get("z", 0.0), 2.0 + index * 0.01,
                                             **dict({"scale": preview.get("scale", 1.0)}, **preview.get("args", {})))
                    BUILT[name] = describe_made(made)
                except Exception as error:      # one broken asset must not hide the rest of the sheet
                    traceback.print_exc()
                    print(f"CATALOG FAILED {name}: {error}", flush=True)
                cells.append({"name": name, "x": cx, "z": base})
            scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
            scene.render.image_settings.file_format = "PNG"
            file = f"assets_{category}_{page // 8 + 1}.png"
            scene.render.filepath = str(out / file)
            bpy.ops.render.render(write_still=True)
            sheets.append({"file": file, "category": category, "cells": cells})
            print(f"CATALOG sheet {file}: {', '.join(group)}", flush=True)
    # the people: every kind standing, then every pose
    kinds = sorted(props.KINDS)
    for page in range(0, len(kinds), 14):
        scene = _preview_scene()
        cells = []
        for index, kind in enumerate(kinds[page:page + 14]):
            column, row = index % 7, index // 7
            cx, base = -6.9 + column * 2.3, 5.0 - row * 4.3
            props.person(kind, cx, base, 2.0, 1.55, kind, "stand", 1)
            cells.append({"name": kind, "x": cx, "z": base})
        scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
        scene.render.image_settings.file_format = "PNG"
        file = f"people_kinds_{page // 14 + 1}.png"
        scene.render.filepath = str(out / file)
        bpy.ops.render.render(write_still=True)
        sheets.append({"file": file, "category": "people", "cells": cells})
        print(f"CATALOG sheet {file}", flush=True)
    poses = sorted(props.POSES)
    scene = _preview_scene()
    cells = []
    for index, pose in enumerate(poses):
        column, row = index % 8, index // 8
        cx, base = -7.0 + column * 2.0, 5.0 - row * 4.3
        props.person(pose, cx, base, 2.0, 1.45, "disciple", pose, 1)
        cells.append({"name": pose, "x": cx, "z": base})
    scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(out / "people_poses_1.png")
    bpy.ops.render.render(write_still=True)
    sheets.append({"file": "people_poses_1.png", "category": "people", "cells": cells})
    return sheets


def catalog_sets(out, names=None):
    previews = []
    for name, entry in stage.CATALOG["sets"].items():
        if names and name not in names:
            continue
        for label, arguments in [("", {})] + list(entry["preview"].get("variants", {}).items()):
            try:
                stage.set_format("wide")
                ctx = entry["function"](**arguments)
                scene = ctx["scene"]
                SET_PARTS.setdefault(name, set()).update(
                    key for key, value in ctx.items() if not key.startswith("_") and key not in ("people", "extras", "scene", "bands", "depths")
                    and isinstance(value, (dict, list, tuple, bpy.types.Object)) and value)
                sets.apply_state(ctx, entry["preview"].get("state", {}), 1.0)
                stage.set_camera(scene, *entry["preview"].get("camera", (0.0, 4.5, 20.0)))
                scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
                scene.render.resolution_percentage = 50
                scene.render.image_settings.file_format = "PNG"
                file = f"set_{name}{('_' + label) if label else ''}.png"
                scene.render.filepath = str(out / file)
                bpy.ops.render.render(write_still=True)
                previews.append({"file": file, "set": name, "variant": label, "arguments": arguments})
                print(f"CATALOG set {file}", flush=True)
            except Exception as error:
                traceback.print_exc()
                print(f"CATALOG FAILED set {name} {label}: {error}", flush=True)
    return previews


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    command = args[0] if args else ""
    if command == "catalog":
        out = Path(option(args, "--out")).resolve()
        out.mkdir(parents=True, exist_ok=True)
        only = option(args, "--only")
        result = {"data": catalog_data()}
        if only in (None, "assets"):
            result["sheets"] = catalog_assets(out)
        if only in (None, "sets"):
            result["sets"] = catalog_sets(out, options(args, "--set") or None)
        for name, described in BUILT.items():
            result["data"]["assets"][name].update(described)
        for name, parts in SET_PARTS.items():
            result["data"]["sets"][name]["parts"] = sorted(parts)
        (out / "catalog.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
        print("CATALOG written", out / "catalog.json", flush=True)
        return
    if command == "sheet":
        render_sheet(option(args, "--spec"), option(args, "--part"))
        return
    if command == "still":
        stage.set_format(option(args, "--format", "wide"))
        arguments = json.loads(option(args, "--args", "{}"))
        ctx = stage.CATALOG["sets"][option(args, "--set")]["function"](**arguments)
        scene = ctx["scene"]
        sets.apply_state(ctx, json.loads(option(args, "--state", "{}")), 1.0)
        camera = [float(v) for v in option(args, "--cam", "0,4.5,20").split(",")]
        stage.set_camera(scene, *camera)
        scene.render.resolution_x, scene.render.resolution_y = stage.FORMATS[stage.FORMAT]
        scene.render.resolution_percentage = int(option(args, "--percent", "50"))
        scene.render.image_settings.file_format = "PNG"
        scene.render.filepath = option(args, "--out")
        bpy.ops.render.render(write_still=True)
        print("STILL", option(args, "--out"), flush=True)
        return
    project = direction.Project(option(args, "--project"), option(args, "--work"))
    wanted = options(args, "--shot")
    force = "--force" in args
    every = project.shots()
    wanted = set(wanted) | {s["plates"] for s in every if s["id"] in wanted and "plates" in s}     # a borrower names its owner
    todo = [s for s in every if not wanted or s["id"] in wanted]
    if command == "native":         # longest first, dealt out in turn, so every worker gets the same amount of frames
        todo = sorted((s for s in todo if s.get("native")), key=lambda s: -s["frames"])
    else:
        todo = [s for s in todo if not s.get("native") and "plates" not in s]
    part = option(args, "--part")
    if part:
        index, count = (int(v) for v in part.split("/"))
        todo = [s for i, s in enumerate(todo) if i % count == index]
    for shot in todo:
        try:
            if shot.get("native"):
                if command == "native":
                    render_native(shot, project, force)
            elif command == "plates" and "plates" not in shot:
                render_plates(shot, project, force)
        except Exception as error:  # keep the batch going; the shot is reported and retried later
            traceback.print_exc()
            print(f"FAILED {shot['id']}: {error}", flush=True)


if __name__ == "__main__":
    main()
