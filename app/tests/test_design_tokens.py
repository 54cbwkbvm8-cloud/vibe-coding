"""Design tokens: single source, generated files, and WCAG contrast."""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
TOKENS_PATH = PROJECT_ROOT / "src" / "ai_quiz_overlay" / "ui" / "design" / "tokens.json"
REPO_ROOT = PROJECT_ROOT.parent

BODY_MIN = 4.5
LARGE_MIN = 3.0


def _rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def _luminance(rgb: tuple[int, int, int]) -> float:
    def channel(c: int) -> float:
        c = c / 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (channel(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    la, lb = _luminance(_rgb(a)), _luminance(_rgb(b))
    lighter, darker = max(la, lb), min(la, lb)
    return (lighter + 0.05) / (darker + 0.05)


class TokenTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tokens = json.loads(TOKENS_PATH.read_text(encoding="utf-8"))

    def test_body_pairs_meet_four_point_five(self) -> None:
        pairs = [
            ("text", "bg"),
            ("text", "surface"),
            ("text", "surfaceAlt"),
            ("textMuted", "surface"),
            ("textMuted", "bg"),
            ("textDisabled", "surface"),
            ("accentText", "accent"),
            ("dangerText", "danger"),
        ]
        problems = []
        for theme in ("light", "dark"):
            colors = self.tokens["color"][theme]
            for fg, bg in pairs:
                ratio = contrast(colors[fg], colors[bg])
                if ratio < BODY_MIN:
                    problems.append(f"{theme} {fg}/{bg}={ratio:.2f}")
        self.assertEqual(problems, [], f"contrast below 4.5: {problems}")

    def test_focus_ring_meets_three(self) -> None:
        problems = []
        for theme in ("light", "dark"):
            colors = self.tokens["color"][theme]
            for bg in ("bg", "surface"):
                ratio = contrast(colors["focus"], colors[bg])
                if ratio < LARGE_MIN:
                    problems.append(f"{theme} focus/{bg}={ratio:.2f}")
        self.assertEqual(problems, [], f"focus ring below 3.0: {problems}")

    def test_control_targets_and_type_floor(self) -> None:
        self.assertGreaterEqual(self.tokens["control"]["minTarget"], 32)
        self.assertGreaterEqual(min(self.tokens["font"]["size"].values()), 12)
        self.assertGreaterEqual(self.tokens["control"]["iconStroke"], 1.5)

    def test_generated_files_are_current(self) -> None:
        completed = subprocess.run(
            [sys.executable, str(REPO_ROOT / "tools" / "gen_tokens.py"), "--check"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)

    def test_bubble_tokens_match_sleep_alpha(self) -> None:
        self.assertAlmostEqual(self.tokens["bubble"]["sleepAlpha"], 0.7, places=2)
        for theme in ("light", "dark"):
            self.assertIn("background", self.tokens["bubble"][theme])
            self.assertIn("ink", self.tokens["bubble"][theme])


if __name__ == "__main__":
    unittest.main()