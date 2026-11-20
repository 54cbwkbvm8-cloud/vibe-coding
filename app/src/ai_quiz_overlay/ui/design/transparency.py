"""20% background transparency on light and dark desktops."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QPainter, QPen
from PySide6.QtWidgets import QApplication, QWidget

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from ai_quiz_overlay.ui.design.radius import BASE_RADIUS
from ai_quiz_overlay.ui.design.theme import TOKENS


class TransparencyDemo(QWidget):
    def __init__(self, dark_desktop: bool) -> None:
        super().__init__()
        self.dark_desktop = dark_desktop
        self.resize(760, 460)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        desktop = QColor("#1B1B1B" if self.dark_desktop else "#E8E8E8")
        painter.fillRect(self.rect(), desktop)
        grid = QColor("#2A2A2A" if self.dark_desktop else "#DADADA")
        painter.setPen(QPen(grid, 1))
        for x in range(0, self.width(), 40):
            painter.drawLine(x, 0, x, self.height())
        for y in range(0, self.height(), 40):
            painter.drawLine(0, y, self.width(), y)

        mode = "dark" if self.dark_desktop else "light"
        colors = TOKENS[mode]
        panel = QRectF(80, 70, 600, 320)
        background = QColor(colors["bg"])
        background.setAlphaF(0.20)
        painter.setBrush(background)
        painter.setPen(QPen(QColor(colors["border"]), 1))
        painter.drawRoundedRect(panel, BASE_RADIUS, BASE_RADIUS)

        # Readability backing for text (opaque surface, not affected by opacity)
        text_panel = panel.adjusted(24, 24, -24, -24)
        backing = QColor(colors["surface"])
        backing.setAlphaF(0.72 if self.dark_desktop else 0.86)
        painter.setBrush(backing)
        painter.setPen(QPen(QColor(colors["border"]), 1))
        painter.drawRoundedRect(text_panel, BASE_RADIUS, BASE_RADIUS)

        painter.setPen(QColor(colors["text"]))
        font = QFont("Microsoft YaHei UI", 14)
        painter.setFont(font)
        painter.drawText(text_panel.adjusted(16, 16, -16, -16),
                         Qt.TextFlag.TextWordWrap,
                         "窗口背景层 20%（越透明数值越小）\n"
                         "文字、图标、按钮始终不透明\n"
                         "低透明度自动加可读性衬底\n"
                         "桌面背景仅用于示意")
        painter.end()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    app = QApplication.instance() or QApplication([])
    for font in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\msyhbd.ttc"):
        if Path(font).exists():
            QFontDatabase.addApplicationFont(font)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for name, dark in (("transparency-light-desktop", False), ("transparency-dark-desktop", True)):
        widget = TransparencyDemo(dark)
        widget.show()
        app.processEvents()
        widget.grab().save(str(out / f"{name}.png"))
        widget.hide()
        print("SAVED " + str(out / f"{name}.png"), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())