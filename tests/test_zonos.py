import io
import shutil
import tempfile
import unittest
import wave
from pathlib import Path

from tools.ytbot import zonos


def _wav_bytes(seconds=0.25):
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(44100)
        wav.writeframes(b"\x00\x00" * int(44100 * seconds))
    return buffer.getvalue()


class ZonosProfileTests(unittest.TestCase):
    def test_zaflas_is_the_only_portuguese_voice(self):
        long = zonos.profile_for_channel("zaflas", kind="long")
        short = zonos.profile_for_channel("zaflas", kind="short")
        self.assertEqual((long["voice_id"], long["language"]), (zonos.THIAGO_PT_M, "pt_br"))
        self.assertEqual(long["controls"], {"texture.authoritative": 1.5, "mood.clarity": 1.0})
        self.assertEqual(short["voice_id"], zonos.THIAGO_PT_M)
        self.assertEqual(short["controls"], {"delivery.conversational": 1.0})

    def test_documentary_channels_use_the_english_documentary_profile(self):
        for slug in ("sepia-atlas", "bathylora"):
            profile = zonos.profile_for_channel(slug, kind="documentary")
            self.assertEqual(profile["voice_id"], zonos.THADDEUS_EN_M)
            self.assertEqual(profile["language"], "en_us")
            self.assertEqual(profile["condition_values"], {"speaking_rate": 12})

    def test_every_other_english_channel_uses_thaddeus_neutral(self):
        for slug in ("fallem-prince", "whispers-from-heaven", "zanata", "midnight-tales"):
            profile = zonos.profile_for_channel(slug)
            self.assertEqual((profile["voice_id"], profile["language"]), (zonos.THADDEUS_EN_M, "en_us"))
            self.assertIsNone(profile["controls"])


class ZonosNarrationTests(unittest.TestCase):
    def test_chunk_text_respects_sentence_boundaries_and_limit(self):
        text = " ".join([f"Sentence number {i} has some words in it." for i in range(40)])
        chunks = zonos.chunk_text(text)
        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(len(chunk) <= 600 for chunk in chunks))
        self.assertEqual(" ".join(chunks).split()[0], "Sentence")

    def test_narrate_rejects_empty_text(self):
        with tempfile.TemporaryDirectory() as directory, self.assertRaises(ValueError):
            zonos.narrate("  ", Path(directory) / "narration.aac", generate_wav=lambda payload: _wav_bytes())

    def test_unreachable_server_fails_loud_without_web_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(zonos.ZonosUnavailable):
                zonos.narrate("Hello world.", Path(directory) / "narration.aac",
                              channel_slug="zaflas", base_url="http://127.0.0.1:9")

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg required")
    def test_narrate_builds_aac_with_approved_voice_payloads(self):
        payloads = []

        def fake(payload):
            payloads.append(payload)
            return _wav_bytes()

        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "narration.aac"
            result = zonos.narrate("O solo bem cuidado responde com colheitas generosas. "
                                   "A rotação de culturas protege o terreno da erosão.",
                                   destination, channel_slug="zaflas", kind="short",
                                   generate_wav=fake)
            self.assertTrue(result.is_file() and result.stat().st_size > 0)
            self.assertTrue((Path(directory) / "narration-zonos.json").is_file())
        self.assertTrue(payloads)
        for index, payload in enumerate(payloads):
            self.assertEqual(payload["speaker_embedding_id"], zonos.THIAGO_PT_M)
            self.assertEqual(payload["language"], "pt_br")
            self.assertEqual(payload["speaker_mode"], "embedding")
            self.assertEqual(payload["seed"], 42 + index)


if __name__ == "__main__":
    unittest.main()
