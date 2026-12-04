"""C# bubble event listener: actions, theme resend, reconnect and stop."""

from __future__ import annotations

import logging
import os
import queue
import tempfile
import sys
import time
import unittest
from unittest.mock import patch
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
        self.calls = []

    def connect(self, timeout_ms=0):
        return self

    def handshake(self, timeout_ms=0, token=None):
        return {"payload": {}}

    def receive_if_ready(self, timeout_ms=100):
        return self.receive(timeout_ms) if not self.messages.empty() else None

    def call(self, name, payload=None, timeout_ms=0):
        self.calls.append((name, payload or {}))
        if name == "bubble.show":
            self.show_bubble(payload["blocks"], payload["theme"], timeout_ms)
        return {"kind": "ack", "payload": {}}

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

    def test_application_controller_constructs_and_binds_one_bridge(self) -> None:
        from ai_quiz_overlay.controller import ApplicationController
        from ai_quiz_overlay.logging_config import LOGGER_NAME

        logger = logging.getLogger(LOGGER_NAME)
        initial_handlers = set(logger.handlers)
        with tempfile.TemporaryDirectory() as directory, patch.dict(
            os.environ, {"APPDATA": directory, "LOCALAPPDATA": directory},
        ), patch("ai_quiz_overlay.controller.load_api_key", return_value=None):
            controller = ApplicationController(self.app)
            self.app.processEvents()
            try:
                service = controller.window.settings_panel._pet_service
                self.assertIs(service._bridge, controller.pet_bridge)
            finally:
                controller.cleanup()
                self.assertFalse(controller.pet_bridge._thread.is_alive())
                for handler in set(logger.handlers) - initial_handlers:
                    logger.removeHandler(handler)
                    handler.close()
                controller.window.deleteLater()
                controller.deleteLater()
                self.app.processEvents()

    def test_default_client_uses_installed_executable_for_identity(self) -> None:
        with patch("ai_quiz_overlay.services.pet_bridge.listener.PetBridgeClient") as client:
            listener = PetBridgeListener()
            listener._factory()
        self.assertTrue(client.call_args.kwargs["expected_exe"].endswith("奶蛙桌宠.exe"))

    def test_subscribes_before_reporting_connection(self) -> None:
        client = FakeClient()
        listener = PetBridgeListener(client_factory=lambda: client)
        listener.start()
        try:
            self.assertTrue(self._wait(lambda: listener.connected))
            self.assertEqual(client.calls[0], (
                "event.subscribe", {"events": ["bubble.event", "pet.clicked", "pet.menu"]},
            ))
        finally:
            listener.stop()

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

    def test_theme_update_never_resends_content_or_reopens_bubble(self) -> None:
        client = FakeClient()
        listener = PetBridgeListener(client_factory=lambda: client)
        listener.start()
        try:
            self.assertTrue(self._wait(lambda: listener.connected))
            blocks = [{"type": "paragraph", "text": "answer"}]
            self.assertTrue(listener.show_bubble(blocks, "light"))
            self.assertTrue(listener.resend_theme("dark"))
            self.assertTrue(self._wait(
                lambda: ("bubble.theme", {"theme": "dark"}) in client.calls,
            ))
            self.assertEqual(client.shown, [(blocks, "light")])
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
