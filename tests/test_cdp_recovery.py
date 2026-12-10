import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from tools.ytbot import runtime


def targets(*urls):
    return json.dumps([{"id": f"t{index}", "type": "page", "url": url} for index, url in enumerate(urls)]).encode()


class FakeChromium:
    def __init__(self, outcomes):
        self.outcomes = list(outcomes)
        self.calls = []

    def connect_over_cdp(self, url, **options):
        self.calls.append((url, options))
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


class FakePlaywright:
    def __init__(self, outcomes):
        self.chromium = FakeChromium(outcomes)


class CloseStaleTabsTests(unittest.TestCase):
    def requests(self, listing, clients=0):
        sent = []

        def fake(port, path, method="GET", timeout=8):
            sent.append((method, path))
            return listing if path == "/json/list" else b""

        return sent, patch.object(runtime, "_cdp_request", fake), patch.object(runtime, "attached_clients", return_value=clients)

    def test_closes_only_studio_tabs_first_and_keeps_the_other_pages(self):
        sent, request, clients = self.requests(targets(
            "https://studio.youtube.com/channel/x/videos/upload",
            "https://chatgpt.com/c/abc",
            "https://accounts.google.com/signin",
        ))
        with request, clients:
            closed = runtime.close_stale_tabs(9300, 0)
        self.assertEqual(closed, ["studio.youtube.com"])
        self.assertEqual([path for _method, path in sent if "/json/close/" in path], ["/json/close/t0"])

    def test_second_level_also_closes_generation_tabs_but_never_a_sign_in_page(self):
        sent, request, clients = self.requests(targets(
            "https://studio.youtube.com/x", "https://chatgpt.com/c/abc", "https://accounts.google.com/signin",
        ))
        with request, clients:
            closed = runtime.close_stale_tabs(9300, 1)
        self.assertEqual(sorted(closed), ["chatgpt.com", "studio.youtube.com"])
        self.assertNotIn("/json/close/t2", [path for _method, path in sent])

    def test_opens_a_blank_tab_first_when_every_page_is_stale_so_chrome_does_not_quit(self):
        sent, request, clients = self.requests(targets("https://studio.youtube.com/a", "https://studio.youtube.com/b"))
        with request, clients:
            runtime.close_stale_tabs(9300, 0)
        paths = [path for _method, path in sent]
        self.assertIn(("PUT", "/json/new?about:blank"), sent)
        self.assertLess(paths.index("/json/new?about:blank"), paths.index("/json/close/t0"))

    def test_does_nothing_while_other_automation_is_attached(self):
        sent, request, clients = self.requests(targets("https://studio.youtube.com/a"), clients=1)
        with request, clients:
            self.assertEqual(runtime.close_stale_tabs(9300, 0), [])
        self.assertEqual(sent, [])

    def test_an_unreachable_port_is_not_an_error(self):
        with patch.object(runtime, "attached_clients", return_value=0), \
                patch.object(runtime, "_cdp_request", side_effect=OSError("refused")):
            self.assertEqual(runtime.close_stale_tabs(9300, 0), [])


class AttachedClientsTests(unittest.TestCase):
    HEADER = "  sl  local_address rem_address   st tx_queue rx_queue\n"

    def table(self, *rows):
        handle = tempfile.NamedTemporaryFile("w", suffix=".tcp", delete=False)
        self.addCleanup(Path(handle.name).unlink)
        handle.write(self.HEADER + "".join(f"   0: {row}\n" for row in rows))
        handle.close()
        return handle.name

    def test_counts_only_established_sockets_on_the_port(self):
        # 0x2454 is 9300: one established client, one listener (0A) and one socket on another port.
        path = self.table(
            "0100007F:2454 0100007F:C350 01 00000000:00000000 00:00000000 00000000",
            "0100007F:2454 00000000:0000 0A 00000000:00000000 00:00000000 00000000",
            "0100007F:2455 0100007F:C351 01 00000000:00000000 00:00000000 00000000",
        )
        self.assertEqual(runtime.attached_clients(9300, (path, "/nonexistent")), 1)


class ConnectCdpTests(unittest.TestCase):
    def setUp(self):
        for name in ("sleep",):
            patcher = patch.object(runtime.time, name)
            patcher.start()
            self.addCleanup(patcher.stop)
        patcher = patch.object(runtime, "stop_hidden_chrome")
        self.stop = patcher.start()
        self.addCleanup(patcher.stop)

    def test_connects_first_time_without_touching_any_tab(self):
        browser = object()
        playwright = FakePlaywright([browser])
        with patch.object(runtime, "close_stale_tabs") as close:
            self.assertIs(runtime.connect_cdp(playwright, "http://127.0.0.1:9300"), browser)
        close.assert_not_called()
        self.assertEqual(playwright.chromium.calls[0][1]["timeout"], runtime.CDP_CONNECT_TIMEOUT_MS)

    def test_closes_stale_tabs_after_a_timeout_and_connects_on_the_retry(self):
        browser = object()
        playwright = FakePlaywright([TimeoutError("BrowserType.connect_over_cdp: Timeout 60000ms exceeded."), browser])
        with patch.object(runtime, "close_stale_tabs", return_value=["studio.youtube.com"]) as close:
            self.assertIs(runtime.connect_cdp(playwright, "http://127.0.0.1:9300"), browser)
        close.assert_called_once_with(9300, 0)
        self.assertEqual(len(playwright.chromium.calls), 2)

    def test_escalates_the_level_and_raises_the_last_error_after_the_attempts(self):
        playwright = FakePlaywright([TimeoutError("one"), TimeoutError("two"), TimeoutError("three")])
        with patch.object(runtime, "close_stale_tabs", return_value=[]) as close:
            with self.assertRaisesRegex(TimeoutError, "three"):
                runtime.connect_cdp(playwright, "http://127.0.0.1:9300")
        self.assertEqual([call.args for call in close.call_args_list], [(9300, 0), (9300, 1)])

    def test_never_restarts_the_browser_or_signs_an_account_out(self):
        playwright = FakePlaywright([TimeoutError("one"), TimeoutError("two"), TimeoutError("three")])
        with patch.object(runtime, "close_stale_tabs", return_value=["studio.youtube.com"]):
            with self.assertRaises(TimeoutError):
                runtime.connect_cdp(playwright, "http://127.0.0.1:9300")
        self.stop.assert_not_called()

    def test_connect_hidden_uses_the_recovering_connection(self):
        browser = MagicMock()
        playwright = FakePlaywright([browser])
        with patch.object(runtime, "_assert_cdp_owner"):
            result_browser, context = runtime.connect_hidden(playwright)
        self.assertIs(result_browser, browser)
        self.assertIs(context, browser.contexts[0])


if __name__ == "__main__":
    unittest.main()
