"""Bottom composer: auto-growing input, screenshot/mic/send, hint."""

from __future__ import annotations

import math
import os

from PySide6.QtCore import QMimeData, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QKeyEvent, QPainter, QPalette, QPen
from PySide6.QtWidgets import (
    QAbstractButton,
    QHBoxLayout,
    QLabel,
    QFrame,
    QPlainTextEdit,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ..design.components import LineIconButton
from ..design.icons import paint_icon
from ..design.motion import MotionService
from ..design.radius import BASE_RADIUS
from ..design.mode import widget_mode
from ..design.theme import TOKENS
from ..screenshot_preview import ScreenshotPreview
from .attachment_ui import AttachmentStrip, DropOverlay

HINT = "Enter 发送 · Shift+Enter 换行 · 回答可能有误，重要内容请自行核对"


class AutoTextEdit(QPlainTextEdit):
    send_requested = Signal()
    files_pasted = Signal(list)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setPlaceholderText("输入问题，Enter 发送…")
        self.setTabChangesFocus(True)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.textChanged.connect(self._adjust_height)
        self._adjust_height()

    def _adjust_height(self) -> None:
        line = max(16, self.fontMetrics().lineSpacing())
        doc_height = self.document().size().height()
        lines = max(1, min(6, math.ceil(doc_height / max(1, line))))
        target = line * lines + 16
        if (self.isVisible() and self.height() > 30
                and os.environ.get("QT_QPA_PLATFORM") != "offscreen"):
            MotionService.instance().animate_value(
                f"composer-height-{id(self)}",
                self.height(),
                target,
                lambda value: self.setFixedHeight(int(round(value))),
                duration_key="fast",
                easing="standard",
            )
        else:
            self.setFixedHeight(target)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if (
            event.key() == Qt.Key.Key_V
            and event.modifiers() & Qt.KeyboardModifier.ControlModifier
        ):
            from PySide6.QtWidgets import QApplication
            files = ChatInputBar._local_files(
                QApplication.clipboard().mimeData())
            if files:
                self.files_pasted.emit(files)
                event.accept()
                return
        is_enter = event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
        has_shift = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        if is_enter and not has_shift:
            self.send_requested.emit()
            event.accept()
            return
        super().keyPressEvent(event)


class SendButton(QAbstractButton):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setFixedSize(36, 36)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._busy = False
        self._icon_t = 0.0

    def sizeHint(self) -> QSize:
        return QSize(36, 36)

    def set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.setToolTip("停止生成" if busy else "发送")
        MotionService.instance().animate(
            f"send-icon-{id(self)}", 1.0 if busy else 0.0,
            self._set_icon_t, duration_key="fast", easing="standard",
        )

    def _set_icon_t(self, value: float) -> None:
        self._icon_t = value
        self.update()

    def paintEvent(self, _event) -> None:
        mode = widget_mode(self)
        colors = TOKENS[mode]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        if not self.isEnabled():
            fill = QColor(colors["control"])
            ink = QColor(colors["textDisabled"])
        elif self.isDown():
            fill = QColor(colors["controlPressed"])
            ink = QColor(colors["accentText"])
        else:
            fill = QColor(colors["accentStrong"])
            ink = QColor(colors["accentText"])
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(fill)
        painter.drawRoundedRect(rect, BASE_RADIUS, BASE_RADIUS)
        icon_rect = rect.adjusted(8, 8, -8, -8)
        painter.setOpacity(1.0 - self._icon_t)
        paint_icon(painter, "send", icon_rect, ink, 1.7)
        painter.setOpacity(self._icon_t)
        paint_icon(painter, "stop", icon_rect, ink, 1.7)
        painter.setOpacity(1.0)
        if self.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(colors["focus"]), 2))
            painter.drawRoundedRect(rect.adjusted(1, 1, -1, -1), BASE_RADIUS, BASE_RADIUS)
        painter.end()


