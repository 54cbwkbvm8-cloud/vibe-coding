"""Render restyled P4 dialogs on a neutral backdrop."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PySide6.QtCore import QRect
from PySide6.QtGui import QColor, QFontDatabase, QImage, QPainter, QPixmap
from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "app" / "src"))

from ai_quiz_overlay.ui.design.theme_manager import ThemeManager  # noqa: E402
from ai_quiz_overlay.ui.image_crop_dialog import ImageCropDialog  # noqa: E402
from ai_quiz_overlay.ui.official_web_dialog import OfficialWebRiskDialog  # noqa: E402
from ai_quiz_overlay.ui.screen_recognition_preview import ScreenRecognitionPreview  # noqa: E402
from ai_quiz_overlay.ui.screenshot_overlay import ScreenshotOverlay  # noqa: E402
from ai_quiz_overlay.ui.voice_model_dialog import VoiceModelDialog  # noqa: E402


def _fonts() -> None:
    for font in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\msyhbd.ttc"):
        if Path(font).exists():
            QFontDatabase.addApplicationFont(font)


def _grab(widget, out: Path, name: str) -> None:
    widget.show()
    QApplication.processEvents()
    widget.grab().save(str(out / f"{name}.png"), "PNG")
    widget.hide()
    widget.deleteLater()
    QApplication.processEvents()
    print("SAVED", name, flush=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--theme", choices=["light", "dark"], required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    app = QApplication.instance() or QApplication([])
    _fonts()
    ThemeManager(app, args.theme).apply()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    colors = ThemeManager(app).resolved()
    sample = QImage(900, 620, QImage.Format.Format_ARGB32)
    sample.fill(QColor("#BFC7D2"))
    painter = QPainter(sample)
    painter.setPen(QColor("#2B3440"))
    painter.drawText(40, 60, "示例截图 · 用于界面预览")
    painter.end()

    preview = ScreenRecognitionPreview()
    preview.show_for(sample, "请概括当前画面在做什么。", QRect(120, 100, 420, 320))
    _grab(preview, out, "screen-recognition")

    crop = ImageCropDialog(sample)
    _grab(crop, out, "image-crop")

    risk = OfficialWebRiskDialog(
        reading_only=True, require_countdown=False,
        require_confirmation=False)
    _grab(risk, out, "official-risk")

    voice = VoiceModelDialog()
    _grab(voice, out, "voice-model")

    screen = app.primaryScreen()
    pixmap = QPixmap.fromImage(sample.scaled(900, 620))
    overlay = ScreenshotOverlay(screen, pixmap)
    overlay.resize(900, 620)
    overlay._selection = QRect(160, 120, 420, 300)
    _grab(overlay, out, "screenshot-overlay")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())