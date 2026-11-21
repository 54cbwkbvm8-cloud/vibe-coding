"""Session top bar: title, state, model, settings, window controls."""

from __future__ import annotations

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QHBoxLayout, QLabel, QToolButton, QVBoxLayout, QWidget

from ..design.components import LineIconButton
from .controls import StatusDot

STATE_TEXT = {
    "idle": "待机",
    "thinking": "思考中",
    "answering": "回答中",
    "listening": "聆听中",
    "error": "出错",
}


class ChatTopBar(QWidget):
    settings_requested = Signal()
    tray_requested = Signal()
    minimize_requested = Signal()
    compact_requested = Signal()
    pin_toggled = Signal(bool)
    menu_requested = Signal()
    # Compatibility with the pre-P4 title bar API.
    close_requested = Signal()
    compact_toggle_requested = Signal()
    input_requested = Signal()
    official_risk_requested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("ChatTopBar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedHeight(54)
        self._drag_offset: QPoint | None = None
        self._settings_saved = False
        self._chat_title = ""
        self._chat_status = ""
        self._chat_model = ""

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 6, 10, 6)
        layout.setSpacing(8)

        self.menu_button = LineIconButton("menu", "展开侧栏")
        self.menu_button.clicked.connect(self.menu_requested.emit)
        self.menu_button.hide()
        layout.addWidget(self.menu_button)

        title_box = QVBoxLayout()
        title_box.setSpacing(1)
        self.title_label = QLabel("新对话")
        self.title_label.setObjectName("sessionTitle")
        self.title_label.setTextFormat(Qt.TextFormat.PlainText)
        self.title_label.setStyleSheet("font-size:15px; font-weight:600;")
        status_row = QHBoxLayout()
        status_row.setSpacing(6)
        self.dot = StatusDot()
        self.status_label = QLabel("待机")
        self.status_label.setProperty("muted", True)
        self.status_label.setStyleSheet("font-size:12px;")
        self.model_label = QLabel("")
        self.model_label.setProperty("muted", True)
        self.model_label.setStyleSheet("font-size:12px;")
        status_row.addWidget(self.dot)
        status_row.addWidget(self.status_label)
        status_row.addWidget(self.model_label)
        status_row.addStretch(1)
        title_box.addWidget(self.title_label)
        title_box.addLayout(status_row)
        layout.addLayout(title_box, 1)

        self.official_badge = QToolButton()
        self.official_badge.setObjectName("officialRiskBadge")
        self.official_badge.setText("官网风险")
        self.official_badge.setCursor(Qt.CursorShape.PointingHandCursor)
        self.official_badge.hide()
        self.official_badge.clicked.connect(self.official_risk_requested.emit)
        layout.addWidget(self.official_badge)

        self.settings_button = LineIconButton("settings", "设置")
        self.settings_button.clicked.connect(self.settings_requested.emit)
        layout.addWidget(self.settings_button)

        self.tray_button = LineIconButton("tray", "隐藏到托盘")
        self.close_button = self.tray_button
        self.tray_button.clicked.connect(self.tray_requested.emit)
        self.tray_button.clicked.connect(self.close_requested.emit)
        layout.addWidget(self.tray_button)
        self.minimize_button = LineIconButton("minimize", "最小化")
        self.minimize_button.clicked.connect(self.minimize_requested.emit)
        layout.addWidget(self.minimize_button)
        self.compact_button = LineIconButton("compact", "紧凑模式")
        self.compact_button.clicked.connect(self.compact_requested.emit)
        self.compact_button.clicked.connect(self.compact_toggle_requested.emit)
        layout.addWidget(self.compact_button)
        self.pin_button = LineIconButton("pin", "取消置顶")
        self.pin_button.setCheckable(True)
        self.pin_button.setChecked(True)
        self.pin_button.toggled.connect(self._pin_changed)
        layout.addWidget(self.pin_button)

    def _pin_changed(self, checked: bool) -> None:
        self.pin_button.setToolTip(
            "已置顶，再次点击取消" if checked else "置顶"
        )
        self.pin_toggled.emit(checked)

    def set_left_inset(self, inset: int) -> None:
        layout = self.layout()
        if layout is not None:
            margins = layout.contentsMargins()
            layout.setContentsMargins(max(0, inset) + 14, margins.top(),
                                      margins.right(), margins.bottom())

    def set_title(self, title: str) -> None:
        self.title_label.setText(title)

    def set_state(self, state: str, text: str = "") -> None:
        self.dot.set_state(state)
        self.status_label.setText(text or STATE_TEXT.get(state, state))

    def set_model(self, model: str) -> None:
        self.model_label.setText(f"· {model}" if model else "")

    def set_menu_visible(self, visible: bool) -> None:
        self.menu_button.setVisible(visible)

    def set_compact(self, compact: bool) -> None:
        self.compact_button.kind = "expand" if compact else "compact"
        self.compact_button.setToolTip("展开" if compact else "紧凑模式")
        self.compact_button.update()

    def set_pinned(self, pinned: bool) -> None:
        self.pin_button.blockSignals(True)
        self.pin_button.setChecked(pinned)
        self.pin_button.blockSignals(False)
        self.pin_button.setToolTip(
            "已置顶，再次点击取消" if pinned else "置顶"
        )

    def apply_brand(self, runtime) -> None:
        self._brand_name = getattr(runtime, "software_name", "")

    def set_settings_page_active(self, active: bool) -> None:
        self.settings_button.setVisible(not active)

    def set_settings_context(self, page: str | None) -> None:
        if page is not None:
            if not self._settings_saved:
                self._chat_title = self.title_label.text()
                self._chat_status = self.status_label.text()
                self._chat_model = self.model_label.text()
                self._settings_saved = True
            self.title_label.setText(page)
            self.status_label.setText("设置")
            self.dot.hide()
            self.model_label.hide()
            return
        if not self._settings_saved:
            return
        self.title_label.setText(self._chat_title)
        self.status_label.setText(self._chat_status)
        self.model_label.setText(self._chat_model)
        self.dot.show()
        self.model_label.show()
        self._settings_saved = False

    def set_input_mode_active(self, active: bool) -> None:
        return

    def set_no_focus_mode(self, enabled: bool) -> None:
        return

    def set_compact_mode(self, compact: bool) -> None:
        self.set_compact(compact)

    def set_official_mode_badge(self, visible: bool) -> None:
        self.official_badge.setVisible(visible)

    def set_official_login_state(self, state: str) -> None:
        labels = {
            "logged_in": "官网已登录",
            "logged_out": "官网未登录",
            "unknown": "官网登录未知",
        }
        self.official_badge.setToolTip(labels.get(state, "官网风险说明"))

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = (event.globalPosition().toPoint()
                                 - self.window().frameGeometry().topLeft())
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.window().move(event.globalPosition().toPoint() - self._drag_offset)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._drag_offset = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            window = self.window()
            if window.isMaximized():
                window.showNormal()
            else:
                window.showMaximized()
        super().mouseDoubleClickEvent(event)
