"""P4 main window: multi-conversation UI, input, bubbles, narrow sidebar."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest import mock
from unittest.mock import PropertyMock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_SCALE_FACTOR", "1")
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QColor  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from ai_quiz_overlay.services.conversation_store import ConversationStore  # noqa: E402
from ai_quiz_overlay.ui.chat.input_bar import ChatInputBar  # noqa: E402
from ai_quiz_overlay.ui.chat.message_view import ChatMessageList, MessageBubble  # noqa: E402
from ai_quiz_overlay.ui.design.theme import TOKENS  # noqa: E402
from ai_quiz_overlay.ui.design.theme_manager import ThemeManager  # noqa: E402
from ai_quiz_overlay.ui.main_window import MainWindow  # noqa: E402

def _near(a, b, tolerance: int = 12) -> bool:
    return (abs(a.red() - b.red()) <= tolerance
            and abs(a.green() - b.green()) <= tolerance
            and abs(a.blue() - b.blue()) <= tolerance
            and abs(a.alpha() - b.alpha()) <= tolerance)


PNG = ("data:" + "image/png;base64,"
       "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk"
       "+A8AAQUBAScY42YAAAAASUVORK5CYII=")


class SessionWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def make_window(self) -> tuple[MainWindow, ConversationStore]:
        store = ConversationStore()
        self.store = store
        window = MainWindow(store)
        window.resize(980, 700)
        window.show()
        self.app.processEvents()
        return window, store

    def add_turn(self, conversation, question: str, answer: str) -> None:
        conversation.session.begin_turn(question)
        conversation.session.complete_turn(answer)
        self.store.record_question(conversation, question)

    def test_new_switch_delete_clear(self) -> None:
        window, store = self.make_window()
        first = store.active
        self.add_turn(first, "第一问", "第一答")
        window.start_new_conversation()
        self.app.processEvents()
        second = store.active
        self.assertNotEqual(first.id, second.id)
        self.assertEqual(len(store.conversations), 2)
        self.assertEqual(window.sidebar.list.count(), 2)

        self.add_turn(second, "第二问", "第二答")
        window.select_conversation(first.id)
        self.app.processEvents()
        self.assertEqual(store.active.id, first.id)
        self.assertEqual(len(window.message_list._bubbles), 2)
        self.assertEqual(window.title_bar.title_label.text(), "第一问")

        window._delete_conversation_now(first.id)
        self.app.processEvents()
        self.assertEqual(len(store.conversations), 1)
        self.assertEqual(store.active.id, second.id)

        window._clear_conversations_now()
        self.app.processEvents()
        self.assertEqual(len(store.conversations), 1)
        self.assertTrue(store.active.is_empty)
        self.assertEqual(window.sidebar.list.count(), 1)
        window.hide()
        window.deleteLater()

    def test_in_flight_switch_waits_for_confirmation(self) -> None:
        window, store = self.make_window()
        first = store.active
        self.add_turn(first, "第一问", "第一答")
        second = store.create("quiz")
        self.add_turn(second, "第二问", "第二答")
        store.set_active(first.id)
        window._apply_conversation(first.id)
        captured = {}
        window._confirm_stop_current = lambda action: True
        window.stop_request_then = lambda callback: captured.setdefault("callback", callback)
        with mock.patch.object(MainWindow, "is_busy",
                                new_callable=PropertyMock) as busy:
            busy.return_value = True
            window.select_conversation(second.id)
        self.assertEqual(store.active.id, first.id)
        self.assertIn("callback", captured)
        captured["callback"]()
        self.assertEqual(store.active.id, second.id)
        window.hide()
        window.deleteLater()

    def test_source_conversation_replaces_empty_and_labels_source(self) -> None:
        window, store = self.make_window()
        window._ensure_source_conversation("quick")
        self.assertEqual(len(store.conversations), 1)
        self.assertEqual(store.active.source, "quick")
        self.assertEqual(window.sidebar.list.item(0).data(Qt.ItemDataRole.UserRole + 11), "快速")
        self.add_turn(store.active, "快速问题", "快速回答")
        window._ensure_source_conversation("recognition")
        self.assertEqual(store.active.source, "recognition")
        self.assertEqual(len(store.conversations), 2)
        window.hide()
        window.deleteLater()

    def test_theme_switch_updates_stylesheet_and_palette(self) -> None:
        window, _store = self.make_window()
        light = window.styleSheet()
        window.set_theme_mode("dark")
        self.assertNotEqual(light, window.styleSheet())
        self.assertEqual(window._theme_mode, "dark")
        window.set_theme_mode("light")
        self.assertEqual(window._theme_mode, "light")
        window.hide()
        window.deleteLater()

    def test_compact_send_marks_quick_source(self) -> None:
        window, store = self.make_window()
        window.set_compact_mode(True)
        window._compact_bar.set_text("快速问题")
        started = []
        window._start_request = lambda **kwargs: started.append(True)
        window._handle_compact_send()
        self.assertEqual(window._pending_source, "quick")
        self.assertTrue(started)
        window.set_compact_mode(False)
        window.hide()
        window.deleteLater()

    def test_sidebar_collapses_below_breakpoint_and_opens_overlay(self) -> None:
        window, _store = self.make_window()
        window.resize(680, 700)
        self.app.processEvents()
        self.assertTrue(window.sidebar.isHidden())
        self.assertFalse(window.title_bar.menu_button.isHidden())
        window._open_sidebar_overlay()
        self.assertTrue(window._overlay.isVisible())
        window.resize(980, 700)
        self.app.processEvents()
        self.assertFalse(window.sidebar.isHidden())
        self.assertFalse(window._overlay.isVisible())
        window.hide()
        window.deleteLater()

    def test_assistant_bubble_has_one_outer_border(self) -> None:
        ThemeManager(self.app, "light").apply()
        bubble = MessageBubble("assistant", "")
        bubble.resize(300, 140)
        bubble.show()
        self.app.processEvents()
        image = bubble.grab().toImage()
        border = QColor(TOKENS["light"]["border"])
        # Outer top border is present.
        self.assertTrue(any(_near(image.pixelColor(x, 0), border)
                            for x in range(40, 120)))
        # The Markdown view must not draw a second border around itself.
        for y in range(7, 16):
            for x in range(9, 22):
                color = image.pixelColor(x, y)
                self.assertFalse(_near(color, border, 30),
                                 f"inner bubble border at {(x, y)}: {color.name()}")
        bubble.hide()

    def test_source_and_pet_status_are_visible(self) -> None:
        window, store = self.make_window()
        self.add_turn(store.active, "搜题问题", "搜题回答")
        window.set_pet_status("已连接")
        self.assertIn("已连接", window.sidebar.status.pet.text())
        self.assertEqual(window.sidebar.list.item(0).data(Qt.ItemDataRole.UserRole + 11), "搜题")
        window.hide()
        window.deleteLater()

    def test_message_bubbles_and_markdown(self) -> None:
        window, store = self.make_window()
        conversation = store.active
        conversation.session.begin_turn("带图问题", image_data_url=PNG)
        conversation.session.complete_turn(
            "思路：先看判别式。\n\n```python\nprint(1)\n```\n\n答案：x=1。")
        window.message_list.load(conversation)
        self.app.processEvents()
        self.assertEqual(len(window.message_list._bubbles), 2)
        user = window.message_list._bubbles[0]
        self.assertIsNotNone(user.image_label)
        assistant = window.message_list._bubbles[1]
        self.assertIsNotNone(assistant.view)
        self.assertEqual(len(assistant.view._code_blocks), 1)
        self.assertIn("思路", assistant._text)
        window.hide()
        window.deleteLater()

    def test_error_bubble_and_streaming(self) -> None:
        window, _store = self.make_window()
        window.message_list.add_user("问题")
        bubble = window.message_list.begin_response()
        window.message_list.append_chunk("部分")
        self.assertEqual(window.message_list.markdown_text, "部分")
        window.message_list.end_response(True)
        window.message_list.show_error("尚未配置 API Key")
        self.assertEqual(window.message_list._bubbles[-1].role, "error")
        self.assertIn("尚未配置", window.message_list._bubbles[-1]._text)
        window.hide()
        window.deleteLater()

    def test_bubbles_max_width_is_75_percent(self) -> None:
        window, store = self.make_window()
        self.add_turn(store.active, "问题", "回答")
        window.message_list.load(store.active)
        self.app.processEvents()
        bubble = window.message_list._bubbles[-1]
        self.assertLessEqual(bubble.bubble.maximumWidth(),
                             int(window.message_list.viewport().width() * 0.76))
        window.hide()
        window.deleteLater()

    def test_tab_order_sidebar_topbar_messages_input(self) -> None:
        window, _store = self.make_window()
        order = window.sidebar.new_button
        expected = [
            window.sidebar.list,
            window.sidebar.clear_button,
            window.sidebar.persona_row,
            window.sidebar.settings_row,
            window.title_bar.settings_button,
        ]
        for target in expected:
            order = order.nextInFocusChain()
            while order is not None and (
                order.focusPolicy() == Qt.FocusPolicy.NoFocus
                or not order.isVisibleTo(window)
            ):
                order = order.nextInFocusChain()
            self.assertEqual(order, target)
        window.hide()
        window.deleteLater()

    def test_assistant_view_full_answer_emits_conversation_id(self) -> None:
        from ai_quiz_overlay.assistant_controller import AssistantController

        store = ConversationStore()
        assistant = AssistantController(session_store=store)
        assistant._ensure_conversation()
        emitted: list[int] = []
        assistant.show_full_answer_requested.connect(emitted.append)
        assistant.bubble.view_button.click()
        self.assertEqual(emitted, [assistant._conversation.id])
        assistant.ball.close()
        assistant.input_bar.close()
        assistant.bubble.close()

    def test_assistant_conversation_is_registered(self) -> None:
        from ai_quiz_overlay.assistant_controller import AssistantController

        store = ConversationStore()
        assistant = AssistantController(session_store=store)
        assistant._ensure_conversation()
        sources = [item.source for item in store.conversations]
        self.assertIn("assistant", sources)
        assistant.ball.close()
        assistant.input_bar.close()
        assistant.bubble.close()


class ComposerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_enter_sends_and_shift_enter_newlines(self) -> None:
        bar = ChatInputBar()
        bar.show()
        sent: list[int] = []
        bar.send_requested.connect(lambda: sent.append(1))
        bar.input.setFocus()
        QTest.keyClicks(bar.input, "hello")
        QTest.keyClick(bar.input, Qt.Key.Key_Return)
        self.assertEqual(len(sent), 1)
        QTest.keyClicks(bar.input, "a")
        QTest.keyClick(bar.input, Qt.Key.Key_Return, Qt.KeyboardModifier.ShiftModifier)
        self.assertIn("\n", bar.input.toPlainText())
        bar.hide()

    def test_auto_grow_caps_at_six_lines(self) -> None:
        bar = ChatInputBar()
        bar.show()
        one = bar.input.height()
        bar.set_text("\n".join("line" for _ in range(20)))
        self.app.processEvents()
        self.assertGreater(bar.input.height(), one)
        self.assertLessEqual(bar.input.height(), 6 * bar.input.fontMetrics().lineSpacing() + 18)
        bar.hide()

    def test_busy_button_becomes_stop(self) -> None:
        bar = ChatInputBar()
        bar.show()
        stops: list[int] = []
        bar.stop_requested.connect(lambda: stops.append(1))
        bar.set_text("问题")
        bar.set_busy(True)
        bar.send_button.click()
        self.assertEqual(len(stops), 1)
        bar.hide()

    def test_microphone_follows_voice_availability(self) -> None:
        bar = ChatInputBar()
        self.assertFalse(bar.mic_button.isEnabled())
        bar.set_voice_available(True)
        self.assertTrue(bar.mic_button.isEnabled())
        bar.hide()


if __name__ == "__main__":
    unittest.main()
