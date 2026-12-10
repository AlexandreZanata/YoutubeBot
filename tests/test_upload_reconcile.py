"""An unconfirmed upload attempt is settled from Studio's rows, never guessed (2026-12-10 network drop)."""
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import Mock, patch

from tools.ytbot import logic, upload_reconcile as reconcile

TOPIC = "Can a Perfectly Honest Society Still Be Deceptive?"
ATTEMPT_TITLE = "A World Without Lies: The Dark Side of Perfect Honesty"
STALLED = {"text": "upload can a perfectly honest society still be deceptive 4a7259bf2bb6 As verificações começarão em breve "
                   "Pendente Cancelar envio Editar rascunho", "id": "3x7E8s9VU3o", "buttons": ["Cancelar envio"]}
FAILED = {"text": "Why Do Familiar Places Feel Smaller When We Return? Have you ever returned home",
          "id": "", "buttons": ["Retomar o envio", "Cancelar envio"]}
DRAFT = {"text": "52:03 Why Do We Feel Embarrassed for People Who Feel Nothing? Why does watching", "id": "rXrN9oJ5VP4",
         "buttons": ["Editar rascunho"]}


class ClassifyTests(unittest.TestCase):
    def test_a_stalled_upload_titled_with_the_staged_file_name_is_incomplete(self):
        self.assertEqual(reconcile.classify([STALLED, DRAFT], ATTEMPT_TITLE, TOPIC), ("incomplete", ""))

    def test_a_row_with_resume_and_cancel_buttons_is_incomplete_even_with_the_real_title(self):
        title = "Why Do Familiar Places Feel Smaller When We Return?"
        self.assertEqual(reconcile.classify([FAILED], title, "x"), ("incomplete", ""))

    def test_one_complete_draft_with_the_title_is_found_by_its_id(self):
        title = "Why Do We Feel Embarrassed for People Who Feel Nothing?"
        self.assertEqual(reconcile.classify([STALLED, DRAFT], title, "x"), ("found", "rXrN9oJ5VP4"))

    def test_no_matching_row_means_nothing_was_uploaded(self):
        self.assertEqual(reconcile.classify([DRAFT], "Another title", "another topic"), ("none", ""))

    def test_two_complete_matches_or_a_complete_row_without_id_stay_fenced(self):
        title = "Why Do We Feel Embarrassed for People Who Feel Nothing?"
        self.assertEqual(reconcile.classify([DRAFT, dict(DRAFT, id="otherVideoId")], title, "x")[0], "ambiguous")
        self.assertEqual(reconcile.classify([dict(DRAFT, id="")], title, "x")[0], "ambiguous")

    def test_english_interface_markers_are_recognized(self):
        row = {"text": "My title Video failed to upload Delete video", "id": "", "buttons": []}
        self.assertEqual(reconcile.classify([row], "My title", "x"), ("incomplete", ""))


class ReconcileAttemptTests(unittest.TestCase):
    def setUp(self):
        self.run = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.meta = {"title": ATTEMPT_TITLE}
        self.attempt = self.run / "upload-attempt.json"
        self.enterContext(patch.object(logic, "record_event"))

    def write_attempt(self, minutes_ago):
        started = datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)
        self.attempt.write_text(json.dumps({"title": ATTEMPT_TITLE, "startedAt": started.isoformat()}))

    def test_a_fresh_attempt_is_left_alone(self):
        self.write_attempt(2)
        with patch.object(reconcile, "read_draft_rows") as rows:
            self.assertEqual(reconcile.reconcile_attempt(Mock(), self.run, TOPIC, self.meta), "recent")
        rows.assert_not_called()
        self.assertTrue(self.attempt.exists())

    def test_an_unreadable_studio_page_keeps_the_fence(self):
        self.write_attempt(60)
        with patch.object(reconcile, "read_draft_rows", return_value=None):
            self.assertEqual(reconcile.reconcile_attempt(Mock(), self.run, TOPIC, self.meta), "unknown")
        self.assertTrue(self.attempt.exists())

    def test_incomplete_upload_sets_the_attempt_aside_and_keeps_its_record(self):
        self.write_attempt(60)
        with patch.object(reconcile, "read_draft_rows", return_value=[STALLED]):
            self.assertEqual(reconcile.reconcile_attempt(Mock(), self.run, TOPIC, self.meta), "incomplete")
        self.assertFalse(self.attempt.exists())
        self.assertEqual(len(list(self.run.glob("upload-attempt.stale-*.json"))), 1)

    def test_found_draft_writes_the_receipt_that_asks_for_a_details_repair(self):
        self.write_attempt(60)
        with patch.object(reconcile, "read_draft_rows", return_value=[dict(DRAFT, text="52:03 " + ATTEMPT_TITLE)]), \
             patch.object(reconcile.youtube, "write_result") as write:
            self.assertEqual(reconcile.reconcile_attempt(Mock(), self.run, TOPIC, self.meta), "found")
        receipt = write.call_args.args[1]
        self.assertEqual((receipt["videoId"], receipt["detailsApplied"], receipt["scheduled"]),
                         ("rXrN9oJ5VP4", False, False))
        self.assertFalse(self.attempt.exists())

    def test_a_run_that_already_has_a_receipt_is_never_reconciled(self):
        self.write_attempt(60)
        (self.run / "upload.json").write_text("{}")
        with patch.object(reconcile, "read_draft_rows") as rows:
            self.assertEqual(reconcile.reconcile_attempt(Mock(), self.run, TOPIC, self.meta), "clear")
        rows.assert_not_called()


