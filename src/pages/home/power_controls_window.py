from PySide6.QtCore import (
    QEvent,
    QObject,
    Property,
    QPropertyAnimation,
    Qt,
)
from PySide6.QtGui import QKeyEvent, QPaintEvent, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from src.components.FloatingToolWindow import FloatingToolWindow
from src.pages.home.power_action_confirmation import (
    PowerActionConfirmationDialog,
)
from src.services.PowerControlService import PowerAction, PowerControlService
from src.services.ThemeService import ThemeService
from src.services.motion import (
    ICON_FEEDBACK_DURATION_MS,
    hover_animations_enabled,
    ui_easing_curve,
)


# Tracks keyboard activation so destructive confirmations remain immediate.
class _PowerActionButton(QPushButton):
    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self._keyboard_activation = False

    @property
    def keyboard_activation(self) -> bool:
        return self._keyboard_activation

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


# Draws scalable system-action glyphs using the selected sidebar accent.
class _PowerActionIcon(QWidget):
    def __init__(
        self,
        action: PowerAction,
        theme_service: ThemeService,
        parent: QWidget,
    ) -> None:
        super().__init__(parent)
        self._action = action
        self._theme_service = theme_service
        self._hover_animations_enabled = hover_animations_enabled()
        self._icon_scale = 1.0
        self.setObjectName(f"power{action.name.title()}Icon")
        self.setFixedSize(40, 40)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        theme_service.theme_changed.connect(self._theme_changed)
        self._hover_animation = QPropertyAnimation(
            self,
            b"icon_scale",
            self,
        )
        self._hover_animation.setDuration(ICON_FEEDBACK_DURATION_MS)
        self._hover_animation.setEasingCurve(ui_easing_curve())
        parent.installEventFilter(self)

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.translate(self.width() / 2, self.height() / 2)
        painter.scale(self._icon_scale, self._icon_scale)
        painter.translate(-self.width() / 2, -self.height() / 2)
        painter.scale(self.width() / 32, self.height() / 32)
        painter.setPen(
            QPen(
                self._theme_service.accent_color,
                1.8,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin,
            )
        )
        painter.setBrush(Qt.BrushStyle.NoBrush)

        if self._action is PowerAction.SHUTDOWN:
            ring = QPainterPath()
            ring.moveTo(11, 8)
            ring.cubicTo(7, 10, 4.5, 14, 4.5, 19)
            ring.cubicTo(4.5, 26, 9.5, 30, 16, 30)
            ring.cubicTo(22.5, 30, 27.5, 26, 27.5, 19)
            ring.cubicTo(27.5, 14, 25, 10, 21, 8)
            painter.drawPath(ring)
            painter.drawLine(16, 3, 16, 16)
        elif self._action is PowerAction.RESTART:
            arrow = QPainterPath()
            arrow.moveTo(22, 5)
            arrow.lineTo(28, 6)
            arrow.lineTo(27, 12)
            painter.drawPath(arrow)

            circle = QPainterPath()
            circle.moveTo(23, 9)
            circle.cubicTo(20, 6, 14, 5, 10, 8)
            circle.cubicTo(4, 12, 3, 20, 8, 25)
            circle.cubicTo(13, 30, 21, 29, 26, 23)
            painter.drawPath(circle)
        elif self._action in (PowerAction.SLEEP, PowerAction.HIBERNATE):
            moon = QPainterPath()
            moon.moveTo(23, 4)
            moon.cubicTo(18, 6, 15, 11, 15, 16)
            moon.cubicTo(15, 23, 20, 28, 27, 28)
            moon.cubicTo(24, 30, 21, 31, 18, 31)
            moon.cubicTo(10, 31, 4, 25, 4, 17)
            moon.cubicTo(4, 9, 10, 3, 18, 3)
            moon.cubicTo(20, 3, 22, 3.5, 23, 4)
            painter.drawPath(moon)

            if self._action is PowerAction.HIBERNATE:
                z_mark = QPainterPath()
                z_mark.moveTo(22, 8)
                z_mark.lineTo(29, 8)
                z_mark.lineTo(22, 15)
                z_mark.lineTo(29, 15)
                painter.drawPath(z_mark)

        painter.end()

    @Property(float)
    def icon_scale(self) -> float:
        return self._icon_scale

    @icon_scale.setter
    def icon_scale(self, value: float) -> None:
        self._icon_scale = value
        self.update()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if self._hover_animations_enabled and watched is self.parentWidget():
            if event.type() == QEvent.Type.Enter:
                self._animate_icon_scale(1.06)
            elif event.type() == QEvent.Type.Leave:
                self._animate_icon_scale(1.0)
        return super().eventFilter(watched, event)

    def _theme_changed(self, _theme_key: str) -> None:
        self.update()

    def _animate_icon_scale(self, target: float) -> None:
        self._hover_animation.stop()
        self._hover_animation.setStartValue(self._icon_scale)
        self._hover_animation.setEndValue(target)
        self._hover_animation.start()


