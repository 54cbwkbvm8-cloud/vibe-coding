"""Message transcript: bordered assistant bubbles, inverted user bubbles."""

from __future__ import annotations

import base64
import re

from PySide6.QtCore import QPoint, QRect, QRectF, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QImage, QPainter, QPalette, QPixmap, QTextCursor
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSizePolicy,
    QTextBrowser,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ..design.components import repolish
from ..design.mode import palette_mode, widget_mode
from ..design.theme import TOKENS
from ..design.components import RoundedScrollBar
from .avatar import Avatar

CODE_RE = re.compile(r"```(?:[^\n`]*)\n.*?```", re.S)
MATH_REPLACEMENTS = {
    r"\Delta": "Δ", r"\delta": "δ", r"\alpha": "α", r"\beta": "β",
    r"\pi": "π", r"\times": "×", r"\div": "÷", r"\pm": "±",
    r"\le": "≤", r"\ge": "≥", r"\neq": "≠", r"\cdot": "·",
    r"\sqrt": "√", r"\infty": "∞", r"\sin": "sin", r"\cos": "cos",
}
SUPERSCRIPTS = str.maketrans("0123456789+-=()", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾")
SUBSCRIPTS = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")


def _plain_math(text: str) -> str:
    def convert(formula: str) -> str:
        value = formula
        for source, target in MATH_REPLACEMENTS.items():
            value = value.replace(source, target)
        value = re.sub(r"\^\{([^}]*)\}", lambda m: m.group(1).translate(SUPERSCRIPTS), value)
        value = re.sub(r"\^([0-9+\-=()])", lambda m: m.group(1).translate(SUPERSCRIPTS), value)
        value = re.sub(r"_\{([^}]*)\}", lambda m: m.group(1).translate(SUBSCRIPTS), value)
        value = re.sub(r"_([0-9])", lambda m: m.group(1).translate(SUBSCRIPTS), value)
        return value.replace("{", "").replace("}", "")
    return re.sub(r"\$([^$\n]+)\$", lambda m: convert(m.group(1)), text)


def _mode(widget: QWidget) -> str:
    return widget_mode(widget)


def _pixmap_from_data_url(url: str | None) -> QPixmap | None:
    if not url or not url.startswith("data:image") or "," not in url:
        return None
    try:
        payload = url.split(",", 1)[1]
        data = base64.b64decode(payload)
        image = QImage.fromData(data)
        if image.isNull():
            return None
        return QPixmap.fromImage(image)
    except Exception:
        return None


class MarkdownView(QTextBrowser):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setLineWidth(0)
        self.setMidLineWidth(0)
        self.setStyleSheet("QTextBrowser { background: transparent; border: none; }")
        self.viewport().setAutoFillBackground(False)
        self.viewport().setStyleSheet("background: transparent;")
        self.setReadOnly(True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setOpenExternalLinks(False)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.document().setDocumentMargin(0)
        self._code_blocks: list[str] = []
        self._streaming = False
        self.anchorClicked.connect(self._anchor_clicked)

    def _prepare(self, text: str) -> str:
        self._code_blocks = []
        blocks = CODE_RE.findall(text)

        self._code_blocks.extend(CODE_RE.findall(text))
        return text

    def set_markdown(self, text: str, streaming: bool = False) -> None:
        self._streaming = streaming
        prepared = self._prepare(_plain_math(text))
        if streaming:
            prepared += "\n\n▍"
        colors = TOKENS[_mode(self)]
        self.document().setDefaultStyleSheet(
            f"a {{ color: {colors['text']}; text-decoration: underline; }}"
            f"pre {{ background-color: {colors['well']}; "
            f"border: 1px solid {colors['border']}; padding: 8px; }}"
            f"code {{ font-family: Consolas, monospace; font-size: 12px; "
            f"background-color: {colors['well']}; }}"
        )
        palette = self.palette()
        palette.setColor(QPalette.ColorRole.Link, QColor(colors["text"]))
        palette.setColor(QPalette.ColorRole.LinkVisited, QColor(colors["textMuted"]))
        self.setPalette(palette)
        self.setMarkdown(prepared)
        code_lines = {
            line.strip()
            for block in self._code_blocks
            for line in block.splitlines()
            if line.strip()
        }
        if code_lines:
            blocks = [(block.position(), block.text())
                      for block in self._iter_blocks()]
            for position, text in blocks:
                if text.strip() not in code_lines:
                    continue
                cursor = QTextCursor(self.document())
                cursor.setPosition(position)
                fmt = cursor.blockFormat()
                fmt.setBackground(QColor(colors["well"]))
                fmt.setLeftMargin(8)
                fmt.setRightMargin(8)
                cursor.setBlockFormat(fmt)
        self._fit_width()
        self._adjust_height()
        QTimer.singleShot(0, self._adjust_height)

    def _iter_blocks(self):
        block = self.document().begin()
        while block.isValid():
            yield block
            block = block.next()

    def _fit_width(self) -> None:
        maximum = self.maximumWidth()
        if maximum >= 16777215:
            return
        ideal = int(self.document().idealWidth()) + 10
        self.setMinimumWidth(max(self.minimumWidth(), 120, min(ideal, maximum)))

    def _adjust_height(self) -> None:
        width = max(80, self.viewport().width())
        self.document().setTextWidth(width)
        height = int(self.document().size().height()) + 12
        self.setFixedHeight(max(24, min(height, 6000)))

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._adjust_height()

    def _anchor_clicked(self, url: QUrl) -> None:
        value = url.toString()
        if value.startswith("copy-code-"):
            index = int(value.split("-")[-1])
            if 0 <= index < len(self._code_blocks):
                QApplication.clipboard().setText(self._code_blocks[index])
            return
        QDesktopServices.openUrl(url)


class BubbleFrame(QFrame):
    def __init__(self, role: str, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName({
            "assistant": "AssistantBubble",
            "user": "UserBubble",
            "error": "ErrorBubble",
            "system": "AssistantBubble",
        }.get(role, "AssistantBubble"))


class MessageBubble(QWidget):
    def __init__(self, role: str, text: str = "", image: str | None = None,
                 parent=None) -> None:
        super().__init__(parent)
        self.role = role
        self._text = text
        self._image = image
        self._streaming = False
        self._copy_text = text

        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(8)

        self.bubble = BubbleFrame(role)
        self.bubble.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        self.body = QVBoxLayout(self.bubble)
        self.body.setContentsMargins(12, 9, 12, 9)
        self.body.setSpacing(6)

        self.copy_button = QToolButton()
        self.copy_button.setObjectName("bubbleCopy")
        self.copy_button.setText("复制")
        self.copy_button.setToolTip("复制本条")
        self.copy_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.copy_button.hide()
        self.copy_button.clicked.connect(self._copy)

        self.header = QHBoxLayout()
        self.header.setContentsMargins(0, 0, 0, 0)
        self.header.addStretch(1)
        self.header.addWidget(self.copy_button)
        self.body.addLayout(self.header)

        if role == "user":
            self.label = QLabel(text)
            self.label.setWordWrap(True)
            self.label.setTextFormat(Qt.TextFormat.PlainText)
            self.label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            self.label.setObjectName("UserBubbleText")
            self.body.addWidget(self.label)
            self.view = None
        elif role in ("error", "system"):
            self.view = None
            self.label = QLabel(text)
            self.label.setWordWrap(True)
            self.label.setTextFormat(Qt.TextFormat.PlainText)
            self.label.setObjectName("ErrorBubbleText")
            self.body.addWidget(self.label)
        else:
            self.view = MarkdownView()
            self.view.set_markdown(text)
            self.body.addWidget(self.view)
            self.label = None
            self.code_button = QToolButton()
            self.code_button.setObjectName("bubbleCopy")
            self.code_button.setText("复制代码")
            self.code_button.setToolTip("复制代码块")
            self.code_button.setCursor(Qt.CursorShape.PointingHandCursor)
            self.code_button.clicked.connect(self._copy_code)
            self.code_button.setVisible(bool(self.view._code_blocks))
            self.body.addWidget(self.code_button)

        pixmap = _pixmap_from_data_url(image)
        self.image_label = None
        if pixmap is not None:
            self.image_label = QLabel()
            self.image_label.setObjectName("BubbleImage")
            self.image_label.setPixmap(pixmap.scaled(
                180, 110, Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation))
            self.image_label.setFixedSize(180, 110)
            self.body.addWidget(self.image_label)

        if role == "user":
            outer.addStretch(1)
            self.user_avatar = Avatar("你", 24)
            outer.addWidget(self.bubble, 0, Qt.AlignmentFlag.AlignTop)
            outer.addWidget(self.user_avatar, 0, Qt.AlignmentFlag.AlignTop)
        else:
            icon = "error" if role == "error" else "info" if role == "system" else ""
            self.avatar = Avatar("奶", 28, icon=icon)
            outer.addWidget(self.avatar, 0, Qt.AlignmentFlag.AlignTop)
            outer.addWidget(self.bubble, 0, Qt.AlignmentFlag.AlignTop)
            outer.addStretch(1)

    def set_max_width(self, width: int) -> None:
        self.bubble.setMaximumWidth(max(120, width))
        if self.view is not None:
            view_width = max(80, width - 24)
            self.view.setMaximumWidth(view_width)
            if self.role == "assistant":
                minimum = 420 if (len(self._text) > 140 or "```" in self._text) else 240
                self.view.setMinimumWidth(min(view_width, minimum))
            self.view._fit_width()
            self.view._adjust_height()
        if self.label is not None:
            self.label.setMaximumWidth(max(80, width - 24))

    def enterEvent(self, event) -> None:
        self.copy_button.show()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self.copy_button.hide()
        super().leaveEvent(event)

    def _copy(self) -> None:
        QApplication.clipboard().setText(self._copy_text)

    def _copy_code(self) -> None:
        if self.view is not None:
            QApplication.clipboard().setText("\n\n".join(self.view._code_blocks))

    def _update_code_button(self) -> None:
        if getattr(self, "code_button", None) is not None:
            self.code_button.setVisible(bool(self.view._code_blocks))

    def append_chunk(self, chunk: str) -> None:
        self._text += chunk
        self._copy_text = self._text
        if self.view is not None:
            self.view.set_markdown(self._text, streaming=True)
            self._update_code_button()

    def end_stream(self, completed: bool = True) -> None:
        self._streaming = False
        if self.view is not None:
            self.view.set_markdown(self._text, streaming=False)
            self._update_code_button()

    def set_error(self, message: str) -> None:
        self._text = message
        self._copy_text = message
        if self.view is not None:
            self.view.set_markdown(message, streaming=False)
        elif self.label is not None:
            self.label.setText(message)


class ChatMessageList(QScrollArea):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBar(RoundedScrollBar(Qt.Orientation.Vertical, self))
        self.container = QWidget()
        self.container.setObjectName("ChatMessageList")
        self.layout = QVBoxLayout(self.container)
        self.layout.setContentsMargins(24, 18, 24, 18)
        self.layout.setSpacing(14)
        self.layout.addStretch(1)
        self.setWidget(self.container)
        self._bubbles: list[MessageBubble] = []
        self._stream_bubble: MessageBubble | None = None
        self._empty = QLabel("输入问题开始对话，或按 Ctrl+K 新建会话")
        self._empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty.setProperty("muted", True)
        self._empty.setMinimumHeight(360)
        self.layout.insertWidget(0, self._empty)

    def _clear(self) -> None:
        for bubble in self._bubbles:
            bubble.deleteLater()
        self._bubbles.clear()
        self._stream_bubble = None

    def load(self, conversation) -> None:
        self._clear()
        rows = conversation.transcript()
        self._empty.setVisible(not rows)
        for row in rows:
            role = str(row["role"])
            bubble = MessageBubble(role, str(row["text"]), row.get("image"))
            self._add(bubble)
        self._apply_widths()
        QTimer.singleShot(0, self._scroll_bottom)

    # Compatibility surface used by the existing MainWindow streaming code.
    def begin_response(self) -> MessageBubble:
        return self.add_stream()

    def append_chunk(self, chunk: str) -> None:
        if self._stream_bubble is not None:
            self._stream_bubble.append_chunk(chunk)

    def end_response(self, completed: bool = True) -> None:
        self.end_stream()

    def show_placeholder(self) -> None:
        self._clear()
        self._empty.show()

    def show_error(self, message: str) -> None:
        self.add_error(message)

    @property
    def markdown_text(self) -> str:
        if self._stream_bubble is not None:
            return self._stream_bubble._text
        return ""

    def add_user(self, text: str, image: str | None = None) -> MessageBubble:
        self._empty.hide()
        bubble = MessageBubble("user", text, image)
        self._add(bubble)
        QTimer.singleShot(0, self._scroll_bottom)
        return bubble

    def add_stream(self) -> MessageBubble:
        self._empty.hide()
        bubble = MessageBubble("assistant", "")
        self._stream_bubble = bubble
        self._add(bubble)
        QTimer.singleShot(0, self._scroll_bottom)
        return bubble

    def end_stream(self) -> None:
        if self._stream_bubble is not None:
            self._stream_bubble.end_stream()

    def add_error(self, text: str) -> MessageBubble:
        self._empty.hide()
        bubble = MessageBubble("error", text)
        self._add(bubble)
        QTimer.singleShot(0, self._scroll_bottom)
        return bubble

    def _add(self, bubble: MessageBubble) -> None:
        self._bubbles.append(bubble)
        self.layout.insertWidget(self.layout.count() - 1, bubble)
        bubble.set_max_width(self._max_width())

    def _max_width(self) -> int:
        return int(max(220, self.viewport().width() * 0.75))

    def _apply_widths(self) -> None:
        width = self._max_width()
        for bubble in self._bubbles:
            bubble.set_max_width(width)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self._empty.isVisible():
            self._empty.setMinimumHeight(max(120, self.viewport().height() - 36))
        self._apply_widths()

    def _scroll_bottom(self) -> None:
        bar = self.verticalScrollBar()
        bar.setValue(bar.maximum())
