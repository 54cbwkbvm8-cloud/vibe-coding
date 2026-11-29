"""Limit the size and frequency of text delivery to the pet bubble."""
from __future__ import annotations

from PySide6.QtCore import QObject, QTimer, Slot

from .listener import PetBridgeListener

_DISPLAY_LIMIT = 16_000
_CHUNK_LIMIT = 4_000
_TRUNCATED = "\n…（点击查看完整回答）"


class PetReplyStream(QObject):
    def __init__(self, bridge: PetBridgeListener, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._bridge = bridge
        self.conversation_id: int | None = None
        self._pending = ""
        self._displayed = 0
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(100)
        self._timer.timeout.connect(self._flush)

    def begin(self, conversation_id: int, theme: str, *, animate: bool) -> None:
        self.reset()
        if self._bridge.update_stream("begin", {"theme": theme, "animate": animate}, conversation_id):
            self.conversation_id = conversation_id

    @Slot(int, str)
    def append(self, conversation_id: int, text: str) -> None:
        if self.conversation_id != conversation_id or self._displayed > _DISPLAY_LIMIT:
            return
        remaining = max(0, _DISPLAY_LIMIT - self._displayed)
        self._pending += text[:remaining]
        self._displayed += len(text)
        if self._displayed > _DISPLAY_LIMIT:
            self._pending += _TRUNCATED
        if self._pending and not self._timer.isActive():
            self._timer.start()

    def finish(self, conversation_id: int, outcome: str) -> bool:
        if self.conversation_id != conversation_id:
            return False
        self._flush()
        active = self.conversation_id is not None
        self.reset()
        return active and self._bridge.update_stream("end", {"outcome": outcome})

    def reset(self) -> None:
        self._timer.stop()
        self.conversation_id = None
        self._pending = ""
        self._displayed = 0

    def _flush(self) -> None:
        text, self._pending = self._pending, ""
        for start in range(0, len(text), _CHUNK_LIMIT):
            if not self._bridge.update_stream("delta", {"text": text[start:start + _CHUNK_LIMIT]}):
                self.reset()
                break
