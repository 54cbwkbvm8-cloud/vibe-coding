"""Message transcript: bordered assistant bubbles, inverted user bubbles."""

from __future__ import annotations

import base64
import math
import os
import re

from PySide6.QtCore import QPoint, QRect, QRectF, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import (
    QColor,
    QDesktopServices,
    QImage,
    QPainter,
    QPalette,
    QPixmap,
    QTextCursor,
    QTextFrameFormat,
    QTextTable,
)
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTextBrowser,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ..design.components import repolish
from ..design.mode import palette_mode, widget_mode
from ..design.theme import FONT_MONO, LAYOUT, TOKENS
from ..design.components import RoundedScrollBar, SmoothScrollArea
from ..design.motion import MotionService
from .avatar import Avatar
from ..brand_assets import (
    naiwa_avatar_pixmap,
    title_logo_pixmap,
    user_avatar_pixmap,
)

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
        self._code_language = ""
        blocks = CODE_RE.findall(text)
        self._code_blocks.extend(blocks)
        match = re.search(r"```([^\n`]*)\n", text)
        if match:
            self._code_language = match.group(1).strip()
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
            f"code {{ font-family: '{FONT_MONO}', Consolas, monospace; "
            f"font-size: 12px; background-color: {colors['well']}; }}"
            f"table {{ border-collapse: collapse; margin: 8px 0; }}"
            f"th, td {{ border: 1px solid {colors['border']}; "
            f"padding: 6px 10px; }}"
            f"th {{ background-color: {colors['well']}; font-weight: 600; }}"
        )
        palette = self.palette()
        palette.setColor(QPalette.ColorRole.Link, QColor(colors["text"]))
        palette.setColor(QPalette.ColorRole.LinkVisited, QColor(colors["textMuted"]))
        self.setPalette(palette)
        self.setMarkdown(prepared)
        for frame in self.document().rootFrame().childFrames():
            if isinstance(frame, QTextTable):
                fmt = frame.format()
                fmt.setCellPadding(6)
                fmt.setCellSpacing(0)
                fmt.setBorder(1)
                fmt.setBorderBrush(QColor(colors["border"]))
                fmt.setBorderStyle(
                    QTextFrameFormat.BorderStyle.BorderStyle_Solid
                )
                frame.setFormat(fmt)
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
        try:
            import shiboken6
            if not shiboken6.isValid(self):
                return
        except Exception:
            pass
        maximum = self.maximumWidth()
        if maximum >= 16777215:
            return
        ideal = int(self.document().idealWidth()) + 10
        self.setMinimumWidth(max(self.minimumWidth(), 120, min(ideal, maximum)))

    def _adjust_height(self) -> None:
        try:
            import shiboken6
            if not shiboken6.isValid(self):
                return
        except Exception:
            pass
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


class CodeBlock(QFrame):
    """A fenced code block with its own language header and copy action."""

    def __init__(self, language: str, code: str, parent=None) -> None:
        super().__init__(parent)
        self.code = code.rstrip("\n")
        self.setObjectName("CodeBlock")
        self.setSizePolicy(QSizePolicy.Policy.Expanding,
                           QSizePolicy.Policy.Fixed)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        header = QFrame()
        header.setObjectName("CodeHeader")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(12, 4, 6, 4)
        header_layout.setSpacing(8)
        label = QLabel((language or "代码").upper())
        label.setObjectName("CodeLanguage")
        header_layout.addWidget(label, 1)
        copy = QToolButton()
        copy.setObjectName("codeCopyButton")
        copy.setText("复制")
        copy.setCursor(Qt.CursorShape.PointingHandCursor)
        copy.clicked.connect(
            lambda: QApplication.clipboard().setText(self.code)
        )
        header_layout.addWidget(copy)
        layout.addWidget(header)
        body = QLabel(self.code)
        body.setObjectName("CodeBody")
        body.setTextFormat(Qt.TextFormat.PlainText)
        body.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        body.setWordWrap(False)
        layout.addWidget(body)


