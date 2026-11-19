"""A fake pet server used by the Python client tests (Windows only)."""

from __future__ import annotations

import sys
import threading
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from ai_quiz_overlay.services.pet_bridge.pipe import PipeServer  # noqa: E402
from ai_quiz_overlay.services.pet_bridge.protocol import (  # noqa: E402
    decode_message,
    encode_frame,
    encode_message,
)


class FakePet:
    def __init__(self, path: str, reply=None) -> None:
        self.path = path
        self.reply = reply
        self.server = PipeServer(path)
        self.handle = None
        self.received: list[bytes] = []
        self.raw_reply: bytes | None = None
        self.error: Exception | None = None
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def start(self) -> "FakePet":
        self._thread.start()
        return self

    def _run(self) -> None:
        try:
            self.handle = self.server.accept()
            while not self._stop.is_set():
                header = self.handle.read_exact(4, 5000)
                length = int.from_bytes(header, "big")
                body = self.handle.read_exact(length, 5000)
                self.received.append(body)
                message = decode_message(body)
                if self.raw_reply is not None:
                    self.send_raw(self.raw_reply)
                    continue
                response = self.reply(message) if self.reply else self._default(message)
                if response is not None:
                    self.send(response)
        except Exception as exc:  # noqa: BLE001 - recorded for assertions
            self.error = exc

    @staticmethod
    def _default(message: dict) -> dict:
        if message.get("kind") != "cmd":
            return None
        name = message.get("name")
        if name == "hello":
            return {
                "v": 1,
                "id": message["id"],
                "kind": "ack",
                "name": "hello",
                "ok": True,
                "payload": {"protocol": 1},
            }
        if name in ("bubble.show", "bubble.append", "bubble.hide",
                    "capture.hide", "capture.restore"):
            return {
                "v": 1, "id": message["id"], "kind": "ack", "name": name,
                "ok": True, "payload": {},
            }
        if name == "ping":
            return {
                "v": 1,
                "id": message["id"],
                "kind": "ack",
                "name": "ping",
                "ok": True,
                "payload": {},
            }
        return {
            "v": 1,
            "id": message["id"],
            "kind": "err",
            "name": "error",
            "code": "unknown_command",
            "payload": {},
        }

    def send(self, message: dict) -> None:
        self.send_raw(encode_frame(encode_message(message)))

    def send_raw(self, data: bytes) -> None:
        if self.handle is not None:
            self.handle.write(data)

    def stop(self) -> None:
        self._stop.set()
        if self.handle is not None:
            self.handle.close()
        self.server.close()
        self._thread.join(timeout=3)