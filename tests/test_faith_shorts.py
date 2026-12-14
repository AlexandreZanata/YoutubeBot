import json
import tempfile
import unittest
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

from tools.ytbot import faith_shorts, logic, shorts_distribute


class FaithShortsTests(unittest.TestCase):
    def test_reflection_hours_are_apart_from_the_long_videos(self):
        slots = faith_shorts.short_slots(2, (8, 20), date(2027, 1, 1))
        self.assertEqual([slot.strftime("%H:%M") for slot in slots], ["08:00", "20:00"])
        self.assertEqual(slots[0].date(), date(2027, 1, 1))

    def test_skip_slots_leaves_the_first_slot_to_another_run(self):
        slots = faith_shorts.short_slots(2, (8, 20), date(2027, 1, 1), skip=1)
        self.assertEqual([slot.strftime("%m-%d %H:%M") for slot in slots],
                         ["01-01 20:00", "01-02 08:00"])

    def test_metadata_carries_the_shorts_tag(self):
        meta = faith_shorts.metadata("Hannah", "Texto.")
        self.assertIn("#Shorts", meta["title"])
        self.assertIn("#shorts", meta["description"])

    def test_every_channel_now_publishes_shorts(self):
        from tools.ytbot import channels, shorts_distribute

        expected = set(channels.CHANNELS)
        self.assertEqual(set(faith_shorts.CHANNELS), expected)
        self.assertEqual(set(shorts_distribute.SHORTS_CHANNELS), expected)

    def test_midnight_tales_keeps_one_short_every_two_days(self):
        slots = faith_shorts.short_slots(3, (9,), date(2027, 1, 1), interval_days=2)
        self.assertEqual([slot.strftime("%m-%d %H:%M") for slot in slots],
                         ["01-01 09:00", "01-03 09:00", "01-05 09:00"])
        self.assertEqual(faith_shorts.CHANNELS["midnight-tales"]["interval_days"], 2)

    def test_midnight_tales_long_videos_keep_the_two_day_cadence(self):
        from tools.ytbot import channels

        channel = channels.get("midnight-tales")
        self.assertEqual(channel.interval_days, 2)
        self.assertEqual(channel.slots, (21,))
        self.assertEqual(channel.channel_id, "UCLukC7RYzHlXHjtnlkbe4Vw")

    def test_sepia_and_bathylora_keep_every_two_days_for_longs_and_shorts(self):
        from tools.ytbot import channels

        for slug, hours in (("sepia-atlas", (9,)), ("bathylora", (21,))):
            channel = channels.get(slug)
            self.assertEqual(channel.interval_days, 2)
            self.assertEqual(channel.slots, (21,))
            self.assertEqual(faith_shorts.CHANNELS[slug]["interval_days"], 2)
            self.assertEqual(faith_shorts.CHANNELS[slug]["hours"], hours)

    def test_a_copied_background_is_detected_against_other_shorts(self):
        import tempfile
        from pathlib import Path
        from PIL import Image

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            first = root / "first"
            second = root / "second"
            first.mkdir()
            second.mkdir()
            image = Image.new("RGB", (108, 192), "black")
            image.paste("white", (0, 0, 108, 96))
            image.save(first / "thumbnail.png")
            image.save(second / "thumbnail.png")
            self.assertEqual(faith_shorts.background_signature(first / "thumbnail.png"),
                             faith_shorts.background_signature(second / "thumbnail.png"))
            self.assertIsNotNone(faith_shorts.similar_background(root, first))
            image2 = Image.new("RGB", (108, 192), "gray")
            image2.paste("white", (0, 96, 108, 192))
            image2.save(second / "thumbnail.png")
            with patch.object(faith_shorts, "_background_edge_signature") as edges:
                self.assertIsNone(faith_shorts.similar_background(root, first))
            edges.assert_not_called()

    def test_background_check_distinguishes_shapes_with_the_same_coarse_brightness(self):
        from PIL import Image

        ridge = (0, 14, 28, 42, 56, 70, 56, 42, 28, 14, 0, 14, 28, 42, 56, 70, 84)

        def save_pattern(path, profile):
            image = Image.new("L", (17, 16))
            image.putdata([value + (140 if row < 8 else 0)
                           for row in range(16) for value in profile])
            image.resize((170, 320), Image.Resampling.NEAREST).save(path)

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            previous = root / "previous"
            current = root / "current"
            previous.mkdir()
            current.mkdir()
            original = previous / "thumbnail.png"
            candidate = current / "thumbnail.png"
            save_pattern(original, ridge)
            save_pattern(candidate, [84 - value for value in ridge])
            self.assertEqual(faith_shorts.background_signature(original),
                             faith_shorts.background_signature(candidate))
            self.assertIsNone(faith_shorts.similar_background(root, current))

            near = [value + 5 for value in ridge]
            near[8] = 54
            save_pattern(candidate, near)
            edge_distance = (faith_shorts._background_edge_signature(original) ^
                             faith_shorts._background_edge_signature(candidate)).bit_count()
            self.assertGreater(edge_distance, 0)
            self.assertEqual(faith_shorts.similar_background(root, current), original)

    def test_each_channel_has_a_topic_queue(self):
        for spec in faith_shorts.CHANNELS.values():
            self.assertGreaterEqual(len(spec["topics"]), 5)

    def test_related_link_verifies_after_dom_ready(self):
        context = MagicMock()
        page = MagicMock()
        page.locator.return_value.inner_text.side_effect = ["Related video", "An older published episode"]
        page.get_by_text.return_value.count.return_value = 1
        page.get_by_role.return_value.count.return_value = 0
        with patch.object(faith_shorts.youtube, "open_edit", return_value=page):
            linked = faith_shorts.link_related_video(context, "short-id", "An older published episode")
        self.assertTrue(linked)
        page.reload.assert_called_once_with(wait_until="domcontentloaded")
        page.close.assert_called_once()

    def test_live_batch_starts_under_shared_leases_and_keeps_generation_browser(self):
        held = set()

        @contextmanager
        def lease(name):
            held.add(name)
            try:
                yield
            finally:
                held.remove(name)

        def start():
            self.assertEqual(held, {"generation", "profile", "channel"})

        store = MagicMock()
        store.account.return_value = {"cdp_port": 9301}
        store.generation_slots.side_effect = lambda: lease("generation")
        store.profile_lock.side_effect = lambda _account: lease("profile")
        with TemporaryDirectory() as directory, \
             patch.object(faith_shorts.config, "DATA", Path(directory)), \
             patch.object(faith_shorts, "AccountStore", return_value=store), \
             patch.object(faith_shorts, "channel_lock", lambda _channel: lease("channel")), \
             patch.object(faith_shorts, "sync_playwright"), \
             patch.object(faith_shorts.runtime, "start_hidden_chrome", side_effect=start) as launch, \
             patch.object(faith_shorts.runtime, "stop_hidden_chrome") as stop, \
             patch.object(faith_shorts.runtime, "connect_hidden", return_value=(MagicMock(), MagicMock())), \
             patch.object(faith_shorts.runtime, "configure_downloads"), \
             patch.object(faith_shorts.runtime, "configure_extension"), \
             patch.object(faith_shorts.account, "ensure_channel"), \
             patch.object(faith_shorts, "published_longs", return_value=[]), \
             patch.object(faith_shorts, "generate_script", side_effect=RuntimeError("test asset error")):
            failures = faith_shorts.run("whispers-from-heaven", count=1)
        self.assertEqual([error for _topic, error in failures], ["test asset error"])
        self.assertEqual(launch.call_count, 2)
        store.profile_lock.assert_called_once_with(faith_shorts.CHANNELS["whispers-from-heaven"]["upload"])
        stop.assert_not_called()
        self.assertEqual(held, set())

    def test_distribution_ignores_expired_uploads_and_unconfirmed_drafts(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, scheduled, slot, video_id in (
                ("old", True, "2026-11-27 09:00", "old"),
                ("current", True, "2026-11-30 09:00", "current"),
                ("draft", False, "2026-12-10 09:00", "draft"),
                ("missing-id", True, "2026-12-12 09:00", ""),
            ):
                path = root / name / "upload.json"
                path.parent.mkdir()
                path.write_text(json.dumps({"scheduled": scheduled, "slot": slot, "videoId": video_id}))
            with patch.object(shorts_distribute, "shorts_root", return_value=root):
                latest = shorts_distribute.last_scheduled("zaflas", datetime(2026, 11, 28, 11))
        self.assertEqual(latest, datetime(2026, 11, 30, 9))

    def test_distribution_advances_by_channel_cadence_and_caps_at_available_topics(self):
        ends = {"zaflas": datetime(2026, 11, 28, 18),
                "sepia-atlas": datetime(2026, 11, 29, 9),
                "reflection": datetime(2026, 11, 29, 20),
                "fallem-prince": None}
        capacity = {"zaflas": 1, "sepia-atlas": 3, "reflection": 3, "fallem-prince": 0}
        plan = shorts_distribute.allocate_by_date(4, ends, capacity, datetime(2026, 11, 28, 11))
        self.assertEqual(plan, {"zaflas": 1, "sepia-atlas": 1, "reflection": 2, "fallem-prince": 0})

    def test_fresh_topics_skip_attempts_without_skipping_unrelated_history(self):
        topics = faith_shorts.CHANNELS["zaflas"]["topics"]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            uncertain = root / logic.slug(topics[0])
            uncertain.mkdir()
            (uncertain / "topic.txt").write_text(topics[0])
            (root / "outside-the-queue").mkdir()
            (root / logic.slug(topics[1])).mkdir()  # Dry-run scaffolding only.
            selected = faith_shorts.queued_topics("zaflas", root)
        self.assertEqual(selected[0], topics[1])
        self.assertNotIn(topics[0], selected)


if __name__ == "__main__":
    unittest.main()

    def test_shorts_distribution_uses_the_gemini_engine(self):
        from tools.ytbot import shorts_distribute

        command = shorts_distribute.command_for("reflection", 1)
        self.assertIn("--engine", command)
        self.assertEqual(command[command.index("--engine") + 1], "gemini")
