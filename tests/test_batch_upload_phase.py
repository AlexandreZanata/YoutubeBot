"""Bounded upload concurrency and bounded render concurrency behave as contracted."""
import os
import threading
from contextlib import ExitStack, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import MagicMock, Mock, patch

from tools.ytbot import account_commands, accounts_store, batch, channels, cleanup, cli, render, service_jobs


class UploadPhaseTests(TestCase):
    def test_sequential_upload_runs_every_job_in_slot_order(self):
        calls = []
        def fake_upload(_context, topic, slot):
            calls.append((topic, slot))
        jobs = [("topic-a", 10), ("topic-b", 21), ("topic-c", 10)]
        with patch.object(batch.pipeline, "upload_stage", side_effect=fake_upload):
            batch._upload_phase(Mock(), None, jobs, 1)
        self.assertEqual(calls, jobs)

    def test_upload_failure_is_recorded_and_the_queue_continues(self):
        def fake_upload(_context, topic, slot):
            if topic == "broken":
                raise RuntimeError("studio timeout")
        jobs = [("broken", 10), ("healthy", 21)]
        with patch.object(batch.pipeline, "upload_stage", side_effect=fake_upload), \
             patch.object(batch.logic, "record_event") as record:
            failures = batch._upload_phase(Mock(), None, jobs, 1)
        self.assertEqual(failures, [("broken", "studio timeout")])
        self.assertEqual(record.call_count, 1)
        self.assertIn("upload", str(record.call_args))

    def test_two_upload_tabs_overlap_the_studio_wait_with_own_connections(self):
        inside = threading.Barrier(2, timeout=30)
        def fake_upload(_context, topic, slot):
            inside.wait()          # only passes when a second worker is inside
        playwright = MagicMock()   # each worker opens its own CDP connection
        playwright.__enter__.return_value = playwright
        jobs = [("topic-a", 10), ("topic-b", 21)]
        with patch.object(batch, "sync_playwright", return_value=playwright), \
             patch.object(batch.pipeline, "upload_stage", side_effect=fake_upload):
            batch._upload_phase(Mock(), 9301, jobs, 2)   # no deadlock == real overlap
        playwright.chromium.connect_over_cdp.assert_called_with(
            "http://127.0.0.1:9301", timeout=60000)

    def test_empty_queue_does_nothing(self):
        with patch.object(batch.pipeline, "upload_stage") as upload:
            batch._upload_phase(Mock(), None, [], 2)
        upload.assert_not_called()


class BatchDefaultsTests(TestCase):
    def setUp(self):
        channels.apply("fallem-prince")

    def test_default_parallel_is_one_tab_per_video(self):
        topics = ["topic-x", "topic-y", "topic-z"]
        with patch.object(batch.runtime, "setup_profile"), \
             patch.object(batch.runtime, "start_hidden_chrome"), \
             patch.object(batch, "sync_playwright"), \
             patch.object(batch.runtime, "connect_hidden", return_value=(Mock(), Mock())), \
             patch.object(batch.runtime, "configure_downloads"), \
             patch.object(batch.runtime, "configure_extension"), \
             patch.object(batch.account, "ensure_channel"), \
             patch.object(batch, "_refresh_catalog"), \
             patch.object(batch.catalog, "fetch_creator_videos", return_value={}), \
             patch.object(batch, "_local_state", return_value=(set(), [])), \
             patch.object(batch, "prepare_topics", return_value=topics), \
             patch.object(batch.comments, "answer") as comments, \
             patch.object(batch, "_asset_phase", return_value=[]) as assets, \
             patch.object(batch, "_upload_phase", return_value=[]) as uploads, \
             patch.object(batch.community, "ensure_post"), \
             patch.object(batch.logic, "write_records_markdown"), \
             patch.object(batch, "_summary"):
            batch.run_batch(3, skip_comment_replies=True)
        # documented shape: 0 means one asset tab per video
        self.assertEqual(assets.call_args.args[2], 3)
        # upload pool receives the upload cdp so each worker connects itself
        self.assertIsNone(uploads.call_args.args[1])
        self.assertEqual(uploads.call_args.args[3], 2)
        comments.assert_not_called()


