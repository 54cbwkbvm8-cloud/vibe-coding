"""Persistent C# pet-bridge listener: bubble events, theme resend, reconnect."""

from __future__ import annotations

import threading
import time
from typing import Callable

from PySide6.QtCore import QObject, Signal

from .client import PetBridgeClient
from .protocol import ProtocolError


class PetBridgeListener(QObject):
    """Runs the blocking pipe read in one daemon thread.

    ``bubble_event`` carries only the action name (copy/close/show).  File
    contents, bubble text and paths are never logged or emitted.
    """

    bubble_event = Signal(str)
    status_changed = Signal(bool)
    connection_error = Signal(str)

    def __init__(
        self,
        parent=None,
        client_factory: Callable[[], PetBridgeClient] | None = None,
        retry_s: float = 2.0,
    ) -> None:
        super().__init__(parent)
        self._factory = client_factory or PetBridgeClient
        self._retry_s = max(0.2, float(retry_s))
        self._stop = threading.Event()
        self._io_lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._client: PetBridgeClient | None = None
        self._last_blocks: list[dict] = []
        self._last_theme = "light"
        self._connected = False

    @property
    def connected(self) -> bool:
        return self._connected

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._run, name="pet-bridge-listener", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        with self._io_lock:
            client = self._client
            self._client = None
        if client is not None:
            try:
                client.close()
            except Exception:
                pass
        thread = self._thread
        self._thread = None
        if thread is not None:
            thread.join(timeout=1.0)
        self._set_connected(False)

    def show_bubble(self, blocks: list[dict], theme: str = "light") -> bool:
        self._last_blocks = list(blocks)
        self._last_theme = theme
        client = self._client
        if client is None or not self._connected:
            return False
        with self._io_lock:
            try:
                client.show_bubble(self._last_blocks, theme)
                return True
            except Exception:
                return False

    def resend_theme(self, theme: str) -> bool:
        self._last_theme = theme
        if not self._last_blocks:
            return False
        return self.show_bubble(self._last_blocks, theme)

    def _set_connected(self, value: bool) -> None:
        if value == self._connected:
            return
        self._connected = value
        self.status_changed.emit(value)

    def _run(self) -> None:
        while not self._stop.is_set():
            client = None
            try:
                client = self._factory()
                client.connect(timeout_ms=600)
                client.handshake(timeout_ms=2000)
                with self._io_lock:
                    self._client = client
                self._set_connected(True)
                self._read_loop(client)
            except Exception as exc:
                self._set_connected(False)
                self.connection_error.emit(type(exc).__name__)
            finally:
                with self._io_lock:
                    if self._client is client:
                        self._client = None
                if client is not None:
                    try:
                        client.close()
                    except Exception:
                        pass
            if not self._stop.is_set():
                self._stop.wait(self._retry_s)

    def _read_loop(self, client: PetBridgeClient) -> None:
        while not self._stop.is_set():
            with self._io_lock:
                message = client.receive(timeout_ms=180)
            if message.get("kind") != "evt":
                continue
            if message.get("name") != "bubble.event":
                continue
            payload = message.get("payload")
            action = payload.get("action") if isinstance(payload, dict) else ""
            if action in ("copy", "close", "show"):
                self.bubble_event.emit(action)
            # Unknown actions are ignored rather than surfaced as text.