"""Render default vs custom avatars at 28/36 px for 1x, 2x and 3x."""

from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path
from unittest import mock

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QImage, QPainter, QPen
from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "app" / "src"))

from ai_quiz_overlay.branding import asset_path  # noqa: E402
from ai_quiz_overlay.config import AppConfig, PersonalizationConfig  # noqa: E402
from ai_quiz_overlay.personalization_runtime import (  # noqa: E402
    BrandRuntime,
    set_brand_runtime,
)
from ai_quiz_overlay.services.conversation_store import ConversationStore  # noqa: E402
from ai_quiz_overlay.ui.design.window import render_window_preview  # noqa: E402
from ai_quiz_overlay.ui.main_window import MainWindow  # noqa: E402
from ai_quiz_overlay.services import personalization_assets  # noqa: E402
from ai_quiz_overlay.services.personalization_assets import (  # noqa: E402
    PersonalizationAssetDraft,
)
from ai_quiz_overlay.ui.brand_assets import (  # noqa: E402
    naiwa_avatar_pixmap,
    title_logo_pixmap,
    user_avatar_pixmap,
)
from ai_quiz_overlay.ui.chat.avatar import Avatar  # noqa: E402
from ai_quiz_overlay.ui.design.theme import TOKENS  # noqa: E402
from ai_quiz_overlay.ui.design.theme_manager import ThemeManager  # noqa: E402


def _fonts() -> None:
    for font in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\msyhbd.ttc"):
        if Path(font).exists():
            QFontDatabase.addApplicationFont(font)


def _user_image() -> QImage:
    image = QImage(720, 720, QImage.Format.Format_ARGB32)
    image.fill(QColor("#7C8FA5"))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#F4F1EB"))
    painter.drawEllipse(QRectF(270, 150, 180, 180))
    painter.drawEllipse(QRectF(170, 370, 380, 300))
    painter.end()
    return image


def _naiwa_image() -> QImage:
    image = QImage(720, 720, QImage.Format.Format_ARGB32)
    image.fill(QColor("#B9C6A8"))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#33413A"))
    painter.drawEllipse(QRectF(170, 210, 110, 110))
    painter.drawEllipse(QRectF(440, 210, 110, 110))
    painter.setBrush(QColor("#3E5148"))
    painter.drawRoundedRect(QRectF(230, 420, 260, 70), 35, 35)
    painter.end()
    return image


def _stage(directory: Path) -> tuple[Path, Path]:
    with mock.patch.object(
        personalization_assets,
        "personalization_directory",
        return_value=directory,
    ):
        draft = PersonalizationAssetDraft()
        user = draft.stage_avatar("user", _user_image())
        naiwa = draft.stage_avatar("naiwa", _naiwa_image())
        draft.commit()
    return directory / user, directory / naiwa


def _pixmap(widget: Avatar):
    widget.show()
    QApplication.processEvents()
    pixmap = widget.grab()
    widget.hide()
    return pixmap


