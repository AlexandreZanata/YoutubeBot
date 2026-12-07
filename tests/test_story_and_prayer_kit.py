"""Behavior of the Story & Prayer kit (offline: no network, Codex, Gemini or real episode needed)."""

from __future__ import annotations

import copy
import importlib.util
import json
import re
import sys
import tempfile
import unittest
from itertools import pairwise
from pathlib import Path
from unittest.mock import patch

KIT = Path(__file__).resolve().parents[1] / "scripts" / "story_and_prayer"
sys.path.insert(0, str(KIT))

import package
import scripture
import shots
import validate_episode

HAS_DEPS = all(importlib.util.find_spec(name) for name in ("numpy", "PIL"))
HAS_SKIA = HAS_DEPS and importlib.util.find_spec("skia") is not None
if HAS_DEPS:
    import demo

VERSE = "And she was in bitterness of soul, and prayed unto the LORD, and wept sore."


def episode_with(say, **extra) -> dict:
    scene = {"id": "sc01", "segment": "cold_open", "type": "scene", "refs": [], "say": say,
             "art": "A woman at a table.", "shots": [{"frame": "wide", "at": 0}, {"frame": "wide", "at": 1}]}
    return {"scenes": [scene], "characters": {}, **extra}


class ScriptureTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        cache = self.root / "cache" / "kjv"
        cache.mkdir(parents=True)
        (cache / "1-samuel-1-10.json").write_text(json.dumps({"text": VERSE + "\n"}))
        for patcher in (patch.object(scripture, "CACHE", self.root / "cache"),
                        patch("urllib.request.urlopen", side_effect=AssertionError("network used"))):
            patcher.start()
            self.addCleanup(patcher.stop)

    def run_folder(self, spoken: str, ledger_text: str = VERSE) -> Path:
        run = self.root / "run"
        run.mkdir(exist_ok=True)
        (run / "scripture.json").write_text(json.dumps({"translation": "KJV", "entries": [
            {"id": "1sa-1-10", "ref": "1 Samuel 1:10", "translation": "KJV", "use": "quoted", "text": ledger_text}]}))
        scene = {"id": "sc09", "segment": "story_2", "type": "scripture", "ref": "1sa-1-10", "refs": ["1sa-1-10"],
                 "say": [{"text": spoken, "scripture": "1sa-1-10"}]}
        (run / "episode.json").write_text(json.dumps({"scenes": [scene]}))
        return run

    def test_accepts_a_verbatim_quote_with_straight_or_curly_quotes(self):
        for spoken in (f'"{VERSE}"', "“prayed unto the LORD, and wept sore,” she said"):
            self.assertEqual(scripture.check(self.run_folder(spoken)), [], spoken)

    def test_rejects_one_changed_word(self):
        problems = scripture.check(self.run_folder('"And she was in bitterness of heart, and prayed unto the LORD."'))
        self.assertTrue(any("not verbatim" in p for p in problems), problems)

    def test_rejects_a_ledger_text_that_differs_from_the_source(self):
        problems = scripture.check(self.run_folder(f'"{VERSE}"', ledger_text=VERSE.replace("wept", "wept bitterly")))
        self.assertTrue(any("differs from the source" in p for p in problems), problems)

    def test_ledger_ids_follow_the_reference(self):
        self.assertEqual(scripture.entry_id("1 Samuel 1:10"), "1sa-1-10")
        self.assertEqual(scripture.entry_id("Genesis 12:1-3"), "gen-12-1-3")


