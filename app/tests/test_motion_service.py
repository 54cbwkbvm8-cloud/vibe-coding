"""Deterministic motion clock, interruption and reduced-motion behaviour."""

from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from PySide6.QtWidgets import QApplication  # noqa: E402

from ai_quiz_overlay.ui.design.motion import MotionService  # noqa: E402


class MotionServiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self) -> None:
        self.service = MotionService.instance()
        self.service.set_mode("on")
        self.service.use_test_clock(True)
        self.service.finish_all()

    def test_tokens_match_spec(self) -> None:
        tokens = json.loads(
            (PROJECT_ROOT / "src/ai_quiz_overlay/ui/design/tokens.json")
            .read_text(encoding="utf-8")
        )
        self.assertEqual(tokens["motion"],
                         {"instant": 0, "fast": 120, "base": 180, "slow": 260})

    def test_zero_fifty_hundred_frames(self) -> None:
        values = []
        self.service.animate("probe", 1.0, values.append,
                             duration_key="base", easing="standard")
        self.service.advance(90)
        mid = values[-1]
        self.service.advance(90)
        self.assertAlmostEqual(values[0], 0.0, places=3)
        self.assertGreater(mid, 0.05)
        self.assertLess(mid, 0.95)
        self.assertAlmostEqual(values[-1], 1.0, places=6)
        self.assertEqual(self.service.active_count, 0)

    def test_retarget_continues_from_current_value(self) -> None:
        values = []
        self.service.animate("probe", 1.0, values.append,
                             duration_key="base", easing="standard")
        self.service.advance(90)
        mid = values[-1]
        self.service.animate("probe", 0.0, values.append,
                             duration_key="base", easing="standard")
        self.service.advance(45)
        self.assertLess(values[-1], mid + 0.001)
        self.service.advance(200)
        self.assertAlmostEqual(values[-1], 0.0, places=6)
        self.assertEqual(self.service.active_count, 0)

    def test_reduced_motion_is_instant(self) -> None:
        self.service.set_mode("off")
        values = []
        self.service.animate("probe", 1.0, values.append)
        self.assertEqual(values, [1.0])
        self.assertEqual(self.service.active_count, 0)
        self.service.set_mode("on")

    def test_five_hundred_interruptions_leave_one_animation(self) -> None:
        import random
        rng = random.Random(7)
        values = []
        last_target = 0.0
        for _ in range(500):
            last_target = rng.choice((0.0, 1.0))
            self.service.animate("probe", last_target, values.append,
                                 duration_key="fast", easing="standard")
            self.service.advance(rng.choice((0, 7, 23, 61)))
            self.assertLessEqual(self.service.active_count, 1)
        self.service.finish_all()
        self.assertEqual(values[-1], last_target)
        self.assertEqual(self.service.active_count, 0)
        self.assertFalse(self.service._timer.isActive())

    def test_finish_all_lands_on_target(self) -> None:
        values = []
        self.service.animate("probe", 1.0, values.append)
        self.service.finish_all()
        self.assertEqual(values[-1], 1.0)
        self.assertEqual(self.service.active_count, 0)
        self.assertFalse(self.service._timer.isActive())


if __name__ == "__main__":
    unittest.main()