def _label(painter: QPainter, x: int, y: int, w: int, text: str,
           color: str, size: int) -> None:
    font = QFont("Microsoft YaHei UI")
    font.setPixelSize(size)
    painter.setFont(font)
    painter.setPen(QColor(color))
    painter.drawText(
        QRectF(x, y, w, size * 1.8),
        Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
        text,
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--theme", choices=["light", "dark"], required=True)
    parser.add_argument("--scale", type=int, choices=[1, 2, 3], default=1)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    app = QApplication.instance() or QApplication([])
    _fonts()
    manager = ThemeManager(app, args.theme)
    manager.apply()
    colors = TOKENS[args.theme]
    scale = args.scale
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        user_path, naiwa_path = _stage(root / "assets")
        set_brand_runtime(
            BrandRuntime(
                interface_name="奶蛙",
                software_name="奶蛙",
                app_icon_path=asset_path("brand", "app_icon.ico"),
                title_logo_path=None,
                ball_image_path=None,
                background_path=None,
                background_mode="cover",
                background_blur=0,
                background_dim=40,
                revision=1,
                user_avatar_path=user_path,
                naiwa_avatar_path=naiwa_path,
            )
        )

        rows = (
            ("默认 · 我的", lambda size: Avatar(
                "", size, icon="person")),
            ("自定义 · 我的", lambda size: Avatar(
                "", size, pixmap=user_avatar_pixmap(size))),
            ("默认 · 奶蛙", lambda size: Avatar(
                "", size, pixmap=title_logo_pixmap(size))),
            ("自定义 · 奶蛙", lambda size: Avatar(
                "", size, pixmap=naiwa_avatar_pixmap(size))),
        )
        sizes = (28, 36)
        cell_w, cell_h = 210, 92
        label_w, header_h = 180, 76
        width = label_w + cell_w * len(sizes) + 280
        height = header_h + cell_h * len(rows) + 40
        sheet = QImage(width * scale, height * scale,
                       QImage.Format.Format_ARGB32)
        sheet.fill(QColor(colors["bg"]))
        painter = QPainter(sheet)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.scale(scale, scale)
        _label(painter, 20, 12, width, "头像 28 / 36 · 1x 2x 3x 清晰度",
               colors["text"], 16)
        for index, size in enumerate(sizes):
            _label(painter, label_w + index * cell_w, 44, cell_w,
                   f"{size} px", colors["textMuted"], 13)
        for row_index, (title, factory) in enumerate(rows):
            y = header_h + row_index * cell_h
            _label(painter, 20, y + 30, label_w - 10, title,
                   colors["text"], 14)
            for index, size in enumerate(sizes):
                widget = factory(size)
                pixmap = _pixmap(widget)
                painter.drawPixmap(
                    label_w + index * cell_w + 70,
                    y + 26,
                    pixmap,
                )
                widget.deleteLater()
        painter.setPen(QColor(colors["textMuted"]))
        font = QFont("Microsoft YaHei UI")
        font.setPixelSize(13)
        painter.setFont(font)
        painter.drawText(
            QRectF(label_w + cell_w * len(sizes) + 20,
                   header_h + 30, 250, 80),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop,
            "28 / 36 px 为实际显示尺寸；\n1x / 2x / 3x 三张表分别\n对应 100% / 200% / 300%。",
        )
        painter.end()
        path = out / f"avatars-{args.scale}x-{args.theme}.png"
        sheet.save(str(path), "PNG")
        print("SAVED", path, flush=True)

        if scale == 1:
            import ai_quiz_overlay.personalization_runtime as runtime_module
            with mock.patch.object(
                personalization_assets,
                "personalization_directory",
                return_value=root / "assets",
            ), mock.patch.object(
                runtime_module,
                "personalization_directory",
                return_value=root / "assets",
            ):
                window = MainWindow(ConversationStore())
                window.resize(1100, 760)
                config = AppConfig(
                    theme=args.theme,
                    personalization=PersonalizationConfig(
                        user_avatar_asset=user_path.name,
                        naiwa_avatar_asset=naiwa_path.name,
                    ),
                )
                window.load_api_settings(config, None)
                window.show()
                QApplication.processEvents()
                window.show_settings_page()
                window.settings_panel._select_page(4)
                from ai_quiz_overlay.ui.design.motion import MotionService
                MotionService.instance().finish_all()
                QApplication.processEvents()
                scroll = window.settings_panel.scroll_areas[4]
                scroll.ensureWidgetVisible(
                    window.settings_panel.avatar_previews["user_avatar"],
                    0, 120)
                QApplication.processEvents()
                image = render_window_preview(window, args.theme)
                settings_path = out / f"settings-avatars-{args.theme}.png"
                image.save(str(settings_path), "PNG")
                print("SAVED", settings_path, flush=True)
                window.hide()
                window.deleteLater()
                QApplication.processEvents()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())