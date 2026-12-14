"""Automatic topic suggestions keep ChatGPT limited to article and audio work."""
from pathlib import Path
import tempfile
import unittest
from unittest import TestCase
from unittest.mock import Mock, patch

from tools.ytbot import codex_media, config, topics


class CodexTopicContracts(TestCase):
    def test_topic_request_is_bounded_text_only_and_keeps_channel_rules(self):
        candidates = ["Why Do Forgotten Dreams Still Shape Our Decisions?", "Can Silence Change the Way We Remember?", "Why Does Time Feel Different When Alone?"]
        with patch.object(config, 'prompt', return_value='Channel rules with {titles}'), patch.object(codex_media, '_execute', return_value={'topics': candidates}) as execute:
            self.assertEqual(codex_media.generate_topics(3, ['Existing narrative']), candidates)
        self.assertFalse(execute.call_args.kwargs['images'])
        self.assertIn('Channel rules', execute.call_args.args[2])
        self.assertIn('Existing narrative', execute.call_args.args[2])
        self.assertIn('Use no tools', execute.call_args.args[2])
        with self.assertRaises(ValueError):
            codex_media.generate_topics(13, [])
        with patch.object(codex_media, '_execute', return_value={'topics': ['Repeated topic', 'repeated topic']}):
            with self.assertRaises(ValueError):
                codex_media.generate_topics(2, [])

    def test_owner_queue_precedes_any_model_suggestion(self):
        with tempfile.TemporaryDirectory() as folder:
            queue = Path(folder)/'topics.txt'
            queue.write_text('Why Does Silence Make Our Memories Feel Louder?\n')
            with patch.object(config, 'TOPICS', queue), patch.object(topics.logic, 'load_catalog', return_value=[]), patch.object(codex_media, 'generate_topics') as codex, patch.object(topics.chat, 'generate_topics') as chat:
                result = topics.prepare_topics(Mock(), 1)
            self.assertEqual(len(result), 1)
            codex.assert_not_called()
            chat.assert_not_called()

    def test_codex_candidates_still_pass_existing_novelty_filter(self):
        old = 'Why Does Silence Make Our Memories Feel Louder?'
        new = 'Can Time Exist Without Anyone to Experience It?'
        context = Mock()
        with patch.object(topics, '_read_queued_topics', return_value=[]), patch.object(topics.logic, 'load_catalog', return_value=[{'title': old}]), patch.object(codex_media, 'available', return_value=True), patch.object(codex_media, 'generate_topics', return_value=[old, new, 'What Happens When a Dream Becomes a Memory?']), patch.object(topics.chat, 'generate_topics') as chat:
            self.assertEqual(topics.prepare_topics(context, 1), [new])
        chat.assert_not_called()
        context.new_page.assert_not_called()

    def test_installed_codex_failure_falls_back_to_chatgpt_topics(self):
        with patch.object(topics, '_read_queued_topics', return_value=[]), patch.object(topics.logic, 'load_catalog', return_value=[]), patch.object(codex_media, 'available', return_value=True), patch.object(codex_media, 'generate_topics', side_effect=RuntimeError('fenced')), patch.object(topics.chat, 'generate_topics', return_value=['A unique topic about attention']) as chat:
            chosen = topics.prepare_topics(Mock(), 1)
        self.assertEqual(chosen, ['A unique topic about attention'])
        chat.assert_called()


class UniqueThumbnailTests(TestCase):
    def test_duplicate_thumbnail_is_detected(self):
        import tempfile
        from pathlib import Path
        from PIL import Image
        from tools.ytbot import assets

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("one", "two"):
                run = root / name
                run.mkdir()
                Image.new("RGB", (320, 180), (90, 70, 50)).save(run / "thumbnail.png")
            self.assertIsNotNone(assets.duplicate_thumbnail(root / "two"))

    def test_distinct_thumbnail_passes(self):
        import tempfile
        from pathlib import Path
        from PIL import Image
        from tools.ytbot import assets

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = root / "one"
            second = root / "two"
            first.mkdir(); second.mkdir()
            Image.linear_gradient("L").resize((320, 180)).convert("RGB").save(first / "thumbnail.png")
            Image.linear_gradient("L").rotate(90).resize((320, 180)).convert("RGB").save(second / "thumbnail.png")
            self.assertIsNone(assets.duplicate_thumbnail(second))

    def test_same_layout_but_different_scene_passes(self):
        """Two golden-hour farm photos share a bright-sky/dark-field layout (same brightness hash) but are not copies."""
        import tempfile
        from pathlib import Path
        from PIL import Image
        from tools.ytbot import assets

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = root / "one"
            second = root / "two"
            first.mkdir(); second.mkdir()
            for run, field in ((first, 40), (second, 100)):
                image = Image.new("L", (320, 180), 220)
                image.paste(field, (0, 90, 320, 180))
                image.convert("RGB").save(run / "thumbnail.png")
            self.assertEqual(
                assets.thumbnail_signature(first / "thumbnail.png"),
                assets.thumbnail_signature(second / "thumbnail.png"))
            self.assertIsNone(assets.duplicate_thumbnail(second))

    def test_reencoded_copy_is_still_a_duplicate(self):
        import tempfile
        from pathlib import Path
        from PIL import Image, ImageDraw
        from tools.ytbot import assets

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = root / "one"
            second = root / "two"
            first.mkdir(); second.mkdir()
            image = Image.new("RGB", (640, 360), (230, 170, 90))
            ImageDraw.Draw(image).rectangle((0, 200, 640, 360), fill=(40, 90, 30))
            image.save(first / "thumbnail.png")
            image.resize((320, 180)).save(second / "thumbnail.png")
            self.assertEqual(assets.duplicate_thumbnail(second), first / "thumbnail.png")
