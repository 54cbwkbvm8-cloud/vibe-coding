"""Accessibility: targets, keyboard focus order, text fits at 200%."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QFont, QFontMetrics  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

from ai_quiz_overlay.ui.design import components as C  # noqa: E402
from ai_quiz_overlay.ui.design.theme_manager import ThemeManager  # noqa: E402


class AccessibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])
        ThemeManager(cls.app, "light").apply()

    def test_click_targets_at_least_32(self) -> None:
        widgets = [
            C.Button("确定"),
            C.IconButton("+", "新增"),
            C.LineIconButton("minimize", "最小化"),
            C.Switch(True),
        ]
        for widget in widgets:
            size = widget.sizeHint()
            width = max(size.width(), widget.minimumWidth(), widget.width())
            height = max(size.height(), widget.minimumHeight(), widget.height())
            self.assertGreaterEqual(width, 32, type(widget).__name__)
            self.assertGreaterEqual(height, 32, type(widget).__name__)

    def test_list_rows_meet_min_target(self) -> None:
        view = C.List(["搜题对话 · 3 条", "助手对话 · 12 条"])
        view.resize(240, 160)
        view.show()
        self.app.processEvents()
        rect = view.visualItemRect(view.item(0))
        self.assertGreaterEqual(rect.height(), 32)
        view.hide()

    def test_button_text_fits_at_200_percent(self) -> None:
        button = C.Button("发送", "primary")
        font = QFont(button.font())
        font.setPointSizeF(font.pointSizeF() * 2)
        metrics = QFontMetrics(font)
        needed = metrics.horizontalAdvance("发送") + 32
        hint = button.sizeHint().width() * 2
        self.assertGreaterEqual(hint, needed)

    def test_tab_order_reaches_all_controls(self) -> None:
        window = QWidget()
        first = C.Button("一")
        second = C.Button("二")
        third = C.LineIconButton("pin", "图钉")
        for widget in (first, second, third):
            widget.setParent(window)
            widget.move(10, 10)
        window.setTabOrder(first, second)
        window.setTabOrder(second, third)
        window.show()
        self.app.processEvents()
        first.setFocus()
        self.app.processEvents()
        self.assertTrue(first.hasFocus())
        QTest.keyClick(first, Qt.Key.Key_Tab)
        self.app.processEvents()
        self.assertTrue(second.hasFocus())
        QTest.keyClick(second, Qt.Key.Key_Tab)
        self.app.processEvents()
        self.assertTrue(third.hasFocus())
        window.close()

    def test_switch_toggles_with_space(self) -> None:
        switch = C.Switch(False)
        switch.show()
        self.app.processEvents()
        switch.setFocus()
        QTest.keyClick(switch, Qt.Key.Key_Space)
        self.assertTrue(switch.isChecked())
        switch.close()


if __name__ == "__main__":
    unittest.main()
