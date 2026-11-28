import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import Mock, call, patch

from tools.ytbot import config, upload_guard, youtube


class UploadAttemptTests(unittest.TestCase):
    def setUp(self):
        temporary = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(temporary)
        self.run = self.root / "episode"
        self.run.mkdir()
        self.context = Mock()
        self.context.new_page.return_value.url = config.STUDIO_UPLOAD
        self.meta = {"title": "An episode", "description": "The episode description"}
        self.attempt = self.run / "upload-attempt.json"
        self.enterContext(patch.object(config, "DATA", self.root))
        self.enterContext(patch.object(youtube.runtime, "select_channel"))
        self.enterContext(patch.object(upload_guard, "page_blocked"))

    def test_staging_failure_leaves_run_eligible(self):
        with patch.object(youtube.upload_dialog, "set_file_input") as send:
            with self.assertRaises(FileNotFoundError):
                youtube.open_upload(self.context, self.run, self.meta)
        self.assertFalse(self.attempt.exists())
        send.assert_not_called()

    def test_disconnected_transfer_blocks_retry_before_opening_studio(self):
        (self.run / "video.mp4").write_bytes(b"fixture")

        def disconnected(_page, _path):
            self.assertEqual(json.loads(self.attempt.read_text())["title"], self.meta["title"])
            raise ConnectionError("Chrome disconnected after file selection")

        with patch.object(youtube.upload_dialog, "set_file_input", side_effect=disconnected) as send:
            with self.assertRaises(ConnectionError):
                youtube.open_upload(self.context, self.run, self.meta)
            with self.assertRaisesRegex(upload_guard.UploadBlocked, "unconfirmed"):
                youtube.open_upload(self.context, self.run, self.meta)
        self.context.new_page.assert_called_once()
        send.assert_called_once()

    def test_existing_video_record_blocks_new_transfer(self):
        (self.run / "upload.json").write_text('{"videoId":"abc12345678"}')
        with self.assertRaises(upload_guard.UploadBlocked):
            youtube.open_upload(self.context, self.run, self.meta)
        self.context.new_page.assert_not_called()

    def test_closed_wizard_preserves_attempt_and_blocks_a_second_transfer(self):
        (self.run / "video.mp4").write_bytes(b"fixture")
        page = self.context.new_page.return_value
        page.get_by_role.return_value.count.return_value = 1
        page.get_by_text.return_value.count.return_value = 0
        page.locator.return_value.inner_text.return_value = "Todas as alterações foram salvas."
        page.locator.return_value.count.return_value = 0
        page.locator.side_effect = (
            lambda selector: Mock(count=Mock(return_value=1))
            if selector == "#step-badge-3:visible" else page.locator.return_value)
        with patch.object(youtube.upload_dialog, "set_file_input") as send, \
             patch.object(youtube.upload_dialog, "fill_editable"), \
             patch.object(youtube.upload_dialog, "answer_audience"), \
             patch.object(youtube, "lookup_video_id") as lookup:
            with self.assertRaisesRegex(upload_guard.UploadBlocked, "closed the upload dialog"):
                youtube.open_upload(self.context, self.run, self.meta)
            with self.assertRaisesRegex(upload_guard.UploadBlocked, "unconfirmed"):
                youtube.open_upload(self.context, self.run, self.meta)
        self.assertEqual(json.loads(self.attempt.read_text())["title"], self.meta["title"])
        self.assertFalse((self.run / "upload.json").exists())
        self.assertEqual(page.wait_for_timeout.call_args_list.count(call(3000)), 2)
        page.close.assert_called_once()
        send.assert_called_once()
        lookup.assert_not_called()

    def test_wrong_channel_closes_the_tab_before_opening_the_upload_dialog(self):
        page = self.context.new_page.return_value
        page.url = "https://studio.youtube.com/channel/UCNotTheRequestedChannel"
        with self.assertRaisesRegex(RuntimeError, "channel identity mismatch"):
            youtube.open_upload(self.context, self.run, self.meta)
        page.get_by_role.assert_not_called()
        page.close.assert_called_once()
        self.assertFalse(self.attempt.exists())

    def test_ambiguous_exact_titles_do_not_yield_a_recovery_id(self):
        page = self.context.new_page.return_value
        first = "https://studio.youtube.com/video/abc12345678/edit"
        second = "https://studio.youtube.com/video/xyz12345678/edit"
        page.evaluate.side_effect = [[first, first], [first, second]]
        self.assertEqual(youtube.lookup_video_id(self.context, self.meta["title"]), "abc12345678")
        self.assertEqual(youtube.lookup_video_id(self.context, self.meta["title"]), "")

    def test_concurrent_attempts_admit_only_one_writer(self):
        def claim(index):
            try:
                youtube._record_upload_attempt(self.run, f"Attempt {index}")
            except upload_guard.UploadBlocked:
                return False
            return True

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sum(pool.map(claim, range(2))), 1)
        self.assertEqual(self.attempt.stat().st_mode & 0o777, 0o600)


class UploadWaitTests(unittest.TestCase):
    def setUp(self):
        self.page = Mock()
        self.page.get_by_text.return_value.count.return_value = 0
        self.page.locator.return_value.inner_text.return_value = "Studio contents"

    def test_completion_message_wins_even_after_dialog_disappears(self):
        completed = Mock()
        completed.count.side_effect = [0, 0, 1]
        hidden = Mock()
        hidden.count.return_value = 0
        self.page.get_by_text.side_effect = (
            lambda label: completed if label == "Upload complete" else hidden)
        self.page.locator.return_value.count.return_value = 0
        upload_guard.wait_upload(self.page, dialog_seen=True)
        self.assertEqual(self.page.wait_for_timeout.call_args_list, [call(3000), call(3000)])

    def test_visible_dialog_resets_the_consecutive_missing_polls(self):
        self.page.locator.return_value.count.side_effect = [1, 0, 0, 1, 0, 0, 0]
        self.page.locator.side_effect = (
            lambda selector: Mock(count=Mock(return_value=1))
            if selector == "#step-badge-3:visible" else self.page.locator.return_value)
        with self.assertRaisesRegex(upload_guard.UploadBlocked, "closed the upload dialog"):
            upload_guard.wait_upload(self.page)
        self.assertEqual(self.page.wait_for_timeout.call_args_list, [call(3000)] * 6)

    def test_hidden_but_attached_dialog_can_still_finish(self):
        completed = Mock()
        completed.count.side_effect = [0, 0, 0, 1]
        hidden = Mock()
        hidden.count.return_value = 0
        self.page.get_by_text.side_effect = (
            lambda label: completed if label == "Upload complete" else hidden)
        self.page.locator.side_effect = (
            lambda selector: hidden
            if selector == "#step-badge-3:visible" else self.page.locator.return_value)
        self.page.locator.return_value.count.return_value = 1
        upload_guard.wait_upload(self.page, dialog_seen=True)
        self.assertEqual(self.page.wait_for_timeout.call_args_list, [call(3000)] * 3)

    def test_unrecognized_dialog_layout_preserves_original_bounded_wait(self):
        clock = 0

        def wait(milliseconds):
            nonlocal clock
            clock += milliseconds / 1000

        self.page.locator.return_value.count.return_value = 0
        self.page.wait_for_timeout.side_effect = wait
        with patch.object(upload_guard.time, "monotonic", lambda: clock):
            with self.assertRaisesRegex(upload_guard.UploadBlocked, "did not finish"):
                upload_guard.wait_upload(self.page, timeout=12)
        self.assertEqual(clock, 12)
