import re
import unittest
from pathlib import Path
from unittest import mock

from tools.ytbot import channels, site_cta

HASHTAGGED = "Opening paragraph.\n\nMore text.\n\n#shorts #faith #bible\n\nTAGS: a, b"
RELIGION = ("reflection", "whispers-from-heaven", "story-and-prayer")


class SiteCtaScopeTests(unittest.TestCase):
    def test_only_the_three_religion_channels_carry_the_call_to_action(self):
        self.assertEqual(set(site_cta.SOURCES), set(RELIGION))
        for slug in RELIGION:
            self.assertIn(slug, channels.CHANNELS)
            self.assertTrue(site_cta.enabled(slug))
        for slug in set(channels.CHANNELS) - set(RELIGION):
            self.assertFalse(site_cta.enabled(slug), slug)

    def test_other_channels_keep_their_metadata_untouched(self):
        meta = {"title": "Plantio", "description": "Texto em portugues."}
        self.assertIs(site_cta.stamp_meta(meta, "zaflas"), meta)
        self.assertIs(site_cta.stamp_meta(meta, "fallem-prince"), meta)

    def test_converted_channel_keeps_its_private_pricing_video_out_of_reach(self):
        self.assertIn("STP5N04RJI8", site_cta.EXCLUDED)


class LinkTests(unittest.TestCase):
    def test_every_source_fits_the_site_limit_with_the_button_place_in_front(self):
        for slug in RELIGION:
            for kind in ("long", "short"):
                for where in ("", "pin"):
                    url = site_cta.link(slug, kind, where)
                    source = url.split("src=")[1]
                    self.assertLessEqual(len(source), 29, url)
                    # the checkout form sends "<place>.<source>" and keeps 40 characters
                    self.assertLessEqual(len("start-monthly." + source), 40, url)
                    self.assertRegex(source, r"^[a-z0-9-]+$")
                    self.assertTrue(url.startswith("https://storyandprayer.com/start/?src=yt-"))

    def test_an_overlong_source_is_refused(self):
        with mock.patch.dict(site_cta.SOURCES, {"reflection": "yt-" + "x" * 30}):
            with self.assertRaises(ValueError):
                site_cta.link("reflection", "long")


class DescriptionTests(unittest.TestCase):
    def test_a_long_video_opens_with_the_block_and_keeps_its_body(self):
        text = site_cta.stamp_description(HASHTAGGED, "whispers-from-heaven", "long")
        self.assertTrue(text.startswith("Pray these stories at home."))
        self.assertIn("?src=yt-whispers-long", text)
        self.assertTrue(text.endswith(HASHTAGGED))

    def test_a_short_gets_the_block_before_its_hashtags(self):
        text = site_cta.stamp_description(HASHTAGGED, "reflection", "short")
        self.assertTrue(text.startswith("Opening paragraph.\n\nMore text.\n\nFree 7-day journal"))
        self.assertIn("?src=yt-reflection-short\n\n#shorts #faith #bible\n\nTAGS: a, b", text)

    def test_a_short_without_hashtags_gets_the_block_last(self):
        text = site_cta.stamp_description("Just a story.", "reflection", "short")
        self.assertTrue(text.startswith("Just a story.\n\nFree 7-day journal"))

    def test_stamping_twice_changes_nothing(self):
        for kind in ("long", "short"):
            once = site_cta.stamp_description(HASHTAGGED, "reflection", kind)
            self.assertEqual(site_cta.stamp_description(once, "reflection", kind), once)
            self.assertEqual(once.count("storyandprayer.com"), 1)

    def test_an_empty_description_becomes_the_block(self):
        self.assertEqual(site_cta.stamp_description("", "reflection", "long"),
                         site_cta.description_block("reflection", "long"))

    def test_the_text_is_plain_english_without_dashes_or_exclamations(self):
        for slug in RELIGION:
            for kind in ("long", "short"):
                for text in (site_cta.description_block(slug, kind),
                             site_cta.comment_text(slug, kind, "abc12345678")):
                    self.assertNotRegex(text, "[—–!]")
                    self.assertNotRegex(text, r"\w-\s|\s-\s")
                    self.assertTrue(text.isascii(), text)

    def test_stamp_meta_infers_a_short_from_the_title_or_the_folder(self):
        meta = {"title": "A Lamp for the Darkest Room #Shorts", "description": "Story."}
        self.assertIn("src=yt-whispers-short", site_cta.stamp_meta(meta, "whispers-from-heaven")["description"])
        meta = {"title": "A Lamp", "description": "Story."}
        run = Path("/x/channels/reflection/shorts/a-lamp")
        self.assertIn("src=yt-reflection-short", site_cta.stamp_meta(meta, "reflection", run)["description"])
        long_run = Path("/x/channels/reflection/runs/a-lamp")
        self.assertIn("src=yt-reflection-long", site_cta.stamp_meta(meta, "reflection", long_run)["description"])
        self.assertIn("src=yt-sap-short", site_cta.stamp_meta(meta, "story-and-prayer", kind="short")["description"])

    def test_stamp_meta_does_not_mutate_its_input(self):
        meta = {"title": "T", "description": "Story."}
        stamped = site_cta.stamp_meta(meta, "reflection")
        self.assertEqual(meta["description"], "Story.")
        self.assertNotEqual(stamped["description"], meta["description"])


