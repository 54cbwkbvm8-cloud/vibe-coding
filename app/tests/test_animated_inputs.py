"""Animated input chrome: tweened hover/focus, keyboard-only focus ring."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from PySide6.QtCore import QEvent, Qt  # noqa: E402
from PySide6.QtGui import QColor, QFocusEvent  # noqa: E402
from PySide6.QtWidgets import QApplication, QComboBox, QLineEdit  # noqa: E402

from ai_quiz_overlay.ui.design.inputs import (  # noqa: E402
    AnimatedComboBox,
    AnimatedLineEdit,
    AnimatedPlainTextEdit,
)
from ai_quiz_overlay.ui.design.motion import MotionService  # noqa: E402
from ai_quiz_overlay.ui.design.qss import build_qss  # noqa: E402
from ai_quiz_overlay.ui.design.theme import TOKENS  # noqa: E402
from ai_quiz_overlay.ui.design.theme_manager import ThemeManager  # noqa: E402


def _near(a: QColor, b: QColor, tolerance: int = 18) -> bool:
    return (abs(a.red() - b.red()) <= tolerance
            and abs(a.green() - b.green()) <= tolerance
            and abs(a.blue() - b.blue()) <= tolerance)


class AnimatedInputTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self) -> None:
        self.service = MotionService.instance()
        self.service.set_mode("on")
        self.service.use_test_clock(True)
        self.service.finish_all()
        self.manager = ThemeManager(self.app, "light")
        self.manager.apply()

    def tearDown(self) -> None:
        self.service.finish_all()
        self.service.use_test_clock(False)

    def _field(self) -> AnimatedLineEdit:
        field = AnimatedLineEdit()
        field.resize(240, 36)
        field.show()
        self.app.processEvents()
        return field

    def test_hover_and_focus_tween_instead_of_snapping(self) -> None:
        field = self._field()
        self.app.sendEvent(field, QEvent(QEvent.Type.Enter))
        self.service.advance(55)
        self.assertGreater(field._hover_t, 0.02)
        self.assertLess(field._hover_t, 0.98)
        self.service.advance(220)
        self.assertAlmostEqual(field._hover_t, 1.0, places=6)
        self.app.sendEvent(field, QEvent(QEvent.Type.Leave))
        self.service.advance(220)
        self.assertAlmostEqual(field._hover_t, 0.0, places=6)
        field.hide()

    def test_keyboard_focus_shows_ring_and_mouse_focus_does_not(self) -> None:
        field = self._field()
        self.app.sendEvent(
            field, QFocusEvent(QEvent.Type.FocusIn,
                               Qt.FocusReason.MouseFocusReason))
        self.service.finish_all()
        self.assertFalse(field.property("keyboardFocus"))
        self.app.processEvents()
        image = field.grab().toImage()
        focus = QColor(TOKENS["light"]["focus"])
        row = [image.pixelColor(x, 2) for x in range(8, field.width() - 8)]
        self.assertFalse(any(_near(color, focus) for color in row),
                         "mouse focus must not draw the keyboard ring")

        self.app.sendEvent(
            field, QFocusEvent(QEvent.Type.FocusOut,
                               Qt.FocusReason.TabFocusReason))
        self.app.sendEvent(
            field, QFocusEvent(QEvent.Type.FocusIn,
                               Qt.FocusReason.TabFocusReason))
        self.service.finish_all()
        self.assertTrue(field.property("keyboardFocus"))
        image = field.grab().toImage()
        row = [image.pixelColor(x, 2) for x in range(8, field.width() - 8)]
        self.assertTrue(any(_near(color, focus) for color in row),
                        "keyboard focus must draw the 2 px ring")
        field.clearFocus()
        field.hide()

    def test_animated_inputs_have_transparent_qss_chrome(self) -> None:
        qss = build_qss("light")
        for name in ("AnimatedLineEdit", "AnimatedComboBox",
                     "AnimatedPlainTextEdit", "AnimatedTextEdit"):
            self.assertIn(name, qss)
        self.assertIn("background: transparent", qss)

    def test_combo_and_multiline_share_the_same_animation(self) -> None:
        self.assertTrue(issubclass(AnimatedLineEdit, QLineEdit))
        self.assertTrue(issubclass(AnimatedComboBox, QComboBox))
        widget = AnimatedComboBox()
        widget.resize(200, 36)
        widget.show()
        self.app.processEvents()
        self.app.sendEvent(widget, QEvent(QEvent.Type.Enter))
        self.service.advance(55)
        self.assertGreater(widget._hover_t, 0.02)
        self.service.advance(220)
        self.assertAlmostEqual(widget._hover_t, 1.0, places=6)
        widget.hide()

        area = AnimatedPlainTextEdit()
        area.resize(240, 96)
        area.show()
        self.app.processEvents()
        self.app.sendEvent(area, QEvent(QEvent.Type.Enter))
        self.service.advance(220)
        self.assertAlmostEqual(area._hover_t, 1.0, places=6)
        area.hide()

    def test_emphasis_switch_updates_live_tokens(self) -> None:
        original = TOKENS["light"]["control"]
        self.manager.set_emphasis("轻")
        self.assertEqual(self.manager.emphasis, "轻")
        self.assertEqual(TOKENS["light"]["control"],
                         "#ECEAE6")
        self.assertIn(TOKENS["light"]["control"], build_qss("light"))
        self.manager.set_emphasis("极淡")
        self.assertEqual(TOKENS["light"]["control"], "#F2F0EC")
        self.assertIn("#F2F0EC", build_qss("light"))
        self.manager.set_emphasis("更轻")
        self.assertEqual(TOKENS["light"]["control"], original)


if __name__ == "__main__":
    unittest.main()