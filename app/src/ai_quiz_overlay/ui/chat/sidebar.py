"""Left sidebar: brand, new conversation, recent list, status, nav."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFontMetrics, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ...services.conversation_store import ConversationStore
from .avatar import Avatar
from .controls import NavRow, ShortcutButton
from .conversation_list import ID_ROLE, ConversationList


class StatusCard(QFrame):
    clicked = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(10)
        self.avatar = Avatar("", 28)
        layout.addWidget(self.avatar)
        text = QVBoxLayout()
        text.setSpacing(2)
        self.primary = QLabel("API 接入")
        self.primary.setStyleSheet("font-size:14px; font-weight:500;")
        self.secondary = QLabel("未配置 Key")
        self.secondary.setProperty("muted", True)
        self.secondary.setStyleSheet("font-size:12px;")
        self.pet = QLabel("桌宠：未连接")
        self.pet.setProperty("muted", True)
        self.pet.setStyleSheet("font-size:12px;")
        for label in (self.primary, self.secondary, self.pet):
            label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            text.addWidget(label)
        layout.addLayout(text, 1)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(event)


class SidebarContent(QWidget):
    new_requested = Signal()
    clear_requested = Signal()
    conversation_selected = Signal(int)
    delete_requested = Signal(int)
    settings_requested = Signal()
    persona_requested = Signal()
    status_clicked = Signal()

    def __init__(self, store: ConversationStore, parent=None) -> None:
        super().__init__(parent)
        self._store = store
        self.setObjectName("ChatSidebar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedWidth(260)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 10)
        layout.setSpacing(10)

        header = QHBoxLayout()
        header.setSpacing(10)
        self.logo = Avatar("", 28)
        header.addWidget(self.logo)
        title_box = QVBoxLayout()
        title_box.setSpacing(1)
        self.name_label = QLabel("奶蛙的荣光")
        self.name_label.setTextFormat(Qt.TextFormat.PlainText)
        self.name_label.setStyleSheet("font-size:15px; font-weight:600;")
        self.subtitle_label = QLabel("搜题模式")
        self.subtitle_label.setProperty("muted", True)
        self.subtitle_label.setStyleSheet("font-size:12px;")
        title_box.addWidget(self.name_label)
        title_box.addWidget(self.subtitle_label)
        header.addLayout(title_box, 1)
        layout.addLayout(header)

        self.new_button = ShortcutButton("＋  新对话", "Ctrl+K")
        self.new_button.clicked.connect(self.new_requested.emit)
        layout.addWidget(self.new_button)

        recent = QHBoxLayout()
        recent.setContentsMargins(2, 0, 2, 0)
        recent_label = QLabel("最近对话")
        recent_label.setProperty("muted", True)
        recent_label.setStyleSheet("font-size:12px; font-weight:600;")
        self.clear_button = QToolButton()
        self.clear_button.setObjectName("sidebarClear")
        self.clear_button.setText("清空")
        self.clear_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clear_button.setToolTip("清空全部会话")
        self.clear_button.clicked.connect(self.clear_requested.emit)
        recent.addWidget(recent_label)
        recent.addStretch(1)
        recent.addWidget(self.clear_button)
        layout.addLayout(recent)

        self.list = ConversationList()
        self.list.conversation_selected.connect(self.conversation_selected.emit)
        self.list.delete_requested.connect(self.delete_requested.emit)
        layout.addWidget(self.list, 1)

        self.status = StatusCard()
        self.status.clicked.connect(self.status_clicked.emit)
        layout.addWidget(self.status)

        self.persona_row = NavRow("persona", "人设")
        self.persona_row.clicked.connect(self.persona_requested.emit)
        layout.addWidget(self.persona_row)
        self.settings_row = NavRow("settings", "设置")
        self.settings_row.clicked.connect(self.settings_requested.emit)
        layout.addWidget(self.settings_row)

        footer = QLabel("API Key 仅保存在本机，\n使用 Windows 加密保存")
        footer.setWordWrap(True)
        footer.setProperty("muted", True)
        footer.setStyleSheet("font-size:12px;")
        layout.addWidget(footer)

        self.refresh()

    def set_brand(self, name: str, pixmap: QPixmap | None) -> None:
        self._full_name = name
        self.name_label.setToolTip(name)
        self.name_label.setText(QFontMetrics(self.name_label.font()).elidedText(
            name, Qt.TextElideMode.ElideRight, 196))
        self.logo.set_pixmap(pixmap)
        self.status.avatar.set_pixmap(pixmap)

    def set_status_avatar(self, pixmap: QPixmap | None) -> None:
        self.status.avatar.set_pixmap(pixmap)

    def set_model(self, model: str) -> None:
        self._model = model
        self._refresh_subtitle()

    def set_mode(self, mode: str) -> None:
        self._mode = mode
        self._refresh_subtitle()

    def _refresh_subtitle(self) -> None:
        mode = getattr(self, "_mode", "搜题模式")
        model = getattr(self, "_model", "")
        self.subtitle_label.setText(f"{mode} · {model}" if model else mode)

    def set_api(self, configured: bool) -> None:
        self.status.primary.setText("API 接入")
        self.status.secondary.setText("Key 已配置" if configured else "未配置 Key")
        self.status.setCursor(
            Qt.CursorShape.ArrowCursor if configured else Qt.CursorShape.PointingHandCursor
        )

    def set_pet(self, text: str) -> None:
        self.status.pet.setText(f"桌宠：{text}")

    def refresh(self) -> None:
        rows = [
            {"id": item.id, "title": item.title, "source": item.source_label}
            for item in self._store.conversations
        ]
        self.list.set_conversations(rows, self._store.active.id)

    def set_active(self, conversation_id: int) -> None:
        for row in range(self.list.count()):
            item = self.list.item(row)
            if item is not None and int(item.data(ID_ROLE)) == conversation_id:
                self.list.setCurrentRow(row)
                break
