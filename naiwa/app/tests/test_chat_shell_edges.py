"""Pixel checks for the full-bleed sidebar and continuous dividers."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_SCALE_FACTOR", "1")
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from PySide6.QtCore import QPoint  # noqa: E402
from PySide6.QtGui import QColor  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

try:  # noqa: E402
    from .qt_cleanup import cleanup_qtwidgets
except ImportError:
    from qt_cleanup import cleanup_qtwidgets

from ai_quiz_overlay.ui.design.theme import TOKENS  # noqa: E402
from ai_quiz_overlay.ui.main_window import MainWindow  # noqa: E402


def close(a: QColor, b: QColor, tolerance: int = 10) -> bool:
    return (abs(a.red() - b.red()) <= tolerance
            and abs(a.green() - b.green()) <= tolerance
            and abs(a.blue() - b.blue()) <= tolerance
            and abs(a.alpha() - b.alpha()) <= tolerance)


class ChatShellEdgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def make_image(self, theme: str):
        window = MainWindow()
        window.resize(1000, 720)
        window.set_theme_mode(theme)
        window.show()
        self.app.processEvents()
        image = window.grab().toImage()
        return window, image

    def test_sidebar_fills_left_edge_and_lines_are_continuous(self) -> None:
        for theme in ("light", "dark"):
            window, image = self.make_image(theme)
            colors = TOKENS[theme]
            surface = QColor(colors["surface"])
            border = QColor(colors["border"])
            bg = QColor(colors["bg"])
            width, height = image.width(), image.height()

            # The left/top/bottom strips of the sidebar are the sidebar colour;
            # no dark window-background edge is allowed inside.
            for y in range(20, height - 20):
                self.assertTrue(close(image.pixelColor(2, y), surface),
                                f"{theme} left edge at y={y}")
            for x in range(20, 266):
                self.assertTrue(close(image.pixelColor(x, 2), surface),
                                f"{theme} top edge at x={x}")
                self.assertTrue(close(image.pixelColor(x, height - 3), surface),
                                f"{theme} bottom edge at x={x}")
            for y in range(80, height - 80):
                self.assertTrue(close(image.pixelColor(265, y), surface),
                                f"{theme} sidebar right gutter at y={y}")

            # The vertical divider is continuous from the window top to bottom.
            gaps = []
            for y in range(0, height):
                if not any(close(image.pixelColor(x, y), border, 40)
                           for x in range(270, 274)):
                    gaps.append(y)
            self.assertEqual(gaps, [], f"{theme} vertical divider gaps: {gaps[:8]}")

            # The top-bar divider runs from the vertical divider to the right edge.
            top_y = window.title_bar.mapTo(window, QPoint(
                0, window.title_bar.height())).y() - 1
            top_gaps = []
            for x in range(274, width - 1):
                if not any(close(image.pixelColor(x, y), border, 40)
                           for y in range(top_y - 1, top_y + 2)):
                    top_gaps.append(x)
            self.assertEqual(top_gaps, [], f"{theme} top divider gaps: {top_gaps[:8]}")

            # The composer divider also reaches the right edge.
            input_y = window.input_bar.mapTo(window, QPoint(0, 0)).y()
            bottom_gaps = []
            for x in range(274, width - 1):
                if not any(close(image.pixelColor(x, y), border, 40)
                           for y in range(input_y - 1, input_y + 2)):
                    bottom_gaps.append(x)
            self.assertEqual(bottom_gaps, [], f"{theme} input divider gaps: {bottom_gaps[:8]}")

            # All four window corners are transparent, and no square colour
            # wedge leaks into them.
            for point in ((0, 0), (width - 1, 0), (0, height - 1),
                          (width - 1, height - 1)):
                self.assertEqual(image.pixelColor(*point).alpha(), 0,
                                 f"{theme} corner {point}")
            self.assertTrue(close(image.pixelColor(14, 14), surface),
                            f"{theme} top-left corner is not sidebar")
            self.assertTrue(close(image.pixelColor(width - 15, 14), bg),
                            f"{theme} top-right corner is not window background")
            self.assertTrue(close(image.pixelColor(14, height - 15), surface),
                            f"{theme} bottom-left corner is not sidebar")
            self.assertTrue(close(image.pixelColor(width - 15, height - 15), bg),
                            f"{theme} bottom-right corner is not window background")

            # Content keeps its pre-change x/position (1 px tolerance).
            logo = window.sidebar.logo.mapTo(window, QPoint(0, 0))
            self.assertLessEqual(abs(logo.x() - 24), 1)
            self.assertLessEqual(abs(logo.y() - 24), 1)
            self.assertLessEqual(abs(window.sidebar.new_button.mapTo(
                window, QPoint(0, 0)).x() - 24), 1)
            self.assertLessEqual(abs(window.input_bar.input.mapTo(
                window, QPoint(0, 0)).x() - 318), 1)
            self.assertLessEqual(abs(window.title_bar.title_label.mapTo(
                window, QPoint(0, 0)).x() - 286), 1)
            window.hide()
            window.deleteLater()

    def test_narrow_overlay_backdrop_fills_top_to_bottom(self) -> None:
        for theme in ("light", "dark"):
            window = MainWindow()
            window.resize(680, 700)
            window.set_theme_mode(theme)
            window.show()
            self.app.processEvents()
            window._open_sidebar_overlay()
            QTest.qWait(200)
            self.app.processEvents()
            image = window.grab().toImage()
            colors = TOKENS[theme]
            surface = QColor(colors["surface"])
            width, height = image.width(), image.height()
            for y in range(20, height - 20):
                self.assertTrue(close(image.pixelColor(2, y), surface),
                                f"{theme} overlay left y={y}")
            for x in range(20, 266):
                self.assertTrue(close(image.pixelColor(x, 2), surface),
                                f"{theme} overlay top x={x}")
                self.assertTrue(close(image.pixelColor(x, height - 3), surface),
                                f"{theme} overlay bottom x={x}")
            self.assertTrue(close(image.pixelColor(14, 14), surface))
            self.assertTrue(close(image.pixelColor(14, height - 15), surface))
            self.assertEqual(image.pixelColor(0, 0).alpha(), 0)
            self.assertEqual(image.pixelColor(0, height - 1).alpha(), 0)
            window.hide()
            window.deleteLater()

    def test_footer_has_no_single_character_last_line(self) -> None:
        window, _image = self.make_image("light")
        labels = window.sidebar.findChildren(type(window.sidebar.name_label))
        footer = [label for label in labels if "API Key" in label.text()][0]
        lines = footer.text().splitlines()
        self.assertEqual(len(lines), 2)
        self.assertTrue(lines[0].endswith("，"))
        self.assertGreater(len(lines[1]), 1)
        window.hide()
        window.deleteLater()


if __name__ == "__main__":
    unittest.main()


def tearDownModule() -> None:
    cleanup_qtwidgets()
