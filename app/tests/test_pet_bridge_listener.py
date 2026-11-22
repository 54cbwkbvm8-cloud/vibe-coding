"""C# bubble event listener: actions, theme resend, reconnect and stop."""

from __future__ import annotations

import queue
import sys
import time
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from PySide6.QtWidgets import QApplication  # noqa: E402

from ai_quiz_overlay.services.pet_bridge.listener import (  # noqa: E402
    PetBridgeListener,
)


class FakeClient:
    def __init__(self, messages=None) -> None:
        self.messages: queue.Queue = queue.Queue()
        for message in messages or []:
            self.messages.put(message)
        self.shown: list[tuple[list, str]] = []
        self.closed = False

    def connect(self, timeout_ms=0):
        return self

    def handshake(self, timeout_ms=0, token=None):
        return {"payload": {}}

    def receive(self, timeout_ms=100):
        try:
            return self.messages.get(timeout=max(0.01, timeout_ms / 1000))
        except queue.Empty:
            return {"kind": "ack"}

    def show_bubble(self, blocks, theme="light", timeout_ms=0):
        self.shown.append((list(blocks), theme))
        return {"kind": "ack"}

    def close(self):
        self.closed = True


class ListenerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def _wait(self, condition, timeout=2.0) -> bool:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            self.app.processEvents()
            if condition():
                return True
            time.sleep(0.01)
        return False

    def test_bubble_actions_are_dispatched_without_content(self) -> None:
        client = FakeClient([
            {"kind": "evt", "name": "bubble.event",
             "payload": {"action": "copy"}},
            {"kind": "evt", "name": "bubble.event",
             "payload": {"action": "show"}},
            {"kind": "evt", "name": "bubble.event",
             "payload": {"action": "close"}},
            {"kind": "evt", "name": "bubble.event",
             "payload": {"action": "text-that-must-not-escape"}},
        ])
        listener = PetBridgeListener(client_factory=lambda: client)
        actions: list[str] = []
        listener.bubble_event.connect(actions.append)
        listener.start()
        try:
            self.assertTrue(self._wait(lambda: len(actions) >= 3))
            self.assertEqual(actions, ["copy", "show", "close"])
        finally:
            listener.stop()
        self.assertFalse(listener.connected)

    def test_theme_resend_uses_last_blocks(self) -> None:
        client = FakeClient()
        listener = PetBridgeListener(client_factory=lambda: client)
        listener.start()
        try:
            self.assertTrue(self._wait(lambda: listener.connected))
            blocks = [{"type": "paragraph", "text": "answer"}]
            self.assertTrue(listener.show_bubble(blocks, "light"))
            self.assertTrue(listener.resend_theme("dark"))
            self.assertEqual(client.shown, [
                (blocks, "light"),
                (blocks, "dark"),
            ])
        finally:
            listener.stop()

    def test_reconnect_status(self) -> None:
        good = FakeClient()
        attempts = {"count": 0}

        def factory():
            attempts["count"] += 1
            if attempts["count"] == 1:
                raise OSError("no pipe")
            return good

        listener = PetBridgeListener(
            client_factory=factory, retry_s=0.2)
        states: list[bool] = []
        listener.status_changed.connect(states.append)
        listener.start()
        try:
            self.assertTrue(self._wait(
                lambda: listener.connected and bool(states)))
            self.assertTrue(any(states))
            self.assertEqual(states[-1], True)
        finally:
            listener.stop()
        self.assertTrue(good.closed)


if __name__ == "__main__":
    unittest.main()