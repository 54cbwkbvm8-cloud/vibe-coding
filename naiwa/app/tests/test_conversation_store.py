"""In-memory conversation store: create, switch, delete, clear, titles."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from ai_quiz_overlay.services.chat_session import (  # noqa: E402
    ASSISTANT_SYSTEM_PROMPT,
    SYSTEM_PROMPT,
)
from ai_quiz_overlay.services.conversation_store import (  # noqa: E402
    ConversationStore,
    make_title,
)


class Clock:
    def __init__(self) -> None:
        self.value = 0.0

    def __call__(self) -> float:
        self.value += 1.0
        return self.value


class ConversationStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.clock = Clock()
        self.store = ConversationStore(self.clock)

    def test_default_conversation_is_empty_quiz(self) -> None:
        active = self.store.active
        self.assertEqual(active.source, "quiz")
        self.assertTrue(active.is_empty)
        self.assertEqual(active.source_label, "搜题")
        self.assertTrue(active.session.begin_turn("问题")[0]["content"] == SYSTEM_PROMPT)

    def test_new_conversation_and_source_prompt(self) -> None:
        first = self.store.active
        second = self.store.create("assistant")
        self.assertNotEqual(first.id, second.id)
        self.assertEqual(self.store.active.id, second.id)
        self.assertEqual(second.session.begin_turn("你好")[0]["content"],
                         ASSISTANT_SYSTEM_PROMPT)
        self.assertEqual(second.source_label, "助手")

    def test_new_conversation_reuses_empty_active(self) -> None:
        first = self.store.active
        again = self.store.new_conversation("quiz")
        self.assertEqual(first.id, again.id)
        other = self.store.new_conversation("assistant")
        self.assertNotEqual(first.id, other.id)

    def test_switch_preserves_context(self) -> None:
        first = self.store.active
        first.session.begin_turn("第一问")
        first.session.complete_turn("第一答")
        second = self.store.create("quiz")
        second.session.begin_turn("第二问")
        second.session.complete_turn("第二答")
        self.assertTrue(self.store.set_active(first.id))
        self.assertEqual(self.store.active.id, first.id)
        self.assertEqual(self.store.active.turn_count, 1)
        messages = self.store.active.session.begin_turn("继续")
        self.assertEqual(messages[1]["content"], "第一问")
        self.assertEqual(messages[2]["content"], "第一答")

    def test_delete_active_selects_remaining_or_creates(self) -> None:
        first = self.store.active
        second = self.store.create("quiz")
        self.assertTrue(self.store.delete(second.id))
        self.assertEqual(self.store.active.id, first.id)
        self.assertTrue(self.store.delete(first.id))
        self.assertEqual(len(self.store.conversations), 1)
        self.assertTrue(self.store.active.is_empty)

    def test_clear_removes_all_and_creates_one_empty(self) -> None:
        self.store.create("assistant")
        self.store.clear()
        self.assertEqual(len(self.store.conversations), 1)
        self.assertTrue(self.store.active.is_empty)
        self.assertEqual(self.store.active.source, "quiz")

    def test_title_from_question_and_truncation(self) -> None:
        conversation = self.store.active
        self.store.record_question(conversation, "  第一行\n第二行  ")
        self.assertEqual(conversation.title, "第一行 第二行")
        long = "这是一个非常非常长的问题" * 4
        long_conversation = self.store.create("quiz")
        self.store.record_question(long_conversation, long)
        self.assertTrue(long_conversation.title.endswith("…"))
        self.assertLessEqual(len(long_conversation.title), 25)
        self.assertEqual(make_title("", True), "截图提问")

    def test_transcript_splits_image_content(self) -> None:
        conversation = self.store.active
        conversation.session.begin_turn("看图", image_data_url="[image omitted]")
        rows = conversation.transcript()
        self.assertEqual(rows[0]["role"], "user")
        self.assertEqual(rows[0]["text"], "看图")
        self.assertEqual(rows[0]["image"], "[image omitted]")

    def test_listener_fires_on_create_switch_delete_clear(self) -> None:
        calls: list[int] = []
        self.store.add_listener(lambda: calls.append(1))
        first = self.store.active
        second = self.store.create("assistant")
        self.store.set_active(first.id)
        self.store.delete(second.id)
        self.store.clear()
        self.assertGreaterEqual(len(calls), 4)


if __name__ == "__main__":
    unittest.main()
