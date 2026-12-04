"""Deterministic frames for message enter, thinking dots, scroll button, dialog."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QImage, QPainter
from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "app" / "src"))

from ai_quiz_overlay.ui.chat.message_view import (  # noqa: E402
    ChatMessageList,
    MessageBubble,
)
from ai_quiz_overlay.ui.design.components import Dialog  # noqa: E402
from ai_quiz_overlay.ui.design.motion import MotionService  # noqa: E402
from ai_quiz_overlay.ui.design.theme import TOKENS  # noqa: E402
from ai_quiz_overlay.ui.design.theme_manager import ThemeManager  # noqa: E402


def _fonts() -> None:
    for font in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\msyhbd.ttc"):
        if Path(font).exists():
            QFontDatabase.addApplicationFont(font)


def _page(theme: str, size=(460, 260)) -> QWidget:
    page = QWidget()
    page.setObjectName("MotionPage")
    page.resize(*size)
    page.setStyleSheet(
        f"QWidget#MotionPage {{ background: {TOKENS[theme]['bg']}; }}")
    layout = QVBoxLayout(page)
    layout.setContentsMargins(20, 20, 20, 20)
    page._layout = layout
    page.show()
    QApplication.processEvents()
    return page


def _save(page: QWidget, out: Path, name: str) -> None:
    QApplication.processEvents()
    page.grab().save(str(out / f"{name}.png"), "PNG")
    print("SAVED", name, flush=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--theme", choices=["light", "dark"], default="light")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    app = QApplication.instance() or QApplication([])
    _fonts()
    ThemeManager(app, args.theme).apply()
    service = MotionService.instance()
    service.set_mode("on")
    service.use_test_clock(True)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    # Message enter.
    page = _page(args.theme)
    bubble = MessageBubble("user", "你好，这是一条刚到达的消息")
    page._layout.addWidget(bubble)
    page._layout.addStretch(1)
    page.show()
    QApplication.processEvents()
    previous = 0
    for elapsed in (0, 30, 70, 140):
        service.advance(elapsed - previous)
        previous = elapsed
        _save(page, out, f"message-enter-{elapsed}")
    service.finish_all()
    page.hide()
    page.deleteLater()

    # Thinking dots at three phases.
    page = _page(args.theme)
    thinking = MessageBubble("assistant", "")
    page._layout.addWidget(thinking)
    page._layout.addStretch(1)
    page.show()
    QApplication.processEvents()
    service.finish_all()
    dots = thinking._thinking
    for index, phase in enumerate((0.0, 0.33, 0.66)):
        dots._phase = phase
        dots.update()
        _save(page, out, f"thinking-{index}")
    thinking.hide()
    page.hide()
    page.deleteLater()

    # Scroll button.
    page = _page(args.theme, (520, 300))
    view = ChatMessageList()
    view.resize(460, 240)
    page._layout.addWidget(view)
    view.show()
    QApplication.processEvents()
    for index in range(10):
        view.add_user(f"第 {index} 条消息")
    QApplication.processEvents()
    service.finish_all()
    view.verticalScrollBar().setValue(0)
    QApplication.processEvents()
    service.advance(0)
    _save(page, out, "scroll-button-0")
    service.advance(60)
    _save(page, out, "scroll-button-1")
    service.advance(80)
    _save(page, out, "scroll-button-2")
    view.hide()
    page.hide()
    page.deleteLater()

    # Dialog scale.
    dialog = Dialog("标题", "对话框缩放与淡入")
    dialog.resize(460, 260)
    dialog.show()
    QApplication.processEvents()
    previous = 0
    for elapsed in (0, 60, 180):
        service.advance(elapsed - previous)
        previous = elapsed
        image = dialog.grab().toImage()
        image.save(str(out / f"dialog-scale-{elapsed}.png"), "PNG")
        print("SAVED dialog", elapsed, flush=True)
    dialog.hide()
    dialog.deleteLater()
    service.use_test_clock(False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())