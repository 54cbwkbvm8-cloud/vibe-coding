"""Desktop quick input shares the store without sharing assistant turns."""

import os
from pathlib import Path
import sys
import time
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QApplication

from ai_quiz_overlay.assistant_controller import AssistantController
from ai_quiz_overlay.config import AppConfig
from ai_quiz_overlay.services.conversation_store import ConversationStore
from ai_quiz_overlay.services.pet_bridge.reply_stream import PetReplyStream
from ai_quiz_overlay.ui.design.motion import MotionService
from ai_quiz_overlay.ui.design.theme import TOKENS
from ai_quiz_overlay.ui.design.theme_manager import ThemeManager


class SyntheticProvider:
    def __init__(self):
        self.requests = []

    def open_stream(self, request):
        self.requests.append(request.messages)
        return self

    def __iter__(self):
        yield '第一段'
        yield '第二段'

    def close(self):
        pass


class AssistantQuickTests(unittest.TestCase):
    def test_assistant_input_uses_flat_theme_surface(self):
        app = QApplication.instance() or QApplication([])
        assistant = AssistantController()
        previous_stylesheet = app.styleSheet()
        previous_palette = app.palette()
        bar = assistant.input_bar
        bar.resize(520, 72)
        try:
            for mode in ('light', 'dark'):
                ThemeManager(app, mode).apply()
                frame = bar.grab().toImage()
                self.assertEqual(frame.pixelColor(4, frame.height() // 2),
                                 QColor(TOKENS[mode]['surface']))
                self.assertEqual(frame.pixelColor(0, 0).alpha(), 0)
                field = bar.input.grab().toImage()
                self.assertEqual(field.pixelColor(field.width() - 18, field.height() // 2),
                                 QColor(TOKENS[mode]['field']))
        finally:
            app.setStyleSheet(previous_stylesheet)
            app.setPalette(previous_palette)
            assistant.shutdown()

    def test_pet_stream_caps_display_and_flushes_before_end(self):
        app = QApplication.instance() or QApplication([])
        bridge = Mock()
        bridge.update_stream.return_value = True
        reply = PetReplyStream(bridge)
        reply.begin(7, 'dark', animate=False)
        reply.append(8, '来自另一个会话')
        reply.append(7, 'a' * 15_999)
        reply.append(7, '甲乙')
        self.assertTrue(reply.finish(7, 'completed'))
        calls = [call.args for call in bridge.update_stream.call_args_list]
        self.assertEqual(calls[0], ('begin', {'theme': 'dark', 'animate': False}, 7))
        self.assertEqual(calls[-1], ('end', {'outcome': 'completed'}))
        chunks = [payload['text'] for phase, payload in calls[1:-1] if phase == 'delta']
        self.assertTrue(all(len(chunk) <= 4000 for chunk in chunks))
        self.assertEqual(''.join(chunks), 'a' * 15_999 + '甲\n…（点击查看完整回答）')
        self.assertIsNone(reply.conversation_id)
        self.assertFalse(reply._timer.isActive())
        app.processEvents()

    def test_enter_escape_and_independent_in_memory_quick_history(self):
        app = QApplication.instance() or QApplication([])
        motion = MotionService.instance()
        previous = motion._mode
        motion.set_mode('off')
        store = ConversationStore()
        assistant = AssistantController(session_store=store)
        assistant.configure(AppConfig(), 'synthetic-local')
        anchor = QRect(180, 190, 48, 48)
        replies = QSignalSpy(assistant.reply_completed)
        provider = SyntheticProvider()
        try:
            assistant.show_quick_input(anchor)
            self.assertTrue(assistant.input_bar.isVisible())
            QTest.keyClick(assistant.input_bar.input, Qt.Key.Key_Escape)
            self.assertFalse(assistant.input_bar.isVisible())
            with patch('ai_quiz_overlay.assistant_controller.create_chat_provider', return_value=provider):
                for count, question in enumerate(('快问一', '继续快问'), 1):
                    assistant.show_quick_input(anchor)
                    assistant.input_bar.input.setText(question)
                    QTest.keyClick(assistant.input_bar.input, Qt.Key.Key_Return)
                    deadline = time.monotonic() + 4
                    while replies.count() < count and time.monotonic() < deadline:
                        QTest.qWait(20)
                    self.assertEqual(replies.count(), count)
            quick = [item for item in store.conversations if item.source == 'quick']
            self.assertEqual(len(quick), 1)
            self.assertEqual(quick[0].turn_count, 2)
            self.assertEqual(replies.at(1), [quick[0].id, '第一段第二段'])
            self.assertEqual(store.active.source, 'quiz')
            self.assertEqual([entry['role'] for entry in provider.requests[1]],
                             ['system', 'user', 'assistant', 'user'])
            self.assertFalse(assistant.ball.isVisible())
        finally:
            assistant.shutdown()
            motion.set_mode(previous)
            app.processEvents()
