"""Render the three soft-control presets from production widgets.

One process handles one preset and one theme because QT_SCALE_FACTOR is fixed
when QApplication starts. The composer strip is cropped from the real window.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from PySide6.QtCore import QPoint, QRect
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import (QApplication, QFrame, QHBoxLayout, QLabel,
                               QSizePolicy, QVBoxLayout)

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "app" / "src"))
sys.path.insert(0, str(ROOT / "tools" / "vm"))

from render_main_window import build_state  # noqa: E402

from ai_quiz_overlay.config import AppConfig  # noqa: E402
from ai_quiz_overlay.services.conversation_store import ConversationStore  # noqa: E402
from ai_quiz_overlay.ui.design import theme  # noqa: E402
from ai_quiz_overlay.ui.design.motion import MotionService  # noqa: E402
from ai_quiz_overlay.ui.design.theme_manager import ThemeManager  # noqa: E402
from ai_quiz_overlay.ui.design.window import render_window_preview  # noqa: E402
from ai_quiz_overlay.ui.main_window import MainWindow  # noqa: E402

STATES = ("default", "hover", "pressed", "focus", "attached")
SLUGS = {"qing": "轻", "gengqing": "更轻", "jidan": "极淡"}


def _fonts() -> None:
    for font in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\msyhbd.ttc"):
        if Path(font).exists():
            QFontDatabase.addApplicationFont(font)


def _apply_legacy(path: Path) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    for mode in ("light", "dark"):
        colors = dict(data["color"][mode])
        # The old palette predates the soft-control tokens; map them onto its
        # own values so the "before" shot stays a faithful old-palette render.
        colors.setdefault("accentStrong", colors["accent"])
        colors.setdefault("accentStrongHover", colors["accentHover"])
        colors.setdefault("accentStrongPressed", colors["accentPressed"])
        colors.setdefault("field", colors["surfaceAlt"])
        colors.setdefault("fieldHover", colors["hover"])
        colors.setdefault("segmentSelected", colors["surfaceAlt"])
        colors.setdefault("switchThumb",
                          "#FFFFFF" if mode == "light" else "#F4F1EB")
        theme.TOKENS[mode] = colors


def _composer_style(composer: QFrame, state: str) -> None:
    colors = theme.TOKENS[_theme_mode()]
    if state == "hover":
        fill, border, width = colors["fieldHover"], colors["controlBorderHover"], 1
    elif state == "pressed":
        fill, border, width = colors["fieldHover"], colors["controlBorderHover"], 1
    elif state == "focus":
        fill, border, width = colors["field"], colors["focus"], 2
    else:
        fill, border, width = colors["field"], colors["controlBorder"], 1
    composer.setStyleSheet(
        "QFrame#Composer {"
        f"background: {fill}; border: {width}px solid {border};"
        "border-radius: 14px; }"
    )


def _theme_mode() -> str:
    return _theme_mode.mode  # type: ignore[attr-defined]


def _chip(colors: dict) -> QFrame:
    chip = QFrame()
    chip.setObjectName("AttachmentChipPreview")
    chip.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
    chip.setStyleSheet(
        "QFrame#AttachmentChipPreview {"
        f"background: {colors['control']};"
        f"border: 1px solid {colors['controlBorder']};"
        "border-radius: 10px; }"
        "QLabel { background: transparent; border: none; }"
    )
    row = QHBoxLayout(chip)
    row.setContentsMargins(10, 6, 8, 6)
    row.setSpacing(8)
    kind = QLabel("TXT")
    kind.setStyleSheet(
        f"color: {colors['textMuted']}; font-size: 11px; font-weight: 600;"
    )
    name = QLabel("作业说明.txt · 12 KB")
    name.setStyleSheet(f"color: {colors['text']}; font-size: 12px;")
    status = QLabel("解析完成 · 约 640 tokens")
    status.setStyleSheet(f"color: {colors['textMuted']}; font-size: 11px;")
    close = QLabel("×")
    close.setStyleSheet(f"color: {colors['textMuted']}; font-size: 14px;")
    for widget in (kind, name, status, close):
        row.addWidget(widget)
    row.addStretch(1)
    return chip


def _with_chip(window: MainWindow, on: bool) -> None:
    composer = window.input_bar.composer
    layout = composer.layout()
    existing = composer.findChild(QFrame, "AttachmentChipPreview")
    if on and existing is None:
        layout.insertWidget(0, _chip(theme.TOKENS[_theme_mode()]))
    elif not on and existing is not None:
        existing.deleteLater()


def render_main_and_settings(slug: str, mode: str, out: Path) -> None:
    preset = SLUGS[slug]
    manager = ThemeManager(QApplication.instance(), mode)
    manager.set_emphasis(preset)
    manager.apply()
    window = build_state("wide-sessions", mode)
    window.resize(1100, 760)
    QApplication.processEvents()
    MotionService.instance().finish_all()
    image = render_window_preview(window, mode)
    image.save(str(out / f"main-{slug}-{mode}.png"), "PNG")
    print("SAVED", out / f"main-{slug}-{mode}.png", flush=True)

    for state in STATES:
        _with_chip(window, state == "attached")
        _composer_style(window.input_bar.composer, state)
        QApplication.processEvents()
        MotionService.instance().finish_all()
        QApplication.processEvents()
        pixmap = window.grab()
        bar = window.input_bar.composer
        pos = bar.mapTo(window, QPoint(0, 0))
        scale = pixmap.devicePixelRatio() or 1.0
        rect = QRect(
            round((pos.x() - 22) * scale), round((pos.y() - 12) * scale),
            round((bar.width() + 44) * scale), round((bar.height() + 42) * scale),
        )
        pixmap.copy(rect).save(
            str(out / f"composer-{state}-{slug}-{mode}.png"), "PNG")
        print("SAVED", out / f"composer-{state}-{slug}-{mode}.png", flush=True)
    _with_chip(window, False)
    window.hide()
    window.deleteLater()
    QApplication.processEvents()

    settings = MainWindow(ConversationStore())
    settings.resize(1100, 760)
    settings.load_api_settings(
        AppConfig(theme=mode, control_emphasis=preset), None)
    settings.show()
    QApplication.processEvents()
    settings.show_settings_page()
    settings.settings_panel._select_page(2)  # Appearance
    MotionService.instance().finish_all()
    QApplication.processEvents()
    image = render_window_preview(settings, mode)
    image.save(str(out / f"settings-{slug}-{mode}.png"), "PNG")
    print("SAVED", out / f"settings-{slug}-{mode}.png", flush=True)
    settings.hide()
    settings.deleteLater()
    QApplication.processEvents()


def render_legacy(path: Path, mode: str, out: Path) -> None:
    _apply_legacy(path)
    manager = ThemeManager(QApplication.instance(), mode)
    manager.apply()
    window = build_state("wide-sessions", mode)
    window.resize(1100, 760)
    QApplication.processEvents()
    MotionService.instance().finish_all()
    render_window_preview(window, mode).save(
        str(out / f"main-before-{mode}.png"), "PNG")
    _composer_style(window.input_bar.composer, "default")
    QApplication.processEvents()
    bar = window.input_bar.composer
    pos = bar.mapTo(window, QPoint(0, 0))
    pixmap = window.grab()
    scale = pixmap.devicePixelRatio() or 1.0
    rect = QRect(
        round((pos.x() - 22) * scale), round((pos.y() - 12) * scale),
        round((bar.width() + 44) * scale), round((bar.height() + 42) * scale),
    )
    pixmap.copy(rect).save(
        str(out / f"composer-default-before-{mode}.png"), "PNG")
    window.hide()
    window.deleteLater()
    QApplication.processEvents()

    settings = MainWindow(ConversationStore())
    settings.resize(1100, 760)
    settings.load_api_settings(
        AppConfig(theme=mode, control_emphasis="更轻"), None)
    settings.show()
    QApplication.processEvents()
    settings.show_settings_page()
    settings.settings_panel._select_page(2)
    MotionService.instance().finish_all()
    QApplication.processEvents()
    render_window_preview(settings, mode).save(
        str(out / f"settings-before-{mode}.png"), "PNG")
    print("SAVED legacy", mode, flush=True)
    settings.hide()
    settings.deleteLater()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--preset", default="jidan", choices=list(SLUGS))
    parser.add_argument("--theme", choices=["light", "dark"], required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--legacy", default="")
    args = parser.parse_args()
    app = QApplication.instance() or QApplication([])
    _fonts()
    _theme_mode.mode = args.theme  # type: ignore[attr-defined]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    if args.legacy:
        render_legacy(Path(args.legacy), args.theme, out)
    else:
        render_main_and_settings(args.preset, args.theme, out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())