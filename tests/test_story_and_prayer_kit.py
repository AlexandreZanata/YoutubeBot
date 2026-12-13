"""Behavior of the Story & Prayer kit (offline: no network, Codex, Gemini or real episode needed)."""

from __future__ import annotations

import copy
import importlib.util
import json
import re
import shutil
import sys
import tempfile
import types
import unittest
from datetime import datetime
from itertools import pairwise
from pathlib import Path
from typing import ClassVar
from unittest.mock import patch

KIT = Path(__file__).resolve().parents[1] / "scripts" / "story_and_prayer"
sys.path.insert(0, str(KIT))

import follow_up
import narrate_chatgpt
import package
import scripture
import shots
import upload_run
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

    def test_the_pinned_comment_keeps_the_question_with_its_invitation(self):
        asked = [{"segment": "for_you", "text": "First."}, {"segment": "for_you", "text": "What are you waiting on?"},
                 {"segment": "for_you", "text": "Write it below."}]
        with patch.object(package, "flatten", return_value=asked):
            self.assertTrue(package.pinned_comment(demo.EPISODE).startswith(
                "What are you waiting on? Write it below.\n\nhttps://storyandprayer.com/"))
        with patch.object(package, "flatten", return_value=[asked[0], asked[2]]):
            self.assertTrue(package.pinned_comment(demo.EPISODE).startswith("Write it below.\n\n"))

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

    def test_a_quiet_peaky_capture_gets_a_limiter_and_a_normal_one_only_a_static_gain(self):
        def chain_for(lufs, peak):
            with patch.object(self.render_stills, "measure", return_value={"lufs": lufs, "true_peak": peak}):
                return self.render_stills.narration_filter(Path("narration.wav"))

        chain, gain, _, limited = chain_for(-29.0, -4.8)          # ChatGPT Read aloud: static gain stops at -25.6
        self.assertTrue(limited)
        self.assertIn("alimiter", chain)
        self.assertAlmostEqual(gain, 11.5)
        chain, gain, _, limited = chain_for(-20.0, -10.0)         # reaches -16 on gain alone
        self.assertFalse(limited)
        self.assertEqual(chain, "volume=4.0dB")
        self.assertNotIn("atempo", chain_for(-29.0, -4.8)[0])      # tempo and pitch are never touched

    def test_narration_gain_is_one_static_value_that_keeps_the_peak_headroom(self):
        gain, levels = self.render_stills.narration_gain(self.run_dir / "narration.wav")
        self.assertLessEqual(levels["true_peak"] + gain, -1.5 + 0.05)