class ValidatorTests(unittest.TestCase):
    def test_long_sentence_is_a_problem_but_quoted_scripture_is_exempt(self):
        long = " ".join(["word"] * 30) + "."
        errors, _, _ = validate_episode.validate(episode_with(["Short one.", long]))
        self.assertTrue(any("30 words" in e for e in errors), errors)
        quoted = episode_with(["Short one.", {"text": long, "scripture": "x"}])
        errors, _, _ = validate_episode.validate(quoted)
        self.assertFalse(any("30 words" in e for e in errors), errors)

    def test_missing_segment_and_interleaving_are_reported(self):
        errors, _, _ = validate_episode.validate(episode_with(["One.", "Two."]))
        self.assertIn("segment missing: prayer", errors)
        base = episode_with(["One.", "Two."])
        again = copy.deepcopy(base["scenes"][0])
        again["id"] = "sc02"
        other = {**again, "id": "sc03", "segment": "promise"}
        base["scenes"] += [other, again]
        errors, _, _ = validate_episode.validate(base)
        self.assertTrue(any("interleave" in e for e in errors), errors)

    def test_prayer_must_end_with_amen_and_have_enough_lines(self):
        prayer = {"id": "prayer", "segment": "prayer", "type": "prayer", "art": "A candle.",
                  "say": [f"Line {n}." for n in range(20)]}
        episode = {"scenes": [prayer], "characters": {}}
        errors, _, _ = validate_episode.validate(episode)
        self.assertIn('the prayer must end with exactly "Amen."', errors)
        prayer["say"][-1] = "Amen."
        errors, _, _ = validate_episode.validate(episode)
        self.assertNotIn('the prayer must end with exactly "Amen."', errors)
        prayer["say"] = prayer["say"][:5] + ["Amen."]
        errors, _, _ = validate_episode.validate(episode)
        self.assertTrue(any("prayer has 6 lines" in e for e in errors), errors)

    def test_banned_phrases_dashes_and_text_in_art(self):
        episode = episode_with(["We will pray for you — now.", "Sow a seed."])
        episode["scenes"][0]["art"] = "A door with the word HOPE written above it."
        errors, _, _ = validate_episode.validate(episode)
        joined = "\n".join(errors)
        for needle in ("we will pray for you", "seed", "em or en dash", "art asks for text"):
            self.assertIn(needle, joined)

    @unittest.skipUnless(HAS_DEPS, "numpy and Pillow are required")
    def test_the_demo_episode_has_only_budget_problems(self):
        errors, _, table = validate_episode.validate(demo.EPISODE)
        self.assertEqual(len(table), 8)
        self.assertTrue(all("total" in e or "prayer has" in e for e in errors), errors)


class ShotTests(unittest.TestCase):
    def test_focus_expands_to_16_9_inside_the_image_with_a_minimum_width(self):
        width, height = 1536, 1024
        small = shots.expand_focus([0.48, 0.48, 0.52, 0.52], width, height)
        self.assertAlmostEqual((small[2] - small[0]) / width, 0.42, places=3)
        corner = shots.expand_focus([0.0, 0.0, 0.1, 0.1], width, height)
        self.assertGreaterEqual(corner[0], 0)
        self.assertGreaterEqual(corner[1], 0)
        tall = shots.expand_focus([0.2, 0.1, 0.4, 0.9], width, height)
        for crop in (small, corner, tall):
            self.assertAlmostEqual((crop[2] - crop[0]) / (crop[3] - crop[1]), 16 / 9, places=4)
            self.assertLessEqual(crop[2], width + 1e-6)
            self.assertLessEqual(crop[3], height + 1e-6)
        self.assertLessEqual(tall[2] - tall[0], width)

    def test_detail_shot_pushes_in_to_its_nominal_crop(self):
        start, end = shots.detail_path([0.4, 0.3, 0.6, 0.5], 1536, 1024)
        self.assertGreaterEqual(start[2] - start[0], end[2] - end[0])
        self.assertAlmostEqual((end[2] - end[0]) / 1536, 0.42, places=3)

    def test_ease_is_monotonic_and_reaches_both_ends(self):
        values = [shots.ease(i / 200) for i in range(201)]
        self.assertEqual((values[0], round(values[-1], 9)), (0.0, 1.0))
        self.assertTrue(all(b >= a for a, b in pairwise(values)))

    def test_wide_moves_differ_between_neighbours(self):
        moves, previous = [], None
        for number in range(1, 30):
            previous = shots.pick_move("sc07", number, previous)
            moves.append(previous)
        self.assertTrue(all(a != b for a, b in pairwise(moves)))
        self.assertEqual(set(moves), set(shots.WIDE_MOVES))

    @unittest.skipUnless(HAS_DEPS, "numpy and Pillow are required")
    def test_plan_times_scenes_from_sentences_and_ends_after_the_hold(self):
        timeline = demo.timeline(demo.EPISODE)
        planned = shots.plan(demo.EPISODE, timeline)
        scenes = planned["scenes"]
        self.assertEqual(scenes[0]["start"], 0.0)
        first = timeline["sentences"][4]["start"]  # first sentence of the title card
        self.assertAlmostEqual(scenes[1]["start"], first - 0.25, places=3)
        self.assertAlmostEqual(planned["duration"], timeline["sentences"][-1]["end"] + 4, places=3)
        self.assertTrue(all(a["end"] == b["start"] for a, b in pairwise(scenes)))
        for scene in scenes:
            self.assertEqual(scene["shots"][0]["start"], scene["start"])
            self.assertEqual(scene["shots"][-1]["end"], scene["end"])


