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
            patch("tools.ytbot.zonos.narrate") as narrate,
            patch.object(faith_shorts, "generate_script", return_value=PORTUGUESE_SCRIPT),
        ):
            run_dir = Path(directory)
            text = faith_shorts._generate_narration(context, None, "Plantio", run_dir, stages)
        self.assertEqual(text, PORTUGUESE_SCRIPT)
        self.assertEqual(stages, {"narration", "background"})
        narrate.assert_called_once()
        page.close.assert_called_once()

    def test_gemini_script_failure_falls_back_to_chatgpt_script_and_zonos_audio(self):
        # Gemini no longer produces audio: a typed Gemini failure in the *script* stage
        # discards only that stage; the Short still gets ChatGPT text + local ZONOS audio.
        context = Mock()
        stages = {"narration", "background"}
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(faith_shorts.config, "CHANNEL", Mock(language="en")),
            patch.object(gemini, "generate_script",
                         side_effect=gemini.GeminiCaptureUnavailableError("composer down")) as script,
            patch.object(faith_shorts, "generate_script", return_value=ENGLISH_SCRIPT) as fallback,
            patch("tools.ytbot.zonos.narrate") as narrate,
        ):
            run_dir = Path(directory)
            text = faith_shorts._generate_narration(context, None, "One", run_dir, stages)
        self.assertEqual(text, ENGLISH_SCRIPT)
        self.assertEqual(stages, {"background"})
        script.assert_called_once()
        fallback.assert_called_once()
        narrate.assert_called_once()
        self.assertEqual(narrate.call_args.kwargs["kind"], "short")

    def test_unavailable_profile_skips_later_gemini_image(self):
        stages = {"narration", "background"}
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(gemini, "generate_script",
                         side_effect=gemini.GeminiProfileUnavailableError("CDP unavailable")),
            patch.object(faith_shorts, "generate_script", return_value=ENGLISH_SCRIPT),
            patch("tools.ytbot.zonos.narrate"),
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

