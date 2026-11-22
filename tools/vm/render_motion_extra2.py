"""Frames for window scale, screenshot preview, status pulse and scrim."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFontDatabase, QImage, QPainter
from PySide6.QtWidgets import QApplication, QWidget

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "app" / "src"))

from ai_quiz_overlay.ui.chat.controls import StatusDot  # noqa: E402
from ai_quiz_overlay.ui.design.motion import MotionService  # noqa: E402
from ai_quiz_overlay.ui.design.scrim import ModalScrim  # noqa: E402
from ai_quiz_overlay.ui.design.theme_manager import ThemeManager  # noqa: E402
from ai_quiz_overlay.ui.design.window_scale import animate_window_scale  # noqa: E402
from ai_quiz_overlay.ui.screenshot_preview import ScreenshotPreview  # noqa: E402


def _fonts() -> None:
    for font in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\msyhbd.ttc"):
        if Path(font).exists():
            QFontDatabase.addApplicationFont(font)


def _save(widget, out: Path, name: str) -> None:
    QApplication.processEvents()
    widget.grab().save(str(out / f"{name}.png"), "PNG")
    print("SAVED", name, flush=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    app = QApplication.instance() or QApplication([])
    _fonts()
    ThemeManager(app, "light").apply()
    service = MotionService.instance()
    service.set_mode("on")
    service.use_test_clock(True)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    host = QWidget()
    host.setStyleSheet("background: #ECEAE6;")
    host.resize(440, 320)
    host.show()
    QApplication.processEvents()

    widget = QWidget(host)
    widget.setStyleSheet("background: #F9F7F3; border: 1px solid #DBD7D0;")
    widget.setGeometry(20, 40, 400, 240)
    animate_window_scale(widget)
    previous = 0
    for elapsed in (0, 40, 90, 160):
        service.advance(elapsed - previous)
        previous = elapsed
        _save(host, out, f"window-scale-{elapsed}")
    service.finish_all()
    widget.deleteLater()

    preview = ScreenshotPreview()
    preview.setParent(host)
    preview.move(20, 260)
    image = QImage(240, 140, QImage.Format.Format_ARGB32)
    image.fill(QColor("#BFC7D2"))
    preview.set_image(image)
    previous = 0
    for elapsed in (0, 40, 120):
        service.advance(elapsed - previous)
        previous = elapsed
        _save(host, out, f"screenshot-preview-{elapsed}")
    service.finish_all()
    preview.deleteLater()

    dot = StatusDot()
    dot.setParent(host)
    dot.move(20, 20)
    dot.show()
    dot.set_state("thinking")
    for index, phase in enumerate((0.0, 0.33, 0.66)):
        dot._phase = phase
        dot.update()
        _save(host, out, f"status-pulse-{index}")
    dot.deleteLater()

    dim = QWidget(host)
    dim.setGeometry(0, 0, 440, 320)
    dim.setStyleSheet("background: #ECEAE6;")
    dim.show()
    scrim = ModalScrim(dim)
    scrim.show_fade()
    previous = 0
    for elapsed in (0, 40, 120):
        service.advance(elapsed - previous)
        previous = elapsed
        _save(dim, out, f"dialog-scrim-{elapsed}")
    service.finish_all()
    scrim.hide()
    dim.deleteLater()
    service.use_test_clock(False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())