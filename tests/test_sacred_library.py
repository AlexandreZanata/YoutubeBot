"""Sacred authoring, rendering and artifact contracts without a model or account."""

from __future__ import annotations

import json
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path

from procedural_animation import SCHEMA_VERSION, styles
from procedural_animation.contracts.validation import validate_storyboard
from procedural_animation.core.timeline import CompiledTimeline
from procedural_animation.director.compiler import compile_storyboard
from procedural_animation.library.catalog import describe, generate_gallery, search, validate_index
from procedural_animation.library.components import COMPONENTS, build_component, validate_params
from procedural_animation.library.composer import SACRED_LOOKS, recipes
from procedural_animation.library.motion import PRESETS, motion_at

from tests.procedural_support import HAS_SKIA

EXAMPLES = Path(__file__).resolve().parents[1] / "procedural_animation" / "library" / "examples"


def board(*compositions, look="paper_dawn"):
    return {"schema_version": SCHEMA_VERSION, "title": "A sacred storyboard", "seed": 146, "style": look,
            "scenes": [{"id": f"scene_{n}", "start": n * 4, "end": (n + 1) * 4, "composition": composition}
                       for n, composition in enumerate(compositions)]}


class SacredContractTests(unittest.TestCase):
    def test_index_search_show_and_metadata(self):
        index = validate_index()
        self.assertGreaterEqual(len(index["components"]), 60)
        for component_id, component in COMPONENTS.items():
            with self.subTest(component=component_id):
                self.assertTrue(component.description)
                self.assertTrue(component.tags["en"] and component.tags["pt"])
                self.assertIn("base", component.anchors)
                self.assertEqual(component.example["component"], component_id)
                self.assertEqual(set(index["components"][component_id]["thumbnails"]), set(SACRED_LOOKS))
        self.assertEqual(describe("oil_lamp")["parameters"]["size"]["minimum"], 0.3)
        self.assertTrue(search("lamparina"))
        with self.assertRaisesRegex(ValueError, "did you mean 'oil_lamp'"):
            describe("oil_lam")

    def test_every_component_validates_common_parameters_and_builds(self):
        for component_id, component in COMPONENTS.items():
            with self.subTest(component=component_id):
                self.assertTrue(build_component(component_id).items)
                default = validate_params(component_id)
                self.assertEqual(default["size"], 1.0)
                self.assertEqual(validate_params(component_id, {"variant": 12})["variant"], 12)
                self.assertEqual(validate_params(component_id, {"color_role": "highlight"})["color_role"], "highlight")
                for bad in ({"mood": "chaos"}, {"variant": 1.5}, {"size": 5}, {"unknown": "ink"}):
                    with self.assertRaises(ValueError):
                        validate_params(component_id, bad)
                self.assertEqual(build_component(component_id, 17, component.example["params"]).fingerprint(),
                                 build_component(component_id, 17).fingerprint())

    def test_recipes_compile_and_examples_cover_three_looks(self):
        for name in recipes():
            with self.subTest(recipe=name):
                timeline = compile_storyboard(board({"recipe": name}))
                self.assertGreaterEqual(len(timeline.scenes[0].environment["params"]["layers"]), 3)
                self.assertEqual(timeline.fingerprint(), CompiledTimeline.from_json(timeline.to_json()).fingerprint())
        examples = [json.loads(path.read_text()) for path in sorted(EXAMPLES.glob("*.json"))]
        self.assertEqual({compile_storyboard(example).style for example in examples}, set(SACRED_LOOKS))

    def test_composition_rejects_unknown_ids_with_suggestions(self):
        tests = ({"recipe": "prayer_in_silenc"}, {"layers": [{"component": "oil_lam", "motion": "drif"}]},
                 {"layers": [{"component": "oil_lamp", "params": {"mood": "wrong"}}]})
        expected = ("did you mean 'prayer_in_silence'", "did you mean 'oil_lamp'", "Valid parameters")
        for composition, detail in zip(tests, expected):
            parsed, report = validate_storyboard(board(composition))
            self.assertIsNone(parsed)
            self.assertIn(detail, report.format())

    def test_motion_is_repeatable_with_bounded_results(self):
        for name in PRESETS:
            with self.subTest(name=name):
                samples = [motion_at(name, t, 10, 7, .8) for t in (.0, .5, 5, 9.9, 10)]
                self.assertEqual(samples, [motion_at(name, t, 10, 7, .8) for t in (.0, .5, 5, 9.9, 10)])
                for motion in samples:
                    self.assertGreater(motion.scale, 0.0)
                    self.assertTrue(0 <= motion.opacity <= 1 and 0 <= motion.reveal <= 1)


@unittest.skipUnless(HAS_SKIA, "requires skia-python")
class SacredRenderingTests(unittest.TestCase):
    @staticmethod
    def renderer(timeline, width, height):
        from procedural_animation.renderers.base import create_renderer

        return create_renderer(timeline, width, height)

    def test_every_component_renders_at_phone_and_landscape_in_all_looks(self):
        for look in SACRED_LOOKS:
            model = board(*({"layers": [{"component": name, "scale": .45, "motion": "breathe"}]}
                            for name in COMPONENTS), look=look)
            for scene in model["scenes"]:
                scene["transition"] = {"type": "cut", "duration": 0}
            timeline = compile_storyboard(model)
            for width, height in ((270, 480), (480, 270)):
                renderer = self.renderer(timeline, width, height)
                before = [sha256(renderer.render_frame(scene.t0 + 1.0)).digest() for scene in timeline.scenes]
                clone = self.renderer(CompiledTimeline.from_json(timeline.to_json()), width, height)
                for scene, expected in reversed(tuple(zip(timeline.scenes, before))):
                    self.assertEqual(sha256(clone.render_frame(scene.t0 + 1.0)).digest(), expected,
                                     f"{look}/{width}x{height}/{scene.id}")
                self.assertEqual(len(set(before)), len(COMPONENTS))

    def test_gallery_writes_all_thumbnails_and_one_sheet_per_look(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            gallery = generate_gallery(root)
            self.assertEqual(len(gallery), len(SACRED_LOOKS))
            self.assertTrue(all(path.stat().st_size > 1000 for path in gallery))
            self.assertEqual(len(list((root / "thumbnails").glob("*/*.png"))), len(COMPONENTS) * len(SACRED_LOOKS))

    def test_caption_band_contrast_through_transitions(self):
        import numpy as np

        for look in SACRED_LOOKS:
            model = board({"recipe": "dawn_over_hills"}, {"recipe": "storm_at_sea"}, look=look)
            model["scenes"][1]["transition"] = {"type": "dip", "duration": 1.0}
            renderer = self.renderer(compile_storyboard(model), 270, 480)
            x0, y0, x1, y1 = renderer.layout.subtitle_area
            text = styles.load(look).subtitles.primary_color
            foreground = np.array([int(text[i:i + 2], 16) for i in (8, 6, 4)]) / 255

            def luma(rgb):
                linear = np.where(rgb <= .04045, rgb / 12.92, ((rgb + .055) / 1.055) ** 2.4)
                return linear @ np.array([.2126, .7152, .0722])

            for t in (1, 3.75, 4, 4.25, 6):
                bgra = np.asarray(renderer.render_frame(t))
                background = bgra[round(y0*480):round(y1*480), round(x0*270):round(x1*270), 2::-1] / 255
                contrast = (luma(foreground) + .05) / (luma(background).max() + .05)
                self.assertGreaterEqual(contrast, 4.5, f"{look} {t}s")
