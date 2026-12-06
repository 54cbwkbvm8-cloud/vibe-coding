"""DeepSeek pricing file and Beijing peak/idle input estimates."""

from __future__ import annotations

import sys
import unittest
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from ai_quiz_overlay.services.deepseek_pricing import (  # noqa: E402
    BEIJING,
    estimate_input_cost,
    is_peak,
    load_pricing,
)


class PricingTests(unittest.TestCase):
    def test_file_has_source_and_date(self) -> None:
        data = load_pricing()
        self.assertEqual(data["read_date"], "2026-12-05")
        self.assertIn("api-docs.deepseek.com", data["source"])
        self.assertEqual(data["currency"], "CNY")

    def test_peak_and_idle_windows(self) -> None:
        monday = datetime(2026, 11, 23, tzinfo=BEIJING)
        self.assertEqual(monday.weekday(), 0)
        self.assertTrue(is_peak(monday.replace(hour=9, minute=0)))
        self.assertTrue(is_peak(monday.replace(hour=10)))
        self.assertFalse(is_peak(monday.replace(hour=12, minute=0)))
        self.assertFalse(is_peak(monday.replace(hour=13)))
        self.assertTrue(is_peak(monday.replace(hour=14)))
        self.assertFalse(is_peak(monday.replace(hour=18)))
        saturday = monday.replace(day=28, hour=10)
        self.assertEqual(saturday.weekday(), 5)
        self.assertFalse(is_peak(saturday))
        self.assertFalse(is_peak(monday.replace(hour=10), holiday=True))

    def test_input_cost_uses_peak_and_idle_rates(self) -> None:
        monday = datetime(2026, 11, 23, tzinfo=BEIJING)
        peak = estimate_input_cost(1_000_000, "deepseek-flash",
                                   when=monday.replace(hour=10))
        idle = estimate_input_cost(1_000_000, "deepseek-flash",
                                   when=monday.replace(hour=13))
        self.assertIsNotNone(peak)
        self.assertIsNotNone(idle)
        self.assertAlmostEqual(peak.cost_cny, 2.0)
        self.assertAlmostEqual(idle.cost_cny, 1.0)
        self.assertTrue(peak.peak)
        self.assertFalse(idle.peak)
        self.assertIn("估算", peak.note)

    def test_aliases_and_unknown_model(self) -> None:
        monday = datetime(2026, 11, 23, 10, tzinfo=BEIJING)
        alias = estimate_input_cost(
            500_000, "deepseek-v4-flash-vision-exp", when=monday)
        self.assertIsNotNone(alias)
        self.assertAlmostEqual(alias.cost_cny, 1.0)
        self.assertIsNone(estimate_input_cost(1000, "unknown-model"))
        zero = estimate_input_cost(0, "deepseek-flash", when=monday)
        self.assertEqual(zero.cost_cny, 0.0)


if __name__ == "__main__":
    unittest.main()