# Presents confirmed system power actions inside the shared floating shell.
class PowerControlsWindow(FloatingToolWindow):
    _MINIMUM_SIZE = (600, 460)
    _ACTION_DETAILS = {
        PowerAction.SHUTDOWN: (
            "Shut down",
            "Close apps and power off the PC.",
        ),
        PowerAction.RESTART: (
            "Restart",
            "Close apps and start the PC again.",
        ),
        PowerAction.SLEEP: (
            "Sleep",
            "Pause your session for a quick return.",
        ),
        PowerAction.HIBERNATE: (
            "Hibernate",
            "Save your session and power off.",
        ),
    }

    def __init__(
        self,
        theme_service: ThemeService,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(
            theme_service,
            "SYSTEM ACTIONS",
            "Power Controls",
            "READY",
            parent,
            window_id="home.power_controls",
        )
        self.setObjectName("powerControlsWindow")
        self._power_service = PowerControlService(self)
        self._power_service.action_failed.connect(self._show_error)
        self._build_actions()

    def _build_actions(self) -> None:
        surface = QFrame(self.content_widget)
        surface.setObjectName("powerActionSurface")
        surface_layout = QVBoxLayout(surface)
        surface_layout.setContentsMargins(24, 22, 24, 24)
        surface_layout.setSpacing(12)
        surface_layout.addStretch(1)

        heading = QLabel("Choose a power action", surface)
        heading.setObjectName("powerActionHeading")
        heading.setSizePolicy(
            QSizePolicy.Policy.Preferred,
            QSizePolicy.Policy.Fixed,
        )
        surface_layout.addWidget(heading)

        description = QLabel(
            "Save your work before shutting down or restarting.",
            surface,
        )
        description.setObjectName("powerActionHint")
        description.setSizePolicy(
            QSizePolicy.Policy.Preferred,
            QSizePolicy.Policy.Fixed,
        )
        surface_layout.addWidget(description)
        surface_layout.addSpacing(8)

        grid = QGridLayout()
        grid.setObjectName("powerActionGrid")
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(16)
        for index, (action, details) in enumerate(self._ACTION_DETAILS.items()):
            label, action_description = details
            button = self._create_action_button(
                action,
                label,
                action_description,
                surface,
            )
            grid.addWidget(button, index // 2, index % 2)
        surface_layout.addLayout(grid)
        surface_layout.addStretch(2)
        self.content_layout.addWidget(surface, 1)

    def _create_action_button(
        self,
        action: PowerAction,
        label: str,
        description: str,
        parent: QWidget,
    ) -> QPushButton:
        button = _PowerActionButton(parent)
        button.setObjectName(f"power{action.name.title()}Button")
        button.setProperty("powerActionButton", True)
        button.setProperty("powerAction", action.value)
        button.setAccessibleName(f"{label}. {description}")
        button.setMinimumHeight(132)

        layout = QHBoxLayout(button)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(16)

        icon = _PowerActionIcon(action, self._theme_service, button)
        layout.addWidget(icon, 0, Qt.AlignmentFlag.AlignTop)

        details_layout = QVBoxLayout()
        details_layout.setSpacing(8)
        title = QLabel(label, button)
        title.setObjectName("powerActionTitle")
        title.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        details_layout.addWidget(title)

        detail = QLabel(description, button)
        detail.setObjectName("powerActionDescription")
        detail.setWordWrap(True)
        detail.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        details_layout.addWidget(detail)
        details_layout.addStretch(1)
        layout.addLayout(details_layout, 1)

        button.clicked.connect(
            lambda _checked=False, selected=action: self._confirm_action(
                selected,
                animate=not button.keyboard_activation,
            )
        )
        return button

    def _confirm_action(
        self,
        action: PowerAction,
        animate: bool = True,
    ) -> None:
        label, description = self._ACTION_DETAILS[action]
        dialog = PowerActionConfirmationDialog(
            action,
            label,
            description,
            self._theme_service,
            self,
            animate,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        try:
            self._power_service.execute(action)
        except (OSError, RuntimeError) as error:
            self._show_error(str(error))

    def _show_error(self, message: str) -> None:
        QMessageBox.critical(
            self,
            "Power action failed",
            message,
        )
