import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from tools.ytbot import distribute, shorts_distribute


class AllocationTests(unittest.TestCase):
    def test_next_video_goes_to_the_channel_with_fewer_scheduled(self):
        plan = distribute.allocate(3, {"a": 0, "b": 1})
        self.assertEqual(plan, {"a": 2, "b": 1})

    def test_plan_levels_the_channels_before_adding_extras(self):
        plan = distribute.allocate(8, {"a": 6, "b": 0})
        self.assertEqual(plan, {"a": 1, "b": 7})

    def test_zero_videos_keeps_every_channel_untouched(self):
        plan = distribute.allocate(0, {"a": 3, "b": 8})
        self.assertEqual(plan, {"a": 0, "b": 0})

    def test_every_upload_channel_has_its_bound_account(self):
        self.assertEqual(distribute.UPLOAD_ACCOUNTS["midnight-tales"], "midnight")
        self.assertEqual(distribute.UPLOAD_ACCOUNTS["zanata"], "zanata")
        self.assertEqual(distribute.UPLOAD_ACCOUNTS["reflection"], "reflection")

    def test_negative_count_is_rejected(self):
        with self.assertRaises(ValueError):
            distribute.allocate(-1, {"a": 0})


class DocumentaryChannelTests(unittest.TestCase):
    def test_documentary_channels_never_enter_the_water_fill(self):
        from tools.ytbot import channels

        audited = distribute.audit()
        for slug in channels.DOCUMENTARY_CHANNELS:
            self.assertNotIn(slug, audited)

    def test_batch_refuses_documentary_channels(self):
        from types import SimpleNamespace
        from unittest.mock import patch

        from tools.ytbot import batch, config

        fake = SimpleNamespace(slug="sepia-atlas")
        with patch.object(config, "CHANNEL", fake):
            with self.assertRaisesRegex(RuntimeError, "documentary"):
                batch.run_batch(1)


class CommentRepliesTests(unittest.TestCase):
    def test_long_distribution_skips_inbox_and_passes_option_to_channel(self):
        with TemporaryDirectory() as root, \
             patch.object(distribute.config, "DATA", Path(root)), \
             patch.object(distribute, "audit", return_value={}), \
             patch.object(distribute, "audit_dates", return_value={}), \
             patch.object(distribute, "allocate_by_date", return_value={"vocal-pages": 1}), \
             patch.object(distribute.subprocess, "run", return_value=Mock(returncode=0)) as run, \
             patch("tools.ytbot.comments.answer_all") as comments:
            self.assertEqual(distribute.run_distribution(1, skip_comment_replies=True), [])
        self.assertIn("--skip-comment-replies", run.call_args.args[0])
        comments.assert_not_called()

    def test_shorts_distribution_skips_inbox_and_starts_production(self):
        plan = dict.fromkeys(shorts_distribute.SHORTS_CHANNELS, 0)
        plan["zaflas"] = 1
        with patch.object(shorts_distribute, "plan_distribution", return_value=plan), \
             patch.object(shorts_distribute.subprocess, "run", return_value=Mock(returncode=0)) as run, \
             patch("tools.ytbot.comments.answer_all") as comments:
            self.assertEqual(shorts_distribute.run_distribution(1, skip_comment_replies=True), [])
        run.assert_called_once()
        self.assertIn("faith-shorts", run.call_args.args[0])
        comments.assert_not_called()


class BrowserImageOptionsTests(unittest.TestCase):
    def test_long_distribution_propagates_browser_images_through_child_cli(self):
        from tools.ytbot import cli

        parser = cli.build_parser()
        args = parser.parse_args(["distribute", "--browser-images", "--dry-run"])
        with patch.object(distribute, "run_distribution", return_value=[]) as dry_run:
            args.func(args)
        self.assertTrue(dry_run.call_args.kwargs["browser_images"])
        with TemporaryDirectory() as root, \
             patch.object(distribute.config, "DATA", Path(root)), \
             patch.object(distribute, "audit", return_value={}), \
             patch.object(distribute, "audit_dates", return_value={}), \
             patch.object(distribute, "allocate_by_date", return_value={"vocal-pages": 1}), \
             patch.object(distribute.subprocess, "run", return_value=Mock(returncode=0)) as run:
            self.assertEqual(
                distribute.run_distribution(1, skip_comment_replies=True, browser_images=True), [])
        self.assertTrue(parser.parse_args(run.call_args.args[0][3:]).browser_images)


if __name__ == "__main__":
    unittest.main()