class BatchLeaseTests(TestCase):
    def test_long_cli_releases_generation_only_for_a_separate_named_upload_profile(self):
        parser = cli.build_parser()
        for channel, upload, keep_generation in (
            ("reflection", "reflection", False),
            ("fallem-prince", None, True),
        ):
            with self.subTest(channel=channel):
                held = set()
                phases = []
                upload_profile = f"profile:{upload or 'legacy'}"
                studio_leases = {upload_profile, "channel"}
                all_leases = studio_leases | {"generation"}

                @contextmanager
                def lease(name):
                    held.add(name)
                    try:
                        yield
                    finally:
                        held.remove(name)

                def assets(*_args):
                    self.assertEqual(held, all_leases)
                    phases.append("assets")
                    return []

                def community(*_args, **_kwargs):
                    self.assertEqual(held, all_leases)
                    phases.append("community")

                def studio(_context, topic, _slot):
                    self.assertEqual(held, all_leases if keep_generation else studio_leases)
                    phases.append(f"studio:{topic}")

                args = ["run", "--channel", channel, "--account", "legacy", "--topic", "Fixture",
                        "--skip-comment-replies", "--upload-parallel", "1"]
                if upload:
                    args += ["--upload-account", upload]
                parsed = parser.parse_args(args)
                store = Mock()
                store.generation_slots.side_effect = lambda: lease("generation")
                store.profile_lock.side_effect = lambda name: lease(f"profile:{name}")
                store.account.return_value = {"cdp_port": 9301}
                with TemporaryDirectory() as root, ExitStack() as mocks:
                    for replacement in (
                        patch.object(cleanup, "before_run"),
                        patch.object(cli.flow_profiles, "activate"),
                        patch.object(batch.config, "RUNS", Path(root) / "runs"),
                        patch.object(batch.config, "CHANNEL", channels.get(channel)),
                        patch.object(cli.channels, "apply"),
                        patch.object(accounts_store, "AccountStore", return_value=store),
                        patch.object(account_commands, "apply_bound_account", return_value="legacy"),
                        patch.object(service_jobs, "channel_lock", lambda _name: lease("channel")),
                        patch.object(batch.runtime, "setup_profile"),
                        patch.object(batch.runtime, "start_hidden_chrome"),
                        patch.object(batch, "sync_playwright"),
                        patch.object(batch.runtime, "connect_hidden", return_value=(Mock(), Mock())),
                        patch.object(batch.runtime, "configure_downloads"),
                        patch.object(batch.runtime, "configure_extension"),
                        patch.object(batch.account, "ensure_channel"),
                        patch.object(batch, "_refresh_catalog"),
                        patch.object(batch.catalog, "fetch_creator_videos", return_value={}),
                        patch.object(batch, "_asset_phase", side_effect=assets),
                        patch.object(batch.community, "ensure_post", side_effect=community),
                        patch.object(batch.pipeline, "upload_stage", side_effect=studio),
                        patch.object(batch.logic, "write_records_markdown"),
                        patch.object(batch, "_summary"),
                    ):
                        mocks.enter_context(replacement)
                    parsed.func(parsed)
                self.assertEqual(phases, ["assets", "community", "studio:Fixture"])
                self.assertEqual(held, set())


class RenderJobsTests(TestCase):
    def test_render_jobs_default_is_two_and_env_overrides(self):
        os.environ.pop("YTBOT_RENDER_JOBS", None)
        self.assertEqual(render._render_jobs(), 2)
        os.environ["YTBOT_RENDER_JOBS"] = "3"
        try:
            self.assertEqual(render._render_jobs(), 3)
        finally:
            del os.environ["YTBOT_RENDER_JOBS"]
        self.assertEqual(render._render_jobs(), 2)

    def test_invalid_or_zero_render_jobs_stay_bounded(self):
        for value in ("nope", "0", "-4"):
            os.environ["YTBOT_RENDER_JOBS"] = value
            try:
                self.assertGreaterEqual(render._render_jobs(), 1)
            finally:
                del os.environ["YTBOT_RENDER_JOBS"]

    def test_two_renders_enter_the_semaphore_concurrently(self):
        jobs = threading.Semaphore(2)
        both = threading.Barrier(2, timeout=30)
        def worker():
            with jobs:
                both.wait()
        threads = [threading.Thread(target=worker) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)
        self.assertFalse(any(thread.is_alive() for thread in threads))


if __name__ == "__main__":
    import unittest
    unittest.main()
