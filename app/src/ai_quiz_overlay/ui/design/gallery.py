"""Component gallery: every component and state on one screen.

Run: python -m ai_quiz_overlay.ui.design.gallery --theme light --out gallery.png
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QFontDatabase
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
    layout.setContentsMargins(20, 20, 20, 20)
    layout.setSpacing(12)
    heading = QLabel(title)
    heading.setObjectName("groupTitle")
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
    danger = C.Button("删除", "danger")
    disabled = C.Button("禁用", "primary")
    disabled.setEnabled(False)
    focused = C.Button("聚焦", "secondary")
    focused.setFocus()
    text_button = C.Button("查看风险说明", "secondary")
    icon = C.LineIconButton("settings", "设置")
    body = QWidget()
    layout = QVBoxLayout(body)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(8)
    layout.addWidget(row(primary, secondary, danger))
    layout.addWidget(row(disabled, focused, text_button, icon))
    return card("按钮与图标按钮", body)


def inputs_card() -> QFrame:
    body = QWidget()
    layout = QVBoxLayout(body)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(8)
    layout.addWidget(C.TextInput("搜索题目、粘贴文本…"))
    layout.addWidget(C.TextArea("多行输入：输入你的问题"))
    layout.addWidget(row(C.Select(["通用助手", "跟随当前模式"]),
                         C.Select(["浅色", "深色", "跟随系统"])))
    return card("输入与下拉", body)


def choices_card() -> QFrame:
    body = QWidget()
    layout = QVBoxLayout(body)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(8)
    layout.addWidget(C.SwitchRow("启用语音", True))
    layout.addWidget(C.SwitchRow("全屏时自动隐藏", False))
    layout.addWidget(row(C.Check("多选列表项"), C.Radio("单选")))
    layout.addWidget(C.Segmented(["搜题", "助手", "快速对话"]))
    return card("选择与分段", body)


def navigation_card() -> QFrame:
    body = QWidget()
    layout = QVBoxLayout(body)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(8)
    tabs = C.Tabs(["搜题对话", "助手对话", "快速对话"])
    tabs.setMinimumHeight(96)
    layout.addWidget(tabs)
    nav = C.List(["接入与模式", "快捷键", "外观"], icons=["plug", "keyboard", "palette"])
    nav.setMinimumHeight(180)
    nav.setCurrentRow(1)
    layout.addWidget(nav)
    return card("页签与导航", body)


def feedback_card() -> QFrame:
    body = QWidget()
    layout = QVBoxLayout(body)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(8)
    layout.addWidget(C.Banner("设置已保存。", "info"))
    layout.addWidget(C.Banner("接口密钥无效，请检查设置。", "error"))
    layout.addWidget(C.Progress(42))
    layout.addWidget(C.Slider())
    bar = C.RoundedScrollBar(Qt.Orientation.Vertical)
    bar.setRange(0, 100)
    bar.setValue(30)
    bar.setFixedHeight(72)
    layout.addWidget(bar)
    return card("提示、进度与滚动条", body)


def rows_card() -> QFrame:
    card_frame = QFrame()
    card_frame.setObjectName("SettingsCard")
    layout = QVBoxLayout(card_frame)
    layout.setContentsMargins(20, 12, 20, 12)
    layout.setSpacing(0)
    for index, (title, value) in enumerate((
        ("界面名称", "超级奶蛙助手"),
        ("软件名称", "奶蛙的荣光"),
    )):
        if index:
            line = QFrame()
            line.setObjectName("settingsRowDivider")
            line.setFixedHeight(1)
            layout.addWidget(line)
        row_widget = QWidget()
        row_layout = QHBoxLayout(row_widget)
        row_layout.setContentsMargins(0, 10, 0, 10)
        label = QLabel(title)
        label.setObjectName("rowTitle")
        row_layout.addWidget(label, 1)
        field = C.TextInput()
        field.setText(value)
        field.setFixedWidth(260)
        row_layout.addWidget(field)
        layout.addWidget(row_widget)
    outer = QWidget()
    outer_layout = QVBoxLayout(outer)
    outer_layout.setContentsMargins(0, 0, 0, 0)
    outer_layout.addWidget(card_frame)
    return card("设置卡片行", outer)


def gallery_widget() -> QWidget:
    root = QWidget()
    root.setObjectName("Root")
    grid = QGridLayout(root)
    grid.setContentsMargins(32, 32, 32, 32)
    grid.setSpacing(16)
    grid.addWidget(buttons_card(), 0, 0)
    grid.addWidget(inputs_card(), 0, 1)
    grid.addWidget(choices_card(), 1, 0)
    grid.addWidget(navigation_card(), 1, 1)
    grid.addWidget(feedback_card(), 2, 0)
    grid.addWidget(rows_card(), 2, 1)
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
    ThemeManager(app, args.theme).apply()
    scroll = QScrollArea()
    scroll.setObjectName("Root")
    scroll.setVerticalScrollBar(C.RoundedScrollBar(Qt.Orientation.Vertical, scroll))
    scroll.setWidgetResizable(True)
    scroll.setWidget(gallery_widget())
    scroll.resize(1100, 900)
    scroll.show()
    app.processEvents()
    if args.out:
        scroll.grab().save(args.out)
        print("SAVED " + args.out)
        return 0
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
