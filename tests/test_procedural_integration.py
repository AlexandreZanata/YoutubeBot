import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools.ytbot import channels, cleanup, config, faith_shorts, logic, procedural_visual
from tools.ytbot.cli import build_parser

from tests.procedural_support import CAN_RENDER, make_tone

ENGLISH = [{"start": 0.0, "end": 3.5, "text": "He walked alone on the road."},
           {"start": 4.0, "end": 7.5, "text": "Then someone handed him a stone."},
           {"start": 8.0, "end": 11.5, "text": "At last, he sat down to rest."}]
PORTUGUESE = [{"start": 0.0, "end": 3.5, "text": "Ele caminhava sozinho pela estrada, sem pressa."},
              {"start": 4.0, "end": 7.5, "text": "Alguém lhe entregou uma pedra pesada, e ele não recusou."},
              {"start": 8.0, "end": 11.5, "text": "Por fim, parou para descansar à sombra."}]


class Policy(unittest.TestCase):
    def test_documentary_channels_refuse_procedural_by_default(self):
        for slug in channels.DOCUMENTARY_CHANNELS:
            with self.assertRaises(procedural_visual.ProceduralPolicyError):
                procedural_visual.assert_allowed(slug)
            procedural_visual.assert_allowed(slug, allow_illustrative=True)
        procedural_visual.assert_allowed("vocal-pages")

    def test_unknown_channel_is_refused(self):
        with self.assertRaises(SystemExit):
            procedural_visual.assert_allowed("nope")

    def test_default_style_per_channel(self):
        self.assertEqual(procedural_visual.default_style("fallem-prince"), "dark_ink")
        self.assertEqual(procedural_visual.default_style("vocal-pages"), "minimalist_ink")
        self.assertEqual(procedural_visual.default_style("zaflas"), "minimalist_ink")

    def test_illustrative_results_carry_a_disclosure(self):
        meta = {"title": "t", "description": "d"}
        procedural_visual.apply_metadata(meta, {"visual_mode": "procedural", "style": "dark_ink", "illustrative": True,
                                                "description_note": procedural_visual.ILLUSTRATIVE_NOTE})
        self.assertTrue(meta["illustrative_reconstruction"])
        self.assertIn("Illustrative animation", meta["description"])
        self.assertEqual(meta["animation_style"], "dark_ink")
        plain = {"description": "d"}
        procedural_visual.apply_metadata(plain, {"visual_mode": "ai-video"})
        procedural_visual.apply_metadata(plain, None)
        self.assertEqual(plain, {"description": "d"})


class Cli(unittest.TestCase):
    def parse(self, *argv):
        return build_parser().parse_args(argv)

    def test_documented_command_line_parses(self):
        args = self.parse("shorts", "--channel", "vocal-pages", "--count", "1", "--visual-mode", "procedural",
                          "--animation-style", "minimalist_ink")
        self.assertEqual((args.visual_mode, args.animation_style), ("procedural", "minimalist_ink"))
        args = self.parse("faith-shorts", "--channel", "fallem-prince", "--visual-mode", "procedural", "--animation-style", "dark_ink")
        self.assertEqual(args.animation_style, "dark_ink")
        self.assertIsNotNone(self.parse("distribute-shorts", "--visual-mode", "procedural").func)

    def test_existing_modes_and_choices_are_unchanged(self):
        for mode in ("static", "ai-video"):
            self.assertEqual(self.parse("shorts", "--channel", "zaflas", "--visual-mode", mode).visual_mode, mode)
        self.assertIsNone(self.parse("shorts", "--channel", "zaflas").visual_mode)
        with self.assertRaises(SystemExit):
            self.parse("shorts", "--channel", "zaflas", "--visual-mode", "veo")
        with self.assertRaises(SystemExit):
            self.parse("shorts", "--channel", "zaflas", "--visual-mode", "procedural", "--animation-style", "neon")


