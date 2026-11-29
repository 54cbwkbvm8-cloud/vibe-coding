"""Sidebar conversation list with rounded selection and hover delete."""

from __future__ import annotations

from PySide6.QtCore import QRectF, QSignalBlocker, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QListWidget,
    QListWidgetItem,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
)

from ..design.radius import radius_for_size
from ..design.mode import palette_mode, widget_mode
from ..design.theme import TOKENS
from ..design.icons import paint_icon
from ..design.components import RoundedScrollBar
from ..design.motion import MotionService
from ..design.snapshot import SnapshotOverlay

ID_ROLE = int(Qt.ItemDataRole.UserRole) + 10
SOURCE_ROLE = int(Qt.ItemDataRole.UserRole) + 11
DELETE_WIDTH = 28


class ConversationDelegate(QStyledItemDelegate):
    def sizeHint(self, option: QStyleOptionViewItem, index) -> QSize:
        return QSize(0, 40)

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index) -> None:
        widget = option.widget
        palette = widget.palette() if widget is not None else option.palette
        mode = widget_mode(widget) if widget is not None else palette_mode(palette)
        colors = TOKENS[mode]
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)
        surface = QRectF(option.rect.adjusted(1, 1, -1, -1))
        radius = radius_for_size(surface.width(), surface.height())

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if selected:
            near = False
            if widget is not None and hasattr(widget, "_indicator"):
                near = abs(widget._indicator - index.row()) <= 1.0
            fg = QColor(colors["accentText"] if near else colors["text"])
            muted = QColor(colors["accentText"] if near else colors["textMuted"])
            if not hovered:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(Qt.BrushStyle.NoBrush)
            else:
                painter.setPen(QPen(QColor(colors["controlBorder"]), 1))
                painter.setBrush(QColor(colors["controlHover"]))
                painter.drawRoundedRect(surface, radius, radius)
        elif hovered:
            fg = QColor(colors["text"])
            muted = QColor(colors["textMuted"])
            painter.setPen(QPen(QColor(colors["controlBorder"]), 1))
            painter.setBrush(QColor(colors["controlHover"]))
            painter.drawRoundedRect(surface, radius, radius)
        else:
            fg = QColor(colors["text"])
            muted = QColor(colors["textMuted"])
            painter.setPen(QPen(QColor(colors["controlBorder"]), 1))
            painter.setBrush(QColor(colors["control"]))
            painter.drawRoundedRect(surface, radius, radius)

        title = index.data(Qt.ItemDataRole.DisplayRole) or ""
        source = index.data(SOURCE_ROLE) or ""

        source_width = 40
        delete = hovered
        right_pad = DELETE_WIDTH if delete else 8
        text_rect = surface.adjusted(10, 0, -source_width - right_pad - 6, 0)
        title_font = QFont(option.font)
        title_font.setPixelSize(14)
        title_font.setWeight(QFont.Weight.Medium)
        painter.setFont(title_font)
        painter.setPen(fg)
        metrics = QFontMetrics(title_font)
        elided = metrics.elidedText(str(title), Qt.TextElideMode.ElideRight,
                                    max(10, int(text_rect.width())))
        painter.drawText(text_rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                         elided)

        source_font = QFont(option.font)
        source_font.setPixelSize(12)
        painter.setFont(source_font)
        painter.setPen(muted)
        source_rect = surface.adjusted(surface.width() - source_width - right_pad, 0,
                                       -right_pad, 0)
        painter.drawText(source_rect, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                         str(source))

        if delete:
            icon_rect = QRectF(surface.right() - DELETE_WIDTH + 6, surface.top() + 4,
                               DELETE_WIDTH - 12, surface.height() - 8)
            paint_icon(painter, "close", icon_rect, fg, 1.4)
        painter.restore()


