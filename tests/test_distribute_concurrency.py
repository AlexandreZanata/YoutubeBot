"""Bounded cross-channel distribution and shared generation slots behave as contracted."""
import threading
import time
import unittest
from datetime import datetime
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.ytbot import channels, config, distribute
from tools.ytbot.accounts_store import AccountStore


class GenerationSlotsTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.store = AccountStore(Path(directory.name))

    def test_queued_batch_takes_slot_one_while_slot_zero_is_still_held(self):
        both = threading.Barrier(2, timeout=30)
        release = [threading.Event(), threading.Event()]
        acquired = []

        def first_two():
            with self.store.generation_slots(2) as slot:
                acquired.append(slot)
                both.wait()
                release[slot].wait(timeout=30)

        threads = [threading.Thread(target=first_two) for _ in range(2)]
        for thread in threads:
            thread.start()
        third = []

        def queued():
            with self.store.generation_slots(2) as slot:
                third.append(slot)

        waiter = threading.Thread(target=queued)
        try:
            deadline = time.monotonic() + 5
            while len(acquired) < 2 and time.monotonic() < deadline:
                time.sleep(0.05)
            self.assertEqual(sorted(acquired), [0, 1])

            waiter.start()
            waiter.join(timeout=0.4)
            self.assertTrue(waiter.is_alive())
            self.assertEqual(third, [])
            release[1].set()
            waiter.join(timeout=3)
            self.assertEqual(third, [1])
        finally:
            for event in release:
                event.set()
            for thread in threads:
                thread.join(timeout=5)
            if waiter.ident is not None:
                waiter.join(timeout=5)

    def test_slot_count_env_is_bounded_to_one(self):
        with patch.dict("os.environ", {"YTBOT_GENERATION_SLOTS": "1"}):
            with self.store.generation_slots() as first:
                self.assertEqual(first, 0)
            # the slot is released, so a second acquisition works
            with self.store.generation_slots() as second:
                self.assertEqual(second, 0)


class DistributionConcurrencyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        channels.apply("fallem-prince")

    def test_two_channels_run_at_the_same_time(self):
        together = threading.Barrier(2, timeout=60)

        def fake_run(command, cwd=None, stdout=None, stderr=None):
            together.wait()              # only passes when both channels are running
            return unittest.mock.Mock(returncode=0)

        plan = {"whispers-from-heaven": 1, "vocal-pages": 1}
        with patch.object(distribute, "audit", return_value={}), \
             patch.object(distribute, "audit_dates", return_value={}), \
             patch.object(distribute, "allocate_by_date", return_value=plan), \
             patch.object(distribute.subprocess, "run", side_effect=fake_run), \
             patch.object(distribute.time, "sleep", lambda seconds: None), \
             patch.object(distribute.config, "DATA", Path(self.tmp.name)), \
             patch("tools.ytbot.comments.answer_all"):
            failures = distribute.run_distribution(2, concurrency=2)
        self.assertEqual(failures, [])    # no deadlock == real cross-channel overlap

    def test_sequential_concurrency_keeps_one_channel_at_a_time(self):
        active = []
        peak = []
        def fake_run(command, cwd=None, stdout=None, stderr=None):
            active.append(1)
            peak.append(len(active))
            time.sleep(0.2)
            active.pop()
            return unittest.mock.Mock(returncode=0)

        plan = {"whispers-from-heaven": 1, "vocal-pages": 1}
        with patch.object(distribute, "audit", return_value={}), \
             patch.object(distribute, "audit_dates", return_value={}), \
             patch.object(distribute, "allocate_by_date", return_value=plan), \
             patch.object(distribute.subprocess, "run", side_effect=fake_run), \
             patch.object(distribute.config, "DATA", Path(self.tmp.name)), \
             patch("tools.ytbot.comments.answer_all"):
            distribute.run_distribution(2, concurrency=1)
        self.assertEqual(max(peak), 1)

    def test_queued_channels_wait_only_for_the_remaining_start_interval(self):
        clock = 0
        starts = []
        durations = iter((0, 65, 5, 0))

        def sleep(seconds):
            nonlocal clock
            clock += seconds

        def run_channel(_slug, _amount, **_options):
            starts.append(clock)
            sleep(next(durations))
            return 0

        pool = unittest.mock.MagicMock()
        pool.__enter__.return_value = pool
        pool.submit.side_effect = lambda fn, *args: unittest.mock.Mock(
            result=unittest.mock.Mock(return_value=fn(*args)))
        plan = dict.fromkeys(list(channels.CHANNELS)[:4], 1)
        with patch.object(distribute, "audit", return_value={}), \
             patch.object(distribute, "audit_dates", return_value={}), \
             patch.object(distribute, "allocate_by_date", return_value=plan), \
             patch.object(distribute, "_run_channel", side_effect=run_channel), \
             patch.object(distribute, "ThreadPoolExecutor", return_value=pool), \
             patch.object(distribute.time, "monotonic", lambda: clock), \
             patch.object(distribute.time, "sleep", sleep), \
             patch("tools.ytbot.comments.answer_all") as comments:
            self.assertEqual(distribute.run_distribution(4, skip_comment_replies=True), [])
        self.assertEqual(starts, [0, 30, 95, 125])
        comments.assert_not_called()

    def test_a_failed_channel_is_reported(self):
        def fake_run(command, cwd=None, stdout=None, stderr=None):
            return unittest.mock.Mock(returncode=1)

        plan = {"whispers-from-heaven": 2}
        with patch.object(distribute, "audit", return_value={}), \
             patch.object(distribute, "audit_dates", return_value={}), \
             patch.object(distribute, "allocate_by_date", return_value=plan), \
             patch.object(distribute.subprocess, "run", side_effect=fake_run), \
             patch.object(distribute.config, "DATA", Path(self.tmp.name)), \
             patch("tools.ytbot.comments.answer_all"):
            failures = distribute.run_distribution(2, concurrency=2)
        self.assertEqual(failures, [("whispers-from-heaven", 1)])


if __name__ == "__main__":
    unittest.main()


class DateBasedAllocationTests(unittest.TestCase):
    def test_queue_that_ends_first_receives_the_next_videos(self):
        dates = {
            "reflection": datetime(2026, 12, 4, 21, 0),
            "whispers-from-heaven": datetime(2026, 12, 4, 22, 0),
            "bathylora": datetime(2026, 12, 9, 21, 0),
            "sepia-atlas": datetime(2026, 12, 10, 21, 0),
        }
        plan = distribute.allocate_by_date(10, dates)
        self.assertEqual(plan["reflection"] + plan["whispers-from-heaven"], 10)
        self.assertEqual(plan["bathylora"], 0)
        self.assertEqual(plan["sepia-atlas"], 0)

    def test_empty_queue_goes_before_any_scheduled_channel(self):
        dates = {"reflection": None, "whispers-from-heaven": datetime(2026, 12, 4, 22, 0)}
        plan = distribute.allocate_by_date(1, dates)
        self.assertEqual(plan, {"reflection": 1, "whispers-from-heaven": 0})
