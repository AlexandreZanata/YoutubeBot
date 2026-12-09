"""Build, read and display the same sacred catalog used by the composition author."""

from __future__ import annotations

import json
import unicodedata
from dataclasses import asdict
from difflib import get_close_matches
from pathlib import Path

from .. import SCHEMA_VERSION, styles
from ..assets.registry import DISPLAY_LIST_VERSION
from .components import COMPONENTS, build_component
from .composer import COMPOSITION_VERSION, SACRED_LOOKS, recipes, resolve_composition
from .motion import PRESETS

INDEX_PATH = Path(__file__).with_name("index.json")


def build_index() -> dict:
    components = {}
    for name, component in sorted(COMPONENTS.items()):
        components[name] = {
            "description": component.description, "tags": component.tags, "anchors": component.anchors,
            "bounds": component.bounds, "parameters": {k: asdict(v) for k, v in component.params.items()},
            "example": component.example, "art_fingerprint": build_component(name).fingerprint(),
            "thumbnails": {look: f"thumbnails/{look}/{name}.png" for look in SACRED_LOOKS},
        }
    return {
        "version": COMPOSITION_VERSION, "display_list_version": DISPLAY_LIST_VERSION, "components": components,
        "recipes": {name: value.model_dump(mode="json") for name, value in sorted(recipes().items())},
        "presets": list(PRESETS),
        "looks": {name: {"description": styles.load(name).description,
                         "gallery": f"gallery-{name}.png"} for name in SACRED_LOOKS},
    }


def write_index(destination: Path = INDEX_PATH) -> None:
    destination.write_text(json.dumps(build_index(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_index() -> dict:
    return json.loads(INDEX_PATH.read_text(encoding="utf-8"))


def validate_index() -> dict:
    index = load_index()
    comparisons = json.loads(json.dumps(build_index()))
    if index != comparisons:
        raise ValueError("sacred index is out of date; run library index")
    for name in index["recipes"]:
        resolve_composition({"recipe": name})
    return index


def _normalized(value: str) -> str:
    letters = unicodedata.normalize("NFKD", value.casefold().replace("_", " "))
    return "".join(char for char in letters if not unicodedata.combining(char))


def search(query: str) -> list[tuple[str, str, str]]:
    index = load_index()
    words = _normalized(query).split()
    if not words:
        raise ValueError("give a name or a tag to search for")
    matches = []
    for kind in ("components", "recipes"):
        for name, entry in index[kind].items():
            tags = entry["tags"]
            all_tags = sum(tags.values(), []) if isinstance(tags, dict) else tags
            haystack = _normalized(" ".join([name, entry["description"], *all_tags]))
            if all(word in haystack for word in words):
                matches.append((kind, name, entry["description"]))
    return matches


def describe(name: str) -> dict:
    index = load_index()
    for kind in ("components", "recipes", "looks"):
        if name in index[kind]:
            return {"kind": kind, "id": name, **index[kind][name]}
    if name in index["presets"]:
        return {"kind": "presets", "id": name, "example": {"motion": name, "strength": 0.6}}
    names = [*index["components"], *index["recipes"], *index["looks"], *index["presets"]]
    close = get_close_matches(name, names, n=1)
    suggest = f"; did you mean {close[0]!r}?" if close else ""
    raise ValueError(f"unknown sacred library ID {name!r}{suggest}")


def _gallery_board(look: str) -> dict:
    scenes = []
    for i, (name, component) in enumerate(sorted(COMPONENTS.items())):
        x0, y0, x1, y1 = component.bounds
        # Preview the whole silhouette at a sensible scale even for landscape props.
        scale = min(1.65, 0.69 / (x1 - x0), 0.64 / (y1 - y0))
        y = 0.43 + (y1 + y0) * scale / 3.0
        scenes.append({"id": name, "start": i, "end": i + 1,
                       "transition": {"type": "cut", "duration": 0},
                       "composition": {"focus": [0.5, 0.39], "layers": [
                           component.example | {"x": 0.5 - (x0 + x1) * scale / 2, "y": y, "scale": scale}]}})
    return {"schema_version": SCHEMA_VERSION, "title": "Sacred component gallery", "seed": 38,
            "style": look, "scenes": scenes}


def generate_gallery(output: Path) -> list[Path]:
    from PIL import Image, ImageDraw, ImageFont

    from ..director.compiler import compile_storyboard
    from ..renderers.base import create_renderer

    output.mkdir(parents=True, exist_ok=True)
    index = validate_index()
    write_index(output / "index.json")
    width, height, caption = 192, 288, 26
    columns = 7
    rows = (len(COMPONENTS) + columns - 1) // columns
    fonts = (ImageFont.truetype("DejaVuSerif.ttf", 24), ImageFont.truetype("DejaVuSans.ttf", 13))
    emitted = []
    for look in SACRED_LOOKS:
        timeline = compile_storyboard(_gallery_board(look))
        renderer = create_renderer(timeline, width, height)
        header = 54
        sheet = Image.new("RGB", (columns * width, header + rows * (height + caption)), "#171816")
        draw = ImageDraw.Draw(sheet)
        draw.text((16, 12), look.replace("_", " ").title(), font=fonts[0], fill="#fcf4dc")
        for i, scene in enumerate(timeline.scenes):
            name = scene.id
            pixels = renderer.render_frame(scene.t0 + 0.5)
            thumb = Image.frombytes("RGBA", (width, height), bytes(pixels), "raw", "BGRA").convert("RGB")
            destination = output / index["components"][name]["thumbnails"][look]
            destination.parent.mkdir(parents=True, exist_ok=True)
            thumb.save(destination)
            x, y = (i % columns) * width, header + (i // columns) * (height + caption)
            sheet.paste(thumb, (x, y))
            draw.text((x + 9, y + height + 4), name.replace("_", " "), font=fonts[1], fill="#e8deca")
        destination = output / index["looks"][look]["gallery"]
        sheet.save(destination)
        emitted.append(destination)
    return emitted
