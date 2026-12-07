import math
import shutil
import struct
import subprocess
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import Mock, patch

from PIL import Image

from tools.ytbot import engine_fallback, faith_shorts, gemini


ENGLISH_SCRIPT = (
    "As you walk over the flooded field, you hear the rain in the grass, "
    "and the light on your boots comes from porch lamps beside the road. "
) * 3
PORTUGUESE_SCRIPT = (
    "Na rotação de culturas, a proteção do chão aumenta quando você vê "
    "raízes que crescem na lavoura, com atenção à umidade e à formação do solo. "
) * 3


class GeminiShortsTests(unittest.TestCase):
    def setUp(self):
        # the fallback policy counts Gemini failures: never in the real private state file
        self._state_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._state_dir.cleanup)
        state = patch.object(engine_fallback, "STATE", Path(self._state_dir.name) / "gemini-fallback.json")
        state.start()
        self.addCleanup(state.stop)

    def test_zaflas_english_script_falls_back_before_narration(self):
        page = Mock()
        context = Mock()
        context.new_page.return_value = page
        stages = {"narration", "background"}
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(faith_shorts.config, "CHANNEL", Mock(language="pt-BR")),
            patch.object(gemini, "generate_script", return_value=ENGLISH_SCRIPT),
            patch.object(gemini, "read_aloud") as read,
            patch.object(faith_shorts, "generate_script", return_value=PORTUGUESE_SCRIPT),
            patch.object(faith_shorts.chat, "capture_audio") as capture,
        ):
            run_dir = Path(directory)
            text = faith_shorts._generate_narration(context, None, "Plantio", run_dir, stages)
        self.assertEqual(text, PORTUGUESE_SCRIPT)
        self.assertEqual(stages, {"narration", "background"})
        read.assert_not_called()
        capture.assert_called_once_with(page, context, run_dir)
        page.close.assert_called_once()

    def test_typed_capture_failure_latches_only_narration_for_the_batch(self):
        context = Mock()
        stages = {"narration", "background"}
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(faith_shorts.config, "CHANNEL", Mock(language="en")),
            patch.object(gemini, "generate_script", return_value=ENGLISH_SCRIPT) as script,
            patch.object(gemini, "read_aloud",
                         side_effect=gemini.GeminiCaptureUnavailableError("unrouted stream")) as read,
            patch.object(faith_shorts, "generate_script", return_value=ENGLISH_SCRIPT) as fallback,
            patch.object(faith_shorts.chat, "capture_audio"),
        ):
            run_dir = Path(directory)
            for topic in ("One", "Two", "Three"):
                faith_shorts._generate_narration(context, None, topic, run_dir, stages)
        self.assertEqual(stages, {"background"})
        script.assert_called_once()
        read.assert_called_once()
        self.assertEqual(fallback.call_count, 3)

    def test_unavailable_profile_skips_later_gemini_image(self):
        stages = {"narration", "background"}
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(gemini, "generate_script",
                         side_effect=gemini.GeminiProfileUnavailableError("CDP unavailable")),
            patch.object(faith_shorts, "generate_script", return_value=ENGLISH_SCRIPT),
            patch.object(faith_shorts.chat, "capture_audio"),
            patch.object(gemini, "generate_image") as generate,
            patch.object(faith_shorts.assets, "generate_thumbnail") as fallback,
        ):
            run_dir = Path(directory)
            context = Mock()
            faith_shorts._generate_narration(context, None, "One", run_dir, stages)
            faith_shorts._generate_background(context, None, "One", ENGLISH_SCRIPT, run_dir,
                                              run_dir.parent, stages, browser_only=True)
        self.assertEqual(stages, set())
        generate.assert_not_called()
        fallback.assert_called_once_with(context, run_dir, "short-background",
                                         variation="", browser_only=True)

    def test_gemini_background_uses_channel_style_and_replaces_a_duplicate_once(self):
        prompts = []

        def generate(prompt, destination, **_kwargs):
            prompts.append(prompt)
            image = Image.new("RGB", (144, 256), "black")
            box = (0, 0, 144, 128) if len(prompts) == 1 else (0, 128, 144, 256)
            image.paste("white", box)
            image.save(destination)

        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(faith_shorts.config, "prompt", return_value="Abyssal Cinema"),
            patch.object(gemini, "generate_image", side_effect=generate),
        ):
            root = Path(directory)
            prior = root / "prior"
            current = root / "current"
            prior.mkdir()
            current.mkdir()
            prior_image = Image.new("RGB", (144, 256), "black")
            prior_image.paste("white", (0, 0, 144, 128))
            prior_image.save(prior / "thumbnail.png")
            faith_shorts._generate_background(Mock(), None, "Whale fall", ENGLISH_SCRIPT, current,
                                              root, {"background"}, browser_only=True)
            self.assertEqual(len(list(current.glob("thumbnail-similar-*.png"))), 1)
            with Image.open(current / "thumbnail.png") as output:
                self.assertEqual(output.size, (1080, 1920))
            self.assertIsNone(faith_shorts.similar_background(root, current))
        self.assertEqual(len(prompts), 2)
        self.assertTrue(prompts[0].startswith("Whale fall\n\nAbyssal Cinema"))
        self.assertIn("different scene", prompts[1])

    def test_audio_routing_includes_flow_child_and_excludes_other_chrome(self):
        processes = """
           20  1 chrome /opt/chrome/chrome --remote-debugging-port=9345
           21 20 chrome /opt/chrome/chrome --type=zygote
           22 21 chrome /opt/chrome/chrome --type=utility
           23  1 chrome /opt/chrome/chrome --remote-debugging-port=9300
           24 23 chrome /opt/chrome/chrome --type=utility
           25  1 bash bash --remote-debugging-port=9345
        """
        sinks = """
        Sink Input #41
            Sink: 6
            application.process.id = "22"
        Sink Input #42
            Sink: 6
            application.process.id = "24"
        Sink Input #43
            Sink: 6
            application.process.id = "25"
        """
        with patch.object(gemini.subprocess, "run", side_effect=[
            subprocess.CompletedProcess([], 0, processes),
            subprocess.CompletedProcess([], 0, sinks),
            subprocess.CompletedProcess([], 0),
        ]) as run:
            self.assertEqual(gemini._move_chrome_streams(), [("41", "6")])
        self.assertEqual(run.call_count, 3)
        self.assertEqual(run.call_args.args[0], ["pactl", "move-sink-input", "41", gemini.CAPTURE_SINK])

    def test_missing_audio_stream_stops_after_the_bounded_poll(self):
        page = Mock()
        with patch.object(gemini, "_move_chrome_streams", return_value=[]) as route:
            with self.assertRaises(gemini.GeminiCaptureUnavailableError):
                gemini._route_capture(page)
        self.assertEqual(route.call_count, 8)
        self.assertEqual(page.wait_for_timeout.call_count, 8)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
    def test_local_ffmpeg_trims_leading_and_trailing_silence_and_rejects_silent_audio(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            raw = root / "capture.wav"
            silent = root / "silent.wav"
            rate = 16_000
            quiet = bytes(rate * 2)
            signal = b"".join(struct.pack("<h", int(10_000 * math.sin(2 * math.pi * 330 * i / rate)))
                              for i in range(rate * 2))
            for path, frames in ((raw, quiet + signal + quiet), (silent, quiet * 4)):
                with wave.open(str(path), "wb") as audio:
                    audio.setparams((1, 2, rate, 0, "NONE", "not compressed"))
                    audio.writeframes(frames)
            output = gemini._trim_audio(raw, root / "narration.aac")
            result = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                     "-of", "default=nokey=1:noprint_wrappers=1", str(output)],
                                    capture_output=True, text=True, check=True)
            self.assertGreater(float(result.stdout), 1.9)
            self.assertLess(float(result.stdout), 2.6)
            with self.assertRaises(gemini.GeminiUnavailableError):
                gemini._trim_audio(silent, root / "silent.aac")
