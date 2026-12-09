import json
import tempfile
import unittest
from contextlib import nullcontext
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock, Mock, patch

from tools.ytbot import channels, config, faith_shorts, logic, production_shorts as shorts
from tools.ytbot.accounts_store import write_private
from tools.ytbot.production_errors import ProductionBlocked


class ShortProductionTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(channels.apply, "fallem-prince")
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(config, "DATA", self.base))
        self.context = Mock()
        self.topic = "A question in the desert"
        self.item = {"kind": "short", "channel": "reflection", "upload_account": "reflection",
                     "topic": self.topic, "run": logic.slug(self.topic), "slot": "2099-11-30 08:00"}
        self.run = shorts.shorts_root("reflection") / self.item["run"]
        self.meta = faith_shorts.metadata(self.topic, "Narration")

    def test_plan_freezes_distinct_topics_and_does_not_overwrite_existing_slots(self):
        config_rows = {**faith_shorts.CHANNELS["reflection"],
                       "topics": (self.topic, self.topic, "Uncertain production", "The second chapter")}
        self.enterContext(patch.dict(shorts.SHORTS_CHANNELS, {"reflection": {}}, clear=True))
        self.enterContext(patch.dict(faith_shorts.CHANNELS, {"reflection": config_rows}))
        self.enterContext(patch.object(shorts, "datetime", FixedTime))
        fenced = self.run.parent / "uncertain-production"
        fenced.mkdir(parents=True)
        (fenced / "upload-attempt.json").write_text("{}", encoding="utf-8")
        finished = self.run.parent / "finished"
        finished.mkdir()
        shorts.youtube.write_result(finished, {"videoId": "shortDone01", "scheduled": True,
                                               "slot": "2099-11-30 08:00"})
        plan = shorts.plan(2)
        self.assertEqual([row["topic"] for row in plan], [self.topic, "The second chapter"])
        self.assertEqual([row["slot"] for row in plan], ["2099-11-30 12:00", "2099-11-30 17:00"])
        self.assertFalse(self.run.exists())

    def test_media_creates_fresh_directory_and_quarantines_corrupt_partial_script(self):
        store = Mock()
        store.generation_slots.side_effect = nullcontext
        invalid = self.run / "short.txt"

        def disk_guard(path, _required, _stage):
            self.assertTrue(path.is_dir())
            self.assertEqual(self.run.stat().st_mode & 0o777, 0o700)
            invalid.write_bytes(b"\xff")
            for name in ("narration.aac", "thumbnail.png", "video.mp4"):
                (self.run / name).write_bytes(b"partial")

        def narrate(_gen, _pw, _topic, root, _stages, *, saved_text):
            self.assertEqual(saved_text, "")
            self.assertFalse(invalid.exists())
            self.assertFalse((root / "narration.aac").exists())
            return "New complete narration"

        with (patch.object(logic, "require_free_space", side_effect=disk_guard),
              patch("playwright.sync_api.sync_playwright"),
              patch.object(shorts.runtime, "start_hidden_chrome"),
              patch.object(shorts.runtime, "connect_hidden", return_value=(Mock(), Mock())),
              patch.object(shorts.runtime, "configure_downloads"),
              patch.object(shorts.runtime, "configure_extension"),
              patch.object(shorts.faith, "_generate_narration", side_effect=narrate),
              patch.object(shorts.faith, "_generate_background"),
              patch.object(shorts.faith, "render_short"),
              patch.object(shorts, "_video_ready", side_effect=[False, True]),
              patch("src.engine.audio_mixer.get_audio_duration", return_value=42)):
            meta = shorts._media(store, self.run, self.item)
        self.assertIn("New complete narration", meta["description"])
        self.assertEqual(len(list(self.run.glob("short.txt.*.invalid"))), 1)

    def test_existing_id_skips_transfer_and_reuses_legacy_related_id(self):
        self.run.mkdir(parents=True)
        self.run.chmod(0o755)
        (self.run / "metadata.json").write_text(json.dumps(self.meta), encoding="utf-8")
        receipt = {"videoId": "shortKnown1", "relatedVideoId": "longExists1", "detailsApplied": True,
                   "url": "https://youtu.be/shortKnown1", "slot": self.item["slot"], "scheduled": False}
        shorts.youtube.write_result(self.run, receipt)
        store = Mock()
        store.profile_lock.side_effect = lambda _name: nullcontext()

        def schedule(_context, run, result, slot):
            self.assertEqual(run, self.run)
            self.assertEqual(result["videoId"], "shortKnown1")
            self.assertEqual(result["relatedVideoId"], "longExists1")
            self.assertEqual(logic.slot_label(slot), self.item["slot"])
            return dict(result, scheduled=True)

        with (patch.object(shorts, "AccountStore", return_value=store),
              patch.object(shorts, "channel_lock", return_value=nullcontext()),
              patch("playwright.sync_api.sync_playwright"),
              patch.object(shorts.runtime, "start_hidden_chrome"),
              patch.object(shorts.runtime, "connect_hidden", return_value=(Mock(), self.context)),
              patch.object(shorts.account, "ensure_channel") as verify,
              patch.object(shorts.catalog, "fetch_creator_videos", return_value={"videos": []}),
              patch.object(shorts.upload_dialog, "scheduled_at", return_value=False),
              patch.object(shorts.faith, "published_longs", return_value=[
                  {"videoId": "otherLong01", "title": "A newer video"},
                  {"videoId": "longExists1", "title": "The previously linked video"},
              ]),
              patch.object(shorts, "_media") as media,
              patch.object(shorts.youtube, "open_upload") as transfer,
              patch.object(shorts.faith, "link_related_video") as link,
              patch.object(shorts.youtube, "schedule_existing", side_effect=schedule) as schedule_existing):
            shorts.advance(self.item)
        verify.assert_called_once_with(self.context)
        media.assert_not_called()
        transfer.assert_not_called()
        link.assert_not_called()
        schedule_existing.assert_called_once()
        self.assertEqual(self.run.stat().st_mode & 0o777, 0o700)
        self.assertEqual(shorts.read_private(self.run / "production-related.json")["videoId"], "longExists1")

    def test_uncertain_receipt_stops_before_generation_or_studio(self):
        self.run.mkdir(parents=True)
        (self.run / "upload.json").write_text('{"videoId":"invalid"}', encoding="utf-8")
        with (patch.object(shorts, "AccountStore"),
              patch.object(shorts, "channel_lock", return_value=nullcontext()),
              patch.object(shorts, "_media") as media,
              patch.object(shorts.runtime, "connect_hidden") as studio,
              self.assertRaises(ProductionBlocked) as blocked):
            shorts.advance(self.item)
        self.assertEqual(blocked.exception.code, "uncertain_upload")
        media.assert_not_called()
        studio.assert_not_called()

    def test_missing_transfer_id_keeps_attempt_and_never_recovers_by_title(self):
        self.run.mkdir(parents=True, mode=0o700)
        page = Mock()

        def transfer(*_args, require_id):
            self.assertFalse(require_id)
            (self.run / "upload-attempt.json").write_text("{}", encoding="utf-8")
            return page, ""

        with (patch.object(shorts.catalog, "fetch_creator_videos", return_value={"videos": []}),
              patch.object(shorts.faith, "published_longs", return_value=[
                  {"videoId": "longExists1", "title": "An unambiguous long"}]),
              patch.object(shorts.upload_guard, "preflight"),
              patch.object(shorts.youtube, "open_upload", side_effect=transfer),
              patch.object(shorts.youtube, "lookup_video_id") as lookup,
              patch.object(shorts.youtube, "schedule_existing") as schedule,
              self.assertRaises(ProductionBlocked) as blocked):
            shorts._publish(self.context, self.run, self.item, {}, self.meta)
        self.assertEqual(blocked.exception.code, "uncertain_upload")
        lookup.assert_not_called()
        schedule.assert_not_called()
        page.close.assert_called_once()
        self.assertTrue((self.run / "upload-attempt.json").is_file())
        self.assertFalse((self.run / "upload.json").exists())

    def test_related_reservation_avoids_ambiguous_titles_and_refuses_remapping(self):
        self.run.mkdir(parents=True, mode=0o700)
        candidates = [{"videoId": "longVideoA1", "title": "Repeated title"},
                      {"videoId": "longVideoB1", "title": "Repeated  title"},
                      {"videoId": "longExists1", "title": "Distinct title"}]
        with patch.object(shorts.faith, "published_longs", return_value=candidates):
            chosen = shorts._target(self.context, self.run)
        self.assertEqual(chosen["videoId"], "longExists1")
        with patch.object(shorts.faith, "published_longs", return_value=candidates[:2]):
            with self.assertRaises(ProductionBlocked):
                shorts._target(self.context, self.run)
            with self.assertRaises(ProductionBlocked):
                shorts._target(self.context, self.run, linked_id="longVideoA1")
        self.assertEqual(shorts.read_private(self.run / "production-related.json")["videoId"], "longExists1")

    def test_past_slot_retains_alternate_day_cadence(self):
        now = datetime(2099, 11, 29, 12)
        previous = datetime(2099, 11, 29, 9)
        self.assertEqual(shorts._next_slot("midnight-tales", previous, now), datetime(2099, 12, 1, 9))

    def test_related_ui_does_not_accept_a_prefix_or_two_exact_matches(self):
        page = MagicMock()
        locator = page.get_by_text.return_value
        locator.count.return_value = 2
        page.locator.return_value.inner_text.return_value = "The same title with different ending"
        with patch.object(faith_shorts.youtube, "open_edit", return_value=page):
            self.assertFalse(faith_shorts.link_related_video(self.context, "shortKnown1", "The same title"))
        page.evaluate.assert_not_called()
        page.close.assert_called_once()


class FixedTime(datetime):
    @classmethod
    def now(cls, tz=None):
        return datetime(2099, 11, 29, 12, tzinfo=tz)


if __name__ == "__main__":
    unittest.main()
