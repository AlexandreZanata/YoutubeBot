"""Gemini to ChatGPT web fallback policy of the Shorts engine (offline: only a temporary state file)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from tools.ytbot import engine_fallback as fallback

NOW = 1_000_000.0


class EngineFallbackTests(unittest.TestCase):
    def setUp(self):
        self._directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._directory.cleanup)
        self.path = Path(self._directory.name) / "gemini-fallback.json"

    def test_gemini_is_used_until_it_misbehaves(self):
        self.assertTrue(fallback.usable(NOW, self.path))
        self.assertEqual(fallback.describe(NOW, self.path), "Gemini in use")

    def test_one_failure_is_tolerated_and_two_in_a_row_pause_gemini_for_an_hour(self):
        self.assertFalse(fallback.failed("timeout", NOW, self.path))
        self.assertTrue(fallback.usable(NOW, self.path))
        self.assertTrue(fallback.failed("timeout again", NOW, self.path))
        self.assertFalse(fallback.usable(NOW + 60, self.path))
        self.assertIn("paused", fallback.describe(NOW + 60, self.path))
        self.assertTrue(fallback.usable(NOW + fallback.COOLDOWN_SECONDS + 1, self.path))

    def test_a_good_stage_in_between_resets_the_failure_count(self):
        fallback.failed("timeout", NOW, self.path)
        self.assertFalse(fallback.succeeded(90, NOW, self.path))
        self.assertFalse(fallback.failed("timeout", NOW, self.path))
        self.assertTrue(fallback.usable(NOW, self.path))

    def test_one_slow_stage_pauses_gemini_at_once_even_though_it_finished(self):
        self.assertTrue(fallback.succeeded(fallback.STAGE_BUDGET_SECONDS + 1, NOW, self.path))
        self.assertFalse(fallback.usable(NOW + 1, self.path))
        self.assertIn("took", fallback.describe(NOW + 1, self.path))

    def test_the_pause_is_shared_through_the_state_file(self):
        fallback.failed("a", NOW, self.path)
        fallback.failed("b", NOW, self.path)
        self.assertTrue(self.path.is_file())
        self.assertEqual(oct(self.path.stat().st_mode & 0o777), "0o600")


class BestEffortTests(unittest.TestCase):
    """A state file that cannot be written never fails a Short; the counters stay in memory."""

    def test_an_unwritable_state_file_keeps_the_policy_working_in_memory(self):
        fallback._memory.clear()
        self.addCleanup(fallback._memory.clear)
        with patch.object(fallback, "write_private", side_effect=ValueError("a private real directory is required")), \
                patch.object(fallback, "read_private", side_effect=ValueError("not private")):
            self.assertTrue(fallback.usable())
            self.assertFalse(fallback.failed("first"))
            self.assertTrue(fallback.failed("second"))        # no exception, and the pause still takes effect
            self.assertFalse(fallback.usable())


class NarrationRoutingTests(unittest.TestCase):
    """`faith_shorts._generate_narration` follows the policy: ChatGPT web takes over, no Gemini call is made."""

    def setUp(self):
        self._directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._directory.cleanup)
        self.run_dir = Path(self._directory.name)
        state = patch.object(fallback, "STATE", self.run_dir / "gemini-fallback.json")
        state.start()
        self.addCleanup(state.stop)

    def narrate(self):
        from tools.ytbot import faith_shorts

        stages = {"narration", "background"}
        with patch.object(faith_shorts.gemini, "generate_script", side_effect=RuntimeError("down")) as gemini, \
                patch.object(faith_shorts, "generate_script", return_value="the words") as chatgpt, \
                patch.object(faith_shorts.chat, "capture_audio") as audio:
            text = faith_shorts._generate_narration(MagicMock(), None, "topic", self.run_dir, stages)
        return text, gemini, chatgpt, audio

    def test_two_failed_shorts_in_a_row_stop_gemini_for_the_next_one(self):
        for _ in range(2):
            text, gemini, _, _ = self.narrate()
            self.assertEqual(text, "the words")           # each failing Short still falls back by itself
            gemini.assert_called_once()
        self.assertFalse(fallback.usable())
        _, gemini, chatgpt, audio = self.narrate()
        gemini.assert_not_called()                        # the third Short never asks Gemini
        chatgpt.assert_called_once()
        audio.assert_called_once()


if __name__ == "__main__":
    unittest.main()
