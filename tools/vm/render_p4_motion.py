"""Save deterministic Windows widget frames for the final P4 motion review."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QCursor, QPainter, QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMenu, QToolTip, QVBoxLayout, QWidget
from shiboken6 import isValid

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "app" / "src"))

from ai_quiz_overlay.ui.chat.conversation_list import ConversationList
from ai_quiz_overlay.ui.design.components import Progress, Slider
from ai_quiz_overlay.ui.design.inputs import AnimatedComboBox
from ai_quiz_overlay.ui.design.motion import MotionService
from ai_quiz_overlay.ui.design.popup_motion import install_popup_motion
from ai_quiz_overlay.ui.design.theme import TOKENS
from ai_quiz_overlay.ui.design.theme_manager import ThemeManager
from ai_quiz_overlay.ui.main_window import MainWindow

FRAMES = (0, 45, 90, 180)


def frames(widget, out, name, *, background, popup=None, minimum=(460, 390)) -> bool:
    service = MotionService.instance()
    previous = 0
    scale = widget.devicePixelRatioF()
    width = max(widget.width(), minimum[0])
    height = max(widget.height(), minimum[1])
    captures = []
    heights = []
    popup_opacities = []
    popup_visible = False
    for elapsed in FRAMES:
        service.advance(elapsed - previous)
        previous = elapsed
        QApplication.processEvents()
        heights.append(widget.height())
        canvas = QPixmap(round(width * scale), round(height * scale))
        canvas.setDevicePixelRatio(scale)
        canvas.fill(background)
        foreground = widget.grab()
        painter = QPainter(canvas)
        try:
            painter.drawPixmap(0, 0, foreground)
            popup_visible = popup is not None and isValid(popup) and popup.isVisible()
            if popup_visible:
                opacity = popup.windowOpacity()
                popup_opacities.append(opacity)
                painter.setOpacity(opacity)
                point = widget.mapFromGlobal(popup.mapToGlobal(QPoint()))
                painter.drawPixmap(point, popup.grab())
        finally:
            painter.end()
        captures.append((elapsed, canvas))
    for elapsed, canvas in captures:
        output = out / f"{name}-{elapsed:03d}.png"
        if not canvas.save(str(output)):
            raise RuntimeError(f"Could not save {output.name}")
    service.finish_all()
    if name in ("compact", "expand"):
        ordered = sorted(heights, reverse=name == "compact")
        if heights != ordered or len(set(heights)) != len(FRAMES):
            raise RuntimeError(f"{name} skipped a native size frame: {heights}")
        print(f"{name} logical window heights: {heights}")
    if popup is not None and (
        not popup_opacities or popup_opacities[-1] != 1.0
        or not any(0.0 < value < 1.0 for value in popup_opacities)
    ):
        raise RuntimeError(f"{name} did not animate to full opacity: {popup_opacities}")
    print(f"PASS {name}, DPR {scale:g}")
    return popup_visible


def show(widget) -> None:
    widget.show()
    if not QTest.qWaitForWindowExposed(widget):
        raise RuntimeError("Preview window was not exposed")


def main(args: argparse.Namespace) -> int:
    app = QApplication([])
    app.setStyle("Fusion")
    app.setQuitOnLastWindowClosed(False)
    install_popup_motion(app)
    ThemeManager(app, args.theme).apply()
    service = MotionService.instance()
    service.set_mode("on")
    service.use_test_clock(True)
    out = args.out
    out.mkdir(parents=True, exist_ok=True)

    background = QColor(TOKENS[args.theme]['surfaceAlt'])
    window_size = (960, 680)
    window = MainWindow()
    window.set_theme_mode(args.theme)
    window.resize(946, 648)
    show(window)
    service.finish_all()
    window.toggle_compact_mode()
    frames(window, out, "compact", background=background, minimum=window_size)
    window.toggle_compact_mode()
    frames(window, out, "expand", background=background, minimum=window_size)
    window.resize(690, 648)
    frames(window, out, "sidebar-width", background=background, minimum=window_size)
    window.toggle_sidebar()
    frames(window, out, "sidebar-overlay", background=background, minimum=window_size)
    window.hide()

    host = QWidget()
    host.setObjectName("Root")
    host.resize(460, 350)
    layout = QVBoxLayout(host)
    rows = ConversationList()
    slider = Slider()
    slider.setRange(0, 100)
    progress = Progress()
    combo = AnimatedComboBox()
    combo.addItems(["浅色", "深色", "跟随系统"])
    for widget in (rows, slider, progress, combo):
        layout.addWidget(widget)
    show(host)
    a = {"id": 1, "title": "合成会话一", "source": "搜题"}
    b = {"id": 2, "title": "合成会话二", "source": "助手"}
    rows.set_conversations([a], 1)
    service.finish_all()
    rows.set_conversations([b, a], 2)
    frames(host, out, "conversation-add", background=background)
    rows.set_conversations([b], 2)
    frames(host, out, "conversation-delete", background=background)
    rows.set_conversations([], None)
    frames(host, out, "conversation-clear", background=background)
    slider.setValue(75)
    progress.setValue(75)
    frames(host, out, "value-controls", background=background)
    combo.showPopup()
    frames(host, out, "combo", background=background, popup=combo.view().window())
    combo.hidePopup()
    menu = QMenu(host)
    menu.addAction("复制示例")
    menu.addAction("打开设置")
    menu.popup(host.mapToGlobal(QPoint(40, 24)))
    frames(host, out, "menu", background=background, popup=menu)
    menu.hide()
    parent_point = host.mapToGlobal(QPoint(40, 32))
    cursor = QCursor.pos()
    QCursor.setPos(parent_point)
    QApplication.processEvents()
    try:
        QToolTip.showText(parent_point, "示例工具提示", host, host.rect(), 3000)
        tip = next((w for w in app.topLevelWidgets() if w.isVisible()
                    and w.windowType() == Qt.WindowType.ToolTip), None)
        if tip is None:
            raise RuntimeError("Native Qt tooltip did not appear")
        captured = frames(host, out, "tooltip", background=background, popup=tip)
        if not captured:
            raise RuntimeError("Native Qt tooltip closed before the final frame")
    finally:
        QToolTip.hideText()
        QCursor.setPos(cursor)
    host.close()
    window.deleteLater()
    service.use_test_clock(False)
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--theme", choices=("light", "dark"), required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    raise SystemExit(main(args))
