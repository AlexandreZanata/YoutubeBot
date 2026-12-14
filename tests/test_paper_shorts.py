"""The word of reflection makes its Shorts only with the Paper Diorama library (owner rule 2026-12-14, locked)."""

import json
import tempfile
import unittest
from concurrent.futures import Future
from pathlib import Path
from unittest.mock import patch

from tools.paper_film import mixer, shorts_gen
from tools.paper_film.direction import Project
from tools.paper_film.moments import MOMENTS
from tools.ytbot import faith_shorts, paper_shorts, paper_specs, procedural_visual, shorts_distribute


class ReflectionIsPaperOnlyTests(unittest.TestCase):
    def test_reflection_is_locked_to_the_paper_library(self):
        self.assertIn("reflection", faith_shorts.PAPER_ONLY_CHANNELS)
        self.assertNotIn("whispers-from-heaven", faith_shorts.PAPER_ONLY_CHANNELS)

    def test_faith_shorts_hands_reflection_to_the_paper_line_and_never_renders_a_mosaic(self):
        with patch.object(paper_shorts, "run", return_value=[]) as paper, \
             patch.object(procedural_visual, "render_procedural_short") as mosaic, \
             patch.object(faith_shorts, "render_short") as still:
            result = faith_shorts.run("reflection", count=3, skip_slots=1, dry_run=True)
        self.assertEqual(result, [])
        paper.assert_called_once_with("reflection", 3, start=None, skip_slots=1, dry_run=True)
        mosaic.assert_not_called()
        still.assert_not_called()

    def test_even_a_forced_procedural_mode_cannot_reach_the_mosaic_for_reflection(self):
        with patch.object(paper_shorts, "run", return_value=[]) as paper, \
             patch.object(procedural_visual, "render_procedural_short") as mosaic:
            faith_shorts.run("reflection", count=1, visual_mode="procedural", animation_style="illuminated_glass")
        paper.assert_called_once()
        mosaic.assert_not_called()

    def test_distribution_counts_the_specs_not_the_generic_topic_queue(self):
        with patch.object(paper_shorts, "capacity", return_value=7) as capacity, \
             patch.object(shorts_distribute, "last_scheduled", return_value=None), \
             patch.object(shorts_distribute, "shorts_root", return_value=Path(tempfile.gettempdir()) / "none"), \
             patch("tools.ytbot.faith_shorts.queued_topics", return_value=["x"] * 100), \
             patch.object(shorts_distribute, "allocate_by_date", side_effect=lambda c, e, cap, n: cap) as allocate:
            shorts_distribute.plan_distribution(1)
        capacity.assert_called_with("reflection")
        self.assertEqual(allocate.call_args.args[2]["reflection"], 7)


class ReflectionSpecsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.specs = paper_specs.load("reflection")

    def test_there_are_specs_and_they_are_unique(self):
        self.assertGreaterEqual(len(self.specs), 24)
        self.assertEqual(len({s["slug"] for s in self.specs}), len(self.specs))
        self.assertEqual(len({s["title"].casefold() for s in self.specs}), len(self.specs))

    def test_every_spec_is_a_short_with_a_plan_and_metadata(self):
        for spec in self.specs:
            with self.subTest(spec["slug"]):
                self.assertEqual(len(spec["script"]), len(spec["plan"]))
                self.assertTrue(6 <= len(spec["script"]) <= 10)
                words = len(" ".join(spec["script"]).split())
                self.assertTrue(90 <= words <= 160, words)
                self.assertLessEqual(len(spec["title"]), 82)      # " #Shorts" is added and YouTube allows 100
                self.assertTrue(spec["desc"].strip() and spec["tags"].strip() and spec["ref"])
                for name in spec["moments"]:
                    self.assertIn(name, MOMENTS)

    def test_every_spec_makes_a_valid_paper_project(self):
        with tempfile.TemporaryDirectory() as directory:
            for spec in self.specs:
                with self.subTest(spec["slug"]):
                    folder = Path(directory) / spec["slug"]
                    shorts_gen.generate(spec, folder / "project", "reflection")
                    project = Project(folder / "project" / "film.py", folder / "work")
                    self.assertEqual(project.film["channel"], "reflection")
                    self.assertEqual(project.format, "tall")
                    # anchors need the narration timing, which only exists once the voice is made
                    problems = [p for p in project.validate() + mixer.problems(project)
                                if "needs the narration timing" not in p]
                    self.assertEqual(problems, [])

    def test_no_spec_repeats_a_story_the_channel_already_published_as_a_paper_short(self):
        taken = ("Nicodemus by Night", "Five Loaves", "The Sower", "Gethsemane", "Two Small Coins", "Ananias and Saul")
        for spec in self.specs:
            for name in taken:
                self.assertNotIn(name.casefold(), spec["title"].casefold())