class CommentTests(unittest.TestCase):
    def test_a_comment_carries_its_own_pin_link_and_fits_the_limit(self):
        for slug in RELIGION:
            for kind in ("long", "short"):
                text = site_cta.comment_text(slug, kind, "l2-ZZR9buwA")
                self.assertIn(site_cta.link(slug, kind, "pin"), text)
                self.assertLess(len(text), 500)

    def test_a_short_comment_says_links_are_not_clickable_in_shorts(self):
        self.assertRegex(site_cta.comment_text("reflection", "short", "x"), r"(?i)shorts")
        self.assertNotRegex(site_cta.comment_text("reflection", "long", "x"), r"(?i)shorts")

    def test_the_wording_is_stable_per_video_and_varies_across_videos(self):
        self.assertEqual(site_cta.comment_text("reflection", "long", "abc"),
                         site_cta.comment_text("reflection", "long", "abc"))
        texts = {re.sub(r"https?://\S+", "", site_cta.comment_text("reflection", "long", f"id{n}"))
                 for n in range(40)}
        self.assertGreater(len(texts), 1)

    def test_no_comment_claims_that_anyone_reads_or_prays_over_comments(self):
        for text in site_cta.LONG_COMMENTS + site_cta.SHORT_COMMENTS:
            self.assertNotRegex(text, r"(?i)we (read|pray)|pray(ing)? for you|reply to every")


class OwnershipTests(unittest.TestCase):
    handle = "@thewordofreflection"

    def thread(self, author, text):
        return {"index": 0, "author": author, "text": text, "pinned": False}

    def test_only_a_comment_by_the_channel_with_the_link_counts_as_ours(self):
        link = "https://storyandprayer.com/start/?src=yt-reflection-long-pin"
        self.assertTrue(site_cta._is_ours(self.thread("@thewordofreflection", f"x {link}"), self.handle))
        self.assertFalse(site_cta._is_ours(self.thread("@someone", f"x {link}"), self.handle))
        self.assertFalse(site_cta._is_ours(self.thread("@thewordofreflection", "no link"), self.handle))


class OpenWatchTests(unittest.TestCase):
    def test_shorts_watch_opens_the_comments_panel(self):
        page = mock.Mock()
        state = {"clicked": False, "polls": 0}
        page.url = "https://www.youtube.com/shorts/abc123XYZ_-"

        def locator(selector):
            loc = mock.Mock()
            if selector == "ytd-comment-thread-renderer":
                loc.count = lambda: 1 if state["clicked"] else 0
            else:
                loc.count = lambda: 0
            return loc

        def evaluate(_script):
            state["clicked"] = True

        page.locator = locator
        page.evaluate = evaluate
        context = mock.Mock()
        context.new_page.return_value = page
        with mock.patch.object(site_cta.time, "sleep"), \
                mock.patch.object(site_cta.upload_guard, "page_blocked"):
            opened = site_cta._open_watch(context, "abc123XYZ_-")
        self.assertIs(opened, page)
        self.assertTrue(state["clicked"])


