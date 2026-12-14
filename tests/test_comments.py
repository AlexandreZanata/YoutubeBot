import json
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

from tools.ytbot import comments, config


class CommentReplyTests(unittest.TestCase):
    def test_inbox_url_keeps_the_unanswered_filter(self):
        url = comments.inbox_url("UCx0AE-elCyDhfY0d1hQIwdw")
        self.assertTrue(url.startswith(
            "https://studio.youtube.com/channel/UCx0AE-elCyDhfY0d1hQIwdw/comments/inbox"))
        self.assertIn("COMMENT_CATEGORY_NOT_ENGAGED", url)
        self.assertIn("PARENT_ENTITY_CONTENT_TYPE_SHORT", url)

    def test_language_follows_the_comment_instead_of_the_channel(self):
        self.assertEqual(comments.detect_language("Muito bom, gostei demais do vídeo!"), "pt-BR")
        self.assertEqual(comments.detect_language("Great video, thanks for the work"), "en")
        self.assertEqual(comments.detect_language("Adorei a explicação, parabéns"), "pt-BR")
        self.assertEqual(comments.detect_language("Boa!", "pt-BR"), "pt-BR")
        self.assertEqual(comments.detect_language("Top!", "en"), "en")

    def test_english_comment_on_a_portuguese_channel_gets_an_english_reply(self):
        text = comments.reply_text("Great video, keep it up!", "@ana", "zaflas", "en", "pt-BR")
        self.assertIn("Thank you", text)
        self.assertIn("@ana", text)
        self.assertIn("🌱🚜", text)
        self.assertNotIn("Oi,", text)

    def test_portuguese_comment_gets_a_portuguese_reply_with_the_channel_voice(self):
        text = comments.reply_text("Muito bom, gostei do vídeo!", "@joao", "zanata", "pt-BR", "en")
        self.assertIn("Oi, @joao", text)
        self.assertIn("grandes livros", text)
        self.assertIn("😊", text)

    def test_criticism_is_answered_with_respect_and_no_attack(self):
        text = comments.reply_text("This video is boring and wrong", "@bob", "reflection", "en")
        self.assertIn("feedback seriously", text)
        self.assertIn("🙏", text)
        self.assertNotIn("boring", text.lower())

    def test_tone_does_not_fire_on_substrings_like_clients(self):
        self.assertEqual(comments.tone("We act differently with clients and friends"), "praise")
        self.assertEqual(comments.tone("Is that really true?"), "question")

    def test_journal_is_private_and_keyed_by_comment_id(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            channel = mock.Mock(slug="zanata")
            with mock.patch.object(config, "ROOT", root), mock.patch.object(config, "CHANNEL", channel):
                comments._record("abc123", {"state": "replied", "reply": "thanks"})
                self.assertEqual(comments._entry("abc123")["state"], "replied")
                path = comments._journal_path()
                self.assertEqual(path.parent.stat().st_mode & 0o077, 0)
                self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["abc123"]["reply"], "thanks")


