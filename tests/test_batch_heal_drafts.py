"""Drafts the first upload pass could not schedule get one quiet schedule-only retry; nothing uploads twice."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from tools.ytbot import batch


class HealDraftsTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(batch, "HEAL_DELAY_SECONDS", 0))
        self.enterContext(patch.object(batch.logic, "run_path", lambda topic: self.root / topic))

    def receipt(self, topic, scheduled):
        (self.root / topic).mkdir()
        (self.root / topic / "upload.json").write_text(json.dumps({"videoId": "abc", "scheduled": scheduled}))

    def test_only_unscheduled_drafts_are_retried_one_tab_at_a_time(self):
        self.receipt("draft", False)
        self.receipt("done", True)
        (self.root / "fresh").mkdir()  # no receipt: it never uploaded, so the sweep must not touch it
        jobs = [("draft", 1), ("done", 2), ("fresh", 3)]
        with patch.object(batch, "_upload_phase", return_value=[]) as phase:
            failures = batch._heal_drafts(Mock(), None, jobs, [("draft", "could not confirm the schedule")])
        phase.assert_called_once()
        self.assertEqual(phase.call_args.args[2:], ([("draft", 1)], 1))
        self.assertEqual(failures, [])

    def test_a_draft_that_still_fails_stays_in_the_failure_list_once(self):
        self.receipt("draft", False)
        with patch.object(batch, "_upload_phase", return_value=[("draft", "checks still running")]):
            failures = batch._heal_drafts(Mock(), None, [("draft", 1)], [("draft", "first error"), ("other", "kept")])
        self.assertEqual(failures, [("other", "kept"), ("draft", "checks still running")])

    def test_nothing_runs_when_every_draft_is_scheduled(self):
        self.receipt("done", True)
        with patch.object(batch, "_upload_phase") as phase:
            self.assertEqual(batch._heal_drafts(Mock(), None, [("done", 1)], []), [])
        phase.assert_not_called()


if __name__ == "__main__":
    unittest.main()
