from typing import Literal

from PySide6.QtCore import (
    Property,
    QPointF,
    QPropertyAnimation,
    QRectF,
    Qt,
)
from PySide6.QtGui import QKeyEvent, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from src.services.ThemeService import ThemeService
from src.services.motion import (
    ICON_FEEDBACK_DURATION_MS,
    ui_easing_curve,
    widget_animations_enabled,
)

ToolGlyph = Literal["hardware", "power", "media"]


class _ToolGlyph(QWidget):
    def __init__(
        self,
        theme_service: ThemeService,
        glyph: ToolGlyph,
        parent: QWidget,
    ) -> None:
        super().__init__(parent)
        self._theme_service = theme_service
        self._glyph = glyph
        self._press_scale = 1.0
        self.setFixedSize(36, 36)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._scale_animation = QPropertyAnimation(
            self,
            b"press_scale",
            self,
        )
        self._scale_animation.setDuration(ICON_FEEDBACK_DURATION_MS)
        self._scale_animation.setEasingCurve(ui_easing_curve())

    @Property(float)
    def press_scale(self) -> float:
        return self._press_scale

    @press_scale.setter
    def press_scale(self, value: float) -> None:
        self._press_scale = value
        self.update()

    def animate_press(self, pressed: bool) -> None:
        if not widget_animations_enabled():
            return
        self._scale_animation.stop()
        self._scale_animation.setStartValue(self._press_scale)
        self._scale_animation.setEndValue(0.94 if pressed else 1.0)
        self._scale_animation.start()

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        centre = self.rect().center()
        painter.translate(centre)
        painter.scale(self._press_scale, self._press_scale)
        painter.translate(-centre)
        painter.setPen(
            QPen(
                self._theme_service.accent_color,
                2,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin,
            )
        )
        if self._glyph == "hardware":
            chip = QRectF(9, 9, 18, 18)
            painter.drawRoundedRect(chip, 4, 4)
            painter.drawRoundedRect(QRectF(13, 13, 10, 10), 2, 2)
            for offset in (12, 18, 24):
                painter.drawLine(QPointF(offset, 3), QPointF(offset, 9))
                painter.drawLine(QPointF(offset, 27), QPointF(offset, 33))
                painter.drawLine(QPointF(3, offset), QPointF(9, offset))
                painter.drawLine(QPointF(27, offset), QPointF(33, offset))
            return

        if self._glyph == "power":
            painter.drawArc(QRectF(8, 8, 20, 20), 45 * 16, 270 * 16)
            painter.drawLine(QPointF(18, 3), QPointF(18, 19))
            return

        if self._glyph == "media":
            painter.drawLine(QPointF(18, 4), QPointF(18, 24))
            painter.drawLine(QPointF(18, 4), QPointF(28, 2))
            painter.drawEllipse(QRectF(7, 20, 10, 7))
            painter.drawEllipse(QRectF(17, 17, 10, 7))
            return


# Keeps Home tool tiles visually consistent while leaving page layout in HomePage.
class HomeToolTile(QPushButton):
    def __init__(
        self,
        theme_service: ThemeService,
        object_name: str,
        title: str,
        description: str,
        action_label: str,
        glyph: ToolGlyph,
        accessible_name: str,
        tooltip: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._theme_service = theme_service
        self._keyboard_activation = False
        self.setObjectName(object_name)
        self.setAccessibleName(accessible_name)
        self.setToolTip(tooltip)
        self.setFixedSize(128, 128)
        self.setSizePolicy(
            QSizePolicy.Policy.Fixed,
            QSizePolicy.Policy.Fixed,
        )

        tile_layout = QVBoxLayout(self)
        tile_layout.setContentsMargins(12, 10, 12, 10)
        tile_layout.setSpacing(4)
        self._glyph = _ToolGlyph(theme_service, glyph, self)
        tile_layout.addWidget(self._glyph, 0, Qt.AlignmentFlag.AlignLeft)
        tile_layout.addStretch(1)

        title_label = QLabel(title, self)
        title_label.setObjectName("homeToolTileTitle")
        self._make_label_mouse_transparent(title_label)
        tile_layout.addWidget(title_label)

        description_label = QLabel(description, self)
        description_label.setObjectName("homeToolTileDescription")
        description_label.setWordWrap(True)
        self._make_label_mouse_transparent(description_label)
        tile_layout.addWidget(description_label)

        footer = QHBoxLayout()
        footer.setContentsMargins(0, 2, 0, 0)
        action = QLabel(action_label, self)
        action.setObjectName("homeToolTileAction")
        self._make_label_mouse_transparent(action)
        footer.addWidget(action)
        footer.addStretch(1)
        arrow = QLabel("↗", self)
        arrow.setObjectName("homeToolTileAction")
        self._make_label_mouse_transparent(arrow)
        footer.addWidget(arrow)
        tile_layout.addLayout(footer)

        theme_service.theme_changed.connect(self._update_glyph)
        self.pressed.connect(self._press_glyph)
        self.released.connect(self._release_glyph)

    @property
    def keyboard_activation(self) -> bool:
        return self._keyboard_activation

    def _press_glyph(self) -> None:
        if self._keyboard_activation:
            return
        self._glyph.animate_press(True)

    def _release_glyph(self) -> None:
        self._glyph.animate_press(False)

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

    @staticmethod
    def _make_label_mouse_transparent(label: QLabel) -> None:
        label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def _update_glyph(self, _theme_key: str) -> None:
        self._glyph.update()
