import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.ytbot import cleanup, config, upload_staging


class CleanupTests(unittest.TestCase):
    def test_scheduled_run_keeps_records_and_loses_the_video(self):
        with tempfile.TemporaryDirectory() as directory:
            run = Path(directory)
            for name in ("video.mp4", "narration.wav", "narration.aac", "metadata.json",
                         "thumbnail.png", "upload-run.mp4"):
                (run / name).write_bytes(b"x" * 10)
            (run / "upload.json").write_text(
                json.dumps({"scheduled": True, "videoId": "abc12345678"}), encoding="utf-8")
            self.assertTrue(cleanup.scheduled_upload(run))
            files, freed = cleanup.prune_run(run)
            self.assertEqual(files, 3)
            self.assertEqual(freed, 30)
            self.assertFalse((run / "video.mp4").exists())
            self.assertFalse((run / "narration.wav").exists())
            self.assertTrue((run / "narration.aac").exists())
            self.assertTrue((run / "metadata.json").exists())
            self.assertTrue((run / "upload.json").exists())

    def test_dry_run_reports_without_deleting(self):
        with tempfile.TemporaryDirectory() as directory:
            run = Path(directory)
            (run / "video.mp4").write_bytes(b"x" * 10)
            files, freed = cleanup.prune_run(run, dry_run=True)
            self.assertEqual((files, freed), (1, 10))
            self.assertTrue((run / "video.mp4").exists())

    def test_unscheduled_run_is_not_touched(self):
        with tempfile.TemporaryDirectory() as directory:
            run = Path(directory)
            (run / "upload.json").write_text(json.dumps({"videoId": ""}), encoding="utf-8")
            self.assertFalse(cleanup.scheduled_upload(run))

    def test_parallel_uploads_keep_their_staging_files_during_cleanup(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(config, "DATA", Path(directory)):
            first = config.DATA / "alpha" / "same-topic"
            second = config.DATA / "beta" / "same-topic"
            for source, content in ((first, b"first"), (second, b"second")):
                source.mkdir(parents=True)
                (source / "video.mp4").write_bytes(content)
            with upload_staging.staged_upload(first) as path_a, \
                 upload_staging.staged_upload(second) as path_b:
                self.assertNotEqual(path_a, path_b)
                stale = path_a.parent / "stale.mp4"
                stale.write_bytes(b"stale")
                child = subprocess.run(
                    [
                        sys.executable, "-c",
                        "import sys; from pathlib import Path; "
                        "from tools.ytbot import cleanup, config; "
                        "config.DATA = Path(sys.argv[1]); print(cleanup.clean_staging())",
                        directory,
                    ],
                    capture_output=True,
                    text=True,
                    check=True,
                    timeout=10,
                )
                self.assertEqual(child.stdout.strip(), "(0, 0)")
                self.assertEqual(path_a.read_bytes(), b"first")
                self.assertEqual(path_b.read_bytes(), b"second")
            self.assertFalse(path_a.exists())
            self.assertFalse(path_b.exists())
            self.assertEqual(cleanup.clean_staging(), (1, 5))
            self.assertFalse(stale.exists())


if __name__ == "__main__":
    unittest.main()
