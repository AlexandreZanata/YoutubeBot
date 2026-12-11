"""The schedule click is only finished when Studio acknowledges the save (2026-12-10: six drafts stayed unscheduled)."""
import unittest
from unittest.mock import patch

from tools.ytbot import upload_dialog


class FakePage:
    """Plays back the states Studio shows after the Schedule click, one per poll."""

    def __init__(self, states):
        self.states = list(states)
        self.waited = 0
        self.mouse_clicks = 0

    def wait_for_timeout(self, ms):
        self.waited += ms

    def evaluate(self, _script, *_args):
        return self.states.pop(0) if len(self.states) > 1 else self.states[0]


SAVING = {"scheduled": False, "dialog": True}
SAVED = {"scheduled": True, "dialog": True}
CLOSED = {"scheduled": False, "dialog": False}


class ScheduleAckTests(unittest.TestCase):
    def test_acknowledgement_is_the_schedule_summary_or_a_closed_dialog(self):
        self.assertTrue(upload_dialog.schedule_acknowledged(SAVED))
        self.assertTrue(upload_dialog.schedule_acknowledged(CLOSED))
        self.assertFalse(upload_dialog.schedule_acknowledged(SAVING))

    def test_a_slow_save_is_waited_for_instead_of_closing_the_page_after_ten_seconds(self):
        page = FakePage([SAVING] * 8 + [SAVED])  # about 18 s of polls at 2 s each
        self.assertTrue(upload_dialog._wait_for_schedule_ack(page, timeout=120, reclick_after=999))
        self.assertGreater(page.waited, 10000)

    def test_one_real_click_is_sent_when_nothing_is_acknowledged(self):
        page = FakePage([SAVING])
        clicks = []
        with patch.object(upload_dialog, "_mouse_click_center", lambda _page, selector: clicks.append(selector)), \
             patch.object(upload_dialog.time, "time", side_effect=[0, 1, 3, 27, 29, 31, 200]):
            self.assertFalse(upload_dialog._wait_for_schedule_ack(page, timeout=100, reclick_after=25))
        self.assertEqual(clicks, ["#done-button"])

    def test_closed_dialog_counts_as_saved_without_any_extra_click(self):
        page = FakePage([SAVING, CLOSED])
        with patch.object(upload_dialog, "_mouse_click_center") as click:
            self.assertTrue(upload_dialog._wait_for_schedule_ack(page, timeout=120, reclick_after=999))
        click.assert_not_called()


if __name__ == "__main__":
    unittest.main()
