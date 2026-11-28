import unittest
from datetime import datetime
from unittest.mock import Mock, patch

from tools.ytbot import upload_dialog, youtube


class StudioChecksTests(unittest.TestCase):
    def test_pending_checks_prevent_schedule_click(self):
        page = Mock()
        page.locator.return_value.count.return_value = 1
        page.locator.return_value.inner_text.return_value = "Verificação 12%"
        page.evaluate.return_value = {"disabled": "false"}
        with (
            patch.object(upload_dialog, "answer_audience"),
            patch.object(upload_dialog, "_show_visibility"),
            patch.object(upload_dialog, "_click_done") as submit,
            patch.object(upload_dialog.time, "time", side_effect=[0, 0, 241, 241]),
        ):
            with self.assertRaises(upload_dialog.ChecksPending):
                upload_dialog.schedule_in_dialog(page, datetime(2026, 12, 21, 21))
        submit.assert_not_called()

    def test_pending_checks_keep_the_existing_draft_without_a_second_attempt(self):
        page = Mock()
        result = {"videoId": "anExistingId", "scheduled": False}
        with (
            patch.object(upload_dialog, "scheduled_at", return_value=False),
            patch.object(upload_dialog, "schedule_in_dialog", side_effect=upload_dialog.ChecksPending),
            patch.object(youtube, "open_upload_dialog", return_value=page) as open_draft,
        ):
            with self.assertRaises(upload_dialog.ChecksPending):
                youtube.schedule_existing(Mock(), None, result, datetime(2026, 12, 21, 21))
        open_draft.assert_called_once()
        page.close.assert_called_once()
        self.assertFalse(result["scheduled"])
