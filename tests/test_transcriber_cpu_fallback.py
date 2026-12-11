import sys
import types
import unittest
from unittest.mock import patch

from src.core import ai_transcriber


class Segment:
    id = 0
    start = 0.1
    end = 2.0
    text = " Faith and hope. "
    avg_logprob = -0.1


def fake_modules(cuda_available, failures):
    """Fake faster_whisper whose model raises the queued error for each device, then answers."""
    devices = []

    class Model:
        def __init__(self, name, device="cpu", compute_type="int8", **options):
            devices.append(device)
            self.device = device

        def transcribe(self, audio, **options):
            error = failures.get(self.device)
            if error:
                raise error
            return iter([Segment()]), object()

    faster_whisper = types.ModuleType("faster_whisper")
    faster_whisper.WhisperModel = Model
    torch = types.ModuleType("torch")
    torch.cuda = types.SimpleNamespace(is_available=lambda: cuda_available, empty_cache=lambda: None)
    return devices, {"faster_whisper": faster_whisper, "torch": torch}


class CpuFallbackTests(unittest.TestCase):
    def run_transcription(self, cuda_available, failures):
        devices, modules = fake_modules(cuda_available, failures)
        with patch.dict(sys.modules, modules):
            result = ai_transcriber._transcribe_uncached("voice.wav", "large-v3-turbo", "en", False)
        return devices, result

    def test_a_cuda_out_of_memory_retries_on_the_cpu_and_still_returns_the_text(self):
        devices, result = self.run_transcription(
            True, {"cuda": RuntimeError("CUDA failed with error out of memory")})
        self.assertEqual(devices, ["cuda", "cpu"])
        self.assertEqual([segment["text"] for segment in result], ["Faith and hope."])

    def test_a_failure_that_is_not_the_gpu_does_not_retry(self):
        devices, result = self.run_transcription(True, {"cuda": ValueError("audio file is corrupt")})
        self.assertEqual(devices, ["cuda"])
        self.assertEqual(result, [])

    def test_without_a_gpu_it_goes_straight_to_the_cpu(self):
        devices, result = self.run_transcription(False, {})
        self.assertEqual(devices, ["cpu"])
        self.assertEqual(len(result), 1)

    def test_a_cpu_failure_after_the_fallback_returns_no_text(self):
        devices, result = self.run_transcription(
            True, {"cuda": RuntimeError("CUDA failed with error out of memory"),
                   "cpu": RuntimeError("cannot load the model")})
        self.assertEqual(devices, ["cuda", "cpu"])
        self.assertEqual(result, [])


if __name__ == "__main__":
    unittest.main()
