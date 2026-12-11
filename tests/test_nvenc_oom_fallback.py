import unittest
from pathlib import Path
from unittest.mock import patch

from src.engine import video_composer

NVENC_COMMAND = ["ffmpeg", "-y", "-i", "in.png", "-c:v", "h264_nvenc", "-preset", "p3", "-rc", "constqp",
                 "-qp", "28", "-pix_fmt", "yuv420p", "out.mp4"]
OOM = ("[h264_nvenc @ 0x1] dl_fn->cuda_dl->cuCtxCreate failed -> CUDA_ERROR_OUT_OF_MEMORY: out of memory\n"
       "Error while opening encoder - maybe incorrect parameters such as bit_rate, rate, width or height.")


def render(results):
    commands = []

    def fake_execute(command, *_args):
        commands.append(list(command))
        return results.pop(0)

    with patch.object(video_composer, "build_single_pass_command", return_value=list(NVENC_COMMAND)), \
            patch.object(video_composer, "execute_ffmpeg", fake_execute):
        ok = video_composer.render_single_pass_video(
            Path("in.png"), Path("n.wav"), None, None, Path("out.mp4"), total_duration=10.0)
    return ok, commands


class NvencOutOfMemoryTests(unittest.TestCase):
    def test_a_gpu_out_of_memory_renders_again_on_the_cpu_with_the_same_filters(self):
        ok, commands = render([(False, OOM), (True, "")])
        self.assertTrue(ok)
        self.assertEqual(len(commands), 2)
        self.assertIn("h264_nvenc", commands[0])
        self.assertIn("libx264", commands[1])
        self.assertNotIn("h264_nvenc", commands[1])
        self.assertEqual(commands[1][-1], "out.mp4")

    def test_an_unrelated_ffmpeg_error_is_not_retried(self):
        ok, commands = render([(False, "Invalid data found when processing input")])
        self.assertFalse(ok)
        self.assertEqual(len(commands), 1)

    def test_a_missing_nvenc_driver_still_falls_back(self):
        ok, commands = render([(False, "Cannot load libcuda.so.1"), (True, "")])
        self.assertTrue(ok)
        self.assertIn("libx264", commands[1])


if __name__ == "__main__":
    unittest.main()
