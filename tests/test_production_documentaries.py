import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from tools.ytbot import channels, config, production_documentaries as production
from tools.ytbot import runtime, upload_dialog, youtube
from tools.ytbot.production_errors import ProductionBlocked


class DocumentaryProductionTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(channels.apply, "fallem-prince")
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(config, "DATA", self.root))
        channels.apply("bathylora")
        self.item = production.plan(["bathylora/archive-story"])[0]
        self.episode = config.RUNS / "archive-story"
        self.episode.mkdir(parents=True)
        self.metadata = {"title": "Archive Story", "description": "Description\n\nVIDEO CHAPTERS"}

    def test_uncertain_documentary_transfer_cannot_reenter_media_or_studio(self):
        (self.episode / "documentary-upload-attempt.json").write_text("{}", encoding="utf-8")
        with patch.object(production, "_make_media") as media, patch.object(production, "_publish") as publish:
            with self.assertRaises(ProductionBlocked) as error:
                production.advance(self.item)
        self.assertEqual(error.exception.code, "uncertain_upload")
        media.assert_not_called()
        publish.assert_not_called()

    def test_known_documentary_id_does_not_create_a_second_transfer(self):
        result = {"videoId": "a1234567890", "slot": "2099-12-10 21:00", "scheduled": False,
                  "detailsApplied": True, "endScreen": True}
        youtube.write_result(self.episode, result)
        (self.episode / "metadata.json").write_text(json.dumps(self.metadata), encoding="utf-8")
        with patch.object(production, "_make_media") as media, patch.object(production, "_publish") as publish:
            production.advance(self.item)
        media.assert_not_called()
        self.assertEqual(publish.call_args.args, (self.episode, self.item, result, self.metadata))

    def test_verified_schedule_repairs_explicitly_missing_details_by_id(self):
        from tools.ytbot import account, catalog, video_details

        store = Mock()
        store.profile_lock.return_value.__enter__ = Mock()
        store.profile_lock.return_value.__exit__ = Mock()
        page = Mock()
        result = {"videoId": "a1234567890", "slot": "2099-12-10 21:00", "scheduled": True,
                  "detailsApplied": False, "endScreen": True, "url": "https://youtu.be/a1234567890"}
        with (
            patch.object(production, "AccountStore", return_value=store),
            patch("playwright.sync_api.sync_playwright"),
            patch.object(runtime, "start_hidden_chrome"),
            patch.object(runtime, "connect_hidden", return_value=(None, Mock())),
            patch.object(account, "ensure_channel"),
            patch.object(catalog, "fetch_creator_videos", return_value={"videos": [
                {"privacy": "VIDEO_PRIVACY_PUBLIC", "status": "VIDEO_STATUS_PROCESSED"},
            ]}),
            patch.object(upload_dialog, "scheduled_at", return_value=True),
            patch.object(youtube, "upload_video") as upload,
            patch.object(youtube, "open_edit", return_value=page),
            patch.object(youtube, "schedule_existing") as schedule,
            patch.object(video_details, "apply_details") as details,
        ):
            production._publish(self.episode, self.item, result, self.metadata)
        details.assert_called_once_with(page, self.episode, self.metadata, custom_thumbnail=True)
        upload.assert_not_called()
        schedule.assert_not_called()
        self.assertTrue(json.loads((self.episode / "upload.json").read_text())["detailsApplied"])

    def test_schedule_uses_channel_hour_when_existing_reservation_is_invalid(self):
        result = {"slot": "2099-12-10 20:30"}
        slot = production._studio_slot(self.item, {"videos": []}, result)
        self.assertEqual((slot.hour, slot.minute), (21, 0))
        self.assertNotEqual(slot.year, 2099)

    def test_edited_archival_inputs_cannot_be_stamped_onto_an_old_video(self):
        (self.episode / "article.txt").write_text("Edited script", encoding="utf-8")
        (self.episode / "sources.json").write_text("[]", encoding="utf-8")
        (self.episode / "production-qc.json").write_text(
            json.dumps({"article.txt": "prior-script-digest"}), encoding="utf-8")
        with (patch.object(production, "_source_inputs", return_value=(None, self.metadata)),
              patch.object(production.doc, "cmd_audit") as audit):
            with self.assertRaises(ProductionBlocked) as error:
                production._make_media(self.episode, self.item)
        self.assertEqual(error.exception.code, "quality_control")
        audit.assert_not_called()
