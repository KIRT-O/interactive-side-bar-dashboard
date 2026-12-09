from PySide6.QtCore import QEvent, QPropertyAnimation, QSize, Qt
from PySide6.QtGui import QEnterEvent, QKeyEvent, QMouseEvent
from PySide6.QtWidgets import QPushButton, QWidget

from src.services.motion import (
    ICON_FEEDBACK_DURATION_MS,
    hover_animations_enabled,
    ui_easing_curve,
    widget_animations_enabled,
)


# Adds restrained hover and press feedback to icon buttons.
class AnimatedIconButton(QPushButton):
    def __init__(
        self,
        icon_size: QSize,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._base_icon_size = QSize(icon_size)
        self._hover_icon_size = icon_size + QSize(2, 2)
        self._pressed_icon_size = icon_size - QSize(2, 2)
        self._animations_enabled = widget_animations_enabled()
        self._hover_animations_enabled = hover_animations_enabled()
        self._keyboard_activation = False
        self.setIconSize(self._base_icon_size)

        self._icon_animation = QPropertyAnimation(self, b"iconSize", self)
        self._icon_animation.setEasingCurve(ui_easing_curve())

    @property
    def keyboard_activation(self) -> bool:
        return self._keyboard_activation

    def enterEvent(self, event: QEnterEvent) -> None:
        if self._hover_animations_enabled:
            self._animate_icon_size(self._hover_icon_size)
        super().enterEvent(event)

    def leaveEvent(self, event: QEvent) -> None:
        if not self.isDown():
            self._animate_icon_size(self._base_icon_size)
        super().leaveEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._animate_icon_size(self._pressed_icon_size)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        super().mouseReleaseEvent(event)
        if event.button() == Qt.MouseButton.LeftButton:
            target_size = self._base_icon_size
            if self._hover_animations_enabled and self.underMouse():
                target_size = self._hover_icon_size
            self._animate_icon_size(target_size)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() in (
            Qt.Key.Key_Space,
            Qt.Key.Key_Return,
            Qt.Key.Key_Enter,
        ):
            self._keyboard_activation = True
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event: QKeyEvent) -> None:
        super().keyReleaseEvent(event)
        if event.key() in (
            Qt.Key.Key_Space,
            Qt.Key.Key_Return,
            Qt.Key.Key_Enter,
        ):
            self._keyboard_activation = False

    def _animate_icon_size(self, target_size: QSize) -> None:
        if not self._animations_enabled:
            self.setIconSize(target_size)
            return

        self._icon_animation.stop()
        self._icon_animation.setDuration(ICON_FEEDBACK_DURATION_MS)
        self._icon_animation.setStartValue(self.iconSize())
        self._icon_animation.setEndValue(target_size)
        self._icon_animation.start()
