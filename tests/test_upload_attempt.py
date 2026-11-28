import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import Mock, patch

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

    def test_wrong_channel_closes_the_tab_before_opening_the_upload_dialog(self):
        page = self.context.new_page.return_value
        page.url = "https://studio.youtube.com/channel/UCNotTheRequestedChannel"
        with self.assertRaisesRegex(RuntimeError, "channel identity mismatch"):
            youtube.open_upload(self.context, self.run, self.meta)
        page.get_by_role.assert_not_called()
        page.close.assert_called_once()
        self.assertFalse(self.attempt.exists())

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
