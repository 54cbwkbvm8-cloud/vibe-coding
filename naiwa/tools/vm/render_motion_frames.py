"""Render deterministic motion frames for GIFs and contact sheets."""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_SCALE_FACTOR", "1")
os.environ["NAIWA_PAGE_MOTION"] = "1"
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "app" / "src"))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QFontDatabase  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from ai_quiz_overlay.services.conversation_store import ConversationStore  # noqa: E402
from ai_quiz_overlay.ui.chat.input_bar import ChatInputBar, SendButton  # noqa: E402
from ai_quiz_overlay.ui.design import components as C  # noqa: E402
from ai_quiz_overlay.ui.design.motion import MotionService  # noqa: E402
from ai_quiz_overlay.ui.design.theme_manager import ThemeManager  # noqa: E402
from ai_quiz_overlay.ui.main_window import MainWindow  # noqa: E402


def host(widget: QWidget, width: int, height: int) -> QWidget:
    frame = QWidget()
    frame.setObjectName("Root")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(12, 12, 12, 12)
    layout.addWidget(widget)
    frame.resize(width, height)
    frame.show()
    QApplication.processEvents()
    return frame


def capture(widget: QWidget, out: Path, name: str, count: int = 12,
            advance: int = 20, before=lambda _i: None) -> None:
    folder = out / name
    folder.mkdir(parents=True, exist_ok=True)
    service = MotionService.instance()
    for i in range(count):
        before(i)
        QApplication.processEvents()
        widget.grab().save(str(folder / f"{i:02d}.png"))
        if i < count - 1:
            service.advance(advance)


def main() -> int:
    app = QApplication.instance() or QApplication([])
    for font in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\msyhbd.ttc"):
        if Path(font).exists():
            QFontDatabase.addApplicationFont(font)
    ThemeManager(app, "light").apply()
    service = MotionService.instance()
    service.set_mode("on")
    service.use_test_clock(True)
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("motion-frames")
    out.mkdir(parents=True, exist_ok=True)

    switch = C.Switch(False)
    frame = host(switch, 180, 64)
    switch.setChecked(True)
    capture(frame, out, "switch")
    frame.hide()
    service.finish_all()
    frame.deleteLater()
    QApplication.processEvents()

    segmented = C.Segmented(["浅色", "深色", "跟随系统"])
    frame = host(segmented, 460, 80)
    segmented._group.button(2).click()
    capture(frame, out, "segmented")
    frame.hide()
    service.finish_all()
    frame.deleteLater()
    QApplication.processEvents()

    send = SendButton()
    frame = host(send, 84, 84)
    send.set_busy(True)
    capture(frame, out, "send-stop")
    frame.hide()
    service.finish_all()
    frame.deleteLater()
    QApplication.processEvents()

    icon = C.LineIconButton("settings", "设置")
    frame = host(icon, 72, 72)
    MotionService.instance().animate(
        f"icon-hover-{id(icon)}", 1.0, icon._set_hover,
        duration_key="fast", easing="standard",
    )
    capture(frame, out, "icon-hover")
    frame.hide()
    service.finish_all()
    frame.deleteLater()
    QApplication.processEvents()

    scroll = C.SmoothScrollArea()
    body = QWidget()
    body.setMinimumHeight(900)
    QVBoxLayout(body).addWidget(QLabel("滚动内容"))
    scroll.setWidget(body)
    scroll.setWidgetResizable(True)
    frame = host(scroll, 420, 320)
    bar = scroll.verticalScrollBar()
    MotionService.instance().animate_value(
        "demo-scroll", 0, bar.maximum(),
        lambda value: bar.setValue(int(round(value))),
        duration_key="fast", easing="standard",
    )
    capture(frame, out, "smooth-scroll")
    frame.hide()
    service.finish_all()
    frame.deleteLater()
    QApplication.processEvents()

    bar = ChatInputBar()
    frame = host(bar, 760, 180)
    MotionService.instance().animate_value(
        "composer-demo", bar.input.height(), 94,
        lambda value: bar.input.setFixedHeight(int(round(value))),
        duration_key="fast", easing="standard",
    )
    capture(frame, out, "composer-height")
    frame.hide()
    service.finish_all()
    frame.deleteLater()
    QApplication.processEvents()

    window = MainWindow(ConversationStore())
    window.resize(1000, 720)
    window.show()
    QApplication.processEvents()
    window.grab().save(str(out / "window-base.png"))
    window.grab().save(str(out / "theme-light.png"))
    window.hide()
    dark_window = MainWindow(ConversationStore())
    dark_window.resize(1000, 720)
    dark_window.set_theme_mode("dark")
    dark_window.show()
    QApplication.processEvents()
    dark_window.grab().save(str(out / "theme-dark.png"))
    dark_window.hide()
    ThemeManager(app, "light").apply()

    settings = MainWindow(ConversationStore())
    settings.resize(1100, 760)
    settings.show()
    settings.show_settings_page()
    settings.settings_panel._select_page(0)
    QApplication.processEvents()
    settings.settings_panel._select_page(3)
    folder = out / "settings-nav"
    folder.mkdir(parents=True, exist_ok=True)
    for i in range(12):
        settings.grab().save(str(folder / f"{i:02d}.png"))
        service.advance(20)
    service.finish_all()
    QApplication.processEvents()
    settings.grab().save(str(folder / "11.png"))
    settings.hide()

    page_window = MainWindow(ConversationStore())
    page_window.resize(1100, 760)
    page_window.show()
    page_window.show_settings_page()
    page_window.settings_panel._select_page(0)
    QApplication.processEvents()
    page_window.settings_panel._select_page(3)
    folder = out / "settings-page"
    folder.mkdir(parents=True, exist_ok=True)
    for i in range(12):
        page_window.grab().save(str(folder / f"{i:02d}.png"))
        service.advance(20)
    service.finish_all()
    QApplication.processEvents()
    page_window.grab().save(str(folder / "11.png"))
    page_window.hide()

    narrow = MainWindow(ConversationStore())
    narrow.resize(680, 680)
    narrow.show()
    QApplication.processEvents()
    folder = out / "sidebar-overlay"
    folder.mkdir(parents=True, exist_ok=True)
    narrow._open_sidebar_overlay()
    for i in range(12):
        QTest.qWait(16)
        narrow.grab().save(str(folder / f"{i:02d}.png"))
    narrow.hide()

    dialog = C.Dialog("提示", "这是一个对话框淡入示例。")
    dialog.show()
    QTest.qWait(30)
    dialog.grab().save(str(out / "dialog.png"))
    dialog.hide()
    print("FRAMES_DONE", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
