import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from tools.ytbot import gemini
from tools.ytbot.shorts_video import flow_browser


class GeminiFlowStartupTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        profile_root = patch.object(flow_browser.config, "ROOT", self.root)
        profile_root.start()
        self.addCleanup(profile_root.stop)
        self.store_root = self.root / flow_browser.FLOW_STATE_PATH
        self.profile = self.store_root / "profile"

    def configure_profile(self):
        self.store_root.mkdir(parents=True, mode=0o700)
        self.profile.mkdir(mode=0o700)
        (self.profile / "Default").mkdir(mode=0o700)

    def arguments(self, profile=None, *, with_port=True):
        args = [b"/opt/google/chrome/chrome",
                f"--user-data-dir={profile or self.profile}".encode()]
        if with_port:
            args.append(f"--remote-debugging-port={flow_browser.FLOW_CDP_PORT}".encode())
        return args

    def test_missing_profile_does_not_create_profile_or_launch(self):
        with patch.object(flow_browser.subprocess, "Popen") as launch:
            self.assertFalse(gemini.available())
            with self.assertRaisesRegex(gemini.GeminiProfileUnavailableError, "not configured"):
                with gemini._session(Mock()):
                    self.fail("connection opened without a profile")
        self.assertFalse(self.store_root.exists())
        launch.assert_not_called()

    def test_existing_visible_browser_is_reused_and_never_stopped(self):
        self.configure_profile()
        processes = [(55, self.arguments())]
        with (
            patch.object(flow_browser, "cdp_alive", return_value=True),
            patch.object(flow_browser.runtime, "_browser_processes", return_value=processes),
            patch.object(flow_browser, "stop_flow_browser") as stop,
            patch.object(flow_browser.subprocess, "Popen") as launch,
        ):
            self.assertTrue(gemini.available())
            self.assertEqual(flow_browser.ensure_configured_flow_browser(gemini.GEMINI_URL), 0)
        stop.assert_not_called()
        launch.assert_not_called()

    def test_connected_port_for_another_profile_falls_back_without_a_connection(self):
        self.configure_profile()
        playwright = Mock()
        processes = [(55, self.arguments(self.root / "another-profile"))]
        with (
            patch.object(flow_browser, "cdp_alive", return_value=True),
            patch.object(flow_browser.runtime, "_browser_processes", return_value=processes),
            patch.object(flow_browser, "stop_flow_browser") as stop,
            patch.object(flow_browser.subprocess, "Popen") as launch,
        ):
            self.assertFalse(gemini.available())
            with self.assertRaisesRegex(gemini.GeminiProfileUnavailableError, "unverified browser"):
                with gemini._session(playwright):
                    self.fail("connection opened to another profile")
        playwright.chromium.connect_over_cdp.assert_not_called()
        stop.assert_not_called()
        launch.assert_not_called()

    def test_a_profile_open_without_a_debug_port_is_preserved(self):
        self.configure_profile()
        processes = [(55, self.arguments(with_port=False))]
        with (
            patch.object(flow_browser, "cdp_alive", return_value=False),
            patch.object(flow_browser.runtime, "_browser_processes", return_value=processes),
            patch.object(flow_browser, "stop_flow_browser") as stop,
            patch.object(flow_browser.subprocess, "Popen") as launch,
        ):
            with self.assertRaisesRegex(RuntimeError, "already in use"):
                flow_browser.ensure_configured_flow_browser(gemini.GEMINI_URL)
        stop.assert_not_called()
        launch.assert_not_called()

    def test_existing_idle_profile_starts_hidden_once_before_connecting(self):
        self.configure_profile()
        process = Mock(pid=55)
        process.poll.return_value = None
        processes = [(55, self.arguments())]
        playwright = Mock()
        with (
            patch.object(flow_browser, "cdp_alive", side_effect=[False, True]),
            patch.object(flow_browser.runtime, "_browser_processes", side_effect=[[], processes]),
            patch.object(flow_browser, "_start_display") as display,
            patch.object(flow_browser.browser_install, "executable", return_value="chrome"),
            patch.object(flow_browser.subprocess, "Popen", return_value=process) as launch,
        ):
            with gemini._session(playwright) as connection:
                self.assertIs(connection, playwright.chromium.connect_over_cdp.return_value)
        launch.assert_called_once()
        display.assert_called_once()
        self.assertEqual(launch.call_args.args[0][-1], gemini.GEMINI_URL)
        self.assertIn(f"--user-data-dir={self.profile}", launch.call_args.args[0])
        self.assertEqual(launch.call_args.kwargs["env"]["DISPLAY"], flow_browser.FLOW_DISPLAY)
        connection.close.assert_called_once()
        record = flow_browser._pid_data(flow_browser.FlowStore(self.store_root))
        self.assertEqual(record["mode"], "hidden")

    def test_concurrent_start_returns_immediately_without_a_duplicate_launch(self):
        self.configure_profile()
        store = flow_browser.FlowStore(self.store_root)
        with (
            flow_browser._browser_start_lock(store),
            patch.object(flow_browser.subprocess, "Popen") as launch,
        ):
            with self.assertRaisesRegex(RuntimeError, "already starting"):
                flow_browser.ensure_configured_flow_browser(gemini.GEMINI_URL)
        launch.assert_not_called()