class ChatInputBar(QWidget):
    send_requested = Signal()
    stop_requested = Signal()
    screenshot_requested = Signal()
    voice_requested = Signal()
    text_changed = Signal(str)
    files_requested = Signal()
    files_dropped = Signal(list)
    files_pasted = Signal(list)
    files_clear_requested = Signal()

    def __init__(self, parent=None, compact: bool = False) -> None:
        super().__init__(parent)
        self.setObjectName("ChatInputBar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setAcceptDrops(True)
        self._attachment_strip: AttachmentStrip | None = None
        self._busy = False
        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 4, 24, 8)
        outer.setSpacing(6)

        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        row.addStretch(1)
        self.composer = QFrame()
        self.composer.setObjectName("Composer")
        self.composer.setMaximumWidth(760)
        self.composer.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )
        card = QVBoxLayout(self.composer)
        card.setContentsMargins(14, 12, 12, 10)
        card.setSpacing(8)

        self.screenshot_preview = ScreenshotPreview()
        self.screenshot_preview.remove_requested.connect(self.clear_screenshot)
        card.addWidget(self.screenshot_preview)
        self._attachment_host = QWidget()
        self._attachment_host_layout = QVBoxLayout(self._attachment_host)
        self._attachment_host_layout.setContentsMargins(0, 0, 0, 0)
        self._attachment_host_layout.setSpacing(0)
        self._attachment_host.hide()
        card.addWidget(self._attachment_host)

        self.input = AutoTextEdit()
        self.input.setObjectName("composerInput")
        self.input.send_requested.connect(self._send_or_stop)
        self.input.files_pasted.connect(self.files_pasted.emit)
        self.input.textChanged.connect(self._text_changed)
        card.addWidget(self.input)

        toolbar = QHBoxLayout()
        toolbar.setContentsMargins(0, 0, 0, 0)
        toolbar.setSpacing(6)
        self.screenshot_button = LineIconButton("camera", "区域截图（Ctrl+Alt+A）")
        self.screenshot_button.clicked.connect(self.screenshot_requested.emit)
        toolbar.addWidget(self.screenshot_button)
        self.mic_button = LineIconButton("mic", "语音输入")
        self.mic_button.setEnabled(False)
        self.mic_button.clicked.connect(self.voice_requested.emit)
        toolbar.addWidget(self.mic_button)
        self.attach_button = LineIconButton(
            "paperclip",
            "添加文件（文本、代码、PDF、Office 文档、压缩包、图片）",
        )
        self.attach_button.clicked.connect(self.files_requested.emit)
        toolbar.addWidget(self.attach_button)
        toolbar.addStretch(1)
        self.send_button = SendButton()
        self.send_button.setToolTip("发送")
        self.send_button.clicked.connect(self._send_or_stop)
        toolbar.addWidget(self.send_button)
        card.addLayout(toolbar)

        row.addWidget(self.composer, 100)
        row.addStretch(1)
        outer.addLayout(row)

        self.hint = QLabel(HINT)
        self.hint.setProperty("muted", True)
        self.hint.setStyleSheet("font-size:12px;")
        self.hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.hint.setVisible(not compact)
        outer.addWidget(self.hint)
        self._update_send_enabled()

    def _send_or_stop(self) -> None:
        if self._busy:
            self.stop_requested.emit()
        else:
            self.send_requested.emit()

    def _text_changed(self) -> None:
        self._update_send_enabled()
        self.text_changed.emit(self.input.toPlainText())

    def set_attachment_manager(self, manager) -> None:
        self._attachment_manager = manager
        self._attachment_strip = AttachmentStrip(manager)
        self._attachment_strip.clear_content_requested.connect(
            self.files_clear_requested.emit)
        self._attachment_host_layout.addWidget(self._attachment_strip)
        self._attachment_host.setVisible(True)
        manager.changed.connect(self._update_send_enabled)
        manager.notice.connect(lambda _text: self._update_send_enabled())

    def set_cost_estimator(self, estimator) -> None:
        self._cost_estimator = estimator
        self._update_send_enabled()

    def _update_send_enabled(self) -> None:
        manager = getattr(self, "_attachment_manager", None)
        parsing = bool(manager and manager.has_parsing)
        self.send_button.setEnabled(
            (not parsing)
            and (self._busy or bool(self.input.toPlainText().strip()))
        )
        if manager is not None and manager.drafts:
            ready = len(manager.ready_drafts)
            errors = sum(
                1 for draft in manager.drafts if draft.status == "error")
            cost = ""
            estimator = getattr(self, "_cost_estimator", None)
            if estimator is not None and manager.tokens:
                estimate = estimator(manager.tokens)
                if estimate is not None:
                    cost = (
                        f"，输入约 ¥{estimate.cost_cny:.4f}（估算，以官方为准）")
            self.hint.setText(
                f"将发送 {ready} 个文件，约 {manager.tokens} tokens"
                + cost
                + (f"；已跳过 {errors} 个" if errors else "")
            )
        else:
            self.hint.setText(HINT)

    @staticmethod
    def _local_files(mime: QMimeData) -> list[str]:
        if mime is None or not mime.hasUrls():
            return []
        return [
            url.toLocalFile()
            for url in mime.urls()
            if url.isLocalFile() and url.toLocalFile()
        ]

    def dragEnterEvent(self, event) -> None:
        files = self._local_files(event.mimeData())
        if files:
            event.acceptProposedAction()
            self._drop_active = True
            self._drop_hint(True)
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event) -> None:
        if self._local_files(event.mimeData()):
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dragLeaveEvent(self, event) -> None:
        self._drop_hint(False)
        super().dragLeaveEvent(event)

    def dropEvent(self, event) -> None:
        files = self._local_files(event.mimeData())
        self._drop_hint(False)
        if files:
            event.acceptProposedAction()
            self.files_dropped.emit(files)
        else:
            super().dropEvent(event)

    def _drop_hint(self, active: bool) -> None:
        window = self.window()
        overlay = getattr(window, "drop_overlay", None)
        if overlay is None:
            return
        if active:
            overlay.show_hint()
        else:
            overlay.hide_hint()

    def text(self) -> str:
        return self.input.toPlainText()

    def set_text(self, text: str) -> None:
        self.input.setPlainText(text)

    def clear(self) -> None:
        self.input.clear()

    def focus_input(self) -> None:
        self.input.setFocus(Qt.FocusReason.ShortcutFocusReason)
        self.input.selectAll()

    def append_text(self, text: str) -> None:
        cursor = self.input.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        self.input.setTextCursor(cursor)
        self.input.insertPlainText(text)
        self.input.setFocus(Qt.FocusReason.ShortcutFocusReason)

    def set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.input.setEnabled(not busy)
        self.screenshot_button.setEnabled(not busy)
        self.send_button.set_busy(busy)
        self.send_button.setEnabled(True)
        self._update_send_enabled()

    def set_send_enabled(self, enabled: bool) -> None:
        self.send_button.setEnabled(enabled or self._busy)

    def set_voice_available(self, available: bool) -> None:
        self.mic_button.setEnabled(available)
        self.mic_button.setToolTip("语音输入" if available else "语音未启用")

    def set_listening(self, listening: bool) -> None:
        self.mic_button.setToolTip("正在聆听…" if listening else "语音输入")
        self.mic_button.setProperty("listening", listening)
        self.mic_button.update()

    def set_screenshot(self, image) -> None:
        self.screenshot_preview.set_image(image)

    def screenshot_image(self):
        return self.screenshot_preview.image()

    def clear_screenshot(self) -> None:
        self.screenshot_preview.clear_image()
