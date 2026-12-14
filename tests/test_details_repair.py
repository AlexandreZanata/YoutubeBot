"""A staged upload file name must never be scheduled or stay as a video title (Story & Prayer, 2026-12-14)."""

import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock, patch

from tools.ytbot import config, details_repair, faith_shorts, upload_guard, upload_staging, video_details, youtube

INCIDENT_TITLE = "upload a verse to carry into a hard morning c0cdc6a8a472434da37060cfe135f26a"
REAL_TITLE = "A Verse to Carry Into a Hard Morning #Shorts"
SLOT = datetime(2099, 1, 2, 12, 0)


def write_run(root: Path, name: str, video_id: str, **receipt) -> Path:
    run = root / "shorts" / name
    run.mkdir(parents=True)
    (run / "metadata.json").write_text(json.dumps(
        {"title": f"{name} #Shorts", "description": "A description.", "tags": "bible, prayer"}))
    (run / "upload.json").write_text(json.dumps({"videoId": video_id, "scheduled": True, **receipt}))
    return run


def receipt_of(run: Path) -> dict:
    return json.loads((run / "upload.json").read_text())


class PlaceholderTitleTests(unittest.TestCase):
    def test_the_name_studio_gives_a_staged_file_is_recognized(self):
        self.assertTrue(upload_guard.placeholder_title(INCIDENT_TITLE))
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            run = root / "a-verse-to-carry-into-a-hard-morning"
            run.mkdir()
            (run / "video.mp4").write_bytes(b"fixture")
            with patch.object(config, "DATA", root), upload_staging.staged_upload(run) as staged:
                for shown in (staged.name, staged.stem, staged.stem.replace("-", " ")):
                    self.assertTrue(upload_guard.placeholder_title(shown), shown)

    def test_real_titles_are_not_placeholders(self):
        for title in (REAL_TITLE, "Upload Your Worries to God #Shorts", "Psalm 23", "",
                      "Hannah: When You Have Prayed for Years and Nothing Has Changed"):
            self.assertFalse(upload_guard.placeholder_title(title), title)

    def test_preflight_blocks_a_file_name_as_the_metadata_title(self):
        with tempfile.TemporaryDirectory() as temporary:
            run = Path(temporary)
            (run / "video.mp4").write_bytes(b"fixture")
            with self.assertRaisesRegex(upload_guard.UploadBlocked, "upload file name"):
                upload_guard.preflight(run, {"title": INCIDENT_TITLE, "description": "Text"})


class ScheduleFirstFallbackTests(unittest.TestCase):
    """The edit page refuses a fresh draft, so the video is scheduled first and edited after."""

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.run = self.root / "shorts" / "a-verse-to-carry-into-a-hard-morning"
        self.run.mkdir(parents=True)
        self.meta = {"title": REAL_TITLE, "description": "A description."}
        (self.run / "metadata.json").write_text(json.dumps(self.meta))
        self.enterContext(patch.object(upload_guard, "preflight"))
        self.enterContext(patch.object(youtube, "upload_video", return_value="JjCZ1CpHWys"))
        self.open_edit = self.enterContext(patch.object(youtube, "open_edit"))
        self.details = self.enterContext(patch.object(video_details, "apply_details"))
        self.schedule = self.enterContext(patch.object(youtube, "schedule_existing", side_effect=self.scheduled))
        self.seen_before_schedule = None

    def scheduled(self, _context, run_dir, result, _slot):
        self.seen_before_schedule = receipt_of(run_dir)
        result["scheduled"] = True
        youtube.write_result(run_dir, result)
        return result

    def publish(self):
        return youtube.upload_and_schedule_with_context(
            Mock(), self.run, self.meta, SLOT, custom_thumbnail=False, end_screen=False)

    def test_browser_dying_after_the_schedule_leaves_the_details_pending_on_disk(self):
        self.details.side_effect = upload_guard.UploadBlocked("title or description did not persist")
        self.open_edit.side_effect = [Mock(), RuntimeError("Target page, context or browser has been closed")]
        result = self.publish()
        self.assertIs(self.seen_before_schedule["detailsApplied"], False)
        self.assertTrue(result["scheduled"])
        self.assertIs(receipt_of(self.run)["detailsApplied"], False)
        self.assertEqual(details_repair.pending(self.root / "shorts"), [self.run])

    def test_a_run_killed_during_the_schedule_is_still_marked(self):
        self.details.side_effect = upload_guard.UploadBlocked("title or description did not persist")
        self.schedule.side_effect = KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            self.publish()
        receipt = receipt_of(self.run)
        self.assertEqual((receipt["videoId"], receipt["detailsApplied"], receipt["scheduled"]),
                         ("JjCZ1CpHWys", False, False))

    def test_details_kept_by_studio_are_recorded(self):
        self.assertIs(self.publish()["detailsApplied"], True)
        self.assertIs(receipt_of(self.run)["detailsApplied"], True)

    def test_details_applied_after_the_schedule_are_recorded(self):
        self.details.side_effect = [upload_guard.UploadBlocked("title or description did not persist"), None]
        self.assertIs(self.publish()["detailsApplied"], True)
        self.assertEqual(self.details.call_count, 2)
        self.assertIs(receipt_of(self.run)["detailsApplied"], True)


