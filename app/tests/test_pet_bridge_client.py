"""Client tests against a fake named-pipe pet (Windows only)."""

from __future__ import annotations

import os
import sys
import unittest
import uuid
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

WIN = sys.platform == "win32"

if WIN:
    from fake_pet import FakePet  # noqa: E402

    from ai_quiz_overlay.services.pet_bridge.client import (  # noqa: E402
        BridgeIdentityError,
        PetBridgeClient,
    )
    from ai_quiz_overlay.services.pet_bridge.protocol import (  # noqa: E402
        ProtocolError,
        encode_frame,
    )


def pipe_for_test() -> str:
    return "NaiwaGlory.PetBridge.v1.test." + uuid.uuid4().hex[:10]


@unittest.skipUnless(WIN, "named pipes require Windows")
class BridgeClientTests(unittest.TestCase):
    def setUp(self) -> None:
        self.fake = None

    def tearDown(self) -> None:
        if self.fake is not None:
            self.fake.stop()

    def start(self, **kwargs) -> str:
        path = pipe_for_test()
        self.fake = FakePet(path, **kwargs).start()
        return path

    def test_handshake_and_ping(self) -> None:
        path = self.start()
        client = PetBridgeClient(expected_pid=os.getpid(), path=path)
        client.connect()
        ack = client.handshake()
        self.assertEqual(ack["payload"]["protocol"], 1)
        pong = client.call("ping", {})
        self.assertEqual(pong["kind"], "ack")
        client.close()

    def test_pid_mismatch_sends_nothing(self) -> None:
        path = self.start()
        client = PetBridgeClient(expected_pid=os.getpid() + 1, path=path)
        with self.assertRaises(BridgeIdentityError):
            client.connect()
        self.assertEqual(self.fake.received, [])

    def test_expected_path_mismatch(self) -> None:
        path = self.start()
        client = PetBridgeClient(
            expected_exe=r"C:\definitely\not\the\pet.exe", path=path
        )
        with self.assertRaises(BridgeIdentityError):
            client.connect()
        self.assertEqual(self.fake.received, [])

    def test_malformed_response_is_a_protocol_error(self) -> None:
        self.fake = None
        path = pipe_for_test()
        self.fake = FakePet(path)
        self.fake.raw_reply = encode_frame(b'{"v":1,"id":1,')
        self.fake.start()
        client = PetBridgeClient(expected_pid=os.getpid(), path=path)
        client.connect()
        with self.assertRaises(ProtocolError):
            client.call("ping", {})
        client.close()

    def test_reconnect_after_server_restart(self) -> None:
        path = self.start()
        client = PetBridgeClient(expected_pid=os.getpid(), path=path)
        client.connect()
        client.handshake()
        client.close()
        self.fake.stop()
        self.fake = FakePet(path).start()
        again = PetBridgeClient(expected_pid=os.getpid(), path=path)
        again.connect()
        again.handshake()
        again.close()

    def test_error_text_never_contains_payload(self) -> None:
        marker = "SECRET_MARKER_P1"
        with self.assertRaises(ProtocolError) as caught:
            from ai_quiz_overlay.services.pet_bridge.protocol import decode_message

            decode_message(
                (
                    '{"v":1,"id":1,"kind":"cmd","name":"ping","payload":'
                    '{"text":"' + marker + '"}}'
                ).encode("utf-8")
                + b"garbage"
            )
        self.assertNotIn(marker, str(caught.exception))
        self.assertLessEqual(len(caught.exception.code), 64)

    def test_handshake_sends_token(self) -> None:
        path = self.start()
        client = PetBridgeClient(expected_pid=os.getpid(), path=path)
        client.connect()
        client.handshake(token="secret-token")
        client.close()
        self.assertIn(b'"token":"secret-token"', self.fake.received[0])

    def test_bubble_and_capture_commands(self) -> None:
        path = self.start()
        client = PetBridgeClient(expected_pid=os.getpid(), path=path)
        client.connect()
        client.handshake()
        client.show_bubble([{"type": "p", "text": "hi"}], "dark")
        client.append_bubble([{"type": "p", "text": "more"}])
        client.hide_bubble()
        client.capture_hide()
        client.capture_restore()
        client.close()
        joined = b"".join(self.fake.received)
        for name in (b"bubble.show", b"bubble.append", b"bubble.hide",
                     b"capture.hide", b"capture.restore"):
            self.assertIn(name, joined)

    def test_call_without_connect_fails(self) -> None:
        client = PetBridgeClient(expected_pid=os.getpid(), path=pipe_for_test())
        with self.assertRaises(ConnectionError):
            client.send("ping", {})


if __name__ == "__main__":
    unittest.main()