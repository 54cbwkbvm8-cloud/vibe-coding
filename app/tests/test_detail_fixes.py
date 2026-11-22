"""Segmented row geometry, visible secondary controls, chip and dialog detail."""

from __future__ import annotations

import json
import math
import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from PySide6.QtCore import QPoint  # noqa: E402
from PySide6.QtWidgets import QApplication, QFrame, QLabel  # noqa: E402

from ai_quiz_overlay.services.attachment_session import AttachmentDraft  # noqa: E402
from ai_quiz_overlay.services.file_attachments import Attachment  # noqa: E402
from ai_quiz_overlay.ui.chat.attachment_ui import (  # noqa: E402
    AttachmentChip,
    AttachmentDetailsDialog,
)
from ai_quiz_overlay.ui.design.components import Dialog  # noqa: E402
from ai_quiz_overlay.ui.design.qss import build_qss  # noqa: E402
from ai_quiz_overlay.ui.design.theme import TOKENS  # noqa: E402
from ai_quiz_overlay.ui.design.theme_manager import ThemeManager  # noqa: E402
from ai_quiz_overlay.ui.settings_panel import SettingsPanel  # noqa: E402

TOKENS_PATH = PROJECT_ROOT / "src" / "ai_quiz_overlay" / "ui" / "design" / "tokens.json"
TOKENS_JSON = json.loads(TOKENS_PATH.read_text(encoding="utf-8"))


def _linear(c: int) -> float:
    value = c / 255.0
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def _oklch_l(value: str) -> float:
    value = value.lstrip("#")
    r, g, b = (_linear(int(value[i:i + 2], 16)) for i in (0, 2, 4))
    l = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b
    l, m, s = (math.copysign(abs(x) ** (1 / 3), x) for x in (l, m, s))
    return 0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s


class SegmentedRowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_tracks_are_36_inside_60_rows_and_clear_of_dividers(self) -> None:
        panel = SettingsPanel()
        panel.resize(1100, 760)
        panel.show()
        panel._select_page(2)
        self.app.processEvents()
        segments = [panel.theme_segmented, panel.motion_segmented,
                    panel.emphasis_segmented]
        rects = []
        for segment in segments:
            self.assertEqual(segment.height(), 36)
            row = segment.parentWidget()
            self.assertGreaterEqual(row.height(), 60)
            pos = segment.mapTo(panel, QPoint(0, 0))
            rect = segment.rect().translated(pos)
            row_pos = row.mapTo(panel, QPoint(0, 0))
            from PySide6.QtCore import QRect
            row_rect = QRect(row_pos, row.size())
            self.assertTrue(row_rect.contains(rect), (row_rect, rect))
            rects.append(rect)
        for divider in panel.findChildren(QFrame, "settingsRowDivider"):
            pos = divider.mapTo(panel, QPoint(0, 0))
            from PySide6.QtCore import QRect
            line = QRect(pos, divider.size())
            for rect in rects:
                self.assertFalse(rect.intersects(line), (rect, line))
        rects.sort(key=lambda r: r.top())
        for previous, current in zip(rects, rects[1:]):
            self.assertGreaterEqual(current.top() - previous.bottom(), 12,
                                    (previous, current))
        panel.hide()
        panel.deleteLater()


class DistinguishableControlTests(unittest.TestCase):
    def test_secondary_buttons_and_chips_are_visible(self) -> None:
        for theme in ("light", "dark"):
            colors = TOKENS_JSON["color"][theme]
            pairs = (
                ("secondary button", "control", "surface"),
                ("example chip", "surface", "bg"),
                ("attachment chip", "surfaceAlt", "field"),
            )
            for label, fill, background in pairs:
                diff = abs(_oklch_l(colors[fill]) - _oklch_l(colors[background]))
                self.assertGreaterEqual(diff, 0.029,
                                        f"{theme} {label} fill {diff:.4f}")

    def test_upper_bounds_still_hold(self) -> None:
        for theme in ("light", "dark"):
            colors = TOKENS_JSON["color"][theme]
            diff = abs(_oklch_l(colors["control"]) - _oklch_l(colors["surface"]))
            self.assertLessEqual(diff, 0.05, theme)


class ChipAndDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])
        ThemeManager(cls.app, "light").apply()

    def test_error_chip_is_neutral_second_line_and_readable(self) -> None:
        draft = AttachmentDraft(
            id="e1", path="C:/x/tool.bin", name="tool.bin",
            size_bytes=9000, status="error", error_code="unsupported")
        chip = AttachmentChip(draft)
        chip.show()
        self.app.processEvents()
        self.assertEqual(chip.height(), 46)
        self.assertGreaterEqual(chip.name_label.font().pixelSize(), 12)
        self.assertGreaterEqual(chip.meta.font().pixelSize(), 11)
        name_y = chip.name_label.mapTo(chip, QPoint(0, 0)).y()
        meta_y = chip.meta.mapTo(chip, QPoint(0, 0)).y()
        self.assertGreater(meta_y, name_y)
        self.assertEqual(chip.badge.property("state"), "error")
        self.assertEqual(chip.name_label.toolTip(), "tool.bin")
        qss = build_qss("light")
        self.assertIn('QFrame#AttachmentChip[state="error"]', qss)
        error_rule = qss.split('QFrame#AttachmentChip[state="error"]', 1)[1]
        error_rule = error_rule.split('}', 1)[0]
        self.assertIn(TOKENS["light"]["accent"], error_rule)
        self.assertNotIn(TOKENS["light"]["danger"], error_rule)
        chip.hide()
        chip.deleteLater()

    def test_dialog_typography_and_body_labels(self) -> None:
        dialog = Dialog("标题", "正文")
        title = dialog.findChild(QLabel, "dialogTitle")
        body = dialog.findChild(QLabel, "dialogBody")
        self.assertIsNotNone(title)
        self.assertIsNotNone(body)
        qss = build_qss("light")
        self.assertIn("QLabel#dialogTitle", qss)
        self.assertIn("font-size: 16px", qss.split("QLabel#dialogTitle", 1)[1])
        self.assertIn("QLabel#dialogBody", qss)
        self.assertIn("font-size: 13px", qss.split("QLabel#dialogBody", 1)[1])
        draft = AttachmentDraft(
            id="d1", path="C:/x/a.txt", name="a.txt", size_bytes=10,
            status="ready",
            attachment=Attachment(
                name="a.txt", kind="text", mime_type="text/plain",
                text="x", size_bytes=10, token_estimate=1),
        )
        details = AttachmentDetailsDialog(draft)
        labels = details.findChildren(QLabel, "dialogBody")
        self.assertTrue(labels)
        details.deleteLater()

    def test_user_bubble_uses_selected_accent(self) -> None:
        qss = build_qss("light")
        rule = qss.split("QFrame#UserBubble", 1)[1].split("}", 1)[0]
        self.assertIn(TOKENS["light"]["accent"], rule)
        self.assertNotIn(TOKENS["light"]["accentStrong"], rule)


if __name__ == "__main__":
    unittest.main()