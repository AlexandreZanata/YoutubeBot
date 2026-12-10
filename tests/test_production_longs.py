import json
import tempfile
import unittest
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock, patch

from tools.ytbot import channels, config, logic, production_longs
from tools.ytbot.production_errors import ProductionBlocked


class LongProductionTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(channels.apply, "fallem-prince")
        root = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(config, "DATA", Path(root)))
        self.enterContext(patch.object(config, "BROWSER_IMAGES", False))
        self.studio = Mock()
        self.held = set()

    def queued(self, channel, *topics):
        root = production_longs.distribute.runs_root(channel)
        root.mkdir(parents=True)
        (root.parent / "topics.txt").write_text("\n".join(topics), encoding="utf-8")
        return root

    @staticmethod
    def write_receipt(run, *, scheduled=False, slot="2099-11-30 08:00"):
        run.mkdir(parents=True, exist_ok=True)
        (run / "upload.json").write_text(json.dumps({
            "videoId": "longVideo01", "url": "https://youtu.be/longVideo01",
            "slot": slot, "scheduled": scheduled, "detailsApplied": False, "endScreen": True,
        }), encoding="utf-8")

    def test_plan_keeps_topic_order_skips_uncertain_upload_and_uses_earliest_queue(self):
        zaflas = self.queued("zaflas", "Second to be planned")
        self.write_receipt(zaflas / "already-scheduled", scheduled=True, slot="2099-12-03 11:00")
        reflection = self.queued("reflection", "Fenced topic", "Saved draft", "Fresh Reflection topic")
        fenced = reflection / "fenced-topic"
        fenced.mkdir()
        (fenced / "upload-attempt.json").write_text("{}", encoding="utf-8")
        self.write_receipt(reflection / "saved-draft")
        class FixedTime(datetime):
            @classmethod
            def now(cls, tz=None):
                return datetime(2099, 11, 29, 12, tzinfo=tz)

        with patch.object(production_longs, "datetime", FixedTime):
            result = production_longs.plan(2)
        self.assertEqual([(value["channel"], value["topic"], value["slot"]) for value in result], [
            ("reflection", "Saved draft", "2099-11-30 08:00"),
            ("reflection", "Fresh Reflection topic", "2099-11-30 21:00"),
        ])
        self.assertTrue(all(item["run"] == logic.slug(item["topic"]) for item in result))

    def test_plan_reports_capacity_without_creating_runs(self):
        root = self.queued("reflection", "An unused topic")
        with patch.dict(channels.CHANNELS, {"reflection": channels.get("reflection")}, clear=True), \
             patch.object(production_longs, "_fill_topic_queue", side_effect=RuntimeError("unavailable")) as fill:
            with self.assertRaises(ProductionBlocked) as blocked:
                production_longs.plan(2)
            with self.assertRaises(ProductionBlocked):
                production_longs.plan(2)
        self.assertEqual(blocked.exception.code, "waiting_input")
        self.assertEqual(list(root.iterdir()), [])
        fill.assert_called_once_with("reflection", 1)

    def test_missing_topics_use_signed_in_workflow_and_persist_before_the_plan_returns(self):
        self.worker()
        root = self.queued("reflection", "Owner theme")
        queue = root.parent / "topics.txt"
        with patch.dict(channels.CHANNELS, {"reflection": channels.get("reflection")}, clear=True), \
             patch.object(production_longs.topics, "prepare_topics", return_value=["The vacant desert"]) as choose:
            result = production_longs.plan(2)
            self.assertEqual([item["topic"] for item in result], ["Owner theme", "The vacant desert"])
            self.assertEqual(queue.read_text(encoding="utf-8").splitlines(),
                             ["Owner theme", "The vacant desert"])
            self.assertEqual(production_longs.plan(2), result)
        choose.assert_called_once_with(self.studio, 1, ["Owner theme"])
        self.assertEqual(self.held, set())

    def test_signed_out_topic_provider_is_not_retried_as_a_codex_failure(self):
        from tools.ytbot import runtime, topics

        expired = runtime.DeferredLogin("https://chatgpt.com/auth/login", "expired")
        with patch.object(topics.logic, "load_catalog", return_value=[]), \
             patch.object(topics, "_read_queued_topics", return_value=[]), \
             patch.object(topics.codex_media, "available", return_value=False), \
             patch.object(topics.chat, "generate_topics", side_effect=expired) as browser:
            with self.assertRaises(runtime.DeferredLogin):
                topics.prepare_topics(self.studio, 1)
        browser.assert_called_once_with(self.studio, 3, [])

    @contextmanager
    def lease(self, name):
        self.held.add(name)
        try:
            yield
        finally:
            self.held.remove(name)

    def worker(self):
        store = Mock()
        store.load.return_value = {"bindings": {}}
        store.profile_lock.side_effect = lambda name: self.lease(name)
        store.generation_slots.side_effect = lambda: self.lease("generation")
        self.enterContext(patch.object(production_longs, "AccountStore", return_value=store))
        self.enterContext(patch.object(production_longs, "channel_lock", lambda _name: self.lease("channel")))
        self.enterContext(patch("playwright.sync_api.sync_playwright"))
        self.connect = self.enterContext(patch.object(
            production_longs, "_connect", return_value=(Mock(), self.studio)))
        self.verify_channel = self.enterContext(patch.object(production_longs.account, "ensure_channel"))
        self.fetch = self.enterContext(patch.object(
            production_longs.catalog, "fetch_creator_videos", return_value={"videos": []}))
        self.prepare = self.enterContext(patch.object(production_longs, "_assets"))
        self.sweep = self.enterContext(patch("tools.ytbot.site_cta.pin_sweep"))
        return store

    def item(self, topic="Fixture topic"):
        return {"kind": "long", "channel": "reflection", "topic": topic,
                "run": logic.slug(topic), "slot": "2099-11-30 08:00"}

    def test_existing_video_id_repairs_details_and_schedules_without_transferring_file(self):
        store = self.worker()
        item = self.item()
        run = production_longs.distribute.runs_root("reflection") / item["run"]
        self.write_receipt(run)
        (run / "metadata.json").write_text('{"title":"Fixture","description":"Full description"}')
        page = self.enterContext(patch.object(production_longs.youtube, "open_edit")).return_value

        def schedule(_context, run_dir, receipt, slot):
            self.assertEqual(self.held, {"reflection", "channel"})
            self.assertEqual(receipt["videoId"], "longVideo01")
            self.assertTrue(receipt["detailsApplied"])
            self.assertEqual(logic.slot_label(slot), item["slot"])
            receipt["scheduled"] = True
            production_longs.youtube.write_result(run_dir, receipt)
            return receipt

        with patch.object(production_longs.video_details, "apply_details") as details, \
             patch.object(production_longs.youtube, "schedule_existing", side_effect=schedule) as schedule_existing, \
             patch.object(production_longs.youtube, "upload_and_schedule_with_context") as transfer:
            production_longs.advance(item)
        details.assert_called_once()
        page.close.assert_called_once()
        schedule_existing.assert_called_once()
        transfer.assert_not_called()
        store.generation_slots.assert_not_called()
        self.prepare.assert_not_called()
        self.assertTrue(json.loads((run / "upload.json").read_text())["scheduled"])

    def test_uncertain_transfer_is_fenced_before_opening_studio(self):
        self.worker()
        item = self.item()
        run = production_longs.distribute.runs_root("reflection") / item["run"]
        run.mkdir(parents=True)
        marker = run / "upload-attempt.json"
        marker.write_text("{}", encoding="utf-8")
        with self.assertRaises(ProductionBlocked) as blocked:
            production_longs.advance(item)
        self.assertEqual(blocked.exception.code, "uncertain_upload")
        self.connect.assert_not_called()
        self.assertTrue(marker.is_file())

    def test_fresh_long_keeps_profile_and_channel_leases_after_generation(self):
        self.worker()
        item = self.item()
        run = production_longs.distribute.runs_root("reflection") / item["run"]

        def prepare(*_args):
            self.assertEqual(self.held, {"reflection", "channel", "generation"})
            self.assertTrue(config.BROWSER_IMAGES)
            run.mkdir(parents=True, exist_ok=True)
            (run / "metadata.json").write_text('{"title":"Fixture"}', encoding="utf-8")

        def upload(_context, topic, slot):
            self.assertEqual(self.held, {"reflection", "channel"})
            self.assertEqual((topic, logic.slot_label(slot)), (item["topic"], item["slot"]))
            self.write_receipt(run, scheduled=True)
            receipt = json.loads((run / "upload.json").read_text())
            receipt["detailsApplied"] = True
            production_longs.youtube.write_result(run, receipt)

        self.prepare.side_effect = prepare
        with patch.object(production_longs.pipeline, "upload_stage", side_effect=upload) as publish:
            production_longs.advance(item)
        self.verify_channel.assert_called_once_with(self.studio)
        publish.assert_called_once()
        self.assertEqual(self.held, set())

    def test_the_pin_sweep_runs_in_the_channel_browser_before_the_video_is_produced(self):
        self.worker()
        item = self.item()
        run = production_longs.distribute.runs_root("reflection") / item["run"]
        order = []

        def prepare(*_args):
            order.append("assets")
            run.mkdir(parents=True, exist_ok=True)
            (run / "metadata.json").write_text('{"title":"Fixture"}', encoding="utf-8")

        def upload(_context, _topic, _slot):
            self.write_receipt(run, scheduled=True)
            receipt = json.loads((run / "upload.json").read_text())
            receipt["detailsApplied"] = True
            production_longs.youtube.write_result(run, receipt)

        self.sweep.side_effect = lambda context: order.append(("sweep", context))
        self.prepare.side_effect = prepare
        with patch.object(production_longs.pipeline, "upload_stage", side_effect=upload):
            production_longs.advance(item)
        self.assertEqual(order, [("sweep", self.studio), "assets"])

    def test_an_expired_session_found_by_the_sweep_blocks_the_video_for_the_owner(self):
        self.worker()
        self.sweep.side_effect = production_longs.runtime.DeferredLogin(
            "https://accounts.google.com", "session expired")
        with patch.object(production_longs.runtime, "request_login") as request:
            with self.assertRaises(ProductionBlocked) as blocked:
                production_longs.advance(self.item())
        self.assertEqual(blocked.exception.code, "login_required")
        request.assert_called_once()
        self.prepare.assert_not_called()

    def test_frozen_slot_conflict_stops_before_scheduling(self):
        self.worker()
        item = self.item()
        slot = logic.slot_from_label(item["slot"], None)
        with patch.object(logic, "scheduled_slots", return_value={(slot.date(), slot.hour)}), \
             patch.object(production_longs.pipeline, "upload_stage") as publish:
            with self.assertRaises(ProductionBlocked) as blocked:
                production_longs.advance(item)
        self.assertEqual(blocked.exception.code, "slot_conflict")
        publish.assert_not_called()

    def test_exact_studio_title_without_local_receipt_requires_reconciliation(self):
        self.worker()
        item = self.item()
        run = production_longs.distribute.runs_root("reflection") / item["run"]
        run.mkdir(parents=True, exist_ok=True)
        (run / "metadata.json").write_text('{"title":"Saved Studio draft"}', encoding="utf-8")
        self.fetch.return_value = {"videos": [{"videoId": "longVideo01", "title": "Saved Studio draft"}]}
        with patch.object(production_longs.pipeline, "upload_stage") as publish:
            with self.assertRaises(ProductionBlocked) as blocked:
                production_longs.advance(item)
        self.assertEqual(blocked.exception.code, "uncertain_upload")
        publish.assert_not_called()
