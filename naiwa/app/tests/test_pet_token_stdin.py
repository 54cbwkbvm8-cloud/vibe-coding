"""Verify that the WinExe pet reads its one-time token from redirected stdin."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
EXE = PROJECT_ROOT.parent / "pet-src" / "奶蛙桌宠.exe"
WIN = sys.platform == "win32"


@unittest.skipUnless(WIN and EXE.exists(), "requires the built pet executable on Windows")
class TokenStdinTests(unittest.TestCase):
    def test_winexe_reads_token_from_stdin(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "probe.txt"
            completed = subprocess.run(
                [str(EXE), "--token-probe", str(output)],
                input="abc1234567890\n",
                text=True,
                timeout=15,
                check=False,
            )
            self.assertEqual(completed.returncode, 0)
            self.assertTrue(output.exists())
            self.assertEqual(output.read_text(encoding="utf-8").strip(), "OK 13")

    def test_winexe_reports_empty_stdin(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "probe.txt"
            completed = subprocess.run(
                [str(EXE), "--token-probe", str(output)],
                input="",
                text=True,
                timeout=15,
                check=False,
            )
            self.assertEqual(completed.returncode, 0)
            self.assertEqual(output.read_text(encoding="utf-8").strip(), "EMPTY")


if __name__ == "__main__":
    unittest.main()