class Dispatch(unittest.TestCase):
    def test_faith_shorts_dry_run_does_not_touch_models_accounts_or_the_ai_video_settings(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(config, "DATA_DIR", Path(tmp)), \
                mock.patch("tools.ytbot.shorts_video.settings.resolve_runtime_settings", wraps=None) as resolver:
            resolver.return_value = {"visual_mode": "static"}
            result = faith_shorts.run("vocal-pages", 1, visual_mode="procedural", animation_style="minimalist_ink", dry_run=True)
            self.assertEqual(result, [])
            self.assertEqual(resolver.call_args.kwargs["visual_mode"], "static")   # ai-video resolver never sees `procedural`

    def test_faith_shorts_refuses_documentary_channels(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(config, "DATA_DIR", Path(tmp)):
            with self.assertRaises(procedural_visual.ProceduralPolicyError):
                faith_shorts.run("sepia-atlas", 1, visual_mode="procedural", dry_run=True)

    def test_distribution_never_sends_documentary_channels_to_procedural(self):
        from tools.ytbot import shorts_distribute
        command = shorts_distribute.command_for("vocal-pages", 2, visual_mode="procedural", animation_style="dark_ink")
        self.assertIn("procedural", command)
        self.assertEqual(command[command.index("--animation-style") + 1], "dark_ink")
        plain = shorts_distribute.command_for("vocal-pages", 2)
        self.assertNotIn("--visual-mode", plain)


class Cleanup(unittest.TestCase):
    def test_chunk_cache_of_a_scheduled_run_is_pruned_but_records_stay(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / "procedural" / "chunks").mkdir(parents=True)
            (run / "procedural" / "chunks" / "chunk-0000-x.mp4").write_bytes(b"0" * 100)
            (run / "storyboard.json").write_text("{}")
            (run / "video.mp4").write_bytes(b"1")
            files, freed = cleanup.prune_run(run)
            self.assertEqual(files, 2)
            self.assertFalse((run / "procedural" / "chunks" / "chunk-0000-x.mp4").exists())
            self.assertTrue((run / "storyboard.json").exists())


@unittest.skipUnless(CAN_RENDER, "skia-python and ffmpeg are required")
class RenderProceduralShort(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.run = Path(self.tmp.name)
        make_tone(self.run / "narration.aac", 12.0)
        self.patches = [mock.patch.object(logic, "record_event")]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def render(self, slug="vocal-pages", segments=ENGLISH, **kw):
        channels.apply(slug)
        with mock.patch("tools.ytbot.render.transcribe_narration", return_value=segments) as transcribe:
            result = procedural_visual.render_procedural_short(self.run, slug, "The Weight", "script", width=270, height=480, **kw)
        return result, transcribe

    def test_full_offline_run_produces_every_artifact(self):
        result, _ = self.render()
        for name in ("transcript.json", "visual_bible.json", "storyboard.json", "compiled_timeline.json",
                     "render_manifest.json", "narration.ass", "video.mp4", "thumbnail.png", "procedural.json"):
            self.assertTrue((self.run / name).is_file(), name)
        self.assertEqual(result["visual_mode"], "procedural")
        self.assertEqual(result["style"], "minimalist_ink")
        self.assertFalse(result["illustrative"])
        ass = (self.run / "narration.ass").read_text()
        self.assertIn("PlayResX: 270", ass)
        self.assertIn("Dialogue: 0,0:00:00.00,0:00:03.50", ass)
        transcript = json.loads((self.run / "transcript.json").read_text())
        self.assertEqual([s["id"] for s in transcript["segments"]], ["seg_001", "seg_002", "seg_003"])

    def test_second_run_resumes_without_transcribing_or_rendering_again(self):
        self.render()
        manifest = json.loads((self.run / "render_manifest.json").read_text())
        result, transcribe = self.render()
        transcribe.assert_not_called()
        again = json.loads((self.run / "render_manifest.json").read_text())
        self.assertTrue(all(c.get("cached") for c in again["chunks"]))
        self.assertEqual(manifest["timeline_fingerprint"], again["timeline_fingerprint"])

    def test_dark_style_and_channel_default(self):
        result, _ = self.render("fallem-prince")
        self.assertEqual(result["style"], "dark_ink")

    def test_portuguese_channel_rejects_english_narration_before_rendering(self):
        with self.assertRaises(RuntimeError) as ctx:
            self.render("zaflas", segments=ENGLISH)
        self.assertIn("Brazilian Portuguese", str(ctx.exception))
        self.assertFalse((self.run / "video.mp4").exists())

    def test_portuguese_channel_renders_portuguese_labels(self):
        self.render("zaflas", segments=PORTUGUESE)
        board = json.loads((self.run / "storyboard.json").read_text())
        self.assertEqual(board["meta"]["language"], "pt")
        self.assertTrue((self.run / "video.mp4").is_file())

    def test_documentary_channel_is_labelled_when_explicitly_allowed(self):
        with self.assertRaises(procedural_visual.ProceduralPolicyError):
            self.render("bathylora")
        result, _ = self.render("bathylora", allow_illustrative=True)
        self.assertTrue(result["illustrative"])
        self.assertIn("Illustrative", result["description_note"])
        board = json.loads((self.run / "storyboard.json").read_text())
        self.assertEqual(board["meta"]["illustrative"], "true")

    def test_empty_transcription_stops_instead_of_rendering_blank_video(self):
        with self.assertRaises(RuntimeError):
            self.render(segments=[])


if __name__ == "__main__":
    unittest.main()