class GeneratorTests(unittest.TestCase):
    def test_a_bad_plan_token_is_refused(self):
        spec = dict(paper_specs.load("reflection")[0])
        spec["plan"] = ["a.Z.0"] + spec["plan"][1:]
        with tempfile.TemporaryDirectory() as directory, self.assertRaises(shorts_gen.SpecError):
            shorts_gen.generate(spec, Path(directory), "reflection")

    def test_plan_must_match_the_paragraphs(self):
        spec = dict(paper_specs.load("reflection")[0])
        spec["plan"] = spec["plan"][:-1]
        with tempfile.TemporaryDirectory() as directory, self.assertRaises(shorts_gen.SpecError):
            shorts_gen.generate(spec, Path(directory), "reflection")

    def test_unknown_moment_is_refused(self):
        spec = dict(paper_specs.load("reflection")[0], moments=["not_a_moment"])
        with tempfile.TemporaryDirectory() as directory, self.assertRaises(shorts_gen.SpecError):
            shorts_gen.generate(spec, Path(directory), "reflection")

    def test_the_project_never_carries_captions_or_a_sped_up_voice(self):
        spec = paper_specs.load("reflection")[0]
        with tempfile.TemporaryDirectory() as directory:
            shorts_gen.generate(spec, Path(directory), "reflection")
            film = (Path(directory) / "film.py").read_text(encoding="utf-8")
            meta = json.loads((Path(directory) / "metadata.json").read_text(encoding="utf-8"))
        self.assertNotIn("speed", film)
        self.assertNotIn("caption", film)
        self.assertIn("#shorts", meta["description"])


class PaperLineTests(unittest.TestCase):
    def test_a_build_verifies_only_when_decode_cuts_and_voice_are_clean(self):
        good = "full decode: clean\ncuts on the expected frame: 8/8\nvoice offset worst case: 12.5 ms"
        self.assertTrue(paper_shorts.verify_clean(good))
        self.assertFalse(paper_shorts.verify_clean(good.replace("8/8", "7/8")))
        self.assertFalse(paper_shorts.verify_clean(good.replace("12.5", "55.0")))
        self.assertFalse(paper_shorts.verify_clean(good.replace("clean", "errors")))

    def test_pending_skips_scheduled_shorts_and_titles_already_made_in_another_format(self):
        specs = paper_specs.load("reflection")
        first, second, third = specs[0], specs[1], specs[2]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            done = root / paper_shorts.run_dir_of("reflection", first).name
            done.mkdir()
            (done / "upload.json").write_text(json.dumps({"scheduled": True, "videoId": "abc"}))
            other = root / "some-other-run"
            other.mkdir()
            (other / "topic.txt").write_text(second["title"], encoding="utf-8")
            with patch.object(paper_shorts, "shorts_root", return_value=root), \
                 patch.object(paper_shorts.channels, "apply"):
                found = [spec["slug"] for spec in paper_shorts.pending("reflection")]
        self.assertNotIn(first["slug"], found)
        self.assertNotIn(second["slug"], found)
        self.assertIn(third["slug"], found)

    def test_a_resumed_draft_gets_a_related_video_no_other_short_uses(self):
        class Studio:
            def __init__(self, linked):
                self.linked, self.calls = linked, []

            def submit(self, function, *args):
                self.calls.append(args[1:])
                done = Future()
                done.set_result(self.linked)
                return done

        longs = [{"videoId": "L1", "title": "First long"}, {"videoId": "L2", "title": "Second long"}]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            taken = root / "other-short"
            taken.mkdir()
            (taken / "upload.json").write_text(json.dumps({"videoId": "S0", "relatedVideoId": "L1"}))
            run_dir = root / "resumed"
            run_dir.mkdir()
            (run_dir / "upload.json").write_text(json.dumps({"videoId": "S1", "scheduled": True}))
            failed = Studio(False)
            self.assertIsNone(paper_shorts._link_related(failed, None, root, run_dir, "S1", longs))
            self.assertNotIn("relatedVideoId", json.loads((run_dir / "upload.json").read_text()))
            studio = Studio(True)
            self.assertEqual(paper_shorts._link_related(studio, None, root, run_dir, "S1", longs), "L2")
            self.assertEqual(studio.calls, [("S1", "Second long")])
            self.assertEqual(json.loads((run_dir / "upload.json").read_text())["relatedVideoId"], "L2")

    def test_run_stops_loudly_when_the_specs_run_out(self):
        with patch.object(paper_shorts, "pending", return_value=[]):
            with self.assertRaises(paper_shorts.PaperShortsError):
                paper_shorts.run("reflection", 1)


if __name__ == "__main__":
    unittest.main()
