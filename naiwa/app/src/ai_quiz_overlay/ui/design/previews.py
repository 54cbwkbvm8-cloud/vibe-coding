"""Static design previews rendered offscreen with Qt.

Run four times (light/dark x 100%/200%) via tools/vm/run_previews.ps1.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFontDatabase, QPainter, QPen
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from ai_quiz_overlay.ui.design import components as C
from ai_quiz_overlay.ui.design.radius import BASE_RADIUS, radius_for_height
from ai_quiz_overlay.ui.design.theme import BUBBLE, TOKENS
from ai_quiz_overlay.ui.design.theme_manager import ThemeManager
from ai_quiz_overlay.ui.design.window import render_window_preview

THEME = "light"


def logo_label() -> QLabel:
    label = QLabel("奶")
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    label.setFixedSize(24, 24)
    colors = TOKENS[THEME]
    label.setStyleSheet(
        f"border-radius: {radius_for_height(24)}px; background: {colors['accent']};"
        f" color: {colors['accentText']}; font-size: 13px; font-weight: 600;"
    )
    return label


def title_bar(title: str, controls: bool = True) -> QFrame:
    frame = QFrame()
    frame.setObjectName("Card")
    layout = QHBoxLayout(frame)
    layout.setContentsMargins(12, 8, 12, 8)
    layout.setSpacing(8)
    layout.addWidget(logo_label())
    name = QLabel(title)
    name.setStyleSheet("font-weight: 600;")
    layout.addWidget(name)
    layout.addStretch(1)
    if controls:
        for kind, tip in (("compact", "紧凑/展开"), ("minimize", "最小化"),
                          ("tray", "隐藏到托盘"), ("pin", "置顶")):
            layout.addWidget(C.LineIconButton(kind, tip))
    return frame


def page_card(title: str, body: QWidget) -> QFrame:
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


def main_window() -> QWidget:
    root = QWidget()
    root.setObjectName("Root")
    outer = QVBoxLayout(root)
    outer.setContentsMargins(12, 12, 12, 12)
    outer.setSpacing(12)
    outer.addWidget(title_bar("奶蛙的荣光"))
    body = QHBoxLayout()
    body.setSpacing(12)
    sessions = C.List(["搜题对话 · 3 条", "助手对话 · 12 条", "快速对话 · 1 条"])
    sessions.setCurrentRow(0)
    sessions.setFixedWidth(220)
    body.addWidget(sessions)
    content = QVBoxLayout()
    content.setSpacing(12)
    question = QLabel("题目：已知 a=1，b=-3，c=2，求方程的两个根。")
    question.setWordWrap(True)
    question_card = page_card("问题", question)
    question_card.setMaximumHeight(150)
    content.addWidget(question_card)
    answer = QWidget()
    answer_layout = QVBoxLayout(answer)
    answer_layout.setContentsMargins(0, 0, 0, 0)
    answer_layout.setSpacing(8)
    for line in ("思路：先看判别式是否非负，再套求根公式。",
                 "步骤：a=1，b=-3，c=2，Δ=b²-4ac=1。",
                 "答案：x₁=2，x₂=1。"):
        label = QLabel(line)
        label.setWordWrap(True)
        answer_layout.addWidget(label)
    content.addWidget(page_card("回答（奶蛙语气）", answer))
    input_row = QHBoxLayout()
    input_row.addWidget(C.TextInput("继续追问…"), 1)
    input_row.addWidget(C.Button("发送", "primary"))
    content.addLayout(input_row)
    body.addLayout(content, 1)
    outer.addLayout(body, 1)
    root.resize(1100, 720)
    return root


SETTINGS_PAGES = ["接入与模式", "快捷键", "外观", "识别与语音", "个性化", "桌宠", "人设"]


def settings_window(page: str) -> QWidget:
    root = QWidget()
    root.setObjectName("Root")
    outer = QVBoxLayout(root)
    outer.setContentsMargins(12, 12, 12, 12)
    outer.setSpacing(12)
    outer.addWidget(title_bar("设置"))
    body = QHBoxLayout()
    body.setSpacing(12)
    nav = C.List(SETTINGS_PAGES)
    nav.setCurrentRow(SETTINGS_PAGES.index(page))
    nav.setFixedWidth(180)
    body.addWidget(nav)
    panel = QWidget()
    layout = QVBoxLayout(panel)
    layout.setSpacing(12)
    if page == "接入与模式":
        form = QWidget()
        f = QVBoxLayout(form)
        f.setContentsMargins(0, 0, 0, 0)
        f.addWidget(QLabel("AI 服务"))
        f.addWidget(C.Select(["DeepSeek", "本地模拟"]))
        f.addWidget(QLabel("模型"))
        f.addWidget(C.Select(["deepseek-chat", "deepseek-reasoner"]))
        f.addWidget(QLabel("API Key"))
        f.addWidget(C.TextInput("已保存（DPAPI 加密）"))
        f.addWidget(QLabel("默认模式"))
        f.addWidget(C.Segmented(["搜题", "助手", "快速对话"]))
        layout.addWidget(page_card("接入与模式", form))
    elif page == "快捷键":
        form = QWidget()
        f = QVBoxLayout(form)
        for name, keys in (("打开快速对话", "Ctrl+Alt+Space"), ("区域截图", "Ctrl+Alt+S"),
                           ("显示/隐藏桌宠", "Ctrl+Alt+P")):
            row = QHBoxLayout()
            row.addWidget(QLabel(name))
            row.addStretch(1)
            row.addWidget(C.TextInput(keys))
            f.addLayout(row)
        layout.addWidget(page_card("快捷键", form))
    elif page == "外观":
        form = QWidget()
        f = QVBoxLayout(form)
        f.addWidget(QLabel("主题"))
        f.addWidget(C.Segmented(["浅色", "深色", "跟随系统"]))
        f.addWidget(QLabel("窗口不透明度"))
        f.addWidget(C.Slider())
        f.addWidget(C.Banner("低于 60% 时自动加可读性衬底", "info"))
        layout.addWidget(page_card("外观", form))
    elif page == "识别与语音":
        form = QWidget()
        f = QVBoxLayout(form)
        f.addWidget(C.Check("识别后在桌宠旁显示结果"))
        f.addWidget(C.Check("启用本地语音"))
        f.addWidget(C.Select(["中等模型", "小模型", "大模型"]))
        layout.addWidget(page_card("识别与语音", form))
    elif page == "个性化":
        form = QWidget()
        f = QVBoxLayout(form)
        f.addWidget(QLabel("界面名称"))
        f.addWidget(C.TextInput("奶蛙的荣光"))
        f.addWidget(QLabel("圆形 logo"))
        f.addWidget(row_of(C.Button("导入图片"), C.Button("裁剪", "ghost")))
        layout.addWidget(page_card("个性化", form))
    elif page == "桌宠":
        form = QWidget()
        f = QVBoxLayout(form)
        f.addWidget(QLabel("大小"))
        f.addWidget(C.Slider())
        f.addWidget(C.Check("单击打开快速对话"))
        f.addWidget(C.Check("双击动作"))
        layout.addWidget(page_card("桌宠", form))
    else:
        form = QWidget()
        f = QVBoxLayout(form)
        f.addWidget(QLabel("人设强度"))
        f.addWidget(C.Segmented(["关闭", "轻度", "完整"]))
        f.addWidget(C.TextArea("奶蛙的语气说明（示例）"))
        layout.addWidget(page_card("人设", form))
    layout.addStretch(1)
    body.addWidget(panel, 1)
    outer.addLayout(body, 1)
    root.resize(920, 640)
    return root


def row_of(*widgets: QWidget) -> QWidget:
    holder = QWidget()
    layout = QHBoxLayout(holder)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(8)
    for widget in widgets:
        layout.addWidget(widget)
    layout.addStretch(1)
    return holder


def screen_preview() -> QWidget:
    root = QWidget()
    root.setObjectName("Root")
    outer = QVBoxLayout(root)
    outer.setContentsMargins(12, 12, 12, 12)
    outer.setSpacing(12)
    outer.addWidget(title_bar("屏幕识别预览"))
    shot = QFrame()
    shot.setObjectName("Card")
    shot.setMinimumHeight(300)
    shot_layout = QVBoxLayout(shot)
    shot_layout.addWidget(QLabel("（屏幕截图占位）"))
    outer.addWidget(shot, 1)
    result = page_card("识别结果", QLabel("题目：求下列方程的解…（示例文本）"))
    outer.addWidget(result)
    outer.addWidget(row_of(C.Button("插入到输入框", "primary"), C.Button("重新识别", "ghost")))
    root.resize(760, 620)
    return root


def overlay() -> QWidget:
    root = QWidget()
    root.setObjectName("Root")
    root.setStyleSheet("background: rgba(0,0,0,160);")
    outer = QVBoxLayout(root)
    outer.setContentsMargins(40, 40, 40, 40)
    frame = QFrame()
    frame.setStyleSheet("border: 2px dashed #FFFFFF; background: transparent;")
    frame.setMinimumSize(520, 280)
    outer.addWidget(frame, 1)
    hint = QLabel("拖动选择区域 · 回车确认 · Esc 取消")
    hint.setStyleSheet("color: #FFFFFF; background: transparent;")
    hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
    outer.addWidget(hint)
    root.resize(900, 560)
    return root


def consent(title: str, body: str) -> QWidget:
    dialog = C.Dialog(title, body)
    dialog.add_button("取消")
    dialog.add_button("同意", "primary")
    dialog.resize(480, 280)
    return dialog


def download_dialog() -> QWidget:
    dialog = C.Dialog("下载语音模型", "从固定来源下载并校验 SHA-256。")
    dialog.content.addWidget(C.Progress(46))
    dialog.content.addWidget(QLabel("46% · 约 2 分钟"))
    dialog.add_button("取消")
    dialog.add_button("继续", "primary")
    dialog.resize(480, 300)
    return dialog


def crop_dialog() -> QWidget:
    dialog = C.Dialog("裁剪 logo", "拖动选择圆形区域。")
    placeholder = QFrame()
    placeholder.setObjectName("Card")
    placeholder.setMinimumSize(320, 200)
    dialog.content.addWidget(placeholder)
    dialog.content.addWidget(C.Slider())
    dialog.add_button("取消")
    dialog.add_button("保存", "primary")
    dialog.resize(480, 380)
    return dialog


def browser_shell() -> QWidget:
    root = QWidget()
    root.setObjectName("Root")
    outer = QVBoxLayout(root)
    outer.setContentsMargins(12, 12, 12, 12)
    outer.setSpacing(12)
    outer.addWidget(title_bar("官网浏览器"))
    bar = QHBoxLayout()
    bar.addWidget(C.IconButton("←", "后退"))
    bar.addWidget(C.IconButton("→", "前进"))
    bar.addWidget(C.TextInput("https://example.com/"), 1)
    bar.addWidget(C.IconButton("⟳", "刷新"))
    outer.addLayout(bar)
    page = QFrame()
    page.setObjectName("Card")
    page.setMinimumHeight(380)
    page_layout = QVBoxLayout(page)
    page_layout.addWidget(QLabel("（网页内容占位）"))
    outer.addWidget(page, 1)
    root.resize(1000, 640)
    return root


class BubblePreview(QWidget):
    def __init__(self, dark: bool) -> None:
        super().__init__()
        self.dark = dark
        self.resize(420, 200)

    def paintEvent(self, _event) -> None:
        colors = TOKENS["dark" if self.dark else "light"]
        bubble = BUBBLE["dark" if self.dark else "light"]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor("#EDEDED" if not self.dark else "#1E1E1E"))
        rect = QRectF(20, 20, 360, 120)
        painter.setBrush(QColor(bubble["background"]))
        painter.setPen(QPen(QColor(bubble["line"]), 1))
        painter.drawRoundedRect(rect, BASE_RADIUS, BASE_RADIUS)
        painter.setPen(QColor(bubble["ink"]))
        painter.drawText(QRectF(40, 36, 320, 90), Qt.TextFlag.TextWordWrap,
                         "奶蛙说：先看判别式，再代入求根公式。\n答案取 x = 2。")
        painter.setBrush(QColor(bubble["background"]))
        painter.setPen(QPen(QColor(bubble["line"]), 1))
        painter.drawPolygon([
            QPointF(rect.left() + 140, rect.bottom()),
            QPointF(rect.left() + 150, rect.bottom() + 16),
            QPointF(rect.left() + 160, rect.bottom()),
        ])


def bubble_preview(dark: bool) -> QWidget:
    widget = BubblePreview(dark)
    return widget


def compact_window() -> QWidget:
    root = QWidget()
    root.setObjectName("Root")
    outer = QHBoxLayout(root)
    outer.setContentsMargins(8, 8, 8, 8)
    outer.setSpacing(8)
    outer.addWidget(C.LineIconButton("compact", "打开对话"))
    outer.addWidget(C.TextInput("快速提问…"), 1)
    outer.addWidget(C.LineIconButton("pin", "语音"))
    outer.addWidget(C.Button("发送", "primary"))
    root.resize(460, 64)
    return root


def build_all() -> dict[str, QWidget]:
    previews = {
        "main": main_window(),
        "screen-preview": screen_preview(),
        "overlay": overlay(),
        "consent-screen": consent("允许访问屏幕？", "只在点击截图或识别时读取屏幕，内容不上传。"),
        "consent-api": consent("发送内容到 DeepSeek？", "问题与回答会发送到你配置的接口。"),
        "download-model": download_dialog(),
        "crop": crop_dialog(),
        "browser": browser_shell(),
        "bubble-light": bubble_preview(False),
        "bubble-dark": bubble_preview(True),
        "compact": compact_window(),
    }
    for page in SETTINGS_PAGES:
        previews["settings-" + page] = settings_window(page)
    return previews


def main() -> int:
    global THEME
    parser = argparse.ArgumentParser()
    parser.add_argument("--theme", choices=["light", "dark"], default="light")
    parser.add_argument("--out", required=True)
    parser.add_argument("--only", default="")
    args = parser.parse_args()
    THEME = args.theme
    app = QApplication.instance() or QApplication([])
    for font in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\msyhbd.ttc",
                 r"C:\Windows\Fonts\consola.ttf"):
        if Path(font).exists():
            QFontDatabase.addApplicationFont(font)
    manager = ThemeManager(app, args.theme)
    manager.apply()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    previews = build_all()
    names = [args.only] if args.only else list(previews.keys())
    flat = {"overlay", "bubble-light", "bubble-dark"}
    for name in names:
        widget = previews[name]
        target = out / f"{name}-{args.theme}.png"
        if name in flat:
            widget.show()
            app.processEvents()
            widget.grab().save(str(target))
            widget.hide()
        else:
            image = render_window_preview(widget, args.theme)
            image.save(str(target))
        print("SAVED " + str(target), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())