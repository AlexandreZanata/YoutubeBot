from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools.ytbot import channels, config, render


class LongBackground(unittest.TestCase):
    def test_fallem_episode_loops_ember_watch_under_continuous_captions(self):
        with TemporaryDirectory() as directory:
            data = Path(directory)
            background = data / "backgrounds" / "fallem-prince-ember-watch.mp4"
            background.parent.mkdir()
            background.write_bytes(b"MP4 fixture")
            voice = data / "voice.aac"
            segments = [{"start": 123.0, "end": 125.0, "text": "Across the next cycle."}]

            def encode(**arguments):
                arguments["output_path"].write_bytes(b"rendered episode")
                return True

            with (
                patch.object(config, "CHANNEL", channels.get("fallem-prince")),
                patch.object(config, "DATA", data),
                patch.object(render, "fit_narration", return_value=voice),
                patch.object(render, "transcribe_narration", return_value=segments),
                patch("src.engine.audio_mixer.get_audio_duration", return_value=150),
                patch("src.engine.classic_parallel.parallel_workers", return_value=4),
                patch("src.engine.classic_parallel.render_parallel_video", side_effect=encode) as composer,
            ):
                self.assertEqual(render._render_video(data), data / "video.mp4")

            arguments = composer.call_args.kwargs
            self.assertEqual(arguments["image_path"], background)
            self.assertTrue(arguments["background_is_video"])
            self.assertEqual(arguments["total_duration"], 155)
            self.assertEqual(arguments["narr_path"], voice)
            self.assertIsNone(arguments["bgm_path"])
            self.assertEqual((arguments["width"], arguments["height"], arguments["fps"]),
                             (1920, 1080, 30))
            captions = Path(arguments["subtitle_path"]).read_text(encoding="utf-8-sig")
            self.assertIn("0:02:03.00,0:02:05.00", captions)
            self.assertIn("Across the next cycle.", captions)

    def test_fallem_missing_and_empty_background_fail_before_processing_narration(self):
        with TemporaryDirectory() as directory:
            data = Path(directory)
            with (
                patch.object(config, "CHANNEL", channels.get("fallem-prince")),
                patch.object(config, "DATA", data),
                patch.object(render, "fit_narration") as fit,
            ):
                for empty in (False, True):
                    with self.subTest(empty=empty):
                        if empty:
                            (data / "backgrounds").mkdir()
                            (data / "backgrounds" / "fallem-prince-ember-watch.mp4").touch()
                        with self.assertRaisesRegex(RuntimeError, "Missing long-form background.*ember-watch.mp4"):
                            render._render_video(data)
            fit.assert_not_called()
