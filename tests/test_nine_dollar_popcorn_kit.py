"""Behavior of the Nine Dollar Popcorn storyboard kit (offline: no browser, model or built library)."""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ElementTree
from pathlib import Path
from unittest.mock import patch

KIT = Path(__file__).resolve().parents[1] / "scripts" / "nine_dollar_popcorn"
HAS_DEPS = all(importlib.util.find_spec(name) for name in ("skia", "scipy", "numpy", "fontTools"))
HAS_FONTS = Path("/usr/share/fonts/opentype/fira/FiraSans-Heavy.otf").is_file()

if HAS_DEPS:
    sys.path.insert(0, str(KIT))
    import build_art
    import build_audio
    import build_episode
    import narrate_gemini
    import render_storyboard
    from registry import CATEGORIES, PROPS


def library(root: Path) -> None:
    """A manifest-only library built from the kit's own registries."""
    (root / "art").mkdir(parents=True)
    (root / "audio").mkdir(parents=True)
    (root / "art" / "manifest.json").write_text(json.dumps({
        "props": {name: {} for name in PROPS}, "backgrounds": {name: {} for name in build_art.BACKGROUNDS},
        "cards": {name: {} for name in build_art.CARDS}}))
    (root / "audio" / "manifest.json").write_text(json.dumps({
        "sfx": {name: {} for name in build_audio.EFFECTS}, "music": {name: {} for name in build_audio.BEDS}}))


@unittest.skipUnless(HAS_DEPS, "skia-python, scipy, numpy and fonttools are required")
class StoryboardTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        library(self.root / "library")
        patcher = patch.object(render_storyboard, "LIBRARY", self.root / "library")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_numbers_count_up_in_their_own_format(self):
        self.assertEqual(render_storyboard.counted("$9.00", 1.0), "$9.00")
        self.assertEqual(render_storyboard.counted("$9.00", 0.0), "$0.00")
        self.assertEqual(render_storyboard.counted("85%", 0.0), "0%")
        self.assertTrue(render_storyboard.counted("$1,200", 0.999).startswith("$1,"))
        self.assertEqual(render_storyboard.counted("a big share", 0.3), "a big share")

    def test_scenes_take_their_times_from_the_spoken_sentences(self):
        (self.root / "timeline.json").write_text(json.dumps({"duration": 9.0, "sentences": [
            {"id": "s1", "start": 0.4, "end": 2.0}, {"id": "s2", "start": 2.5, "end": 4.0},
            {"id": "s3", "start": 4.4, "end": 6.0}]}))
        board = {"timeline": "timeline.json", "scenes": [
            {"id": "a", "type": "statement", "text": "x", "sentences": ["s1"]},
            {"id": "b", "type": "statement", "text": "y", "sentences": ["s2", "s3"]},
            {"id": "end", "type": "end_card", "hold": 3.0}]}
        render_storyboard.resolve_timing(board, self.root)
        first, second, last = board["scenes"]
        self.assertEqual((first["start"], first["end"]), (0.0, 2.25))
        self.assertEqual((second["start"], second["end"]), (2.25, 6.4))
        self.assertEqual((last["start"], last["end"]), (6.4, 9.4))
        self.assertEqual(render_storyboard.validate(board), [])

    def test_cues_put_items_a_beat_before_their_spoken_word(self):
        (self.root / "timeline.json").write_text(json.dumps({"duration": 12.0, "sentences": [
            {"id": "s1", "start": 1.0, "end": 3.0, "text": "A ticket costs ten dollars."},
            {"id": "s2", "start": 4.0, "end": 8.0, "text": "And the counter takes eight more."}]}))
        board = {"timeline": "timeline.json", "scenes": [
            {"id": "bars", "type": "bars", "sentences": ["s1", "s2"], "cue": [[0, "ten"], [1, 1.0], 1],
             "rows": [{"label": "a", "value": 1}, {"label": "b", "value": 2}, {"label": "c", "value": 3}]}]}
        render_storyboard.resolve_timing(board, self.root)
        scene = board["scenes"][0]
        # "ten" is word 3 of 5 in a 2 s sentence starting at 1.0 -> 2.2 s, shown 0.3 s earlier
        self.assertEqual(scene["cue_times"], [1.9, 5.0, 4.0])
        self.assertEqual(render_storyboard.item_times(scene, 9.0, 3), [1.9, 5.0, 4.0])
        self.assertEqual(render_storyboard.item_times({"first_at": 1, "step": 2}, 9.0, 3), [1.0, 3.0, 5.0])

    def test_emphasis_can_span_several_words(self):
        words = render_storyboard.statement_words({"text": "Almost a *second ticket,* paid in *snacks.*"})
        self.assertEqual([word for word, strong in words if strong], ["second", "ticket,", "snacks."])

    def test_an_unknown_sentence_stops_the_storyboard(self):
        (self.root / "timeline.json").write_text(json.dumps({"duration": 1.0, "sentences": []}))
        board = {"timeline": "timeline.json", "scenes": [
            {"id": "a", "type": "statement", "text": "x", "sentences": ["s9"]}]}
        with self.assertRaisesRegex(SystemExit, "s9"):
            render_storyboard.resolve_timing(board, self.root)

    def test_validation_rejects_what_the_channel_forbids(self):
        board = {"music": [{"bed": "elevator"}], "scenes": [
            {"id": "a", "type": "hologram", "start": 0, "end": 2},
            {"id": "b", "type": "prop_hero", "prop": "unicorn", "start": 2, "end": 20},
            {"id": "c", "type": "big_number", "value": "85%", "start": 21, "end": 24}]}
        errors = "\n".join(render_storyboard.validate(board, {"facts": {}}))
        for expected in ("unknown type 'hologram'", "unknown prop 'unicorn'", "the limit is 12s",
                         "previous scene ends", "cites no fact id", "unknown bed 'elevator'"):
            self.assertIn(expected, errors)

    def test_a_figure_needs_a_sourced_fact(self):
        scene = {"id": "n", "type": "big_number", "value": "85%", "start": 0, "end": 4, "facts": ["f1"]}
        unsourced = render_storyboard.validate({"scenes": [scene]}, {"facts": {"f1": {"value": "85%"}}})
        sourced = render_storyboard.validate(
            {"scenes": [scene]}, {"facts": {"f1": {"value": "85%", "source": "https://example.org/report"}}})
        self.assertTrue(any("no source" in error for error in unsourced))
        self.assertEqual(sourced, [])

    def test_the_shipped_example_matches_the_library(self):
        board = json.loads((KIT / "examples" / "style_test.json").read_text(encoding="utf-8"))
        self.assertEqual(render_storyboard.validate(board), [])


