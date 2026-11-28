import tempfile
import threading
import unittest
from contextlib import ExitStack, nullcontext
from datetime import date
from pathlib import Path
from unittest.mock import Mock, patch

from tools.ytbot import faith_shorts, runtime
from tools.ytbot.upload_guard import UploadBlocked


class ShortsStudioOverlapTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.data = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        spec = {"upload": "zaflas", "hours": (9, 18), "topics": ("Um", "Dois")}
        stack.enter_context(patch.dict(faith_shorts.CHANNELS, {"zaflas": spec}))
        stack.enter_context(patch.object(faith_shorts.channels, "apply"))
        stack.enter_context(patch.object(faith_shorts.config, "DATA", self.data))
        stack.enter_context(patch.object(faith_shorts.config, "DATA_DIR", self.data))
        stack.enter_context(patch.object(faith_shorts.config, "CHANNEL", Mock(slug="zaflas")))
        self.store = stack.enter_context(patch.object(faith_shorts, "AccountStore")).return_value
        self.store.account.return_value = {"cdp_port": 9342}
        self.store.generation_slots.side_effect = nullcontext
        self.store.profile_lock.side_effect = lambda account: nullcontext()
        stack.enter_context(patch.object(faith_shorts, "channel_lock", return_value=nullcontext()))
        stack.enter_context(patch.object(faith_shorts, "sync_playwright", side_effect=nullcontext))
        stack.enter_context(patch.object(runtime, "start_hidden_chrome"))
        stack.enter_context(patch.object(runtime, "connect_hidden", return_value=(Mock(), Mock())))
        stack.enter_context(patch.object(runtime, "configure_downloads"))
        stack.enter_context(patch.object(runtime, "configure_extension"))
        self.narrate = stack.enter_context(patch.object(faith_shorts, "_generate_narration",
                                                        return_value="Narração."))
        stack.enter_context(patch.object(faith_shorts, "_generate_background"))
        stack.enter_context(patch.object(faith_shorts, "render_short"))

        self.main_thread = threading.get_ident()
        self.studio_threads = []
        self.studio_context = Mock()
        self.studio_playwright = Mock()
        self.studio_playwright.stop.side_effect = lambda: self.studio_threads.append(threading.get_ident())
        longs = [{"videoId": "long-one", "title": "Long one"}, {"videoId": "long-two", "title": "Long two"}]

        def open_studio(port):
            self.assertEqual(port, 9342)
            self.studio_threads.append(threading.get_ident())
            return self.studio_playwright, Mock(), self.studio_context, longs

        stack.enter_context(patch.object(faith_shorts, "_open_studio", side_effect=open_studio))
        self.upload = stack.enter_context(patch.object(faith_shorts.youtube, "upload_and_schedule_with_context"))
        self.link = stack.enter_context(patch.object(faith_shorts, "link_related_video", return_value=True))

    def run_batch(self):
        return faith_shorts.run("zaflas", count=2, start=date(2099, 1, 1))

    def test_two_assets_overlap_one_serial_studio_session(self):
        started = threading.Event()
        next_asset = threading.Event()
        operations = []

        def narrate(_gen, _playwright, topic, _run, _stages):
            if topic == "Dois":
                self.assertTrue(started.wait(3), "the first upload must run while asset two is produced")
            operations.append(("asset", topic))
            if topic == "Dois":
                next_asset.set()
            return "Narração."

        def upload(context, _run_dir, meta, slot, **flags):
            self.studio_threads.append(threading.get_ident())
            self.assertIs(context, self.studio_context)
            self.assertEqual(flags, {"custom_thumbnail": False, "end_screen": False})
            topic = meta["title"].split()[0]
            operations.append(("upload", topic, slot.hour))
            if topic == "Um":
                started.set()
                self.assertTrue(next_asset.wait(3))
            return {"videoId": topic, "scheduled": True}

        def link(context, video_id, title):
            self.assertIs(context, self.studio_context)
            operations.append(("link", video_id, title))
            return True

        self.narrate.side_effect = narrate
        self.upload.side_effect = upload
        self.link.side_effect = link
        self.assertEqual(self.run_batch(), [])
        self.assertEqual(operations, [
            ("asset", "Um"), ("upload", "Um", 9), ("asset", "Dois"),
            ("link", "Um", "Long one"), ("upload", "Dois", 18),
            ("link", "Dois", "Long two"),
        ])
        self.assertEqual(len(self.studio_threads), 4)
        self.assertEqual(len(set(self.studio_threads)), 1)
        self.assertNotIn(self.main_thread, self.studio_threads)
        self.store.profile_lock.assert_called_once_with("zaflas")

    def test_uncertain_upload_is_not_repeated_and_the_next_topic_continues(self):
        self.upload.side_effect = [
            UploadBlocked("submission unconfirmed"),
            {"videoId": "Dois", "scheduled": True},
        ]
        self.assertEqual(self.run_batch(), [("Um", "submission unconfirmed")])
        self.assertEqual([call.args[2]["title"] for call in self.upload.call_args_list],
                         ["Um #Shorts", "Dois #Shorts"])
        self.link.assert_called_once_with(self.studio_context, "Dois", "Long one")
        self.assertIn("faith-shorts zaflas upload Um: submission unconfirmed",
                      (self.data / "incidents.log").read_text())

    def test_expired_studio_opens_one_login_for_upload_account_and_stops(self):
        actual_request = runtime.request_login
        active_accounts = []
        login_requests = []
        self.store.activate.side_effect = active_accounts.append

        def request(url, reason):
            if threading.get_ident() != self.main_thread:
                return actual_request(url, reason)
            login_requests.append((active_accounts[-1], url, reason))
            return {}

        self.upload.side_effect = lambda *_args, **_kwargs: runtime.request_login(
            "https://studio.youtube.com/", "expired Studio session")
        with patch.object(runtime, "request_login", side_effect=request):
            self.assertEqual(self.run_batch(), [("Um", "expired Studio session")])
        self.assertEqual(active_accounts, ["zaflas", "legacy", "zaflas"])
        self.assertEqual(login_requests,
                         [("zaflas", "https://studio.youtube.com/", "expired Studio session")])
        self.upload.assert_called_once()
        self.link.assert_not_called()