class PinMenuLabelTests(unittest.TestCase):
    def test_the_pin_item_is_found_in_english_and_in_the_portuguese_youtube_2_profile(self):
        for label in ("Pin", "Pin comment", "Fixar", "Fixar no topo", "Fixar comentário", "  Fixar no topo "):
            self.assertTrue(site_cta.PIN_ITEM.match(label), label)

    def test_other_menu_items_are_never_taken_for_the_pin_item(self):
        for label in ("Editar", "Excluir", "Edit", "Delete", "Report", "Unpin", "Desafixar", "Fixar no topo e excluir"):
            self.assertIsNone(site_cta.PIN_ITEM.match(label), label)


class CatalogRetryTests(unittest.TestCase):
    def test_a_catalog_read_that_stalls_once_is_tried_again(self):
        calls = []

        def fetch(context, **kwargs):
            calls.append(kwargs)
            if len(calls) == 1:
                raise RuntimeError("Studio did not return the next Shorts catalog page")
            return {"videos": [{"videoId": "abc", "privacy": "VIDEO_PRIVACY_PUBLIC"}]}

        with mock.patch.object(site_cta.catalog, "fetch_creator_videos", side_effect=fetch), \
                mock.patch.object(site_cta.time, "sleep"), mock.patch.object(site_cta, "log"):
            payload = site_cta._fetch_complete(object(), True)
        self.assertEqual(len(calls), 2)
        self.assertEqual(payload["videos"][0]["videoId"], "abc")

    def test_a_catalog_read_that_keeps_stalling_stops_after_three_attempts(self):
        fetch = mock.Mock(side_effect=RuntimeError("Studio did not return the next Shorts catalog page"))
        with mock.patch.object(site_cta.catalog, "fetch_creator_videos", fetch), \
                mock.patch.object(site_cta.time, "sleep"), mock.patch.object(site_cta, "log"):
            with self.assertRaises(RuntimeError):
                site_cta._fetch_complete(object(), False)
        self.assertEqual(fetch.call_count, site_cta.CATALOG_ATTEMPTS)


class PinSweepTests(unittest.TestCase):
    """The pin task every channel visit carries, like the daily Community post."""

    def test_a_religion_channel_visit_pins_the_videos_that_went_public_since_the_last_one(self):
        videos = [{"id": "abc"}]
        with mock.patch.object(site_cta.config, "CHANNEL", channels.CHANNELS["reflection"]), \
                mock.patch.object(site_cta, "collect", return_value=videos) as collect, \
                mock.patch.object(site_cta, "run_pins", return_value={"pinned": 1}) as pins:
            result = site_cta.pin_sweep("context")
        collect.assert_called_once_with("context")
        pins.assert_called_once_with("context", "reflection", videos, limit=site_cta.SWEEP_LIMIT)
        self.assertEqual(result, {"pinned": 1})

    def test_a_sweep_stays_short_enough_to_run_before_every_action(self):
        self.assertLessEqual(site_cta.SWEEP_LIMIT, 3)

    def test_other_channels_are_never_visited_for_the_call_to_action(self):
        for slug in set(channels.CHANNELS) - set(RELIGION):
            with mock.patch.object(site_cta.config, "CHANNEL", channels.CHANNELS[slug]), \
                    mock.patch.object(site_cta, "collect") as collect, \
                    mock.patch.object(site_cta, "run_pins") as pins:
                self.assertEqual(site_cta.pin_sweep("context"), {}, slug)
            collect.assert_not_called()
            pins.assert_not_called()

    def test_a_failed_sweep_is_logged_and_never_stops_the_action_that_called_it(self):
        with mock.patch.object(site_cta.config, "CHANNEL", channels.CHANNELS["whispers-from-heaven"]), \
                mock.patch.object(site_cta, "collect", side_effect=RuntimeError("Studio is slow")), \
                mock.patch.object(site_cta, "log") as log:
            self.assertEqual(site_cta.pin_sweep("context"), {})
        self.assertIn("pin sweep warning", log.call_args.args[0])
        self.assertIn("Studio is slow", log.call_args.args[0])

    def test_a_login_request_still_reaches_the_caller_that_owns_it(self):
        expired = site_cta.runtime.DeferredLogin("https://accounts.google.com", "session expired")
        with mock.patch.object(site_cta.config, "CHANNEL", channels.CHANNELS["story-and-prayer"]), \
                mock.patch.object(site_cta, "collect", side_effect=expired):
            with self.assertRaises(site_cta.runtime.DeferredLogin):
                site_cta.pin_sweep("context")


if __name__ == "__main__":
    unittest.main()