class ThinkingDots(QWidget):
    """Three soft dots; the timer runs only while the widget is visible."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setFixedSize(54, 24)
        self._phase = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(60)
        self._timer.timeout.connect(self._tick)

    def showEvent(self, event) -> None:
        self._timer.start()
        super().showEvent(event)

    def hideEvent(self, event) -> None:
        self._timer.stop()
        super().hideEvent(event)

    def _tick(self) -> None:
        self._phase = (self._phase + 0.12) % 1.0
        self.update()

    def paintEvent(self, _event) -> None:
        colors = TOKENS[widget_mode(self)]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        for index in range(3):
            phase = (self._phase + index / 3.0) % 1.0
            wave = 0.5 + 0.5 * math.sin(phase * 6.283185)
            color = QColor(colors["textMuted"])
            color.setAlphaF(0.35 + 0.55 * wave)
            radius = 2.4 + 1.2 * wave
            painter.setBrush(color)
            painter.drawEllipse(
                QRectF(10 + index * 15 - radius,
                       12 - radius, radius * 2, radius * 2))
        painter.end()


class MessageBubble(QWidget):
    def __init__(self, role: str, text: str = "", image: str | None = None,
                 parent=None) -> None:
        super().__init__(parent)
        self.role = role
        self._text = text
        self._image = image
        self._streaming = False
        self._copy_text = text
        self.frameless = (role == "assistant"
                          and os.environ.get("NAIWA_MESSAGE_STYLE", "B") != "A")

        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(10 if self.frameless else 8)

        self.bubble = BubbleFrame(role)
        self.bubble.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        self.body = QVBoxLayout(self.bubble)
        if self.frameless:
            self.bubble.setObjectName("AssistantStream")
            self.bubble.setSizePolicy(QSizePolicy.Policy.Expanding,
                                      QSizePolicy.Policy.Minimum)
            self.body.setContentsMargins(0, 0, 0, 0)
            self.body.setSpacing(8)
        else:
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
            self.view = None
            self.label = None
            self._code_blocks: list[str] = []
            self._content_widgets: list[QWidget] = []
            self._stream_view: MarkdownView | None = None
            self._set_assistant_text(text)
            self._thinking = None
            if not text.strip():
                self._thinking = ThinkingDots()
                self.body.addWidget(self._thinking)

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
            custom = user_avatar_pixmap(28)
            self.user_avatar = Avatar(
                "", 28, pixmap=custom,
                icon="" if custom is not None else "person",
            )
            outer.addWidget(self.bubble, 0, Qt.AlignmentFlag.AlignTop)
            outer.addWidget(self.user_avatar, 0, Qt.AlignmentFlag.AlignTop)
        else:
            icon = "error" if role == "error" else "info" if role == "system" else ""
            self.avatar = Avatar(
                "", 28, pixmap=naiwa_avatar_pixmap(28), icon=icon,
            )
            outer.addWidget(self.avatar, 0, Qt.AlignmentFlag.AlignTop)
            if self.frameless:
                outer.addWidget(self.bubble, 1, Qt.AlignmentFlag.AlignTop)
            else:
                outer.addWidget(self.bubble, 0, Qt.AlignmentFlag.AlignTop)
                outer.addStretch(1)
        self._enter_t = 0.0
        self._entered = False
        self._base_margins = self.body.contentsMargins()
        self._enter_effect = QGraphicsOpacityEffect(self.bubble)
        self._enter_effect.setOpacity(1.0)
        self.bubble.setGraphicsEffect(self._enter_effect)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if self._entered:
            return
        self._entered = True
        if MotionService.instance().multiplier == 0.0:
            self.bubble.setGraphicsEffect(None)
            return
        self._enter_effect.setOpacity(0.0)
        MotionService.instance().animate(
            f"message-enter-{id(self)}", 1.0, self._enter,
            duration_key="fast", easing="enter", start=0.0,
            done=self._finish_enter,
        )

    def _finish_enter(self) -> None:
        self._enter_t = 1.0
        margins = self._base_margins
        self.body.setContentsMargins(
            margins.left(), margins.top(),
            margins.right(), margins.bottom())
        self.bubble.setGraphicsEffect(None)
        self._enter_effect.deleteLater()

    def _enter(self, value: float) -> None:
        self._enter_t = value
        self._enter_effect.setOpacity(value)
        offset = round(6 * (1.0 - value))
        margins = self._base_margins
        self.body.setContentsMargins(
            margins.left(), margins.top() + offset,
            margins.right(), margins.bottom())

    def _drop_thinking(self) -> None:
        if getattr(self, "_thinking", None) is not None:
            self._thinking.deleteLater()
            self._thinking = None

    def set_avatars(self, naiwa: QPixmap | None, user: QPixmap | None) -> None:
        if hasattr(self, "avatar"):
            self.avatar.set_pixmap(naiwa)
            self.avatar.set_text("")
        if hasattr(self, "user_avatar"):
            self.user_avatar.set_pixmap(user)
            self.user_avatar.set_icon("" if user is not None else "person")
            self.user_avatar.set_text("")

    def set_max_width(self, width: int) -> None:
        target = width if self.frameless or self.role in ("error", "system") else int(width * 0.78)
        self.bubble.setMaximumWidth(max(120, target))
        for widget in getattr(self, "_content_widgets", []):
            widget.setMaximumWidth(max(120, width - 24))
            if isinstance(widget, MarkdownView):
                widget.setMinimumWidth(
                    min(width - 24, 420 if len(self._text) > 140 else 240)
                )
                widget._fit_width()
                widget._adjust_height()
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
        self.copy_button.setText("✓")
        QTimer.singleShot(1200, lambda: self.copy_button.setText("复制"))

    def _copy_code(self) -> None:
        if self._code_blocks:
            QApplication.clipboard().setText("\n\n".join(self._code_blocks))

    def _clear_content(self) -> None:
        for widget in self._content_widgets:
            self.body.removeWidget(widget)
            widget.deleteLater()
        self._content_widgets.clear()
        self.view = None
        self._stream_view = None

    def _set_assistant_text(self, text: str) -> None:
        self._clear_content()
        self._code_blocks = []
        cursor = 0
        for match in re.finditer(r"```([^\n`]*)\n(.*?)```", text, re.S):
            prose = text[cursor:match.start()].strip()
            if prose:
                view = MarkdownView()
                view.set_markdown(prose)
                self.body.addWidget(view)
                self._content_widgets.append(view)
                if self.view is None:
                    self.view = view
            language = match.group(1).strip()
            code = match.group(2)
            self._code_blocks.append(code)
            block = CodeBlock(language, code)
            self.body.addWidget(block)
            self._content_widgets.append(block)
            cursor = match.end()
        prose = text[cursor:].strip()
        if prose:
            view = MarkdownView()
            view.set_markdown(prose)
            self.body.addWidget(view)
            self._content_widgets.append(view)
            if self.view is None:
                self.view = view
        if not self._content_widgets:
            view = MarkdownView()
            view.set_markdown(text)
            self.body.addWidget(view)
            self._content_widgets.append(view)
            self.view = view

    def append_chunk(self, chunk: str) -> None:
        self._drop_thinking()
        self._text += chunk
        self._copy_text = self._text
        if self._stream_view is None:
            self._clear_content()
            self._stream_view = MarkdownView()
            self.body.addWidget(self._stream_view)
            self._content_widgets.append(self._stream_view)
            self.view = self._stream_view
        self._stream_view.set_markdown(self._text, streaming=True)

    def end_stream(self, completed: bool = True) -> None:
        self._drop_thinking()
        self._streaming = False
        self._set_assistant_text(self._text)

    def set_error(self, message: str) -> None:
        self._drop_thinking()
        self._text = message
        self._copy_text = message
        if self.view is not None:
            self.view.set_markdown(message, streaming=False)
        elif self.label is not None:
            self.label.setText(message)


class EmptyState(QWidget):
    suggestion_clicked = Signal(str)

    QUIZ_SUGGESTIONS = (
        "解这道数学题",
        "总结这段文字",
        "检查我的答案",
    )
    ASSISTANT_SUGGESTIONS = (
        "帮我理清思路",
        "写一段代码",
        "总结这份资料",
    )

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._source = "quiz"
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(24, 24, 24, 24)
        self._layout.setSpacing(16)
        self._layout.addStretch(1)
        self.logo = Avatar("", 56, pixmap=title_logo_pixmap())
        self._layout.addWidget(self.logo, 0, Qt.AlignmentFlag.AlignHCenter)
        self.greeting = QLabel("今天想解决什么？")
        self.greeting.setObjectName("emptyGreeting")
        self.greeting.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._layout.addWidget(self.greeting)
        self.subtitle = QLabel("把题目、文字或想法发给我。")
        self.subtitle.setObjectName("emptySubtitle")
        self.subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._layout.addWidget(self.subtitle)
        self.chips = QWidget()
        self.chip_layout = QHBoxLayout(self.chips)
        self.chip_layout.setContentsMargins(0, 8, 0, 0)
        self.chip_layout.setSpacing(8)
        self.chip_layout.addStretch(1)
        self.chip_layout.addStretch(1)
        self._layout.addWidget(self.chips)
        self._layout.addStretch(1)
        self._build_chips()

    def set_source(self, source: str) -> None:
        self._source = source
        self._build_chips()

    def set_logo(self, pixmap: QPixmap | None) -> None:
        self.logo.set_pixmap(pixmap)

    def _build_chips(self) -> None:
        while self.chip_layout.count():
            item = self.chip_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        suggestions = (
            self.ASSISTANT_SUGGESTIONS
            if self._source == "assistant"
            else self.QUIZ_SUGGESTIONS
        )
        self.chip_layout.addStretch(1)
        for text in suggestions:
            chip = QPushButton(text)
            chip.setObjectName("emptyChip")
            chip.setCursor(Qt.CursorShape.PointingHandCursor)
            chip.clicked.connect(
                lambda _checked=False, value=text: self.suggestion_clicked.emit(value)
            )
            self.chip_layout.addWidget(chip)
        self.chip_layout.addStretch(1)


class ChatMessageList(SmoothScrollArea):
    suggestion_clicked = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBar(RoundedScrollBar(Qt.Orientation.Vertical, self))
        self.container = QWidget()
        self.container.setObjectName("ChatMessageList")
        outer = QHBoxLayout(self.container)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addStretch(1)
        self.column = QWidget()
        self.column.setMaximumWidth(LAYOUT["transcriptMaxWidth"])
        self.column.setSizePolicy(QSizePolicy.Policy.Expanding,
                                  QSizePolicy.Policy.Preferred)
        self.layout = QVBoxLayout(self.column)
        self.layout.setContentsMargins(24, 24, 24, 24)
        self.layout.setSpacing(24)
        self.layout.addStretch(1)
        outer.addWidget(self.column, 100)
        outer.addStretch(1)
        self.setWidget(self.container)
        self._bubbles: list[MessageBubble] = []
        self._stream_bubble: MessageBubble | None = None
        self._empty = EmptyState()
        self._empty.suggestion_clicked.connect(self.suggestion_clicked.emit)
        self.layout.insertWidget(0, self._empty)
        self.scroll_button = QToolButton(self)
        self.scroll_button.setObjectName("scrollBottom")
        self.scroll_button.setText("↓")
        self.scroll_button.setToolTip("回到最新")
        self.scroll_button.setFixedSize(34, 34)
        self.scroll_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.scroll_button.hide()
        self.scroll_button.clicked.connect(self._scroll_bottom)
        self._scroll_effect = QGraphicsOpacityEffect(self.scroll_button)
        self._scroll_effect.setOpacity(1.0)
        self.scroll_button.setGraphicsEffect(self._scroll_effect)
        self.verticalScrollBar().valueChanged.connect(
            self._update_scroll_button)

    def set_brand_logo(self, pixmap: QPixmap | None,
                       naiwa: QPixmap | None = None,
                       user: QPixmap | None = None) -> None:
        self._empty.set_logo(pixmap)
        naiwa = naiwa if naiwa is not None else pixmap
        for bubble in self._bubbles:
            bubble.set_avatars(naiwa, user)

    def _clear(self) -> None:
        for bubble in self._bubbles:
            bubble.deleteLater()
        self._bubbles.clear()
        self._stream_bubble = None

    def load(self, conversation) -> None:
        self._clear()
        rows = conversation.transcript()
        self._empty.set_source(getattr(conversation, "source", "quiz"))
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
        return int(max(240, self.column.width() - 48))

    def _apply_widths(self) -> None:
        width = self._max_width()
        for bubble in self._bubbles:
            bubble.set_max_width(width)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self._empty.isVisible():
            self._empty.setMinimumHeight(max(120, self.viewport().height() - 36))
        self._apply_widths()
        if hasattr(self, "scroll_button"):
            self._position_scroll_button()
            self._update_scroll_button()

    def _position_scroll_button(self) -> None:
        self.scroll_button.move(
            max(8, self.width() - 34 - 18),
            max(8, self.height() - 34 - 18),
        )

    def _update_scroll_button(self, _value: int = 0) -> None:
        bar = self.verticalScrollBar()
        visible = bar.maximum() - bar.value() > 8
        if visible == self.scroll_button.isVisible():
            return
        if visible:
            self._position_scroll_button()
            self.scroll_button.show()
            self.scroll_button.raise_()
            MotionService.instance().animate(
                "scroll-button", 1.0, self._scroll_button_t,
                duration_key="fast", easing="enter", start=0.0)
        else:
            self._scroll_effect.setOpacity(0.0)
            self.scroll_button.hide()

    def _scroll_button_t(self, value: float) -> None:
        self._scroll_effect.setOpacity(value)
        base = max(8, self.height() - 34 - 18)
        self.scroll_button.move(
            max(8, self.width() - 34 - 18),
            base + round(6 * (1.0 - value)),
        )

    def _scroll_bottom(self) -> None:
        try:
            import shiboken6
            if not shiboken6.isValid(self):
                return
        except Exception:
            pass
        bar = self.verticalScrollBar()
        MotionService.instance().animate_value(
            f"message-scroll-{id(bar)}", bar.value(), bar.maximum(),
            lambda value: bar.setValue(int(round(value))),
            duration_key="fast", easing="standard",
        )
