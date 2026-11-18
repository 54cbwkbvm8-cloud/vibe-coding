"""Protocol codec tests shared by both bridge implementations."""

from __future__ import annotations

import json
import random
import struct
import sys
import time
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from ai_quiz_overlay.services.pet_bridge.protocol import (  # noqa: E402
    MAX_FRAME,
    ProtocolError,
    decode_frame,
    decode_message,
    encode_frame,
    pipe_name,
    sid_hash,
)

SAMPLES = PROJECT_ROOT.parent / "protocol" / "samples"


class ProtocolSampleTests(unittest.TestCase):
    def test_valid_samples(self) -> None:
        manifest = json.loads((SAMPLES / "manifest.json").read_text("utf-8"))
        for name in manifest["valid"]:
            data = (SAMPLES / "messages" / "valid" / f"{name}.json").read_bytes()
            message = decode_message(data)
            self.assertEqual(message["v"], 1, name)
            self.assertIn(message["kind"], {"cmd", "ack", "err", "evt"}, name)

    def test_invalid_samples(self) -> None:
        manifest = json.loads((SAMPLES / "manifest.json").read_text("utf-8"))
        for entry in manifest["invalid"]:
            data = (
                SAMPLES / "messages" / "invalid" / f"{entry['file']}.json"
            ).read_bytes()
            with self.assertRaises(ProtocolError, msg=entry["file"]) as caught:
                decode_message(data)
            self.assertEqual(caught.exception.code, entry["code"], entry["file"])

    def test_invalid_utf8(self) -> None:
        with self.assertRaises(ProtocolError) as caught:
            decode_message(b'{"v":1,\xff}')
        self.assertEqual(caught.exception.code, "invalid_utf8")

    def test_nan_and_infinity_rejected(self) -> None:
        for text in (
            '{"v":1,"id":1,"kind":"cmd","name":"ping","payload":{"x":NaN}}',
            '{"v":1,"id":1,"kind":"cmd","name":"ping","payload":{"x":Infinity}}',
        ):
            with self.assertRaises(ProtocolError):
                decode_message(text.encode("utf-8"))


class FrameTests(unittest.TestCase):
    def test_roundtrip(self) -> None:
        body = b'{"v":1,"kind":"evt","name":"x","payload":{}}'
        frame = encode_frame(body)
        decoded, rest = decode_frame(frame)
        self.assertEqual(decoded, body)
        self.assertEqual(rest, b"")

    def test_empty_frame(self) -> None:
        with self.assertRaises(ProtocolError) as caught:
            decode_frame(struct.pack(">I", 0))
        self.assertEqual(caught.exception.code, "empty_frame")

    def test_oversized_frame(self) -> None:
        with self.assertRaises(ProtocolError) as caught:
            decode_frame(struct.pack(">I", MAX_FRAME + 1))
        self.assertEqual(caught.exception.code, "frame_too_large")

    def test_truncated_header_and_body(self) -> None:
        for data in (b"\x00\x00", struct.pack(">I", 5) + b"\x01\x02"):
            with self.assertRaises(ProtocolError) as caught:
                decode_frame(data)
            self.assertEqual(caught.exception.code, "truncated_frame")

    def test_sticky_frames(self) -> None:
        body = b'{"v":1,"kind":"evt","name":"x","payload":{}}'
        stream = encode_frame(body) + encode_frame(body)
        first, rest = decode_frame(stream)
        second, rest = decode_frame(rest)
        self.assertEqual(first, body)
        self.assertEqual(second, body)
        self.assertEqual(rest, b"")


class IdentityTests(unittest.TestCase):
    def test_sid_hash_is_stable(self) -> None:
        self.assertEqual(sid_hash("S-1-5-21-1"), sid_hash("s-1-5-21-1"))
        self.assertEqual(len(sid_hash("S-1-5-21-1")), 8)

    def test_pipe_name_shape(self) -> None:
        name = pipe_name("S-1-5-21-1")
        self.assertTrue(name.startswith("NaiwaGlory.PetBridge.v1."))
        self.assertNotIn("S-1-5-21-1", name)


class FuzzTests(unittest.TestCase):
    def test_random_and_mutated_input_never_crashes(self) -> None:
        rng = random.Random(20261118)
        base = encode_frame(
            b'{"v":1,"id":7,"kind":"cmd","name":"ping","payload":{"x":1}}'
        )
        started = time.monotonic()
        for index in range(5000):
            if index % 3 == 0:
                data = bytes(rng.randrange(256) for _ in range(rng.randrange(0, 256)))
            elif index % 3 == 1:
                data = bytearray(base)
                for _ in range(1 + rng.randrange(4)):
                    data[rng.randrange(len(data))] = rng.randrange(256)
                data = bytes(data)
            else:
                data = base[: rng.randrange(0, len(base))]
            for reader in (decode_message, self._frame_only):
                try:
                    reader(data)
                except ProtocolError:
                    pass
                except Exception as exc:  # noqa: BLE001 - fuzz must not crash
                    self.fail(f"unexpected {type(exc).__name__} at {index}: {exc}")
        self.assertLess(time.monotonic() - started, 30.0)

    @staticmethod
    def _frame_only(data: bytes) -> None:
        try:
            decode_frame(data)
        except ProtocolError:
            pass


if __name__ == "__main__":
    unittest.main()