if __name__ == "__main__":
    unittest.main()


class UploadStageWiringTests(unittest.TestCase):
    """pipeline.upload_stage settles a fenced run from Studio first, and never uploads a video that exists."""

    def setUp(self):
        from tools.ytbot import pipeline
        self.pipeline = pipeline
        self.run = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (self.run / "metadata.json").write_text(json.dumps({"title": ATTEMPT_TITLE}))
        (self.run / "upload-attempt.json").write_text(json.dumps({"title": ATTEMPT_TITLE}))
        self.enterContext(patch.object(pipeline.logic, "run_path", return_value=self.run))
        self.enterContext(patch.object(pipeline.logic, "set_run_field"))
        self.enterContext(patch.object(pipeline.logic, "record_event"))

    def test_incomplete_upload_is_uploaded_again_after_the_fence_is_set_aside(self):
        with patch.object(self.pipeline.upload_reconcile, "reconcile_attempt", return_value="incomplete"), \
             patch.object(self.pipeline.youtube, "upload_and_schedule_with_context",
                          return_value={"url": "https://youtu.be/new", "slot": "2026-12-30 21:00"}) as upload:
            self.pipeline.upload_stage(Mock(), TOPIC, datetime(2026, 12, 30, 21))
        upload.assert_called_once()

    def test_found_draft_is_repaired_and_scheduled_without_any_upload(self):
        def write_receipt(_context, run_dir, _topic, _meta):
            (run_dir / "upload.json").write_text(json.dumps({
                "videoId": "rXrN9oJ5VP4", "url": "https://youtu.be/rXrN9oJ5VP4", "slot": "", "endScreen": True,
                "scheduled": False, "detailsApplied": False}))
            return "found"

        with patch.object(self.pipeline.upload_reconcile, "reconcile_attempt", side_effect=write_receipt), \
             patch.object(self.pipeline, "_repair_details") as repair, \
             patch.object(self.pipeline.youtube, "schedule_existing",
                          return_value={"slot": "2026-12-30 21:00", "url": "https://youtu.be/rXrN9oJ5VP4"}) as schedule, \
             patch.object(self.pipeline.youtube, "upload_and_schedule_with_context") as upload:
            self.pipeline.upload_stage(Mock(), TOPIC, datetime(2026, 12, 30, 21))
        repair.assert_called_once()
        schedule.assert_called_once()
        upload.assert_not_called()

    def test_without_an_attempt_the_reconciler_is_not_consulted(self):
        (self.run / "upload-attempt.json").unlink()
        with patch.object(self.pipeline.upload_reconcile, "reconcile_attempt") as settle, \
             patch.object(self.pipeline.youtube, "upload_and_schedule_with_context",
                          return_value={"url": "u", "slot": "2026-12-30 21:00"}):
            self.pipeline.upload_stage(Mock(), TOPIC, datetime(2026, 12, 30, 21))
        settle.assert_not_called()
