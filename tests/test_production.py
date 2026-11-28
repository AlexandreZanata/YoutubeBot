import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from tools.ytbot import config, production, youtube
from tools.ytbot.accounts_store import write_private


class ProductionTests(unittest.TestCase):
    def setUp(self):
        workspace = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(config, "DATA", workspace))
        self.episode = {"kind": "long", "channel": "fallem-prince", "topic": "Existing draft",
                        "run": "existing-draft", "slot": "2099-11-30 21:00"}
        self.options = SimpleNamespace(id="fixture", long=1, shorts=None, documentary=[], workers=1,
                                       status=False)
        self.adapter = Mock()
        self.adapter.plan.return_value = [self.episode.copy()]
        self.enterContext(patch.object(production, "_adapter", return_value=self.adapter))
        self.enterContext(patch.object(production, "RETRY_DELAYS", (0, 0)))
        self.enterContext(patch.object(production.time, "sleep", return_value=None))
        self.enterContext(redirect_stdout(io.StringIO()))

    def _simulate_worker(self, outcomes):
        def start(args, **_options):
            root = production._edition(args[3])
            index, attempt = map(int, args[4:6])
            row = production.read_private(root / "edition.json")["items"][index]
            run = production._run_root(row)
            run.mkdir(parents=True, exist_ok=True)
            code = next(outcomes)
            if code == "uncertain_upload":
                (run / "upload-attempt.json").write_text("{}", encoding="utf-8")
            else:
                youtube.write_result(run, {"videoId": "a1234567890", "slot": row["slot"],
                                           "scheduled": code == "completed"})
            write_private(root / f"item-{index}-{attempt}.json", {"code": code})
            return SimpleNamespace(pid=2_000_000_000, poll=lambda: 0)
        return self.enterContext(patch.object(production.subprocess, "Popen", side_effect=start))

    def test_checks_retry_same_topic_and_edition_stays_complete(self):
        worker = self._simulate_worker(iter(["studio_checks_pending", "completed"]))
        production.command(self.options)
        production.command(self.options)
        state = production.read_private(production._edition("fixture") / "edition.json")
        row = state["items"][0]
        self.assertEqual([row["state"], row["attempts"], row["result"]["videoId"]],
                         ["completed", 2, "a1234567890"])
        self.assertEqual(worker.call_count, 2)
        self.adapter.plan.assert_called_once_with(1)

    def test_uncertain_transfer_is_a_blocked_item_and_has_no_internal_retry(self):
        worker = self._simulate_worker(iter(["uncertain_upload"]))
        with self.assertRaises(SystemExit) as failure:
            production.command(self.options)
        self.assertEqual(failure.exception.code, 1)
        worker.assert_called_once()
        root = production._edition("fixture")
        row = production.read_private(root / "edition.json")["items"][0]
        self.assertEqual((row["state"], row["code"]), ("blocked", "uncertain_upload"))

    def test_missing_pid_is_not_recovered_while_item_lock_is_live(self):
        root = production._edition("fixture")
        root.mkdir(mode=0o700, parents=True)
        state = {"id": "fixture", "items": [dict(self.episode, state="running", attempts=1)]}
        with production._exclusive(root / "item-0.lock"):
            self.assertFalse(production._recover_process(root, state, 0))
        self.assertTrue(production._recover_process(root, state, 0))
        self.assertEqual(state["items"][0]["code"], "interrupted")

    def test_second_edition_does_not_claim_an_existing_topic(self):
        self._simulate_worker(iter(["completed"]))
        production.command(self.options)
        second = SimpleNamespace(**vars(self.options))
        second.id = "fixture-b"
        with self.assertRaises(SystemExit):
            production.command(second)
        state = production.read_private(production._edition("fixture-b") / "edition.json")
        self.assertEqual(state["items"], [])
        self.assertEqual(state["planning_errors"], {"long": "topic_reserved"})

    def test_read_only_status_does_not_launch_or_allocate(self):
        self._simulate_worker(iter(["completed"]))
        production.command(self.options)
        before = production._edition("fixture") / "edition.json"
        summary = io.StringIO()
        self.options.status = True
        frozen = before.read_bytes()
        with redirect_stdout(summary):
            production.command(self.options)
        self.assertEqual(before.read_bytes(), frozen)
        self.assertEqual(json.loads(summary.getvalue())["scheduled"], 1)
        self.adapter.plan.assert_called_once_with(1)

    def test_prefailed_atomic_replace_keeps_the_previous_video_id(self):
        run = config.DATA / "media"
        run.mkdir()
        original = {"videoId": "a1234567890", "scheduled": False}
        youtube.write_result(run, original)
        with patch.object(os, "replace", side_effect=OSError("interrupted edit")):
            with self.assertRaises(OSError):
                youtube.write_result(run, {**original, "scheduled": True})
        self.assertEqual(json.loads((run / "upload.json").read_text()), original)
        self.assertEqual([path.name for path in run.iterdir()], ["upload.json"])
