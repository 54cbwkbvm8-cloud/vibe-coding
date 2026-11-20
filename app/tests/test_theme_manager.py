"""Theme switching: light / dark / follow system."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from PySide6.QtTest import QSignalSpy  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from ai_quiz_overlay.ui.design.theme_manager import ThemeManager  # noqa: E402


class ThemeManagerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_fixed_modes_and_stylesheet(self) -> None:
        manager = ThemeManager(self.app, "light")
        self.assertEqual(manager.resolved(), "light")
        manager.apply()
        self.assertIn("QPushButton", self.app.styleSheet())
        manager.set_mode("dark")
        self.assertEqual(manager.resolved(), "dark")
        manager.set_mode("light")
        self.assertEqual(manager.resolved(), "light")

    def test_system_mode_resolves_to_one_of_two(self) -> None:
        manager = ThemeManager(self.app, "system")
        self.assertIn(manager.resolved(), ("light", "dark"))

    def test_mode_change_emits_resolved_signal(self) -> None:
        manager = ThemeManager(self.app, "light")
        spy = QSignalSpy(manager.changed)
        manager.set_mode("dark")
        self.assertEqual(spy.count(), 1)
        self.assertEqual(spy.at(0)[0], "dark")

    def test_stylesheets_differ_between_modes(self) -> None:
        from ai_quiz_overlay.ui.design.qss import build_qss

        self.assertNotEqual(build_qss("light"), build_qss("dark"))
        self.assertIn("#EAEAEA", build_qss("light"))
        self.assertIn("#0E0E0E", build_qss("dark"))


if __name__ == "__main__":
    unittest.main()
