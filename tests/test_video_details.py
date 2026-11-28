"""Studio edit page payload and retry behavior without a live upload."""

from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock, patch

from tools.ytbot import video_details


class VideoDetailsContracts(TestCase):
    def test_apply_details_accepts_tag_lists_and_legacy_text(self):
        for stored_tags in ([" archive ", "deep sea", "deep sea"], "archive, deep sea"):
            with self.subTest(stored_tags=stored_tags):
                page = Mock()
                tag_field = Mock()
                tag_field.count.return_value = 1
                unavailable = Mock()
                unavailable.count.return_value = 0
                chip_bar = Mock()
                chip_bar.first.locator.return_value.all_inner_texts.side_effect = [
                    ["archive", "owner tag"],
                    ["archive", "owner tag", "deep sea"],
                ]
                page.locator.side_effect = {
                    'input[aria-label="Tags"]': tag_field,
                    'input[type=file][accept*="image"]': unavailable,
                    "#save": unavailable,
                    "ytcp-chip-bar": chip_bar,
                }.__getitem__
                page.evaluate.side_effect = ["Documentary", "Description"]
                with patch.object(video_details, "_fill_field", return_value=True):
                    video_details.apply_details(page, Path("."), {
                        "title": "Documentary", "description": "Description", "tags": stored_tags,
                    }, custom_thumbnail=False)
                page.keyboard.type.assert_called_once_with("deep sea,", delay=10)
                page.reload.assert_called_once()