class TitleBeforeScheduleTests(unittest.TestCase):
    """The dialog reopened for a draft shows the file name; the schedule click would save it."""

    def setUp(self):
        self.run = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (self.run / "metadata.json").write_text(json.dumps({"title": REAL_TITLE}))
        self.page = Mock()
        self.shown = INCIDENT_TITLE
        self.enterContext(patch.object(youtube, "open_upload_dialog", return_value=self.page))
        self.confirmed = self.enterContext(patch.object(youtube.upload_dialog, "scheduled_at", return_value=False))
        self.click = self.enterContext(patch.object(youtube.upload_dialog, "schedule_in_dialog"))
        self.enterContext(patch.object(video_details, "field_text", side_effect=lambda _page, _field: self.shown))
        self.fill = self.enterContext(patch.object(video_details, "_fill_field"))

    def schedule(self):
        return youtube.schedule_existing(Mock(), self.run, {"videoId": "JjCZ1CpHWys"}, SLOT)

    def test_a_file_name_that_cannot_be_replaced_is_never_scheduled(self):
        with self.assertRaisesRegex(upload_guard.UploadBlocked, "upload file name"):
            self.schedule()
        self.click.assert_not_called()
        self.page.close.assert_called_once()
        self.assertFalse((self.run / "upload.json").exists())

    def test_the_real_title_is_in_the_dialog_before_the_schedule_click(self):
        order = []

        def fill(_page, field, text):
            order.append((field, text))
            self.shown = text

        self.fill.side_effect = fill
        self.click.side_effect = lambda _page, _slot: order.append(("schedule", self.shown))
        self.confirmed.side_effect = [False, True]
        self.assertTrue(self.schedule()["scheduled"])
        self.assertEqual(order, [("title-textarea", REAL_TITLE), ("schedule", REAL_TITLE)])

    def test_a_dialog_without_a_readable_title_is_scheduled_and_left_to_the_edit(self):
        self.shown = None
        self.confirmed.side_effect = [False, True]
        self.assertTrue(self.schedule()["scheduled"])
        self.fill.assert_not_called()
        self.click.assert_called_once()

    def test_in_dialog_shorts_stop_before_the_schedule_click_too(self):
        (self.run / "video.mp4").write_bytes(b"fixture")
        with patch.object(upload_guard, "preflight"), \
             patch.object(youtube, "open_upload", return_value=(self.page, "JjCZ1CpHWys")):
            with self.assertRaisesRegex(upload_guard.UploadBlocked, "upload file name"):
                youtube.upload_and_schedule_short(
                    Mock(), self.run, {"title": REAL_TITLE, "description": "Text"}, SLOT)
        self.click.assert_not_called()


class RepairTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(config, "DATA", self.root))
        self.page = Mock()
        self.enterContext(patch.object(youtube, "open_edit", return_value=self.page))
        self.details = self.enterContext(patch.object(video_details, "apply_details"))
        self.upload = self.enterContext(patch.object(youtube, "open_upload"))
        self.pending = write_run(self.root, "pending", "pendingVid01", detailsApplied=False)
        self.done = write_run(self.root, "done", "finishedVid1", detailsApplied=True)
        self.legacy = write_run(self.root, "legacy", "legacyVid001")

    def test_only_receipts_that_say_so_are_finished_and_nothing_is_uploaded(self):
        report = details_repair.repair_pending(Mock(), self.root / "shorts")
        self.assertEqual(report, {"repaired": ["pendingVid01"], "failed": []})
        _page, run_dir, meta = self.details.call_args.args
        self.assertEqual((run_dir, meta["title"]), (self.pending, "pending #Shorts"))
        self.assertEqual(self.details.call_args.kwargs, {"custom_thumbnail": False})
        self.assertIs(receipt_of(self.pending)["detailsApplied"], True)
        self.assertTrue(receipt_of(self.pending)["scheduled"])
        self.assertNotIn("detailsApplied", receipt_of(self.legacy))
        self.page.close.assert_called_once()
        self.upload.assert_not_called()
        self.assertEqual(details_repair.pending(self.root / "shorts"), [])

    def test_a_refused_repair_stays_pending_is_journaled_and_does_not_stop_the_next(self):
        other = write_run(self.root, "second", "secondVid001", detailsApplied=False)
        self.details.side_effect = [upload_guard.UploadBlocked("title or description did not persist"), None]
        report = details_repair.repair_pending(Mock(), self.root / "shorts")
        self.assertEqual(report, {"repaired": ["secondVid001"], "failed": ["pending"]})
        self.assertIs(receipt_of(self.pending)["detailsApplied"], False)
        self.assertIs(receipt_of(other)["detailsApplied"], True)
        self.assertIn("details-repair", (self.root / "incidents.log").read_text())
        self.assertIn("did not persist", (self.root / "incidents.log").read_text())

    def test_a_run_whose_own_title_is_a_file_name_is_refused(self):
        (self.pending / "metadata.json").write_text(json.dumps(
            {"title": INCIDENT_TITLE, "description": "Text"}))
        with self.assertRaises(upload_guard.UploadBlocked):
            details_repair.repair_run(Mock(), self.pending)
        self.details.assert_not_called()

    def test_live_catalog_audit_finds_file_names_and_pending_receipts(self):
        known = details_repair.receipts(self.root)
        public, scheduled = {"privacy": "VIDEO_PRIVACY_PUBLIC"}, {"privacy": "VIDEO_PRIVACY_PRIVATE", "scheduled": True}
        videos = [
            {"id": "legacyVid001", "title": INCIDENT_TITLE, **public},      # the 2026-12-14 case: no marker on disk
            {"id": "pendingVid01", "title": "pending #Shorts", **scheduled},  # marker on disk, title looks fine
            {"id": "finishedVid1", "title": "done #Shorts", **public},
            {"id": "unknownVid01", "title": "upload lost run 0123456789abcdef0123456789abcdef", **scheduled},
            {"id": "ownerVideo01", "title": "Hannah: When You Have Prayed for Years", **public},
        ]
        found = {target["id"]: target for target in details_repair.targets(videos, known)}
        self.assertEqual(set(found), {"legacyVid001", "pendingVid01", "unknownVid01"})
        self.assertEqual((found["legacyVid001"]["run"], found["legacyVid001"]["state"]), (str(self.legacy), "public"))
        self.assertTrue(found["legacyVid001"]["placeholder"])
        self.assertFalse(found["pendingVid01"]["placeholder"])
        self.assertEqual((found["unknownVid01"]["run"], found["unknownVid01"]["state"]), ("", "scheduled"))

    def test_an_unscheduled_draft_is_listed_but_never_a_repair_target(self):
        draft = {"privacy": "VIDEO_PRIVACY_PRIVATE", "scheduled": False}
        videos = [
            {"id": "leftoverVid1", "title": "upload sent again 0123456789abcdef0123456789abcdef", **draft},
            {"id": "pendingVid01", "title": "pending #Shorts", **draft},      # still a draft: the upload path owns it
        ]
        found = details_repair.targets(videos, details_repair.receipts(self.root))
        self.assertEqual([(target["id"], target["state"]) for target in found], [("leftoverVid1", "private")])

    def test_receipts_are_found_through_a_linked_runs_folder(self):
        with tempfile.TemporaryDirectory() as volume:
            run = Path(volume) / "an-episode"
            run.mkdir()
            (run / "upload.json").write_text(json.dumps({"videoId": "linkedVid001"}))
            (self.root / "runs").symlink_to(volume, target_is_directory=True)
            (Path(volume) / "loop").symlink_to(self.root, target_is_directory=True)   # a cycle must not hang the walk
            self.assertEqual(details_repair.receipts(self.root)["linkedVid001"], self.root / "runs" / "an-episode")

    def test_a_short_scheduled_without_confirmed_details_is_journaled_not_failed(self):
        owed = {"videoId": "pendingVid01", "scheduled": True, "detailsApplied": False}
        with patch.object(faith_shorts.youtube, "upload_and_schedule_with_context", return_value=owed), \
             patch.object(faith_shorts.config, "CHANNEL", Mock(slug="story-and-prayer")):
            faith_shorts._publish_short(Mock(), self.pending, {}, SLOT, "pending", 0.0, [], [])
        journal = (self.root / "incidents.log").read_text()
        self.assertIn("details-repair story-and-prayer pending: pendingVid01 scheduled without confirmed details",
                      journal)

    def test_every_faith_shorts_run_finishes_pending_details_first(self):
        context = Mock()
        browser = Mock(contexts=[context])
        playwright = Mock()
        with patch.object(faith_shorts, "sync_playwright", return_value=Mock(start=Mock(return_value=playwright))), \
             patch.object(faith_shorts.runtime, "connect_cdp", return_value=browser), \
             patch.object(faith_shorts.account, "ensure_channel"), \
             patch.object(faith_shorts.config, "CHANNEL", Mock(slug="zaflas")), \
             patch.object(faith_shorts.config, "DATA_DIR", self.root), \
             patch.object(faith_shorts, "published_longs", return_value=[]), \
             patch.object(details_repair, "repair_pending") as repair:
            faith_shorts._open_studio(9342)
        repair.assert_called_once_with(context, self.root / "shorts")


if __name__ == "__main__":
    unittest.main()
