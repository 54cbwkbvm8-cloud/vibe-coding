"""One verified pipe connection for desktop pet events and commands."""

from __future__ import annotations

from concurrent.futures import Future, TimeoutError as CommandTimeout
from functools import partial
import os
from pathlib import Path
from queue import Empty, Queue
import sys
import threading
import time
from typing import Callable

from PySide6.QtCore import QObject, Signal

from .client import BridgeIdentityError, PetBridgeClient
from .protocol import ProtocolError


def installed_pet_exe(*, allow_override: bool = True) -> str:
    override = os.environ.get("NAIWA_PET_EXE") if allow_override else None
    if override:
        return override
    if getattr(sys, "frozen", False):
        root = Path(sys.executable).resolve().parent
    else:
        root = Path(__file__).resolve().parents[5]
    return str(root / "pet-src" / "奶蛙桌宠.exe")


class PetBridgeListener(QObject):
    bubble_event = Signal(str)
    bubble_displayed = Signal(int)
    pet_clicked = Signal(int, int)
    pet_menu = Signal(str)
    status_changed = Signal(bool)
    connection_error = Signal(str)

    def __init__(
        self,
        parent=None,
        client_factory: Callable[[], PetBridgeClient] | None = None,
        retry_s: float = 2.0,
        owned_identity: Callable[[], tuple[int, str] | None] | None = None,
    ) -> None:
        super().__init__(parent)
        self._factory = client_factory or partial(
            PetBridgeClient, expected_exe=installed_pet_exe(),
        )
        self._retry_s = max(0.2, float(retry_s))
        self._owned_identity = owned_identity
        self._stop = threading.Event()
        self._state_lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._pending: Queue = Queue()
        self._connected = False
        self._streaming_supported = False
        self._theme = "light"
        self._trusted = False

    @property
    def connected(self) -> bool:
        return self._connected

    @property
    def streaming_supported(self) -> bool:
        return self._connected and self._streaming_supported

    @property
    def trusted(self) -> bool:
        return self._connected and self._trusted

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._run, name="pet-bridge-listener", daemon=True,
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.5)

    def _enqueue(self, name: str, payload: dict, timeout_ms: int) -> Future | None:
        with self._state_lock:
            if not self._connected or self._stop.is_set():
                return None
            response = Future()
            self._pending.put((name, payload, timeout_ms, response))
            return response

    def call(self, name: str, payload: dict, timeout_ms: int = 800) -> dict:
        response = self._enqueue(name, payload, timeout_ms)
        if response is None:
            raise ConnectionError("pet bridge disconnected")
        try:
            return response.result(timeout=(timeout_ms + 100) / 1000)
        except CommandTimeout:
            response.cancel()
            raise

    def submit(self, name: str, payload: dict, timeout_ms: int = 800) -> Future | None:
        return self._enqueue(name, payload, timeout_ms)

    def show_bubble(self, blocks: list[dict], theme: str = "light",
                    conversation_id: int | None = None) -> bool:
        payload = {"blocks": list(blocks), "theme": theme}
        response = self._enqueue("bubble.show", payload, 800)
        if response is None:
            return False
        if conversation_id is not None:
            response.add_done_callback(
                lambda result: self._bubble_acked(result, conversation_id)
            )
        return True

    def _bubble_acked(self, response: Future, conversation_id: int) -> None:
        if not response.cancelled() and response.exception() is None:
            self.bubble_displayed.emit(conversation_id)

    def update_stream(self, phase: str, payload: dict,
                      conversation_id: int | None = None) -> bool:
        if not self.streaming_supported:
            return False
        response = self._enqueue("bubble.stream", {**payload, "phase": phase}, 800)
        if response is None:
            return False
        if conversation_id is not None:
            response.add_done_callback(partial(self._bubble_acked, conversation_id=conversation_id))
        return True

    def set_ai_state(self, state: str) -> None:
        self._enqueue("state.set", {"state": state}, 600)

    def resend_theme(self, theme: str) -> bool:
        self._theme = theme
        return self._enqueue("bubble.theme", {"theme": theme}, 800) is not None

    def _set_connected(self, value: bool) -> None:
        with self._state_lock:
            if value == self._connected:
                return
            self._connected = value
            if not value:
                self._trusted = False
                self._streaming_supported = False
                while not self._pending.empty():
                    _, _, _, response = self._pending.get_nowait()
                    if response.set_running_or_notify_cancel():
                        response.set_exception(ConnectionError("pet bridge disconnected"))
        self.status_changed.emit(value)

    def _run(self) -> None:
        while not self._stop.is_set():
            client = None
            try:
                owned = self._owned_identity() if self._owned_identity is not None else None
                client = PetBridgeClient(expected_pid=owned[0]) if owned is not None else self._factory()
                client.event_handler = self._handle_event
                client.connect(timeout_ms=600)
                hello = client.handshake(timeout_ms=1200, token=owned[1] if owned is not None else None)
                capabilities = hello.get("payload", {})
                self._streaming_supported = capabilities.get("bubble_stream") is True
                self._trusted = owned is not None and capabilities.get("trusted") is True
                client.call("event.subscribe", {"events": ["bubble.event", "pet.clicked", "pet.menu"]},
                            timeout_ms=600)
                self._set_connected(True)
                self.resend_theme(self._theme)
                self._read_loop(client)
            except (OSError, ProtocolError, BridgeIdentityError) as exc:
                self.connection_error.emit(type(exc).__name__)
            finally:
                self._set_connected(False)
                if client is not None:
                    client.close()
            self._stop.wait(self._retry_s)

    def _read_loop(self, client: PetBridgeClient) -> None:
        heartbeat_at = time.monotonic() + 5.0
        while not self._stop.is_set():
            try:
                name, payload, timeout_ms, response = self._pending.get(timeout=0.05)
            except Empty:
                pass
            else:
                if response.set_running_or_notify_cancel():
                    try:
                        response.set_result(client.call(name, payload, timeout_ms=timeout_ms))
                    except ProtocolError as exc:
                        response.set_exception(exc)
                    except OSError as exc:
                        response.set_exception(exc)
                        raise
            if time.monotonic() >= heartbeat_at:
                client.call("ping", {}, timeout_ms=600)
                heartbeat_at = time.monotonic() + 5.0
            message = client.receive_if_ready(timeout_ms=800)
            if message is not None:
                self._handle_event(message)

    def _handle_event(self, message: dict) -> None:
        if message.get("kind") != "evt":
            return
        payload = message.get("payload")
        if not isinstance(payload, dict):
            return
        name = message.get("name")
        if name == "bubble.event":
            action = payload.get("action")
            if action in ("copy", "close", "show", "stop"):
                self.bubble_event.emit(action)
        elif name == "pet.clicked":
            x, y = payload.get("x"), payload.get("y")
            if all(type(value) is int and -(2**31) <= value < 2**31 for value in (x, y)):
                self.pet_clicked.emit(x, y)
        elif name == "pet.menu":
            item = payload.get("item")
            if item in (
                "chat", "settings", "screenshot", "screen_recognition",
                "copy_answer", "show_answer", "about", "exit", "tray",
            ):
                self.pet_menu.emit(item)
