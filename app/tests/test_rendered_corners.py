"""No rendered interactive control may expose a square outer corner.

The test renders every preview (light and dark), finds every visible
interactive widget, and inspects the widget's real pixels in that screenshot.
A square control paints its border into the exact corner; a rounded one leaves
the parent surface there. The region-selection marquee is exempt because its
corners define a crop rectangle.
"""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_SCALE_FACTOR", "1")
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QAbstractButton,
    QApplication,
    QComboBox,
    QLineEdit,
    QListWidget,
    QPlainTextEdit,
    QPushButton,
    QScrollBar,
    QSlider,
    QTabBar,
    QVBoxLayout,
    QWidget,
)

try:  # noqa: E402
    from .qt_cleanup import cleanup_qtwidgets
except ImportError:
    from qt_cleanup import cleanup_qtwidgets

from ai_quiz_overlay.ui.design import components as C  # noqa: E402
from ai_quiz_overlay.ui.design.previews import build_all  # noqa: E402
from ai_quiz_overlay.ui.design.theme import TOKENS  # noqa: E402
from ai_quiz_overlay.ui.design.theme_manager import ThemeManager  # noqa: E402

MATTE = QColor("#FF00FF")
INTERACTIVE = (QAbstractButton, QLineEdit, QPlainTextEdit, QComboBox,
               QSlider, QListWidget, QScrollBar, QTabBar)


def _same(a: QColor, b: QColor, tolerance: int = 3) -> bool:
    return (abs(a.red() - b.red()) <= tolerance
            and abs(a.green() - b.green()) <= tolerance
            and abs(a.blue() - b.blue()) <= tolerance
            and abs(a.alpha() - b.alpha()) <= tolerance)


def _skipped(widget: QWidget) -> bool:
    if isinstance(widget, (C.LineIconButton, C.Switch, C.IconButton, C.Check,
                           C.Radio, C.SegmentButton, QSlider, QScrollBar,
                           QListWidget)):
        return True  # painted by a parent / row delegate, checked elsewhere
    if isinstance(widget, QPushButton):
        role = widget.property("role")
        if role == "ghost":
            return True  # no visible surface to round
        if role == "segment":
            return True  # internal square edges are intentional; group is tested
    return False


def _corner_problems(image: QImage, x: int, y: int, width: int, height: int) -> list[str]:
    if width < 8 or height < 8:
        return []
    if x < 0 or y < 0 or x + width > image.width() or y + height > image.height():
        return []
    border = image.pixelColor(x + width // 2, y)
    fill = image.pixelColor(x + min(6, width // 4), y + height // 2)
    if border.alpha() == 0 and fill.alpha() == 0:
        return []  # transparent surface
    borderless = _same(border, fill)
    problems = []
    for name, (cx, cy), (ox, oy) in (
        ("top-left", (x, y), (x - 2, y - 2)),
        ("top-right", (x + width - 1, y), (x + width + 1, y - 2)),
        ("bottom-left", (x, y + height - 1), (x - 2, y + height + 1)),
        ("bottom-right", (x + width - 1, y + height - 1),
         (x + width + 1, y + height + 1)),
    ):
        corner = image.pixelColor(cx, cy)
        if corner.alpha() == 0:
            continue
        if 0 <= ox < image.width() and 0 <= oy < image.height():
            outside = image.pixelColor(ox, oy)
            # A pale 1px border can be almost identical to the page behind it.
            # If the corner already matches that page, the shape is rounded.
            if _same(corner, outside, 6):
                continue
        square = _same(corner, fill) if borderless else _same(corner, border)
        if square:
            problems.append(name)
    return problems


class Matte(QWidget):
    """Opaque magenta parent that does not cascade a stylesheet to children."""

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), MATTE)
        painter.end()


class RenderedCornerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_all_preview_controls_have_rounded_outer_corners(self) -> None:
        failures = []
        for mode in ("light", "dark"):
            ThemeManager(self.app, mode).apply()
            for name, preview in build_all().items():
                if name == "overlay":
                    continue
                preview.show()
                self.app.processEvents()
                image = preview.grab().toImage()
                for widget in preview.findChildren(QWidget):
                    if not isinstance(widget, INTERACTIVE) or _skipped(widget):
                        continue
                    if not widget.isVisibleTo(preview) or widget.visibleRegion().isEmpty():
                        continue
                    point = widget.mapTo(preview, QPoint(0, 0))
                    problems = _corner_problems(image, point.x(), point.y(),
                                                widget.width(), widget.height())
                    if problems:
                        failures.append(
                            f"{mode} {name}: {type(widget).__name__} {problems}")
                preview.hide()
        self.assertEqual(failures, [], "\n".join(failures))

    def test_sidebar_selected_row_is_rounded(self) -> None:
        ThemeManager(self.app, "light").apply()
        view = C.List(["搜题对话 · 3 条", "助手对话 · 12 条", "快速对话 · 1 条"])
        view.resize(260, 180)
        view.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        view.setCurrentRow(0)
        view.show()
        self.app.processEvents()
        image = view.grab().toImage()
        rect = view.visualItemRect(view.item(0))
        frame = view.viewport().mapTo(view, QPoint(0, 0))
        left = rect.left() + frame.x() + 2
        top = rect.top() + frame.y() + 1
        right = rect.right() + frame.x() - 2
        bottom = rect.bottom() + frame.y() - 1
        accent = image.pixelColor((left + right) // 2, (top + bottom) // 2)
        expected = QColor(TOKENS["light"]["accent"]).lightness()
        self.assertLessEqual(abs(accent.lightness() - expected), 12,
                             "selected row should use the charcoal accent")
        for name, (x, y) in (
            ("top-left", (left, top)),
            ("top-right", (right, top)),
            ("bottom-left", (left, bottom)),
            ("bottom-right", (right, bottom)),
        ):
            self.assertFalse(_same(image.pixelColor(x, y), accent, 24),
                             f"selected row {name} is square")
        view.hide()

    def test_segmented_group_outer_corners_are_rounded(self) -> None:
        ThemeManager(self.app, "light").apply()
        parent = Matte()
        group = C.Segmented(["搜题", "助手", "快速对话"])
        layout = QVBoxLayout(parent)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(group)
        parent.resize(group.sizeHint())
        parent.show()
        self.app.processEvents()
        image = parent.grab().toImage()
        point = group.mapTo(parent, QPoint(0, 0))
        width, height = group.width(), group.height()
        for name, (x, y) in (
            ("top-left", (point.x(), point.y())),
            ("top-right", (point.x() + width - 1, point.y())),
            ("bottom-left", (point.x(), point.y() + height - 1)),
            ("bottom-right", (point.x() + width - 1, point.y() + height - 1)),
        ):
            self.assertTrue(_same(image.pixelColor(x, y), MATTE, 8),
                            f"segmented group {name} is square")
        parent.hide()


if __name__ == "__main__":
    unittest.main()


def tearDownModule() -> None:
    cleanup_qtwidgets()
