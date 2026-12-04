"""Render Composer chips, consent/details dialogs, drop hint and settings."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import (QColor, QFont, QFontDatabase, QImage, QPainter,
                           QPixmap)
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QVBoxLayout,
    QWidget,
)

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "app" / "src"))

from ai_quiz_overlay.config import AppConfig  # noqa: E402
from ai_quiz_overlay.services.attachment_session import AttachmentDraft  # noqa: E402
from ai_quiz_overlay.services.conversation_store import ConversationStore  # noqa: E402
from ai_quiz_overlay.services.file_attachments import Attachment  # noqa: E402
from ai_quiz_overlay.services.deepseek_pricing import estimate_input_cost  # noqa: E402
from ai_quiz_overlay.ui.chat.attachment_manager import AttachmentManager  # noqa: E402
from ai_quiz_overlay.ui.chat.attachment_ui import (  # noqa: E402
    AttachmentConsentDialog,
    AttachmentDetailsDialog,
)
from ai_quiz_overlay.ui.chat.input_bar import ChatInputBar  # noqa: E402
from ai_quiz_overlay.ui.design.motion import MotionService  # noqa: E402
from ai_quiz_overlay.ui.design.theme import TOKENS  # noqa: E402
from ai_quiz_overlay.ui.design.theme_manager import ThemeManager  # noqa: E402
from ai_quiz_overlay.ui.design.window import render_window_preview  # noqa: E402
from ai_quiz_overlay.ui.main_window import MainWindow  # noqa: E402


def _fonts() -> None:
    for font in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\msyhbd.ttc"):
        if Path(font).exists():
            QFontDatabase.addApplicationFont(font)


def _drafts() -> list[AttachmentDraft]:
    ready = AttachmentDraft(
        id="a1", path="C:/fake/作业说明.txt", name="作业说明.txt",
        size_bytes=12 * 1024, status="ready",
        attachment=Attachment(
            name="作业说明.txt", kind="text", mime_type="text/plain",
            text="example", size_bytes=12 * 1024, token_estimate=640),
    )
    pdf = AttachmentDraft(
        id="a2", path="C:/fake/课程报告.pdf", name="课程报告.pdf",
        size_bytes=2_100_000, status="ready",
        attachment=Attachment(
            name="课程报告.pdf", kind="document",
            mime_type="application/pdf", text="pdf", size_bytes=2_100_000,
            token_estimate=3200, truncated=True),
    )
    error = AttachmentDraft(
        id="a3", path="C:/fake/tool.bin", name="tool.bin",
        size_bytes=90_000, status="error", error_code="unsupported_format")
    parsing = AttachmentDraft(
        id="a4", path="C:/fake/数据.csv", name="数据.csv",
        size_bytes=400_000, status="parsing")
    return [ready, pdf, error, parsing]


def _composer_image(theme: str) -> QImage:
    colors = TOKENS[theme]
    host = QWidget()
    host.setObjectName("Root")
    host.setStyleSheet(f"QWidget#Root {{ background: {colors['bg']}; }}")
    layout = QVBoxLayout(host)
    layout.setContentsMargins(24, 18, 24, 18)
    bar = ChatInputBar()
    bar.setFixedWidth(860)
    layout.addWidget(bar)
    manager = AttachmentManager(consent_version=1)
    manager._drafts = _drafts()
    bar.set_attachment_manager(manager)
    from datetime import datetime
    from ai_quiz_overlay.services.deepseek_pricing import BEIJING
    peak = datetime(2026, 11, 23, 10, 0, tzinfo=BEIJING)
    bar.set_cost_estimator(
        lambda tokens: estimate_input_cost(tokens, "deepseek-flash", when=peak))
    manager.changed.emit()
    from PySide6.QtTest import QTest
    QTest.qWait(260)
    host.resize(920, 300)
    host.show()
    QApplication.processEvents()
    MotionService.instance().finish_all()
    QApplication.processEvents()
    image = host.grab().toImage()
    host.hide()
    host.deleteLater()
    return image


def _dialog_image(dialog, theme: str) -> QImage:
    dialog.show()
    QApplication.processEvents()
    MotionService.instance().finish_all()
    QApplication.processEvents()
    image = dialog.grab().toImage()
    dialog.hide()
    dialog.deleteLater()
    return image


def _to_pixmap(image: QImage, width: int | None = None) -> QPixmap:
    if width is not None:
        image = image.scaledToWidth(
            width, Qt.TransformationMode.SmoothTransformation)
    image.setDevicePixelRatio(1.0)
    return QPixmap.fromImage(image)


def _sheet(theme: str, composer, details, consent, overlay, settings) -> QImage:
    colors = TOKENS[theme]
    width = 1900
    height = 1500
    image = QImage(width, height, QImage.Format.Format_ARGB32)
    image.fill(QColor(colors["bg"]))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    font = QFont("Microsoft YaHei UI")
    font.setPixelSize(16)
    font.setBold(True)
    painter.setFont(font)
    painter.setPen(QColor(colors["text"]))
    painter.drawText(24, 30, "Composer 附件芯片")
    painter.drawPixmap(24, 44, _to_pixmap(composer, 900))
    painter.drawText(24, 340, "附件详情")
    painter.drawPixmap(24, 354, _to_pixmap(details))
    painter.drawText(620, 340, "首次同意")
    painter.drawPixmap(620, 354, _to_pixmap(consent))
    painter.drawText(24, 760, "拖放提示")
    painter.drawPixmap(24, 774, _to_pixmap(overlay, 940))
    painter.drawText(1000, 30, "设置 · 文件")
    painter.drawPixmap(1000, 44, _to_pixmap(settings, 880))
    painter.end()
    return image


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
    colors = TOKENS[args.theme]

    composer = _composer_image(args.theme)
    details = _dialog_image(
        AttachmentDetailsDialog(_drafts()[0]), args.theme)
    consent = _dialog_image(AttachmentConsentDialog(), args.theme)

    window = MainWindow(ConversationStore())
    window.resize(1100, 760)
    window.load_api_settings(
        AppConfig(theme=args.theme, attachment_consent_version=1), None)
    window.show()
    QApplication.processEvents()
    window.drop_overlay.show_hint()
    MotionService.instance().finish_all()
    QApplication.processEvents()
    overlay = render_window_preview(window, args.theme)
    window.hide()
    window.deleteLater()
    QApplication.processEvents()

    settings = MainWindow(ConversationStore())
    settings.resize(1100, 760)
    settings.load_api_settings(
        AppConfig(theme=args.theme, attachment_consent_version=1), None)
    settings.show()
    QApplication.processEvents()
    settings.show_settings_page()
    settings.settings_panel._select_page(3)
    MotionService.instance().finish_all()
    QApplication.processEvents()
    scroll = settings.settings_panel.scroll_areas[3]
    scroll.ensureWidgetVisible(
        settings.settings_panel.attachment_consent_label, 0, 120)
    QApplication.processEvents()
    settings_image = render_window_preview(settings, args.theme)
    settings.hide()
    settings.deleteLater()
    QApplication.processEvents()

    composer.save(str(out / f"composer-{args.theme}.png"), "PNG")
    details.save(str(out / f"details-{args.theme}.png"), "PNG")
    consent.save(str(out / f"consent-{args.theme}.png"), "PNG")
    overlay.save(str(out / f"overlay-{args.theme}.png"), "PNG")
    settings_image.save(str(out / f"settings-{args.theme}.png"), "PNG")
    print("SAVED", out, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())