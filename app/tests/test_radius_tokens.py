"""Radius tokens: single source, no hard-coded radii in UI code."""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DESIGN = PROJECT_ROOT / "src" / "ai_quiz_overlay" / "ui" / "design"
TOKENS = json.loads((DESIGN / "tokens.json").read_text(encoding="utf-8"))
BUBBLE = PROJECT_ROOT.parent / "pet-src" / "源码" / "NaiwaDesktop" / "BubbleWindow.cs"

ALLOWED = {"checkbox": 4, "scrollbar": 4}


class RadiusTokenTests(unittest.TestCase):
    def test_token_values(self) -> None:
        radius = TOKENS["radius"]
        self.assertEqual(radius["window"], 27)       # 54 px measured / 2
        self.assertEqual(radius["container"], 14)    # round(window / 2)
        self.assertEqual(radius["control"], 16)      # control height 32 / 2 (capsule)
        self.assertEqual(radius["bubble"], 14)       # same as container
        for name, value in ALLOWED.items():
            self.assertEqual(radius[name], value)

    def test_qss_uses_tokens_only(self) -> None:
        source = (DESIGN / "qss.py").read_text(encoding="utf-8")
        literals = [int(v) for v in re.findall(r"border-radius:\s*(\d+)px", source)]
        self.assertEqual(literals, [], "QSS border-radius must interpolate tokens")

    def test_python_painting_uses_tokens(self) -> None:
        problems = []
        for path in DESIGN.glob("*.py"):
            source = path.read_text(encoding="utf-8")
            for match in re.finditer(r"drawRoundedRect\([^)]*?,\s*(\d+)\s*,\s*(\d+)\s*\)", source):
                problems.append(f"{path.name}: drawRoundedRect(..., {match.group(1)})")
        self.assertEqual(problems, [], f"hard-coded rounded-rect radii: {problems}")

    def test_csharp_bubble_uses_generated_radius(self) -> None:
        source = BUBBLE.read_text(encoding="utf-8")
        self.assertNotRegex(source, r"RoundedRect\(rect,\s*\d+\)")
        self.assertIn("BubbleColors.Radius", source)

    def test_generated_csharp_radius_matches_token(self) -> None:
        generated = (PROJECT_ROOT.parent / "pet-src" / "源码" / "NaiwaDesktop" / "BubbleColors.generated.cs").read_text(encoding="utf-8")
        self.assertIn(f"Radius = {TOKENS['radius']['bubble']};", generated)


if __name__ == "__main__":
    unittest.main()
