"""Render the 6-state x 12-control soft-palette matrix from production widgets."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontDatabase,
    QImage,
    QPainter,
    QPixmap,
)
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QLabel,
    QPlainTextEdit,
    QStyle,
    QStyleOptionViewItem,
    QVBoxLayout,
    QWidget,
)

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "app" / "src"))
sys.path.insert(0, str(ROOT / "tools" / "vm"))

from ai_quiz_overlay.ui.chat.controls import NavRow  # noqa: E402
from ai_quiz_overlay.ui.design import components as C  # noqa: E402
from ai_quiz_overlay.ui.design.motion import MotionService  # noqa: E402
from ai_quiz_overlay.ui.design.inputs import (  # noqa: E402
    AnimatedComboBox,
    AnimatedLineEdit,
)
from ai_quiz_overlay.ui.design.theme import TOKENS  # noqa: E402
from ai_quiz_overlay.ui.design.theme_manager import ThemeManager  # noqa: E402

STATES = ("默认", "悬停", "按下", "键盘聚焦", "选中", "禁用")
ROWS = ("次要按钮", "主按钮", "图标按钮", "开关按钮", "导航项", "会话行",
        "芯片", "Composer", "输入框", "开关", "分段控件", "下拉框")
CELL = (330, 132)


def _fonts() -> None:
    for font in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\msyhbd.ttc"):
        if Path(font).exists():
            QFontDatabase.addApplicationFont(font)


def _container(colors: dict) -> QWidget:
    box = QWidget()
    box.setObjectName("MatrixCell")
    box.resize(*CELL)
    box.setStyleSheet(
        f"QWidget#MatrixCell {{ background: {colors['bg']}; }}")
    layout = QVBoxLayout(box)
    layout.setContentsMargins(12, 10, 12, 10)
    layout.addStretch(1)
    return box


def _finish(box: QWidget, widget: QWidget, layout) -> QWidget:
    layout.addWidget(widget, 0, Qt.AlignmentFlag.AlignCenter)
    layout.addStretch(1)
    box.show()
    QApplication.processEvents()
    return box


def _apply(widget: QWidget, state: str) -> None:
    if state == "禁用":
        widget.setEnabled(False)
        return
    if state == "悬停":
        if hasattr(widget, "_set_hover"):
            widget._set_hover(1.0)
        elif hasattr(widget, "_hover_t"):
            widget._hover_t = 1.0
    elif state == "按下":
        if hasattr(widget, "_set_press"):
            widget._set_press(1.0)
        elif hasattr(widget, "_press_t"):
            widget._press_t = 1.0
        if hasattr(widget, "setDown"):
            widget.setDown(True)
    elif state == "键盘聚焦":
        if hasattr(widget, "_set_focus"):
            widget._set_focus(1.0)
        elif hasattr(widget, "_focus_t"):
            widget._focus_t = 1.0
        widget.setProperty("keyboardFocus", True)
        if hasattr(widget, "_keyboard_focus"):
            widget._keyboard_focus = True
        widget.setFocus(Qt.FocusReason.TabFocusReason)
    elif state == "选中":
        if hasattr(widget, "setCheckable") and widget.isCheckable():
            widget.setChecked(True)
        if isinstance(widget, C.Switch):
            widget.setChecked(True)
            widget._thumb_t = 1.0
    widget.update()


def _button(text: str, role: str, state: str, box, layout):
    widget = C.Button(text, role)
    widget.setFixedWidth(170 if role != "secondary" else 150)
    widget.setFixedHeight(36)
    _apply(widget, state)
    return _finish(box, widget, layout)


def _icon(state: str, box, layout):
    widget = C.LineIconButton("settings", "设置")
    widget.setFixedSize(36, 36)
    _apply(widget, state)
    return _finish(box, widget, layout)


def _toggle(state: str, box, layout):
    widget = C.Button("置顶", "toggle")
    widget.setCheckable(True)
    widget.setFixedSize(120, 36)
    _apply(widget, state)
    return _finish(box, widget, layout)


def _switch(state: str, box, layout):
    widget = C.Switch(False)
    _apply(widget, state)
    return _finish(box, widget, layout)


def _segmented(state: str, box, layout):
    widget = C.Segmented(["搜题", "助手", "快速"])
    widget.setFixedWidth(260)
    if state == "选中":
        widget._buttons[1].setChecked(True)
        widget._indicator = 1.0
    elif state == "键盘聚焦":
        widget._buttons[1].setFocus(Qt.FocusReason.TabFocusReason)
        widget._buttons[1]._keyboard_focus = True
    _apply(widget, state)
    return _finish(box, widget, layout)


def _input(state: str, box, layout):
    widget = AnimatedLineEdit()
    widget.setPlaceholderText("输入问题…")
    widget.setFixedSize(220, 38)
    if state == "选中":
        widget.setText("已选中文字")
        widget.selectAll()
    _apply(widget, state)
    return _finish(box, widget, layout)


def _combo(state: str, box, layout):
    widget = AnimatedComboBox()
    widget.addItems(["搜题", "助手", "快速"])
    widget.setFixedSize(200, 38)
    if state == "选中":
        widget.setCurrentIndex(1)
    _apply(widget, state)
    return _finish(box, widget, layout)


def _chip_style(colors: dict, state: str) -> tuple[str, str, str]:
    if state == "悬停":
        return colors["controlHover"], colors["controlBorderHover"], colors["text"]
    if state == "按下":
        return colors["controlPressed"], colors["controlBorderHover"], colors["text"]
    if state == "键盘聚焦":
        return colors["control"], colors["focus"], colors["text"]
    if state == "选中":
        return colors["accent"], colors["accent"], colors["accentText"]
    if state == "禁用":
        return colors["controlDisabled"], colors["borderSubtle"], colors["textDisabled"]
    return colors["control"], colors["controlBorder"], colors["text"]


def _chip(state: str, box, layout):
    colors = TOKENS[_theme()]  # type: ignore[name-defined]
    fill, border, ink = _chip_style(colors, state)
    width = 2 if state == "键盘聚焦" else 1
    widget = QLabel("示例问题：解释判别式")
    widget.setAlignment(Qt.AlignmentFlag.AlignCenter)
    widget.setFixedSize(260, 40)
    widget.setStyleSheet(
        "QLabel {"
        f"background: {fill}; border: {width}px solid {border};"
        f"border-radius: 12px; color: {ink}; font-size: 13px;"
        "}"
    )
    return _finish(box, widget, layout)


def _composer_style(colors: dict, state: str) -> tuple[str, str, int]:
    if state == "悬停":
        return colors["fieldHover"], colors["controlBorderHover"], 1
    if state == "按下":
        return colors["fieldHover"], colors["controlBorderHover"], 1
    if state == "键盘聚焦":
        return colors["field"], colors["focus"], 2
    if state == "选中":
        return colors["field"], colors["accent"], 2
    if state == "禁用":
        return colors["controlDisabled"], colors["borderSubtle"], 1
    return colors["field"], colors["controlBorder"], 1


def _composer(state: str, box, layout):
    colors = TOKENS[_theme()]  # type: ignore[name-defined]
    fill, border, width = _composer_style(colors, state)
    frame = QFrame()
    frame.setObjectName("Composer")
    frame.setFixedSize(300, 96)
    frame.setStyleSheet(
        "QFrame#Composer {"
        f"background: {fill}; border: {width}px solid {border};"
        "border-radius: 14px; }"
    )
    inner = QVBoxLayout(frame)
    inner.setContentsMargins(14, 12, 12, 10)
    text = QLabel("输入问题，Enter 发送…")
    text.setStyleSheet(
        f"color: {colors['textMuted'] if state != '禁用' else colors['textDisabled']};"
        "font-size: 13px; background: transparent; border: none;"
    )
    inner.addWidget(text)
    inner.addStretch(1)
    buttons = QLabel("⧉    ◉")
    buttons.setStyleSheet(
        f"color: {colors['textDisabled'] if state == '禁用' else colors['text']};"
        "font-size: 14px; background: transparent; border: none;"
    )
    inner.addWidget(buttons)
    return _finish(box, frame, layout)


def _row_pixmap(text: str, icon: str, state: str) -> QPixmap:
    colors = TOKENS[_theme()]  # type: ignore[name-defined]
    view = C.List([text], icons=[icon] if icon else None)
    view.resize(260, 40)
    option = QStyleOptionViewItem()
    option.initFrom(view)
    option.rect = QRect(0, 0, 260, 40)
    option.widget = view
    flags = QStyle.StateFlag.State_Enabled
    if state == "悬停":
        flags |= QStyle.StateFlag.State_MouseOver
    elif state == "按下":
        flags |= QStyle.StateFlag.State_MouseOver
    elif state == "键盘聚焦":
        flags |= QStyle.StateFlag.State_HasFocus
        flags |= QStyle.StateFlag.State_KeyboardFocusChange
    elif state == "选中":
        flags |= QStyle.StateFlag.State_Selected
    elif state == "禁用":
        flags = QStyle.StateFlag.State_None
    option.state = flags
    dpr = view.devicePixelRatioF() or 1.0
    pixmap = QPixmap(int(260 * dpr), int(40 * dpr))
    pixmap.setDevicePixelRatio(dpr)
    pixmap.fill(QColor(colors["bg"]))
    painter = QPainter(pixmap)
    view.itemDelegate().paint(painter, option, view.model().index(0, 0))
    painter.end()
    return pixmap


def _delegate_row(kind: str, state: str, box, layout):
    if kind == "导航项":
        pixmap = _row_pixmap("设置", "sliders", state)
    else:
        pixmap = _row_pixmap("第 1 个会话：这是一条标题", "", state)
    label = QLabel()
    dpr = pixmap.devicePixelRatio() or 1.0
    label.setFixedSize(QSize(round(260), round(40)))
    label.setPixmap(pixmap)
    label.setStyleSheet("background: transparent; border: none;")
    return _finish(box, label, layout)


def _render_cell(row: str, state: str) -> QPixmap:
    colors = TOKENS[_theme()]  # type: ignore[name-defined]
    box = _container(colors)
    layout = box.layout()
    if row == "次要按钮":
        _button("次要按钮", "secondary", state, box, layout)
    elif row == "主按钮":
        _button("主要操作", "primary", state, box, layout)
    elif row == "图标按钮":
        _icon(state, box, layout)
    elif row == "开关按钮":
        _toggle(state, box, layout)
    elif row in ("导航项", "会话行"):
        _delegate_row(row, state, box, layout)
    elif row == "芯片":
        _chip(state, box, layout)
    elif row == "Composer":
        _composer(state, box, layout)
    elif row == "输入框":
        _input(state, box, layout)
    elif row == "开关":
        _switch(state, box, layout)
    elif row == "分段控件":
        _segmented(state, box, layout)
    elif row == "下拉框":
        _combo(state, box, layout)
    QApplication.processEvents()
    pixmap = box.grab()
    box.hide()
    box.deleteLater()
    QApplication.processEvents()
    return pixmap


def _theme() -> str:
    return _theme.mode  # type: ignore[attr-defined]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--theme", choices=["light", "dark"], required=True)
    parser.add_argument("--preset", default="jidan")
    parser.add_argument("--out", required=True)
    parser.add_argument("--scale", type=float, default=1.0)
    args = parser.parse_args()
    app = QApplication.instance() or QApplication([])
    _fonts()
    _theme.mode = args.theme  # type: ignore[attr-defined]
    MotionService.instance().set_mode("off")
    manager = ThemeManager(app, args.theme)
    manager.set_emphasis({"qing": "轻", "gengqing": "更轻", "jidan": "极淡"}[args.preset])
    manager.apply()

    cell_w, cell_h = (round(CELL[0] * args.scale),
                      round(CELL[1] * args.scale))
    label_w = round(140 * args.scale)
    header_h = round(44 * args.scale)
    image = QImage(label_w + cell_w * len(STATES),
                   header_h + cell_h * len(ROWS),
                   QImage.Format.Format_ARGB32)
    colors = TOKENS[args.theme]
    image.fill(QColor(colors["bg"]))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    font = QFont("Microsoft YaHei UI")
    font.setPixelSize(round(12 * args.scale))
    painter.setFont(font)
    painter.setPen(QColor(colors["textMuted"]))
    for column, state in enumerate(STATES):
        painter.drawText(
            QRect(label_w + column * cell_w, 0, cell_w, header_h),
            Qt.AlignmentFlag.AlignCenter, state)
    for row_index, row in enumerate(ROWS):
        painter.setPen(QColor(colors["text"]))
        painter.drawText(
            QRect(0, header_h + row_index * cell_h, label_w, cell_h),
            Qt.AlignmentFlag.AlignCenter, row)
    painter.end()

    for row_index, row in enumerate(ROWS):
        for column, state in enumerate(STATES):
            pixmap = _render_cell(row, state)
            scaled = pixmap.scaled(
                cell_w, cell_h,
                Qt.AspectRatioMode.IgnoreAspectRatio,
                Qt.TransformationMode.SmoothTransformation)
            scaled.setDevicePixelRatio(1.0)
            painter = QPainter(image)
            painter.drawPixmap(label_w + column * cell_w,
                               header_h + row_index * cell_h, scaled)
            painter.end()
    target = Path(args.out) / f"matrix-{args.preset}-{args.theme}@{int(args.scale)}x.png"
    image.save(str(target), "PNG")
    print("SAVED", target, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())