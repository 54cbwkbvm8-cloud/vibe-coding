"""Regression: rapid bubble show/append/hide must not break the bridge.

Runs the real pet on Windows with --test-hooks so the test can read back the
bubble's plain text.  Guards the cross-thread WinForms defect fixed in P2b.
"""

from __future__ import annotations

import os
import secrets
import subprocess
import sys
import time
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
EXE = PROJECT_ROOT.parent / "pet-src" / "奶蛙桌宠.exe"
WIN = sys.platform == "win32"


def _error_log_size() -> int:
    folder = Path(os.environ.get("LOCALAPPDATA", "")) / "NaiwaDesktopPet"
    path = folder / "error.log"
    return path.stat().st_size if path.exists() else 0


@unittest.skipUnless(WIN and EXE.exists(), "requires the built pet executable on Windows")
class BridgeStreamingTests(unittest.TestCase):
    def setUp(self) -> None:
        sys.path.insert(0, str(PROJECT_ROOT / "src"))
        from ai_quiz_overlay.services.pet_bridge.client import PetBridgeClient

        self.error_before = _error_log_size()
        self.token = secrets.token_hex(32)
        self.proc = subprocess.Popen(
            [str(EXE), "--bridge", "--bridge-token-stdin", "--test-hooks"],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        assert self.proc.stdin is not None
        self.proc.stdin.write((self.token + "\n").encode("ascii"))
        self.proc.stdin.flush()

        deadline = time.monotonic() + 30
        self.client = PetBridgeClient(expected_pid=self.proc.pid)
        while True:
            try:
                self.client.connect(timeout_ms=1000)
                break
            except OSError:
                if self.proc.poll() is not None:
                    self.fail("pet exited before the bridge became available")
                if time.monotonic() >= deadline:
                    raise
                time.sleep(0.25)
        self.client.handshake(token=self.token)

    def tearDown(self) -> None:
        try:
            self.client.close()
        except Exception:
            pass
        if self.proc.stdin is not None:
            try:
                self.proc.stdin.close()
            except Exception:
                pass
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()

    def _query_text(self) -> str:
        response = self.client.call("bubble.query", {})
        self.assertTrue(response.get("ok"), response)
        return response.get("payload", {}).get("text", "")

    def test_rapid_show_append_hide_keeps_content_and_process(self) -> None:
        blocks = [{"type": "p", "text": "开头段落"}]
        self.assertTrue(self.client.call("bubble.show", {"blocks": blocks, "theme": "light"})["ok"])

        rounds = 60
        for i in range(rounds):
            marker = f"第{i}轮标记"
            show = self.client.call(
                "bubble.show",
                {"blocks": [{"type": "p", "text": marker}], "theme": "light"},
            )
            self.assertTrue(show.get("ok"), show)
            for j in range(4):
                appended = self.client.call(
                    "bubble.append",
                    {
                        "blocks": [
                            {"type": "p", "text": f"追加{j}"},
                            {"type": "h", "text": f"标题{j}"},
                            {"type": "code", "runs": [{"text": f"x = {j};", "code": True}]},
                        ]
                    },
                )
                self.assertTrue(appended.get("ok"), appended)
            if i % 10 == 0:
                self.assertTrue(self.client.call("bubble.hide", {}).get("ok"))
            if i % 20 == 0:
                text = self._query_text()
                self.assertIn(marker, text)
            # 5 calls per round at ~16 rounds/s stays under the 100/s limiter.
            time.sleep(0.06)

        final_marker = "最终内容校验"
        self.client.call(
            "bubble.show",
            {"blocks": [{"type": "p", "text": final_marker}], "theme": "dark"},
        )
        self.client.call("bubble.append", {"blocks": [{"type": "p", "text": "尾部追加"}]})
        text = self._query_text()
        self.assertIn(final_marker, text)
        self.assertIn("尾部追加", text)

        self.assertIsNone(self.proc.poll(), "pet process exited during streaming")
        self.assertEqual(_error_log_size(), self.error_before, "pet reported an exception")
        self.assertTrue(self.client.call("ping", {})["ok"])


if __name__ == "__main__":
    unittest.main()