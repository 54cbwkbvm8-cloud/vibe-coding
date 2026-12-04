"""In-memory multi-conversation store (never persisted)."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Callable

from .chat_session import ASSISTANT_SYSTEM_PROMPT, ChatSession, SYSTEM_PROMPT

SOURCE_LABELS = {
    "quiz": "搜题",
    "assistant": "助手",
    "quick": "快速",
    "recognition": "识别",
}

SOURCE_PROMPTS = {
    "quiz": SYSTEM_PROMPT,
    "assistant": ASSISTANT_SYSTEM_PROMPT,
    "quick": ASSISTANT_SYSTEM_PROMPT,
    "recognition": SYSTEM_PROMPT,
}

TITLE_LIMIT = 24
DEFAULT_TITLE = "新对话"


def make_title(question: str, has_image: bool = False) -> str:
    text = " ".join(question.strip().splitlines())
    if not text and has_image:
        return "截图提问"
    if not text:
        return DEFAULT_TITLE
    if len(text) > TITLE_LIMIT:
        return text[:TITLE_LIMIT].rstrip() + "…"
    return text


def _content_parts(content: object) -> tuple[str, str | None]:
    if isinstance(content, str):
        return content, None
    if isinstance(content, list):
        text = ""
        image = None
        for part in content:
            if not isinstance(part, dict):
                continue
            if part.get("type") == "text":
                text = str(part.get("text", ""))
            elif part.get("type") == "image_url":
                image = str(part.get("image_url", {}).get("url", "")) or None
        return text, image
    return str(content), None


@dataclass
class Conversation:
    id: int
    source: str
    session: ChatSession
    title: str = DEFAULT_TITLE
    created_at: float = 0.0
    updated_at: float = 0.0

    @property
    def source_label(self) -> str:
        return SOURCE_LABELS.get(self.source, self.source)

    @property
    def turn_count(self) -> int:
        return self.session.turn_count

    @property
    def is_empty(self) -> bool:
        return not self.session.messages

    def transcript(self) -> list[dict[str, object]]:
        rows: list[dict[str, object]] = []
        display = self.session.display_messages
        if display:
            for message in display:
                rows.append({
                    "role": str(message.get("role", "assistant")),
                    "text": str(message.get("content", "")),
                    "image": message.get("image"),
                })
            return rows
        for message in self.session.messages:
            text, image = _content_parts(message.get("content"))
            rows.append({
                "role": str(message.get("role", "assistant")),
                "text": text,
                "image": image,
            })
        return rows

    def has_image(self) -> bool:
        return any(row["image"] for row in self.transcript())


class ConversationStore:
    """Ordered, in-memory conversations with one active conversation."""

    def __init__(self, clock: Callable[[], float] | None = None,
                 default_source: str = "quiz") -> None:
        if default_source not in SOURCE_LABELS:
            raise ValueError(f"unknown source: {default_source}")
        self._clock = clock or time.monotonic
        self._next_id = 1
        self._items: list[Conversation] = []
        self._active_id: int | None = None
        self._listeners: list[Callable[[], None]] = []
        self.create(default_source, activate=True, notify=False)

    def add_listener(self, callback: Callable[[], None]) -> None:
        if callback not in self._listeners:
            self._listeners.append(callback)

    def remove_listener(self, callback: Callable[[], None]) -> None:
        if callback in self._listeners:
            self._listeners.remove(callback)

    def _notify(self) -> None:
        for callback in list(self._listeners):
            callback()

    @property
    def conversations(self) -> list[Conversation]:
        return sorted(self._items, key=lambda item: (item.updated_at, item.id),
                      reverse=True)

    @property
    def active(self) -> Conversation:
        for item in self._items:
            if item.id == self._active_id:
                return item
        if not self._items:
            return self.create("quiz", notify=False)
        self._active_id = self._items[-1].id
        return self._items[-1]

    def get(self, conversation_id: int | None) -> Conversation | None:
        for item in self._items:
            if item.id == conversation_id:
                return item
        return None

    def create(self, source: str = "quiz", title: str = DEFAULT_TITLE,
               activate: bool = True, notify: bool = True,
               session: ChatSession | None = None) -> Conversation:
        if source not in SOURCE_LABELS:
            raise ValueError(f"unknown source: {source}")
        now = self._clock()
        conversation = Conversation(
            id=self._next_id,
            source=source,
            session=session or ChatSession(SOURCE_PROMPTS[source]),
            title=title,
            created_at=now,
            updated_at=now,
        )
        self._next_id += 1
        self._items.append(conversation)
        if activate:
            self._active_id = conversation.id
        if notify:
            self._notify()
        return conversation

    def set_active(self, conversation_id: int) -> bool:
        if self.get(conversation_id) is None:
            return False
        if self._active_id == conversation_id:
            return True
        self._active_id = conversation_id
        self._notify()
        return True

    def new_conversation(self, source: str = "quiz",
                         reuse_empty: bool = True) -> Conversation:
        active = self.active
        if reuse_empty and active.is_empty and active.source == source:
            self.set_active(active.id)
            return active
        return self.create(source)

    def delete(self, conversation_id: int) -> bool:
        conversation = self.get(conversation_id)
        if conversation is None:
            return False
        was_active = conversation.id == self._active_id
        self._items.remove(conversation)
        if was_active:
            remaining = self.conversations
            if remaining:
                self._active_id = remaining[0].id
            else:
                self._active_id = None
                self.create(conversation.source, notify=False)
        self._notify()
        return True

    def clear(self, source: str = "quiz") -> None:
        self._items.clear()
        self._active_id = None
        self.create(source, notify=False)
        self._notify()

    def record_question(self, conversation: Conversation,
                        question: str, has_image: bool = False) -> None:
        if conversation.title in (DEFAULT_TITLE, ""):
            conversation.title = make_title(question, has_image)
        conversation.updated_at = self._clock()
        self._notify()

    def touch(self, conversation: Conversation) -> None:
        conversation.updated_at = self._clock()
        self._notify()
