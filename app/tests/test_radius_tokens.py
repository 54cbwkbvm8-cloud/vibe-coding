"""Radius tokens: one base value, no hard-coded radii in design code."""

from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = PROJECT_ROOT.parent
DESIGN = PROJECT_ROOT / "src" / "ai_quiz_overlay" / "ui" / "design"
TOKENS = json.loads((DESIGN / "tokens.json").read_text(encoding="utf-8"))
BUBBLE = REPO_ROOT / "pet-src" / "源码" / "NaiwaDesktop" / "BubbleWindow.cs"
GENERATED = REPO_ROOT / "pet-src" / "源码" / "NaiwaDesktop" / "BubbleColors.generated.cs"

sys.path.insert(0, str(PROJECT_ROOT / "src"))
from ai_quiz_overlay.ui.design.radius import BASE_RADIUS, radius_for_height, radius_for_size  # noqa: E402


class RadiusTokenTests(unittest.TestCase):
    def test_base_token_and_one_functional_exception(self) -> None:
        self.assertEqual(TOKENS["radius"], {"base": 14, "checkbox": 4})
        self.assertEqual(BASE_RADIUS, 14)
        self.assertEqual(TOKENS["radius"]["checkbox"], 4)

    def test_small_element_rule(self) -> None:
        # Radius is base or half of the shorter side, whichever is smaller.
        self.assertEqual(radius_for_size(16, 16), 8)     # checkbox / radio
        self.assertEqual(radius_for_size(24, 24), 12)    # switch track
        self.assertEqual(radius_for_size(6, 24), 3)      # scrollbar handle
        self.assertEqual(radius_for_size(4, 4), 2)       # slider groove
        self.assertEqual(radius_for_size(8, 8), 4)       # progress
        self.assertEqual(radius_for_size(16, 16), 8)     # slider handle
        self.assertEqual(radius_for_height(32), 14)      # button
        self.assertEqual(radius_for_height(28), 14)      # boundary
        self.assertEqual(radius_for_height(27), 13)      # below boundary
        self.assertEqual(radius_for_height(900), 14)     # window

    def test_qss_uses_tokens_only(self) -> None:
        source = (DESIGN / "qss.py").read_text(encoding="utf-8")
        literals = [int(v) for v in re.findall(r"border-radius:\s*(\d+)px", source)]
        self.assertEqual(literals, [], "QSS border-radius must interpolate tokens")

    def test_python_painting_uses_tokens(self) -> None:
        problems = []
        for path in DESIGN.glob("*.py"):
            source = path.read_text(encoding="utf-8")
            for match in re.finditer(r"drawRoundedRect\([^)]*?,\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*\)", source):
                problems.append(f"{path.name}: drawRoundedRect(..., {match.group(1)})")
        self.assertEqual(problems, [], f"hard-coded rounded-rect radii: {problems}")

    def test_no_multi_level_radius_names(self) -> None:
        source = "".join(path.read_text(encoding="utf-8") for path in DESIGN.glob("*.py"))
        for name in ("window", "container", "control", "scrollbar", "bubble"):
            self.assertNotIn(f'RADIUS["{name}"]', source, name)
        # The only extra name is the user-approved checkbox functional exception.
        self.assertIn('RADIUS["checkbox"]', source)

    def test_real_window_shell_uses_base(self) -> None:
        from ai_quiz_overlay.theme import THEME

        self.assertEqual(THEME.window_radius, BASE_RADIUS)
        self.assertEqual(THEME.panel_radius, BASE_RADIUS)
        self.assertEqual(THEME.control_radius, BASE_RADIUS)

    def test_csharp_bubble_uses_generated_radius(self) -> None:
        source = BUBBLE.read_text(encoding="utf-8")
        self.assertNotRegex(source, r"RoundedRect\(rect,\s*\d+\)")
        self.assertIn("BubbleColors.Radius", source)

    def test_generated_csharp_radius_matches_token(self) -> None:
        generated = GENERATED.read_text(encoding="utf-8")
        self.assertIn(f"Radius = {TOKENS['radius']['base']};", generated)


if __name__ == "__main__":
    unittest.main()