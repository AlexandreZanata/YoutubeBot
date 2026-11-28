import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.ytbot import config, runtime


class LoginMarkerTests(unittest.TestCase):
    def test_pending_login_is_recorded_without_credentials(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(config, "DATA", Path(directory)):
                entry = runtime.record_login_request(
                    "https://studio.youtube.com/", "expired", Path("/home/user/profile"))
            marker = Path(directory) / "needs-login.json"
            self.assertTrue(marker.is_file())
            data = json.loads(marker.read_text(encoding="utf-8"))
            self.assertEqual(data["url"], "https://studio.youtube.com/")
            self.assertEqual(data["reason"], "expired")
            self.assertEqual(data["name"], "profile")
            self.assertNotIn("cookie", json.dumps(data).lower())
            self.assertEqual(entry, data)

    def test_verified_profile_can_only_clear_its_own_marker(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            first, second = root / "first", root / "second"
            url = "https://studio.youtube.com/"
            with patch.object(config, "DATA", root), patch.object(config, "PROFILE", first):
                runtime.record_login_request(url, "first expired", first)
                runtime.record_login_request(url, "second expired", second)
                runtime.clear_login_request(url)
                self.assertFalse(runtime._profile_login_marker(first).exists())
                self.assertTrue(runtime._profile_login_marker(second).exists())
                self.assertEqual(json.loads((root / "needs-login.json").read_text())["profile"],
                                 str(second))

    def test_existing_visible_login_prevents_reopening_or_hidden_start(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            profile = root / "profile"
            url = "https://studio.youtube.com/"
            with (
                patch.object(config, "DATA", root),
                patch.object(config, "PROFILE", profile),
                patch.object(runtime, "_browser_processes", return_value=[
                    (123, [f"--user-data-dir={profile}".encode(), b"--new-window"]),
                ]),
                patch.object(runtime, "stop_hidden_chrome") as stop,
                patch.object(runtime.subprocess, "Popen") as open_browser,
            ):
                expected = runtime.record_login_request(url, "expired", profile)
                self.assertEqual(runtime.request_login(url, "expired again"), expected)
                with self.assertRaisesRegex(RuntimeError, "finish sign-in"):
                    runtime.start_hidden_chrome()
                stop.assert_not_called()
                open_browser.assert_not_called()


if __name__ == "__main__":
    unittest.main()
