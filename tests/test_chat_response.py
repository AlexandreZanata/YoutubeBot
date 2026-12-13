"""Response identity and formatting without clipboard access or live accounts."""
from unittest import TestCase
from unittest.mock import Mock
from tools.ytbot import chat


class ChatResponseContracts(TestCase):
    def test_topic_lines_ignore_chatgpt_ui_text(self):
        raw = (
            "1. Why Inequality Was Never Inevitable\n"
            "Is this conversation helpful so far?\n"
            "2. The Fear Behind Perfectionism\n"
            "Connection interrupted. Waiting for the complete answer\n"
            "3. The Structure of Social Revolutions\n"
            "Show more\n"
        )
        self.assertEqual(chat.topic_lines(raw), [
            "Why Inequality Was Never Inevitable",
            "The Fear Behind Perfectionism",
            "The Structure of Social Revolutions",
        ])

    def test_latest_response_preserves_metadata_and_does_not_read_clipboard(self):
        page = Mock()
        page.locator.return_value.inner_text.return_value = (
            "Sidebar\nYou said:\nOld request\nChatGPT said:\nOld response\n"
            "You said:\nMetadata request\nChatGPT said:\n"
            "TITLE OPTIONS:\n1. A Title\n\n#mind #identity\nTAGS: mind, identity\n"
            "ChatGPT can make mistakes. Check important info.\nLatest response"
        )
        self.assertEqual(chat.copy_last(page),
                         "TITLE OPTIONS:\n1. A Title\n\n#mind #identity\nTAGS: mind, identity")
        page.evaluate.assert_not_called()
        page.keyboard.assert_not_called()

    def test_article_cleaning_keeps_only_narration_from_the_latest_response(self):
        page = Mock()
        page.locator.return_value.inner_text.return_value = (
            "You said:\nTheme: A topic\nChatGPT said:\n"
            "**Imagine this** — a thought becomes your own.\n\nSecond paragraph.\n"
            "Simple Deep Dive is now a plugin\nUse plugin\nThinking effort\nMedium"
        )
        self.assertEqual(chat.extract_assistant_text(page),
                         "Imagine this , a thought becomes your own.\n\nSecond paragraph.")


class FakePage:
    """A page whose message box appears only after its "Try in chat" button is clicked."""

    def __init__(self, textbox_visible: bool, buttons: tuple = ()):
        self.textbox_visible = textbox_visible
        self.buttons = {name: self._button(name) for name in buttons}
        self.visited: list = []
        self.clicked: list = []

    def _button(self, name):
        button = Mock()
        button.count.return_value = 1
        button.first.is_visible.return_value = True
        button.first.click.side_effect = lambda: (self.clicked.append(name), setattr(self, "textbox_visible", True))
        return button

    def get_by_role(self, role, name=None):
        found = Mock()
        if role == "textbox":
            found.count.return_value = 1 if self.textbox_visible else 0
            found.first.is_visible.return_value = self.textbox_visible
        elif role == "button" and name in self.buttons:
            return self.buttons[name]
        else:
            found.count.return_value = 0
        return found

    def get_by_text(self, *_args, **_kwargs):
        found = Mock()
        found.count.return_value = 0
        return found

    def goto(self, url, **_kwargs):
        self.visited.append(url)

    def wait_for_timeout(self, _ms):
        pass


class PluginPageContracts(TestCase):
    """ChatGPT turned the custom GPT into a plugin page that has no message box (2026-12-11)."""

    def test_plugin_page_opens_a_chat_with_its_button(self):
        page = FakePage(textbox_visible=False, buttons=("Try in chat",))
        self.assertTrue(chat.start_chat_from_plugin_page(page))
        self.assertEqual(page.clicked, ["Try in chat"])
        self.assertTrue(page.textbox_visible)

    def test_a_page_that_already_has_a_message_box_is_left_alone(self):
        page = FakePage(textbox_visible=True, buttons=("Try in chat",))
        self.assertFalse(chat.start_chat_from_plugin_page(page))
        self.assertEqual(page.clicked, [])

    def test_a_page_with_no_button_and_no_box_changes_nothing(self):
        page = FakePage(textbox_visible=False)
        self.assertFalse(chat.start_chat_from_plugin_page(page))

    def test_open_gpt_visits_the_gpt_url_then_reaches_a_chat(self):
        page = FakePage(textbox_visible=False, buttons=("Try in chat",))
        chat.open_gpt(page)
        self.assertEqual(page.visited, [chat.config.GPT_URL])
        self.assertEqual(page.clicked, ["Try in chat"])
