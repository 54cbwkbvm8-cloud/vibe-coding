"""Composer attachment chips, details/consent dialogs and the drop hint."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ...services.attachment_session import (
    CONSENT_TEXT,
    CONSENT_TITLE,
    AttachmentDraft,
)
from ..design.components import Dialog
from ..design.motion import MotionService
from ..design.radius import BASE_RADIUS
from ..design.theme import TOKENS
from ..design.mode import widget_mode


_STATUS = {
    "parsing": "解析中…",
    "cancelled": "已取消",
}


class AttachmentChip(QFrame):
    clicked = Signal(str)
    remove_requested = Signal(str)

    def __init__(self, draft: AttachmentDraft, parent=None,
                 delay_ms: int = 0) -> None:
        super().__init__(parent)
        self.setObjectName("AttachmentChip")
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setFixedHeight(46)
        self.setMaximumWidth(220)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.draft_id = draft.id
        self._name = draft.name
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 5, 4, 5)
        layout.setSpacing(8)
        self.badge = QLabel(_badge(draft))
        self.badge.setObjectName("AttachmentBadge")
        self.name_label = QLabel()
        self.name_label.setObjectName("AttachmentName")
        self.meta = QLabel()
        self.meta.setProperty("muted", True)
        self.meta.setStyleSheet("font-size:11px;")
        for label, size in ((self.badge, 11), (self.name_label, 12),
                            (self.meta, 11)):
            font = label.font()
            font.setPixelSize(size)
            label.setFont(font)
        text_box = QVBoxLayout()
        text_box.setContentsMargins(0, 0, 0, 0)
        text_box.setSpacing(0)
        self.name_label.setStyleSheet("font-size:12px;")
        text_box.addWidget(self.name_label)
        text_box.addWidget(self.meta)
        self.close_button = QToolButton()
        self.close_button.setObjectName("attachmentClose")
        self.close_button.setText("×")
        self.close_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_button.clicked.connect(
            lambda: self.remove_requested.emit(self.draft_id))
        layout.addWidget(self.badge)
        layout.addLayout(text_box, 1)
        layout.addWidget(self.close_button)
        self._effect = QGraphicsOpacityEffect(self)
        self._effect.setOpacity(0.0)
        self.setGraphicsEffect(self._effect)
        if delay_ms > 0:
            QTimer.singleShot(delay_ms, self._fade_in)
        else:
            self._fade_in()
        self.update_draft(draft)

    def _fade_in(self) -> None:
        MotionService.instance().animate(
            f"chip-in-{id(self)}", 1.0, self._opacity,
            duration_key="fast", easing="enter",
        )

    def _opacity(self, value: float) -> None:
        self._effect.setOpacity(value)

    def update_draft(self, draft: AttachmentDraft) -> None:
        metrics = QFontMetrics(self.name_label.font())
        self.name_label.setText(metrics.elidedText(
            draft.name, Qt.TextElideMode.ElideMiddle, 78))
        self.name_label.setToolTip(draft.name)
        self.badge.setText(_badge(draft))
        if draft.status == "ready":
            self.meta.setText(
                f"{draft.display_size} · {draft.token_estimate}t")
        elif draft.status == "error":
            self.meta.setText(
                "内存不足" if draft.error_code == "memory" else "失败")
        else:
            self.meta.setText(_STATUS.get(draft.status, draft.status))
        self.setProperty("state", draft.status)
        self.badge.setProperty("state", draft.status)
        if draft.status == "error":
            self.name_label.setStyleSheet(
                "font-size:12px; font-weight:700;")
        else:
            self.name_label.setStyleSheet("font-size:12px;")
        for widget in (self, self.badge):
            widget.style().unpolish(widget)
            widget.style().polish(widget)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.draft_id)
        super().mouseReleaseEvent(event)

    def fade_out(self, done) -> None:
        MotionService.instance().animate(
            f"chip-in-{id(self)}", 0.0, self._opacity,
            duration_key="fast", easing="exit", done=done,
        )


def _badge(draft: AttachmentDraft) -> str:
    if draft.status == "error":
        return "!"
    suffix = draft.name.rsplit(".", 1)[-1].upper() if "." in draft.name else "FILE"
    if len(suffix) > 4:
        suffix = "FILE"
    return suffix


class AttachmentStrip(QWidget):
    """One row of chips above the Composer input."""

    clear_content_requested = Signal()

    def __init__(self, manager, parent=None) -> None:
        super().__init__(parent)
        self._manager = manager
        self._chips: dict[str, AttachmentChip] = {}
        self.setVisible(False)
        self._layout = QGridLayout(self)
        self._layout.setContentsMargins(0, 2, 0, 2)
        self._layout.setSpacing(6)
        manager.changed.connect(self.sync)

    def sync(self) -> None:
        drafts = {draft.id: draft for draft in self._manager.drafts}
        for draft_id in list(self._chips):
            if draft_id not in drafts:
                chip = self._chips.pop(draft_id)
                chip.fade_out(chip.deleteLater)
        for draft in self._manager.drafts:
            chip = self._chips.get(draft.id)
            if chip is None:
                delay = min(len(self._chips), 4) * 40
                chip = AttachmentChip(draft, self, delay_ms=delay)
                chip.clicked.connect(self._show_details)
                chip.remove_requested.connect(self._remove)
                self._chips[draft.id] = chip
            else:
                chip.update_draft(draft)
        while self._layout.count():
            self._layout.takeAt(0)
        for index, draft in enumerate(self._manager.drafts):
            chip = self._chips.get(draft.id)
            if chip is not None:
                self._layout.addWidget(chip, index // 3, index % 3)
        self.setVisible(bool(self._chips))

    def _show_details(self, draft_id: str) -> None:
        draft = next(
            (d for d in self._manager.drafts if d.id == draft_id), None)
        if draft is not None:
            dialog = AttachmentDetailsDialog(draft, self)
            dialog.clear_requested.connect(self.clear_content_requested.emit)
            dialog.exec()

    def _remove(self, draft_id: str) -> None:
        self._manager.remove(draft_id)


class AttachmentDetailsDialog(Dialog):
    clear_requested = Signal()

    def __init__(self, draft: AttachmentDraft, parent=None) -> None:
        super().__init__("附件详情", "", parent)
        lines = [
            f"文件名：{draft.name}",
            f"大小：{draft.display_size}",
            f"状态：{_STATUS.get(draft.status, '就绪' if draft.ready else draft.status)}",
        ]
        if draft.ready:
            lines.append(f"预计 tokens：{draft.token_estimate}")
            if draft.attachment is not None and draft.attachment.truncated:
                lines.append("内容过长，已截断并标记。")
        elif draft.status == "error":
            lines.append(
                "内存不足，已停止解析。" if draft.error_code == "memory"
                else "这个文件没有被读取或发送，可以删除后换一个文件。")
        lines.append(
            "文件内容会留在本会话上下文中，后续追问会重复计入输入费用。")
        lines.append("文件内容只保存在内存中，不会写入磁盘。")
        for line in lines:
            label = QLabel(line)
            label.setObjectName("dialogBody")
            label.setWordWrap(True)
            label.setTextFormat(Qt.TextFormat.PlainText)
            self.content.addWidget(label)
        clear = self.add_button("清除本会话的文件内容", "secondary")
        clear.clicked.connect(self._clear)
        self._ok = self.add_button("关闭", "secondary")
        self._ok.clicked.connect(self.accept)

    def _clear(self) -> None:
        self.clear_requested.emit()
        self.accept()


class AttachmentConsentDialog(Dialog):
    def __init__(self, parent=None) -> None:
        super().__init__(CONSENT_TITLE, CONSENT_TEXT, parent)
        note = QLabel("同意后可在设置 → 识别、语音与文件 中撤回。")
        note.setObjectName("dialogBody")
        note.setProperty("muted", True)
        note.setWordWrap(True)
        self.content.addWidget(note)
        cancel = self.add_button("取消", "secondary")
        accept = self.add_button("同意并发送", "primary")
        cancel.clicked.connect(self.reject)
        accept.clicked.connect(self.accept)


class DropOverlay(QWidget):
    """Rounded, fading hint shown while files are dragged over the window."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._t = 0.0
        self.hide()

    def show_hint(self) -> None:
        self.setGeometry(self.parent().rect())
        self.show()
        self.raise_()
        MotionService.instance().animate(
            "drop-overlay", 1.0, self._set_t,
            duration_key="fast", easing="enter",
        )

    def hide_hint(self) -> None:
        MotionService.instance().animate(
            "drop-overlay", 0.0, self._set_t,
            duration_key="fast", easing="exit",
            done=self.hide,
        )

    def _set_t(self, value: float) -> None:
        self._t = value
        self.update()

    def paintEvent(self, _event) -> None:
        colors = TOKENS[widget_mode(self)]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        alpha = int(round(235 * self._t))
        fill = QColor(colors["surface"])
        fill.setAlpha(alpha)
        border = QColor(colors["controlBorderHover"])
        border.setAlpha(alpha)
        rect = QRectF(self.rect()).adjusted(14, 14, -14, -14)
        painter.setBrush(fill)
        painter.setPen(QPen(border, 1))
        painter.drawRoundedRect(rect, BASE_RADIUS, BASE_RADIUS)
        text = QColor(colors["text"])
        text.setAlpha(alpha)
        muted = QColor(colors["textMuted"])
        muted.setAlpha(alpha)
        title = QFont("Microsoft YaHei UI")
        title.setPixelSize(18)
        title.setBold(True)
        painter.setFont(title)
        painter.setPen(text)
        painter.drawText(rect.adjusted(0, 40, 0, 0),
                         Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
                         "松开以添加文件")
        body = QFont("Microsoft YaHei UI")
        body.setPixelSize(13)
        painter.setFont(body)
        painter.setPen(muted)
        painter.drawText(
            rect.adjusted(0, 78, 0, 0),
            Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
            "文本、代码、PDF、Office 文档、压缩包、图片",
        )
        painter.end()