class ReligionReplyTests(unittest.TestCase):
    """Religion channels thank the commenter and, politely, point to the site (owner request 2026-12-07)."""

    NOW = datetime(2026, 12, 7, 12, 0)  # noqa: DTZ001
    LINK = "https://storyandprayer.com/start/?src=yt-whispers-reply"

    def link(self, comment="Amen, this prayer helped me tonight", slug="whispers-from-heaven", language="en",
             author="@ana", entries=None):
        return comments.invitation_link(slug, language, comment, author, entries or {}, self.NOW)

    def test_a_kind_comment_gets_thanks_and_a_plain_polite_invitation_with_the_link_last(self):
        link = self.link()
        self.assertEqual(link, self.LINK)
        text = comments.reply_text("Amen, this prayer helped me tonight", "@ana", "whispers-from-heaven", "en", "en", link)
        self.assertTrue(text.startswith("Thank you so much, @ana."))
        self.assertIn("free 7-day journal of Bible stories and prayers", text)
        self.assertIn("no pressure", text)
        self.assertTrue(text.endswith(self.LINK))           # nothing after the URL
        self.assertNotIn("pray for you", text.lower())      # never a claim that anyone prays over comments

    def test_without_a_link_the_reply_still_thanks_and_keeps_the_channel_voice(self):
        text = comments.reply_text("Beautiful story", "@ana", "story-and-prayer", "en", "en")
        self.assertIn("Thank you so much, @ana.", text)
        self.assertIn("Story & Prayer brings one Bible story", text)
        self.assertNotIn("http", text)

    def test_a_question_is_thanked_and_may_carry_the_link(self):
        link = self.link("Where in the Bible is this verse?", slug="reflection")
        text = comments.reply_text("Where in the Bible is this verse?", "@ana", "reflection", "en", "en", link)
        self.assertTrue(text.startswith("Thank you for asking, @ana."))
        self.assertTrue(text.endswith("src=yt-reflection-reply"))

    def test_criticism_portuguese_and_other_channels_never_get_the_link(self):
        self.assertEqual(self.link("this is boring and wrong"), "")
        self.assertEqual(self.link("Amém, muito obrigada", language="pt-BR"), "")
        self.assertEqual(self.link(slug="zaflas"), "")
        self.assertEqual(self.link(slug="zanata"), "")
        text = comments.reply_text("this is boring and wrong", "@bob", "reflection", "en", "en", self.LINK)
        self.assertNotIn("http", text)                       # even if a link were passed, criticism ignores it

    def test_one_linked_reply_per_commenter_per_month(self):
        recent = {"a": {"state": "replied", "linked": True, "author": "@ana",
                        "at": (self.NOW - timedelta(days=10)).isoformat()}}
        self.assertEqual(self.link(entries=recent), "")
        self.assertEqual(self.link(author="@bruno", entries=recent), self.LINK)
        old = {"a": {"state": "replied", "linked": True, "author": "@ana",
                     "at": (self.NOW - timedelta(days=31)).isoformat()}}
        self.assertEqual(self.link(entries=old), self.LINK)

    def test_the_daily_cap_keeps_the_link_from_reading_as_spam(self):
        full = {str(n): {"state": "replied", "linked": True, "author": f"@u{n}",
                         "at": (self.NOW - timedelta(hours=n)).isoformat()} for n in range(comments.LINKED_PER_DAY)}
        self.assertEqual(self.link(entries=full), "")
        full.pop("0")
        self.assertEqual(self.link(entries=full), self.LINK)

    def test_answer_page_records_who_got_the_link_and_does_not_repeat_it(self):
        items = [{"id": "c1", "text": "Amen, thank you for this", "href": "/@ana"},
                 {"id": "c2", "text": "God bless this channel", "href": "/@ana"}]
        typed = []
        with tempfile.TemporaryDirectory() as directory:
            channel = mock.Mock(slug="whispers-from-heaven", language="en")
            with mock.patch.object(config, "ROOT", Path(directory)), mock.patch.object(config, "CHANNEL", channel), \
                    mock.patch.object(comments, "_load_more"), mock.patch.object(comments, "collect", return_value=items), \
                    mock.patch.object(comments, "_thread"), mock.patch.object(comments, "_open_reply", return_value=True), \
                    mock.patch.object(comments, "_fill_reply", side_effect=lambda page, text: typed.append(text) or True), \
                    mock.patch.object(comments, "_click", return_value=True), \
                    mock.patch.object(comments, "_submit_reply", return_value=True):
                result = comments.answer_page(mock.Mock(), channel)
                journal = comments.journal()
        self.assertEqual(result["replied"], 2)
        self.assertIn("storyandprayer.com", typed[0])
        self.assertNotIn("storyandprayer.com", typed[1])    # the same commenter gets the link once
        self.assertTrue(journal["c1"]["linked"] and journal["c1"]["author"] == "@ana")
        self.assertFalse(journal["c2"]["linked"])
        self.assertEqual(journal["c2"]["state"], "replied")


def _playwright_over(context):
    """A stand-in for sync_playwright() whose only browser holds `context`."""
    browser = mock.Mock()
    browser.contexts = [context]
    playwright = mock.Mock()
    playwright.chromium.connect_over_cdp.return_value = browser
    manager = mock.MagicMock()
    manager.__enter__.return_value = playwright
    return manager


class PinSweepAfterInboxTests(unittest.TestCase):
    """Every pre-run inbox visit also pins the call to action on new religion videos."""

    def visit(self, slugs, dry_run, sweep_error=None):
        context = mock.Mock(name="context")
        store = mock.MagicMock()
        store.account.return_value = {"cdp_port": 9999}
        with mock.patch.object(comments, "AccountStore", return_value=store), \
                mock.patch.object(comments, "account_for", return_value="reflection"), \
                mock.patch.object(comments.channels, "apply"), \
                mock.patch.object(comments.runtime, "start_hidden_chrome"), \
                mock.patch.object(comments.account, "ensure_channel"), \
                mock.patch.object(comments, "answer", return_value={"replied": 0}), \
                mock.patch.object(comments, "log"), \
                mock.patch("playwright.sync_api.sync_playwright", return_value=_playwright_over(context)), \
                mock.patch("tools.ytbot.site_cta.pin_sweep", side_effect=sweep_error) as sweep:
            results = comments.answer_all(slugs=slugs, dry_run=dry_run)
        return results, sweep, context

    def test_each_channel_visit_runs_the_pin_sweep_in_the_channel_browser(self):
        results, sweep, context = self.visit(["reflection", "whispers-from-heaven"], dry_run=False)
        self.assertEqual(set(results), {"reflection", "whispers-from-heaven"})
        self.assertEqual(sweep.call_count, 2)
        sweep.assert_called_with(context)

    def test_a_dry_run_never_pins(self):
        _results, sweep, _context = self.visit(["reflection"], dry_run=True)
        sweep.assert_not_called()

    def test_a_failing_sweep_keeps_the_inbox_result(self):
        results, sweep, _context = self.visit(["reflection"], dry_run=False, sweep_error=RuntimeError("boom"))
        sweep.assert_called_once()
        self.assertEqual(results["reflection"], {"replied": 0})


if __name__ == "__main__":
    unittest.main()