class ConversationList(QListWidget):
    conversation_selected = Signal(int)
    delete_requested = Signal(int)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("ConversationList")
        self.setItemDelegate(ConversationDelegate(self))
        self.setMouseTracking(True)
        self.viewport().setMouseTracking(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setVerticalScrollBar(RoundedScrollBar(Qt.Orientation.Vertical, self))
        self.setSelectionMode(QListWidget.SelectionMode.SingleSelection)
        self.setUniformItemSizes(True)
        self.setSpacing(6)
        self._hover_row = -1
        self._indicator = 0.0
        self._rows_overlay = None
        self._conversation_ids: set[int] = set()
        self._row_content: tuple[tuple[int, str, str], ...] = ()
        self.currentItemChanged.connect(self._current_changed)
        self.currentRowChanged.connect(self._slide_to)
        self.itemEntered.connect(self._item_entered)

    def _slide_to(self, row: int) -> None:
        if row < 0:
            return
        MotionService.instance().animate_value(
            f"conversation-indicator-{id(self)}",
            self._indicator, float(row), self._set_indicator,
            duration_key="base", easing="standard",
        )

    def _set_indicator(self, value: float) -> None:
        self._indicator = value
        self.viewport().update()

    def paintEvent(self, event) -> None:
        if self.count():
            low = max(0, min(self.count() - 1, int(self._indicator)))
            high = min(self.count() - 1, low + 1)
            fraction = self._indicator - low
            a = self.visualItemRect(self.item(low))
            b = self.visualItemRect(self.item(high))
            y = a.top() + (b.top() - a.top()) * fraction
            h = a.height() + (b.height() - a.height()) * fraction
            rect = QRectF(a.left() + 1, y + 1, a.width() - 2, h - 2)
            painter = QPainter(self.viewport())
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(TOKENS[widget_mode(self)]["accent"]))
            painter.drawRoundedRect(rect, radius_for_size(rect.width(), rect.height()),
                                    radius_for_size(rect.width(), rect.height()))
            painter.end()
        super().paintEvent(event)

    def set_conversations(self, rows: list[dict], active_id: int | None) -> None:
        content = tuple(
            (int(row["id"]), str(row["title"]), str(row["source"])) for row in rows
        )
        active_row = next(
            (index for index, row in enumerate(content) if row[0] == active_id), -1,
        )
        if content == self._row_content:
            if active_row != self.currentRow():
                with QSignalBlocker(self):
                    self.setCurrentRow(active_row)
                MotionService.instance().stop(f"conversation-indicator-{id(self)}")
                self._set_indicator(float(max(0, active_row)))
            return

        service = MotionService.instance()
        key = f"conversation-rows-{id(self)}"
        ids = {row[0] for row in content}
        snapshot = None
        if ids != self._conversation_ids and self.isVisible() and service.multiplier:
            service.stop(key)
            self._remove_rows_overlay()
            view = self.viewport()
            visible = view.grab()
            snapshot = QPixmap(visible.size())
            snapshot.setDevicePixelRatio(visible.devicePixelRatio())
            snapshot.fill(QColor(TOKENS[widget_mode(self)]["surface"]))
            painter = QPainter(snapshot)
            painter.drawPixmap(0, 0, visible)
            painter.end()
        self._conversation_ids = ids
        self._row_content = content
        service.stop(f"conversation-indicator-{id(self)}")
        with QSignalBlocker(self):
            self.clear()
            for conversation_id, title, source in content:
                item = QListWidgetItem(title)
                item.setData(ID_ROLE, conversation_id)
                item.setData(SOURCE_ROLE, source)
                item.setSizeHint(QSize(0, 40))
                self.addItem(item)
            self.setCurrentRow(active_row)
        self._hover_row = -1
        self._set_indicator(float(max(0, active_row)))
        if snapshot is not None and not snapshot.isNull():
            self._rows_overlay = SnapshotOverlay(snapshot, self.viewport())
            self._rows_overlay.resize(self.viewport().size())
            self._rows_overlay.show()
            self._rows_overlay.raise_()
            service.animate(
                key, 0.0, self._rows_overlay.set_opacity,
                duration_key="fast", easing="exit", start=1.0,
                done=self._remove_rows_overlay,
            )

    def _remove_rows_overlay(self) -> None:
        if self._rows_overlay is not None:
            self._rows_overlay.hide()
            self._rows_overlay.deleteLater()
            self._rows_overlay = None

    def hideEvent(self, event) -> None:
        MotionService.instance().stop(f"conversation-rows-{id(self)}")
        self._remove_rows_overlay()
        super().hideEvent(event)

    def _current_changed(self, current: QListWidgetItem | None, _previous) -> None:
        if current is None:
            return
        self.conversation_selected.emit(int(current.data(ID_ROLE)))

    def _item_entered(self, item: QListWidgetItem) -> None:
        row = self.row(item)
        if row != self._hover_row:
            self._hover_row = row
            self.viewport().update()

    def _row_at(self, pos) -> int:
        item = self.itemAt(pos)
        return self.row(item) if item is not None else -1

    def mouseMoveEvent(self, event) -> None:
        row = self._row_at(event.position().toPoint())
        if row != self._hover_row:
            self._hover_row = row
            self.viewport().update()
        if row >= 0 and self._in_delete_zone(event.position().toPoint()):
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        else:
            self.unsetCursor()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:
        self._hover_row = -1
        self.viewport().update()
        super().leaveEvent(event)

    def _in_delete_zone(self, pos) -> bool:
        item = self.itemAt(pos)
        if item is None:
            return False
        rect = self.visualItemRect(item)
        return pos.x() >= rect.right() - DELETE_WIDTH

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._in_delete_zone(
                event.position().toPoint()):
            item = self.itemAt(event.position().toPoint())
            if item is not None:
                self.delete_requested.emit(int(item.data(ID_ROLE)))
                event.accept()
                return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            item = self.currentItem()
            if item is not None:
                self.delete_requested.emit(int(item.data(ID_ROLE)))
                event.accept()
                return
        super().keyPressEvent(event)