def short_run(root: Path, sentences: list[dict], seconds_each: float = 1.0) -> Path:
    """A tiny Short folder: narration.json, takes, an assembled narration.wav, timeline.json and a picture."""
    import wave

    from PIL import Image

    folder = root / "short"
    (folder / "voice").mkdir(parents=True)
    rate, cursor, timeline = 48000, 0.3, []
    for sentence in sentences:
        timeline.append({"id": sentence["id"], "start": cursor, "end": cursor + seconds_each, "text": sentence["text"]})
        (folder / "voice" / f"{sentence['id']}.wav").write_bytes(b"RIFF")
        cursor += seconds_each + 0.4
    total = cursor + 0.3
    with wave.open(str(folder / "narration.wav"), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(b"\x00\x10" * int(total * rate))
    (folder / "narration.json").write_text(json.dumps({"sentences": sentences}), encoding="utf-8")
    (folder / "timeline.json").write_text(json.dumps({"duration": total, "sentences": timeline}), encoding="utf-8")
    Image.new("RGB", (941, 1672), (16, 30, 60)).save(folder / "background.png")
    return root


SHORT_SENTENCES = [{"id": "s001", "text": "Hannah has walked the road to Shiloh every year."},
                   {"id": "s002", "text": "\"So the woman went her way, and did eat.\"", "ref": "1sa-1-18"}]


@unittest.skipUnless(HAS_SKIA, "skia-python, numpy and Pillow are required")
class ShortRenderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import render_short
        cls.render_short = render_short
        cls.temp = tempfile.TemporaryDirectory()
        cls.run_dir = short_run(Path(cls.temp.name), SHORT_SENTENCES)
        cls.stage = render_short.Stage(cls.run_dir)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_a_complete_short_validates_and_a_missing_take_is_reported(self):
        self.assertEqual(self.render_short.problems(self.run_dir), [])
        take = self.run_dir / "short" / "voice" / "s002.wav"
        saved = take.read_bytes()
        take.unlink()
        try:
            self.assertEqual(self.render_short.problems(self.run_dir), ["no take for s002"])
        finally:
            take.write_bytes(saved)

    def test_captions_follow_the_voice_and_vanish_between_sentences(self):
        first = self.stage.bgra(1.0)                 # inside the first sentence
        gap = self.stage.bgra(self.stage.cues[0]["end"] + 0.3)
        self.assertNotEqual(first, gap)
        self.assertNotEqual(self.stage.bgra(1.0), self.stage.bgra(2.6))

    def test_a_quoted_verse_carries_its_reference(self):
        self.assertEqual(self.stage.refs, {"s002": "1sa-1-18"})

    def test_the_frame_is_vertical_and_starts_from_the_ink_fade(self):
        data = self.stage.draw(0.0).toarray()
        self.assertEqual(data.shape[:2], (1920, 1080))
        self.assertLess(int(data[..., :3].max()), 60)

    def test_captions_are_wrapped_evenly_without_a_lonely_last_word(self):
        _, lines = self.render_short.balanced(
            "So she gets up and walks, alone, to the house of the Lord.", 68, 900, 4)
        self.assertGreater(len(lines), 1)
        self.assertTrue(all(len(line.split()) >= 2 for line in lines), lines)

    def test_the_camera_stays_inside_the_picture_and_keeps_its_shape(self):
        for t in (0.0, self.stage.total / 2, self.stage.total):
            x0, y0, x1, y1 = self.stage.crop(t)
            self.assertGreaterEqual(x0, 0)
            self.assertGreaterEqual(y0, 0)
            self.assertLessEqual(x1, 941.0001)
            self.assertLessEqual(y1, 1672.0001)
            self.assertAlmostEqual((x1 - x0) / (y1 - y0), 1080 / 1920, places=3)

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg is required")
    def test_render_writes_a_vertical_video_and_never_marks_it_uploaded(self):
        out = Path(self.temp.name) / "short.mp4"
        manifest = self.render_short.render(self.run_dir, out)
        self.assertTrue(out.is_file())
        self.assertEqual(manifest["size"], [1080, 1920])
        self.assertFalse(manifest["uploaded"])
        self.assertTrue((self.run_dir / "short" / "render_manifest.json").is_file())


class ShortPackageTests(unittest.TestCase):
    def episode(self, **extra) -> dict:
        return {"short_title": "Hannah Prayed for Years", "short_description": "A quiet verse about waiting.",
                "tags": ["Hannah"], **extra}

    def folder(self, root: Path, episode: dict) -> Path:
        (root / "short").mkdir()
        (root / "episode.json").write_text(json.dumps(episode), encoding="utf-8")
        (root / "scripture.json").write_text(json.dumps({"entries": [{"id": "1sa-1-18", "ref": "1 Samuel 1:18"}]}))
        (root / "short" / "narration.json").write_text(json.dumps({"sentences": SHORT_SENTENCES}), encoding="utf-8")
        return root

    def test_the_short_metadata_has_its_hashtag_scripture_and_no_link(self):
        with tempfile.TemporaryDirectory() as temp:
            run = self.folder(Path(temp), self.episode())
            meta = package.package_short(run)
            self.assertEqual(meta["title"], "Hannah Prayed for Years #Shorts")
            self.assertEqual(meta["scripture"], ["1 Samuel 1:18"])
            self.assertTrue(meta["description"].rstrip().endswith("#shorts #biblestories #prayer #faith"))
            self.assertNotIn("http", meta["description"])
            self.assertTrue((run / "short" / "metadata.json").is_file())
            self.assertEqual(meta["tags"], "Hannah")    # one comma-separated string, the way the upload path reads it

    def test_a_short_without_copy_or_with_its_own_link_is_refused(self):
        with tempfile.TemporaryDirectory() as temp, self.assertRaises(SystemExit):
            package.package_short(self.folder(Path(temp), {"tags": []}))
        with tempfile.TemporaryDirectory() as temp, self.assertRaises(SystemExit):
            linked = self.episode(short_description="Read it at https://storyandprayer.com/start/")
            package.package_short(self.folder(Path(temp), linked))


class OnePassNarrationTests(unittest.TestCase):
    SENTENCES: ClassVar[list[dict]] = [
        {"id": "s1", "text": "Hannah has walked the road to Shiloh."},
        {"id": "s2", "text": "\"So the woman went her way.\"", "say": "So the woman went her way."},
        {"id": "s3", "text": "Amen."}]

    def words(self, text: str, step: float = 0.5, skip: tuple = ()) -> list[dict]:
        heard = [w for w in text.split() if w not in skip]
        return [{"word": f" {w}", "start": i * step, "end": i * step + 0.4} for i, w in enumerate(heard)]

    def test_each_sentence_is_laid_over_the_words_that_were_spoken(self):
        spoken = "Hannah has walked the road to Shiloh. So the woman went her way. Amen."
        rows, report = narrate_chatgpt.align(self.SENTENCES, self.words(spoken))
        self.assertEqual([r["id"] for r in rows], ["s1", "s2", "s3"])
        self.assertEqual((rows[0]["start"], rows[0]["end"]), (0.0, 3.4))
        self.assertEqual(rows[1]["start"], 3.5)
        self.assertGreater(rows[2]["start"], rows[1]["end"])
        self.assertEqual(report["coverage"], 1.0)
        self.assertEqual(rows[1]["text"], self.SENTENCES[1]["text"])     # the caption keeps the quotation marks

    def test_one_misheard_word_does_not_move_a_sentence(self):
        spoken = "Hannah has walked the road to Shiloh. So the woman went her way. Amen."
        rows, report = narrate_chatgpt.align(self.SENTENCES, self.words(spoken, skip=("woman",)))
        self.assertAlmostEqual(rows[1]["start"], 3.5)
        self.assertEqual(report["weak_sentences"], [])
        self.assertLess(report["coverage"], 1.0)

    def test_sentences_never_overlap_and_a_recording_of_another_text_is_refused(self):
        rows, _ = narrate_chatgpt.align(self.SENTENCES, self.words("Hannah has walked the road to Shiloh So woman went Amen"))
        self.assertTrue(all(a["end"] <= b["start"] + 1e-9 for a, b in pairwise(rows)))
        with self.assertRaises(SystemExit):
            narrate_chatgpt.align(self.SENTENCES, self.words("completely different words here"))

    def test_the_message_breaks_paragraphs_where_a_sentence_asks_for_a_long_pause(self):
        script = {"pause": 0.5, "sentences": [{"id": "a", "text": "One."}, {"id": "b", "text": "Two.", "pause_after": 1.2},
                                              {"id": "c", "text": "Three.", "say": "Three!"}]}
        self.assertEqual(narrate_chatgpt.script_text(script), "One. Two.\n\nThree!")

    def test_alignment_retries_on_the_cpu_when_cuda_runs_out_of_memory(self):
        devices = []

        class Word:
            word, start, end = "Hello", 0.0, 0.4

        class Segment:
            words = [Word()]

        class FakeModel:
            def __init__(self, name, device, compute_type):
                devices.append(device)
                if device == "cuda":
                    raise RuntimeError("CUDA failed with error out of memory")

            def transcribe(self, *args, **kwargs):
                return [Segment()], None

        fake_whisper = types.SimpleNamespace(WhisperModel=FakeModel)
        fake_torch = types.SimpleNamespace(cuda=types.SimpleNamespace(is_available=lambda: True))
        with patch.dict(sys.modules, {"faster_whisper": fake_whisper, "torch": fake_torch}):
            words = narrate_chatgpt.recognise(Path("narration.wav"))
        self.assertEqual(devices, ["cuda", "cpu"])
        self.assertEqual(words, [{"word": "Hello", "start": 0.0, "end": 0.4}])

    def test_recover_gaps_adds_the_closing_lines_the_first_pass_skipped(self):
        first = [{"word": " Amen.", "start": 881.64, "end": 882.08}]
        spoken = [{"word": " Amen.", "start": 0.0, "end": 0.4}, {"word": " May", "start": 1.0, "end": 1.2},
                  {"word": " the", "start": 1.2, "end": 1.3}]
        with patch.object(narrate_chatgpt.subprocess, "run"), patch.object(narrate_chatgpt, "recognise", return_value=spoken):
            words = narrate_chatgpt.recover_gaps(Path("narration.wav"), first, 908.8)
        self.assertEqual([w["word"] for w in words], [" Amen.", " May", " the"])
        self.assertAlmostEqual(words[1]["start"], 882.08 - 0.3 + 1.0, places=1)

    def test_recover_gaps_fills_a_stretch_skipped_in_the_middle(self):
        first = [{"word": " Amen.", "start": 880.0, "end": 880.4}, {"word": " yourself", "start": 905.0, "end": 905.5}]
        spoken = [{"word": " May", "start": 1.0, "end": 1.2}, {"word": " Tomorrow", "start": 12.0, "end": 12.5}]
        with patch.object(narrate_chatgpt.subprocess, "run"), patch.object(narrate_chatgpt, "recognise", return_value=spoken):
            words = narrate_chatgpt.recover_gaps(Path("narration.wav"), first, 906.1)
        self.assertEqual([w["word"] for w in words], [" Amen.", " May", " Tomorrow", " yourself"])

    def test_recover_gaps_tries_another_start_when_the_first_cut_is_nearly_empty(self):
        first = [{"word": " Amen.", "start": 880.0, "end": 880.6}, {"word": " yourself", "start": 904.7, "end": 905.2}]
        thin = [{"word": " Amen.", "start": 0.5, "end": 1.4}]
        full = [{"word": f" w{i}", "start": 1.0 + i * 0.4, "end": 1.3 + i * 0.4} for i in range(55)]
        with patch.object(narrate_chatgpt.subprocess, "run"), \
                patch.object(narrate_chatgpt, "recognise", side_effect=[thin, full]) as recognise:
            words = narrate_chatgpt.recover_gaps(Path("narration.wav"), first, 906.1)
        self.assertEqual(recognise.call_count, 2)
        self.assertEqual(len(words), 2 + 55)

    def test_recover_gaps_leaves_a_complete_recognition_alone(self):
        first = [{"word": " Amen.", "start": 881.64, "end": 882.08}, {"word": " Peace.", "start": 884.0, "end": 884.4}]
        with patch.object(narrate_chatgpt, "recognise", side_effect=AssertionError("must not run")):
            self.assertEqual(narrate_chatgpt.recover_gaps(Path("narration.wav"), first, 885.5), first)

    def test_alignment_does_not_hide_an_unrelated_error(self):
        class FakeModel:
            def __init__(self, name, device, compute_type):
                raise RuntimeError("the model file is corrupt")

        fake_whisper = types.SimpleNamespace(WhisperModel=FakeModel)
        fake_torch = types.SimpleNamespace(cuda=types.SimpleNamespace(is_available=lambda: True))
        with patch.dict(sys.modules, {"faster_whisper": fake_whisper, "torch": fake_torch}):
            with self.assertRaises(RuntimeError):
                narrate_chatgpt.recognise(Path("narration.wav"))


class UploadRunTests(unittest.TestCase):
    NOW = datetime(2026, 12, 7, 12, 0)  # noqa: DTZ001  (slots are naive Cuiaba wall time)

    def test_the_slot_is_explicit_and_at_least_an_hour_ahead(self):
        self.assertEqual(upload_run.parse_slot("2026-12-09 21:00", self.NOW), datetime(2026, 12, 9, 21, 0))  # noqa: DTZ001
        with self.assertRaises(SystemExit):
            upload_run.parse_slot("2026-12-07 12:30", self.NOW)
        with self.assertRaises(SystemExit):
            upload_run.parse_slot("tomorrow evening", self.NOW)

    def test_a_short_is_told_apart_and_gets_the_files_the_upload_path_reads(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / "short"
            run.mkdir()
            (run / "short.mp4").write_bytes(b"video")
            (run / "background.png").write_bytes(b"picture")
            self.assertEqual(upload_run.kind_of(run, {"kind": "short"}), "short")
            self.assertEqual(upload_run.kind_of(Path(tmp) / "01-hannah", {}), "long")
            upload_run.prepare_short(run)
            self.assertEqual((run / "video.mp4").read_bytes(), b"video")
            self.assertEqual((run / "thumbnail.png").read_bytes(), b"picture")

    def test_a_scheduled_video_moves_only_when_the_slot_differs(self):
        scheduled = {"videoId": "ID", "slot": "2026-12-09 21:00", "scheduled": True}
        self.assertFalse(upload_run.needs_move(scheduled, datetime(2026, 12, 9, 21, 0)))  # noqa: DTZ001
        self.assertTrue(upload_run.needs_move(scheduled, datetime(2026, 12, 7, 21, 0)))  # noqa: DTZ001

    def test_a_short_that_was_not_rendered_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(SystemExit):
            upload_run.prepare_short(Path(tmp))


class FollowUpTests(unittest.TestCase):
    PUBLIC, PRIVATE = "VIDEO_PRIVACY_PUBLIC", "VIDEO_PRIVACY_PRIVATE"

    def videos(self, long_privacy, short_privacy) -> list[dict]:
        return [{"id": "LONG", "privacy": long_privacy, "title": "Hannah"},
                {"id": "SHORT", "privacy": short_privacy, "title": "Hannah #Shorts"}]

    def test_nothing_is_due_while_the_episode_is_not_public(self):
        due = follow_up.plan("LONG", "SHORT", self.videos(self.PRIVATE, self.PRIVATE), linked=False)
        self.assertEqual(due, {"long_public": False, "link_related": False, "pin": []})

    def test_the_episode_going_public_links_the_short_and_pins_only_public_videos(self):
        due = follow_up.plan("LONG", "SHORT", self.videos(self.PUBLIC, self.PRIVATE), linked=False)
        self.assertEqual(due, {"long_public": True, "link_related": True, "pin": ["LONG"]})
        later = follow_up.plan("LONG", "SHORT", self.videos(self.PUBLIC, self.PUBLIC), linked=True)
        self.assertEqual(later, {"long_public": True, "link_related": False, "pin": ["LONG", "SHORT"]})

    def test_a_missing_upload_record_is_refused_and_the_ids_are_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / "short").mkdir()
            with self.assertRaises(SystemExit):
                follow_up.video_ids(run)
            (run / "upload.json").write_text(json.dumps({"videoId": "LONG"}), encoding="utf-8")
            (run / "short" / "upload.json").write_text(json.dumps({"videoId": "SHORT"}), encoding="utf-8")
            self.assertEqual(follow_up.video_ids(run), ("LONG", "SHORT"))


if __name__ == "__main__":
    unittest.main()
