"""Fade Qt menus and tooltips without replacing their input handling."""

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import QApplication, QMenu, QWidget

from .motion import MotionService


class PopupMotionFilter(QObject):
    def eventFilter(self, widget: QObject, event: QEvent) -> bool:
        event_type = event.type()
        if event_type not in (QEvent.Type.Polish, QEvent.Type.Show, QEvent.Type.Hide):
            return False
        if not isinstance(widget, QWidget):
            return False
        if not isinstance(widget, QMenu) and widget.windowType() != Qt.WindowType.ToolTip:
            return False
        if event_type == QEvent.Type.Polish:
            widget.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
            return False

        service = MotionService.instance()
        key = f"popup-fade-{id(widget)}"
        if event_type == QEvent.Type.Show:
            service.animate(
                key, 1.0, widget.setWindowOpacity, duration_key="fast",
                easing="enter", start=0.0,
            )
        else:
            service.stop(key)
            widget.setWindowOpacity(1.0)
        return False


def install_popup_motion(app: QApplication) -> PopupMotionFilter:
    for effect in (
        Qt.UIEffect.UI_AnimateMenu, Qt.UIEffect.UI_FadeMenu,
        Qt.UIEffect.UI_AnimateTooltip, Qt.UIEffect.UI_FadeTooltip,
    ):
        app.setEffectEnabled(effect, False)
    handler = PopupMotionFilter(app)
    app.installEventFilter(handler)
    return handler