@unittest.skipUnless(HAS_DEPS, "numpy and Pillow are required")
class PackageTests(unittest.TestCase):
    def setUp(self):
        self.timeline = demo.timeline(demo.EPISODE)

    def test_chapters_start_at_zero_and_none_is_shorter_than_ten_seconds(self):
        chapters = package.chapters(demo.EPISODE, self.timeline)
        self.assertEqual(chapters[0]["time"], "0:00")
        self.assertTrue(all(c["length"] >= 10 for c in chapters), chapters)
        self.assertIn("The prayer", [c["title"] for c in chapters])

    def test_short_segments_merge_into_the_previous_chapter(self):
        segments = [c["segment"] for c in package.chapters(demo.EPISODE, self.timeline)]
        self.assertNotIn("promise", segments)
        self.assertEqual(segments[0], "cold_open")

    def test_srt_is_well_formed(self):
        text = package.subtitles(demo.EPISODE, self.timeline)
        blocks = text.strip().split("\n\n")
        self.assertEqual(len(blocks), len(self.timeline["sentences"]))
        last = -1.0
        for number, block in enumerate(blocks, 1):
            lines = block.split("\n")
            self.assertEqual(lines[0], str(number))
            match = re.fullmatch(r"(\d\d):(\d\d):(\d\d),(\d{3}) --> (\d\d):(\d\d):(\d\d),(\d{3})", lines[1])
            self.assertIsNotNone(match, lines[1])
            start = int(match[1]) * 3600 + int(match[2]) * 60 + int(match[3]) + int(match[4]) / 1000
            end = int(match[5]) * 3600 + int(match[6]) * 60 + int(match[7]) + int(match[8]) / 1000
            self.assertLess(start, end)
            self.assertGreaterEqual(start, last)
            last = start
            self.assertTrue(lines[2:])

    def test_description_needs_the_body_and_carries_link_chapters_and_scripture(self):
        with self.assertRaises(SystemExit):
            package.description(demo.EPISODE, demo.LEDGER, self.timeline)
        episode = {**demo.EPISODE, "description": " ".join(["calm"] * 120)}
        text = package.description(episode, demo.LEDGER, self.timeline)
        self.assertTrue(text.startswith("The Waiting Season, day 1: Mara. The page for this story and prayer is free: "))
        self.assertIn("utm_campaign=demo-season&utm_content=day-1", text)
        self.assertIn("0:00 ", text)
        self.assertIn("Scripture: Demo 1:1, King James Version.", text)
        self.assertTrue(text.rstrip().endswith("#bible #prayer #faith #christian #biblestory"))
        self.assertIn("utm_medium=comment", package.pinned_comment(episode))


@unittest.skipUnless(HAS_SKIA, "skia-python, numpy and Pillow are required")
class RenderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import render_stills
        cls.render_stills = render_stills
        cls.temp = tempfile.TemporaryDirectory()
        cls.run_dir = demo.build(Path(cls.temp.name))
        cls.stage = render_stills.Stage(cls.run_dir)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def frame(self, t: float) -> bytes:
        return self.stage.bgra(t)

    def test_a_prayer_frame_changes_when_a_new_line_begins(self):
        prayer = next(s for s in self.stage.scenes if s["type"] == "prayer")
        second = prayer["sentences"][2]["start"]
        before, after = self.frame(second - 0.6), self.frame(second + 0.6)
        self.assertNotEqual(before, after)

    def test_nothing_is_frozen_inside_a_shot(self):
        self.assertNotEqual(self.frame(3.0), self.frame(3.2))

    def test_first_frame_is_the_ink_fade(self):
        data = self.stage.draw(0.0).toarray()
        self.assertLess(int(data[..., :3].max()), 60)

    def test_validate_passes_for_the_demo_and_reports_a_missing_focus_box(self):
        self.assertEqual(self.render_stills.validate(self.run_dir), [])
        focus = self.run_dir / "art" / "focus.json"
        saved = focus.read_text()
        focus.write_text("{}")
        try:
            problems = self.render_stills.validate(self.run_dir)
        finally:
            focus.write_text(saved)
        self.assertTrue(any("no focus box" in p for p in problems), problems)

    def test_narration_gain_is_one_static_value_that_keeps_the_peak_headroom(self):
        gain, levels = self.render_stills.narration_gain(self.run_dir / "narration.wav")
        self.assertLessEqual(levels["true_peak"] + gain, -1.5 + 0.05)


if __name__ == "__main__":
    unittest.main()
