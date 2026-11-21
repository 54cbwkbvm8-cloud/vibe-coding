"""Systematic surface, outline and type checks for the design system."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_SCALE_FACTOR", "1")
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QColor  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication,
    QFrame,
    QPushButton,
    QToolButton,
    QWidget,
)

from ai_quiz_overlay.ui.design import components as C  # noqa: E402
from ai_quiz_overlay.ui.design.components import RoundedScrollBar  # noqa: E402
from ai_quiz_overlay.ui.design.theme import TYPE  # noqa: E402
from ai_quiz_overlay.ui.design.theme_manager import ThemeManager  # noqa: E402
from ai_quiz_overlay.ui.main_window import MainWindow  # noqa: E402
from ai_quiz_overlay.ui.settings_panel import SettingsPanel  # noqa: E402

TOKENS_PATH = PROJECT_ROOT / "src" / "ai_quiz_overlay" / "ui" / "design" / "tokens.json"
TOKENS = json.loads(TOKENS_PATH.read_text(encoding="utf-8"))


def _rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def _luminance(value: str) -> float:
    def channel(c: int) -> float:
        c = c / 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (channel(c) for c in _rgb(value))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast(a: str, b: str) -> float:
    la, lb = _luminance(a), _luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def _opaque_center(widget: QWidget) -> bool:
    from PySide6.QtCore import QPoint
    from PySide6.QtGui import QImage, QPainter, QRegion
    from PySide6.QtWidgets import QWidget as _QW
    widget.ensurePolished()
    image = QImage(max(4, widget.width()), max(4, widget.height()),
                   QImage.Format.Format_ARGB32)
    image.fill(0)
    painter = QPainter(image)
    widget.render(painter, QPoint(0, 0), QRegion(),
                  _QW.RenderFlag.DrawChildren)
    painter.end()
    points = (
        (image.width() // 4, image.height() // 2),
        (image.width() * 3 // 4, image.height() // 2),
        (image.width() // 2, image.height() // 4),
        (image.width() // 2, image.height() * 3 // 4),
    )
    return sum(image.pixelColor(x, y).alpha() > 0 for x, y in points) >= 3


class TokenStructureTests(unittest.TestCase):
    def test_three_surface_layers_are_monotonic(self) -> None:
        for theme in ("light", "dark"):
            colors = TOKENS["color"][theme]
            values = [_luminance(colors[key]) for key in
                      ("bg", "surface", "surfaceAlt")]
            self.assertLess(values[0], values[1], theme)
            self.assertLess(values[1], values[2], theme)
            channels = [sum(_rgb(colors[key])) / 3 for key in
                        ("bg", "surface", "surfaceAlt")]
            self.assertGreaterEqual(channels[1] - channels[0], 6, theme)
            self.assertGreaterEqual(channels[2] - channels[1], 6, theme)

    def test_soft_control_outline_and_text(self) -> None:
        for theme in ("light", "dark"):
            colors = TOKENS["color"][theme]
            self.assertGreaterEqual(
                _contrast(colors["control"], colors["surface"]), 1.15, theme
            )
            self.assertGreaterEqual(
                _contrast(colors["controlBorder"], colors["control"]), 1.3, theme
            )
            self.assertGreaterEqual(
                _contrast(colors["text"], colors["control"]), 4.5, theme
            )
            self.assertGreaterEqual(
                _contrast(colors["accentText"], colors["accent"]), 7.0, theme
            )
            for face in ("surface", "control"):
                self.assertGreaterEqual(
                    _contrast(colors["focus"], colors[face]), 3.0,
                    f"{theme} focus/{face}",
                )

    def test_type_hierarchy(self) -> None:
        page = TYPE["pageTitle"]["size"]
        group = TYPE["groupTitle"]["size"]
        row = TYPE["rowTitle"]["size"]
        body = TYPE["body"]["size"]
        self.assertEqual(page, 22)
        self.assertGreaterEqual(page, group)
        self.assertGreaterEqual(group, row)
        self.assertGreaterEqual(row, body)
        self.assertGreaterEqual(TYPE["pageTitle"]["weight"],
                                TYPE["groupTitle"]["weight"])
        self.assertGreaterEqual(TYPE["groupTitle"]["weight"],
                                TYPE["rowTitle"]["weight"])
        self.assertGreater(TYPE["rowTitle"]["weight"], TYPE["body"]["weight"])

    def test_generated_theme_exposes_new_tokens(self) -> None:
        from ai_quiz_overlay.ui.design import theme

        self.assertEqual(theme.LAYOUT["contentMaxWidth"], 720)
        self.assertEqual(theme.TYPE["pageTitle"]["size"], 22)
        for key in ("shadow", "surfaceAlt", "borderStrong", "hover", "pressed"):
            self.assertIn(key, TOKENS["color"]["light"] if key != "shadow" else TOKENS)


class RoundedSurfaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def assert_rounded(self, widget: QWidget, name: str) -> None:
        widget.resize(max(48, widget.sizeHint().width()),
                      max(32, widget.sizeHint().height()))
        widget.show()
        self.app.processEvents()
        from PySide6.QtCore import QPoint
        from PySide6.QtGui import QImage, QPainter, QRegion
        from PySide6.QtWidgets import QWidget
        widget.ensurePolished()
        scale = widget.devicePixelRatioF() or 1.0
        image = QImage(int(widget.width() * scale),
                       int(widget.height() * scale),
                       QImage.Format.Format_ARGB32)
        image.fill(0)
        painter = QPainter(image)
        widget.render(painter, QPoint(0, 0), QRegion(),
                      QWidget.RenderFlag.DrawChildren)
        painter.end()
        self.assertGreaterEqual(image.width(), 8, name)
        corner = image.pixelColor(0, 0)
        self.assertEqual(corner.alpha(), 0,
                         f"{name} paints a square corner: {corner.name()}")
        widget.hide()
        widget.deleteLater()

    def test_component_corners_follow_tokens(self) -> None:
        manager = ThemeManager(self.app, "light")
        manager.apply()
        widgets = [
            ("button", C.Button("次操作", "secondary")),
            ("switch", C.Switch(True)),
            ("input", C.TextInput("输入")),
            ("select", C.Select(["选项"])),
            ("segmented", C.Segmented(["一", "二", "三"])),
            ("banner", C.Banner("提示文字", "info")),
            ("scrollbar", RoundedScrollBar(Qt.Orientation.Vertical)),
            ("icon", C.LineIconButton("info", "提示")),
        ]
        for name, widget in widgets:
            self.assert_rounded(widget, name)

    def test_settings_cards_and_controls_have_no_square_corners(self) -> None:
        manager = ThemeManager(self.app, "light")
        manager.apply()
        window = MainWindow()
        window.resize(1100, 760)
        window.show_settings_page()
        window.show()
        self.app.processEvents()
        panel = window.settings_panel
        self.assertTrue(panel.isVisible())
        for card in panel.findChildren(QFrame, "SettingsCard"):
            if not card.isVisible() or card.width() < 100:
                continue
            self.assert_rounded(card, "SettingsCard")
        for widget in panel.findChildren(QWidget):
            if not widget.isVisible() or widget.width() < 24 or widget.height() < 24:
                continue
            if isinstance(widget, (QPushButton, QToolButton)):
                self.assert_rounded(widget, type(widget).__name__)
        allowed_filled = {
            "SettingsCard", "Banner", "settingsFooter", "largeSpinBox",
            "SettingsNavBackdrop", "SettingsNavPanel", "SettingsCard",
            "ChatTopBar", "Card", "Root", "settingsContent",
            "SettingsNav", "SettingsNavHost", "qt_scrollarea_viewport",
            "qt_scrollarea_vcontainer", "qt_scrollarea_hcontainer",
        }
        unlisted = []
        for widget in window.findChildren(QWidget):
            if not widget.isVisible() or widget.objectName() in allowed_filled:
                continue
            if widget.testAttribute(Qt.WidgetAttribute.WA_StyledBackground):
                if _opaque_center(widget):
                    unlisted.append(widget.objectName() or type(widget).__name__)
        self.assertEqual(unlisted, [], f"unlisted filled widgets: {unlisted}")
        window.hide()
        window.deleteLater()


if __name__ == "__main__":
    unittest.main()
