from PySide6.QtCore import QPropertyAnimation, Qt
from PySide6.QtGui import QKeyEvent, QShowEvent
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.components.CursorSpotlight import CursorSpotlightOverlay
from src.components.ThemeReveal import reveal_theme_change
from src.services.PowerControlService import PowerAction
from src.services.ThemeService import ThemeService
from src.services.motion import (
    FLOATING_WINDOW_ENTER_DURATION_MS,
    create_opacity_animation,
    widget_animations_enabled,
)


# Confirms a single system power action in a themed, keyboard-safe dialog.
class PowerActionConfirmationDialog(QDialog):
    def __init__(
        self,
        action: PowerAction,
        title: str,
        description: str,
        theme_service: ThemeService,
        parent: QWidget,
        animate: bool,
    ) -> None:
        super().__init__(
            parent,
            Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint,
        )
        self.setObjectName("powerActionConfirmationDialog")
        self.setWindowTitle(f"Confirm {title.lower()}")
        self.setAccessibleName(f"Confirm {title.lower()}")
        self.setWindowModality(Qt.WindowModality.WindowModal)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self._theme_service = theme_service
        self._entrance_animation: QPropertyAnimation | None = None
        self._animations_enabled = (
            animate and widget_animations_enabled()
        )
        if self._animations_enabled:
            self.setWindowOpacity(0.0)

        self.setStyleSheet(theme_service.stylesheet())
        theme_service.theme_changed.connect(self._apply_theme)
        self._build_content(action, title, description)

    def _build_content(
        self,
        action: PowerAction,
        title: str,
        description: str,
    ) -> None:
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)

        surface = QFrame(self)
        surface.setObjectName("powerConfirmationSurface")
        surface_layout = QVBoxLayout(surface)
        surface_layout.setContentsMargins(28, 24, 28, 24)
        surface_layout.setSpacing(12)
        root_layout.addWidget(surface)

        eyebrow = QLabel("CONFIRM SYSTEM ACTION", surface)
        eyebrow.setObjectName("powerConfirmationEyebrow")
        surface_layout.addWidget(eyebrow)

        heading = QLabel(f"{title} this PC?", surface)
        heading.setObjectName("powerConfirmationTitle")
        heading.setWordWrap(True)
        surface_layout.addWidget(heading)

        message = QLabel(
            f"{description} Unsaved work may be lost.",
            surface,
        )
        message.setObjectName("powerConfirmationMessage")
        message.setWordWrap(True)
        surface_layout.addWidget(message)
        surface_layout.addSpacing(8)

        actions = QHBoxLayout()
        actions.setSpacing(12)
        actions.addStretch(1)

        self.cancel_button = QPushButton("Cancel", surface)
        self.cancel_button.setObjectName("powerConfirmationCancel")
        self.cancel_button.setDefault(True)
        self.cancel_button.setAutoDefault(True)
        self.cancel_button.clicked.connect(self.reject)
        actions.addWidget(self.cancel_button)

        self.confirm_button = QPushButton(f"{title} now", surface)
        self.confirm_button.setObjectName("powerConfirmationConfirm")
        self.confirm_button.setAccessibleName(
            f"Confirm {title.lower()} now"
        )
        self.confirm_button.setProperty("powerAction", action.name.lower())
        self.confirm_button.setAutoDefault(False)
        self.confirm_button.clicked.connect(self.accept)
        actions.addWidget(self.confirm_button)
        surface_layout.addLayout(actions)
        self._spotlight_overlay = CursorSpotlightOverlay(
            self,
            surface,
            self._theme_service,
            corner_radius=18,
        )

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        parent = self.parentWidget()
        if parent is not None:
            self.adjustSize()
            self.move(parent.frameGeometry().center() - self.rect().center())

        self.cancel_button.setFocus(Qt.FocusReason.OtherFocusReason)
        if self._animations_enabled:
            self._entrance_animation = create_opacity_animation(
                self,
                b"windowOpacity",
                self,
                FLOATING_WINDOW_ENTER_DURATION_MS,
            )
            self._entrance_animation.start()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.reject()
            return
        super().keyPressEvent(event)

    def _apply_theme(self, _theme_key: str = "") -> None:
        reveal_theme_change(
            self,
            self._theme_service,
            lambda: self.setStyleSheet(
                self._theme_service.stylesheet()
            ),
        )