@unittest.skipUnless(HAS_DEPS, "skia-python, scipy, numpy and fonttools are required")
class EpisodeBuilderTests(unittest.TestCase):
    def test_one_episode_file_yields_aligned_narration_and_storyboard(self):
        narration, board, article = build_episode.build({"title": "T", "scenes": [
            {"id": "hook", "type": "statement", "text": "x",
             "say": ["First.", {"text": "Second one.", "say": "Second... one.", "pause": 0.7}]},
            {"id": "end", "type": "end_card", "hold": 4}]})
        self.assertEqual([s["id"] for s in narration["sentences"]], ["s001", "s002"])
        self.assertEqual(narration["sentences"][1], {"id": "s002", "text": "Second one.",
                                                      "say": "Second... one.", "pause_after": 0.7})
        self.assertEqual(board["scenes"][0]["sentences"], ["s001", "s002"])
        self.assertNotIn("say", board["scenes"][0])
        self.assertNotIn("sentences", board["scenes"][1])
        self.assertEqual(article.strip(), "First. Second one.")


@unittest.skipUnless(HAS_DEPS, "skia-python, scipy, numpy and fonttools are required")
class NarrationAssemblyTests(unittest.TestCase):
    def test_takes_are_placed_with_their_pauses_and_levelled(self):
        import numpy as np
        from scipy.io import wavfile

        rate = narrate_gemini.SR
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "voice").mkdir()
            tone = np.sin(2 * np.pi * 220 * np.arange(rate) / rate)
            wavfile.write(root / "voice" / "s1.wav", rate, (tone * 0.5 * 32767).astype(np.int16))
            wavfile.write(root / "voice" / "s2.wav", rate, (tone[:rate // 2] * 0.3 * 32767).astype(np.int16))
            script = {"lead_in": 0.5, "pause": 0.25, "tail": 1.0, "sentences": [
                {"id": "s1", "text": "One.", "pause_after": 0.75}, {"id": "s2", "text": "Two."}]}
            result = narrate_gemini.assemble(script, root / "voice", root)
            first, second = result["sentences"]
            self.assertEqual((first["start"], first["end"]), (0.5, 1.5))
            self.assertEqual((second["start"], second["end"]), (2.25, 2.75))
            self.assertEqual(result["duration"], 4.0)
            _, track = wavfile.read(root / "narration.wav")
            loud = np.abs(track[int(0.6 * rate):int(1.4 * rate)]).max()
            soft = np.abs(track[int(2.3 * rate):int(2.7 * rate)]).max()
            self.assertLess(loud / soft, 1.2)       # 0.5 against 0.3 before levelling
            self.assertEqual(np.abs(track[:int(0.4 * rate)]).max(), 0)


@unittest.skipUnless(HAS_DEPS, "skia-python, scipy, numpy and fonttools are required")
class NarrationTakeTests(unittest.TestCase):
    def tone(self, path, pitch, seconds=1.0, level=0.4):
        import numpy as np
        from scipy.io import wavfile

        rate = narrate_gemini.SR
        t = np.arange(int(rate * seconds)) / rate
        wave = sum(np.sin(2 * np.pi * pitch * harmonic * t) / harmonic for harmonic in range(1, 6))
        wavfile.write(path, rate, (wave / abs(wave).max() * level * 32767).astype("int16"))

    def test_takes_follow_their_words_when_sentences_are_renumbered(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            for name, reply in (("s001", "O Gemini disse\n\nFirst line."), ("s002", "Second... line."),
                                ("s003", "Sorry, something went wrong. Please try your request again.")):
                (folder / f"{name}.txt").write_text(reply + "\n")
                self.tone(folder / f"{name}.wav", 150)
            script = {"sentences": [{"id": "s001", "text": "A new opening."},
                                    {"id": "s002", "text": "First line."},
                                    {"id": "s003", "text": "Second line.", "say": "Second... line."}]}
            narrate_gemini.adopt_existing(script, folder)
            self.assertEqual(sorted(p.name for p in folder.glob("*.wav")), ["s002.wav", "s003.wav"])
            self.assertEqual(narrate_gemini.clean((folder / "s002.txt").read_text()), "First line.")
            self.assertFalse((folder / "s001.wav").exists())      # the error take is gone, not reused

    def test_a_quoted_sentence_matches_the_reply_that_leaves_its_quotation_marks_out(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / "s009.txt").write_text("Gemini said\n\nSo the woman went her way, and did eat.\n")
            self.tone(folder / "s009.wav", 150)
            script = {"sentences": [{"id": "s100", "text": "\"So the woman went her way, and did eat.\""}]}
            narrate_gemini.adopt_existing(script, folder)
            self.assertEqual([p.name for p in folder.glob("*.wav")], ["s100.wav"])
            self.assertEqual(narrate_gemini.clean("Gemini said \"A line.\""), narrate_gemini.clean("\"A line.\""))

    def test_a_different_voice_is_told_apart_from_the_approved_one(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            self.tone(folder / "approved.wav", 134)
            self.tone(folder / "again.wav", 134)
            self.tone(folder / "other.wav", 205)
            approved = narrate_gemini.fingerprint(folder / "approved.wav")
            self.assertTrue(narrate_gemini.same_voice(approved, narrate_gemini.fingerprint(folder / "again.wav"))[0])
            self.assertFalse(narrate_gemini.same_voice(approved, narrate_gemini.fingerprint(folder / "other.wav"))[0])

    def test_a_streamed_take_is_used_only_when_it_is_new_and_complete(self):
        earlier = {"mime": "audio/mpeg", "bytes": 30000, "ended": True, "idle": 90000.0}
        arriving = {"mime": "audio/mpeg", "bytes": 12000, "ended": False, "idle": 300.0}
        closed = {"mime": "audio/mpeg", "bytes": 30336, "ended": True, "idle": 200.0}
        stalled = {"mime": "audio/mpeg", "bytes": 30336, "ended": False,
                   "idle": narrate_gemini.STREAM_IDLE_MS + 1}
        empty = {"mime": "audio/mpeg", "bytes": 0, "ended": True, "idle": 9000.0}
        self.assertIsNone(narrate_gemini.finished_stream([earlier], 1))            # the previous sentence's audio
        self.assertIsNone(narrate_gemini.finished_stream([earlier, arriving], 1))  # still being delivered
        self.assertIsNone(narrate_gemini.finished_stream([earlier, empty], 1))     # closed with nothing in it
        self.assertEqual(narrate_gemini.finished_stream([earlier, closed], 1), 1)
        self.assertEqual(narrate_gemini.finished_stream([earlier, stalled], 1), 1)


@unittest.skipUnless(HAS_DEPS, "skia-python, scipy, numpy and fonttools are required")
class GeminiBudgetTests(unittest.TestCase):
    """Gemini narration hands over to ChatGPT web after too many failures or too much time."""

    def test_too_many_failed_sentences_stop_gemini(self):
        budget = narrate_gemini.Budget(max_failed=3, minutes=30)
        self.assertFalse(budget.check(failed=2, waiting=100))
        self.assertTrue(budget.check(failed=3, waiting=100))
        self.assertIn("3 sentences failed", budget.reason)

    def test_too_much_time_with_sentences_waiting_stops_gemini(self):
        now = [1000.0]
        budget = narrate_gemini.Budget(max_failed=6, minutes=30, clock=lambda: now[0])
        now[0] += 29 * 60
        self.assertFalse(budget.check(failed=0, waiting=50))
        now[0] += 2 * 60
        self.assertFalse(budget.check(failed=0, waiting=0))      # nothing waiting: it simply finished
        self.assertTrue(budget.check(failed=0, waiting=50))
        self.assertIn("after 30 minutes", budget.reason)

    def test_the_first_reason_is_kept_and_zero_turns_the_rule_off(self):
        budget = narrate_gemini.Budget(max_failed=1, minutes=30)
        budget.check(failed=1, waiting=5)
        reason = budget.reason
        budget.check(failed=9, waiting=5)
        self.assertEqual(budget.reason, reason)
        off = narrate_gemini.Budget(max_failed=0, minutes=0, clock=lambda: 10**9)
        self.assertFalse(off.check(failed=99, waiting=99))


@unittest.skipUnless(HAS_DEPS and shutil.which("ffmpeg"), "ffmpeg and the kit's libraries are required")
class MixTests(unittest.TestCase):
    def test_music_keeps_playing_after_the_voice_ends(self):
        import numpy as np
        from scipy.io import wavfile

        rate = render_storyboard.SR
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            tone = (np.sin(2 * np.pi * 220 * np.arange(rate * 3) / rate) * 0.3 * 32767).astype(np.int16)
            stereo = np.stack([tone, tone], axis=1)
            wavfile.write(root / "music.wav", rate, stereo)
            wavfile.write(root / "effects.wav", rate, np.zeros_like(stereo))
            wavfile.write(root / "voice.wav", rate, stereo[:rate])      # the voice stops after one second
            subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                            f"anullsrc=r={rate}:cl=stereo", "-i", str(root / "music.wav"), "-i",
                            str(root / "effects.wav"), "-i", str(root / "voice.wav"), "-filter_complex",
                            render_storyboard.audio_graph(0.0, 3.0), "-map", "[out]", "-t", "3",
                            str(root / "mix.wav")], check=True)
            _, mix = wavfile.read(root / "mix.wav")
            self.assertAlmostEqual(len(mix) / rate, 3.0, places=1)
            self.assertGreater(np.abs(mix[int(2.2 * rate):int(2.8 * rate)]).max(), 1000)   # the closing card


@unittest.skipUnless(HAS_DEPS, "skia-python, scipy, numpy and fonttools are required")
class LibraryTests(unittest.TestCase):
    def test_every_prop_has_a_category_and_a_meaning(self):
        self.assertGreaterEqual(len(PROPS), 70)
        for item in PROPS.values():
            self.assertIn(item.category, CATEGORIES, item.name)
            self.assertGreater(len(item.meaning), 15, item.name)

    @unittest.skipUnless(HAS_FONTS, "the Fira fonts are required to draw the props")
    def test_every_prop_draws_well_formed_svg_in_the_palette(self):
        import re

        from kit import PALETTE, svg

        allowed = {value.upper() for value in PALETTE.values()} | {"#000", "#000000"}
        for item in PROPS.values():
            markup = svg(item.draw())
            ElementTree.fromstring(markup)
            used = {colour.upper() for colour in re.findall(r'(?:fill|stroke)="(#[0-9A-Fa-f]{3,6})"', markup)}
            self.assertLessEqual(used, allowed, item.name)

    def test_every_automatic_sound_exists(self):
        for kind, (_, cues, _) in render_storyboard.SCENES.items():
            scene = {"parts": [{}] * 3, "rows": [[]] * 3, "nodes": [{}] * 3, "text": "a b c", "total": ["T", "1"],
                     "points": [{}] * 3, "items": ["a"] * 3, "value": "85%"}
            for _, name in cues(scene, 8.0):
                self.assertIn(name, build_audio.EFFECTS, kind)


if __name__ == "__main__":
    unittest.main()
