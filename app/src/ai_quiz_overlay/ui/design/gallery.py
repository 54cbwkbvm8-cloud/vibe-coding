"""Component gallery: every component and state on one screen.

Run: python -m ai_quiz_overlay.ui.design.gallery --theme light --out gallery.png
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PySide6.QtGui import QFontDatabase
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from ai_quiz_overlay.ui.design import components as C
from ai_quiz_overlay.ui.design.theme_manager import ThemeManager


def card(title: str, body: QWidget) -> QFrame:
    frame = QFrame()
    frame.setObjectName("Card")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(16, 16, 16, 16)
    layout.setSpacing(12)
    heading = QLabel(title)
    heading.setProperty("subheading", True)
    layout.addWidget(heading)
    layout.addWidget(body)
    layout.addStretch(1)
    return frame


def row(*widgets: QWidget) -> QWidget:
    holder = QWidget()
    layout = QHBoxLayout(holder)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(8)
    for widget in widgets:
        layout.addWidget(widget)
    layout.addStretch(1)
    return holder


def buttons_card() -> QFrame:
    primary = C.Button("主操作", "primary")
    secondary = C.Button("次操作", "secondary")
    ghost = C.Button("幽灵", "ghost")
    danger = C.Button("删除", "danger")
    disabled = C.Button("禁用", "primary")
    disabled.setEnabled(False)
    focused = C.Button("聚焦", "secondary")
    focused.setFocus()
    body = QWidget()
    layout = QVBoxLayout(body)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(8)
    layout.addWidget(row(primary, secondary, ghost, danger))
    layout.addWidget(row(disabled, focused))
    return card("按钮", body)


def inputs_card() -> QFrame:
    body = QWidget()
    layout = QVBoxLayout(body)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(8)
    layout.addWidget(C.TextInput("搜索题目、粘贴文本…"))
    layout.addWidget(C.TextArea("多行输入：输入你的问题"))
    layout.addWidget(row(C.Select(["通用助手", "跟随当前模式"]), C.Select(["浅色", "深色", "跟随系统"])))
    return card("输入", body)


def choices_card() -> QFrame:
    body = QWidget()
    layout = QVBoxLayout(body)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(8)
    layout.addWidget(row(C.Check("记住选择"), C.Check("启用语音")))
    layout.addWidget(row(C.Radio("轻度"), C.Radio("完整")))
    layout.addWidget(row(QLabel("跟随系统"), C.Switch(True), QLabel("仅托盘")))
    return card("选择", body)


def navigation_card() -> QFrame:
    body = QWidget()
    layout = QVBoxLayout(body)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(8)
    layout.addWidget(C.Segmented(["搜题", "助手", "快速对话"]))
    tabs = C.Tabs(["搜题对话", "助手对话", "快速对话"])
    tabs.setMinimumHeight(96)
    layout.addWidget(tabs)
    return card("分段与页签", body)


def feedback_card() -> QFrame:
    body = QWidget()
    layout = QVBoxLayout(body)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(8)
    layout.addWidget(C.Banner("已保存设置", "info"))
    layout.addWidget(C.Banner("接口密钥无效，请检查设置", "error"))
    layout.addWidget(C.Progress(42))
    layout.addWidget(C.Slider())
    return card("反馈", body)


def lists_card() -> QFrame:
    view = C.List(["搜题对话 · 3 条", "助手对话 · 12 条", "快速对话 · 1 条"])
    view.setCurrentRow(0)
    return card("列表", view)


def gallery_widget() -> QWidget:
    root = QWidget()
    root.setObjectName("Root")
    grid = QGridLayout(root)
    grid.setContentsMargins(24, 24, 24, 24)
    grid.setSpacing(16)
    grid.addWidget(buttons_card(), 0, 0)
    grid.addWidget(inputs_card(), 0, 1)
    grid.addWidget(choices_card(), 1, 0)
    grid.addWidget(navigation_card(), 1, 1)
    grid.addWidget(feedback_card(), 2, 0)
    grid.addWidget(lists_card(), 2, 1)
    return root


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--theme", choices=["light", "dark"], default="light")
    parser.add_argument("--out", default="")
    args = parser.parse_args()
    app = QApplication.instance() or QApplication([])
    for font in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\msyhbd.ttc"):
        if Path(font).exists():
            QFontDatabase.addApplicationFont(font)
    manager = ThemeManager(app, args.theme)
    manager.apply()
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setWidget(gallery_widget())
    scroll.resize(980, 760)
    scroll.show()
    app.processEvents()
    if args.out:
        scroll.grab().save(args.out)
        print("SAVED " + args.out)
        return 0
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())