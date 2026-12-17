from PySide6.QtCore import QObject, QPropertyAnimation, QSize, Qt
from PySide6.QtGui import (
    QCloseEvent,
    QGuiApplication,
    QKeyEvent,
    QMouseEvent,
)
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.components.AlwaysOnTopButton import (
    AlwaysOnTopButton,
    apply_always_on_top,
)
from src.components.CursorSpotlight import CursorSpotlightOverlay
from src.components.ThemeReveal import reveal_theme_change
from src.components.WindowResizeHandles import WindowResizeHandles
from src.services.ThemeService import ThemeService
from src.services.WindowSessionService import (
    available_window_geometry,
    get_window_session,
)
from src.services.motion import (
    FLOATING_WINDOW_ENTER_DURATION_MS,
    create_opacity_animation,
    widget_animations_enabled,
)


class _DraggableHeader(QFrame):
    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setCursor(Qt.CursorShape.SizeAllCursor)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            window_handle = self.window().windowHandle()
            if (
                window_handle is not None
                and window_handle.startSystemMove()
            ):
                event.accept()
                return
        super().mousePressEvent(event)


# Shares the translucent shell, placement, and header for floating tool windows.
class FloatingToolWindow(QMainWindow):
    _SCREEN_MARGIN = 24
    _SIDEBAR_GAP = 16
    _WINDOW_SIZE_RATIO = 0.84
    _VISIBLE_EDGE_RATIO = 0.9
    _MINIMUM_SIZE = (420, 320)
    _DEFAULT_SIZE: tuple[int, int] | None = None
    _USE_CONTENT_MINIMUM = True

    def __init__(
        self,
        theme_service: ThemeService,
        eyebrow: str,
        title: str,
        status_text: str,
        parent: QWidget | None = None,
        window_id: str | None = None,
    ) -> None:
        super().__init__(
            parent,
            Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint,
        )
        self._theme_service = theme_service
        self._session = get_window_session()
        self._session_id = window_id
        if self._session_id is not None:
            self._session.register_window(self._session_id, self)
        self._window_animations: list[QPropertyAnimation] = []
        self.setWindowTitle(title)
        self.setProperty("floatingToolWindow", True)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        self.content_widget = QWidget(self)
        self.content_widget.setObjectName("floatingToolContent")
        self.setCentralWidget(self.content_widget)
        self.content_layout = QVBoxLayout(self.content_widget)
        self.content_layout.setContentsMargins(34, 26, 34, 24)
        self.content_layout.setSpacing(18)

        self.header = _DraggableHeader(self.content_widget)
        self.header.setObjectName("floatingToolHeader")
        header_layout = QHBoxLayout(self.header)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(18)

        title_group = QVBoxLayout()
        title_group.setSpacing(5)
        eyebrow_label = QLabel(eyebrow, self.header)
        eyebrow_label.setObjectName("floatingToolEyebrow")
        title_group.addWidget(eyebrow_label)
        title_label = QLabel(title, self.header)
        title_label.setObjectName("floatingToolTitle")
        title_group.addWidget(title_label)
        header_layout.addLayout(title_group)
        header_layout.addStretch(1)

        self.status_label = QLabel(status_text, self.header)
        self.status_label.setObjectName("floatingToolStatus")
        header_layout.addWidget(self.status_label)

        self.pin_button = AlwaysOnTopButton(
            title,
            "floatingToolPinButton",
            self.header,
        )
        self.pin_button.toggled.connect(self._on_pin_toggled)
        header_layout.addWidget(self.pin_button)

        self.close_button = QPushButton("×", self.header)
        self.close_button.setObjectName("floatingToolCloseButton")
        self.close_button.setAccessibleName(f"Close {title}")
        self.close_button.setToolTip(f"Close {title} (Esc)")
        self.close_button.setCursor(Qt.CursorShape.ArrowCursor)
        self.close_button.clicked.connect(self.close)
        header_layout.addWidget(self.close_button)

        self.content_layout.addWidget(self.header)
        self._theme_service.theme_changed.connect(self._apply_window_theme)
        self._apply_window_theme()
        self._spotlight_overlay = CursorSpotlightOverlay(
            self,
            self,
            theme_service,
        )
        self._resize_handles = WindowResizeHandles(self)
        if self._session_id is not None:
            pinned = self._session.window_always_on_top(self._session_id)
            self.pin_button.blockSignals(True)
            self.pin_button.setChecked(pinned)
            self.pin_button.blockSignals(False)
            self.pin_button.update_labels()
            if pinned:
                apply_always_on_top(self, True)

    def _on_pin_toggled(self, checked: bool) -> None:
        apply_always_on_top(self, checked)
        self.pin_button.update_labels()
        if self._session_id is not None:
            self._session.save_always_on_top(self._session_id, checked)

    def show_floating(self, animate: bool = True) -> None:
        if self.isVisible():
            self.raise_()
            self.activateWindow()
            return

        parent = self.parentWidget()
        owner = parent.window() if parent is not None else None
        screen = (
            owner.screen()
            if owner is not None
            else QGuiApplication.primaryScreen()
        )
        if screen is None:
            raise RuntimeError("A display is required to show this window.")

        available = screen.availableGeometry()
        bounds = available.adjusted(
            self._SCREEN_MARGIN,
            self._SCREEN_MARGIN,
            -self._SCREEN_MARGIN,
            -self._SCREEN_MARGIN,
        )
        saved_geometry = (
            self._session.window_geometry(self._session_id)
            if self._session_id is not None
            else None
        )
        restored = (
            available_window_geometry(saved_geometry, available)
            if saved_geometry is not None
            else None
        )
        if restored is not None:
            x = restored.x()
            y = restored.y()
            width = restored.width()
            height = restored.height()
        elif self._DEFAULT_SIZE is not None:
            width = min(self._DEFAULT_SIZE[0], bounds.width())
            height = min(self._DEFAULT_SIZE[1], bounds.height())
            y = bounds.top() + (bounds.height() - height) // 2
            if owner is None or not owner.frameGeometry().isValid():
                x = bounds.left() + (bounds.width() - width) // 2
            else:
                owner_bounds = owner.frameGeometry()
                space_right = (
                    bounds.right()
                    - owner_bounds.right()
                    - self._SIDEBAR_GAP
                )
                space_left = (
                    owner_bounds.left()
                    - bounds.left()
                    - self._SIDEBAR_GAP
                )
                if space_right >= space_left:
                    x = owner_bounds.right() + self._SIDEBAR_GAP + 1
                    width = min(
                        width,
                        max(1, round(space_right * self._VISIBLE_EDGE_RATIO)),
                    )
                else:
                    width = min(
                        width,
                        max(1, round(space_left * self._VISIBLE_EDGE_RATIO)),
                    )
                    x = owner_bounds.left() - self._SIDEBAR_GAP - width
        elif owner is not None and owner.frameGeometry().isValid():
            width = max(1, round(bounds.width() * self._WINDOW_SIZE_RATIO))
            height = max(1, round(bounds.height() * self._WINDOW_SIZE_RATIO))
            y = bounds.top() + (bounds.height() - height) // 2
            owner_bounds = owner.frameGeometry()
            space_right = (
                bounds.right() - owner_bounds.right() - self._SIDEBAR_GAP
            )
            space_left = (
                owner_bounds.left() - bounds.left() - self._SIDEBAR_GAP
            )
            if space_right >= space_left:
                x = owner_bounds.right() + self._SIDEBAR_GAP + 1
                width = min(
                    width,
                    max(1, round(space_right * self._VISIBLE_EDGE_RATIO)),
                )
            else:
                width = min(
                    width,
                    max(1, round(space_left * self._VISIBLE_EDGE_RATIO)),
                )
                x = owner_bounds.left() - self._SIDEBAR_GAP - width
        else:
            width = max(1, round(bounds.width() * self._WINDOW_SIZE_RATIO))
            height = max(1, round(bounds.height() * self._WINDOW_SIZE_RATIO))
            y = bounds.top() + (bounds.height() - height) // 2
            x = bounds.left() + (bounds.width() - width) // 2

        self._apply_resize_limits(width, height, bounds.size())
        self.setGeometry(x, y, width, height)
        animate_entrance = animate and widget_animations_enabled()
        if animate_entrance:
            self.setWindowOpacity(0.0)
        self.show()
        self.raise_()
        self.activateWindow()
        if self._session_id is not None:
            self._session.set_window_open(self._session_id, True)
        if animate_entrance:
            self._animate_window_entrance()

    def _apply_resize_limits(
        self,
        width: int,
        height: int,
        maximum_size: QSize | None = None,
    ) -> None:
        # The window can grow up to the available screen area. Its minimum
        # stays at the content size needed, capped by the maximum.
        if maximum_size is None:
            maximum_size = QSize(width, height)
        maximum_width = max(1, maximum_size.width())
        maximum_height = max(1, maximum_size.height())
        self.setMaximumSize(maximum_width, maximum_height)
        hint = QSize()
        if self._USE_CONTENT_MINIMUM:
            layout = self.layout()
            if layout is not None:
                layout.activate()
            hint = self.minimumSizeHint()
        self.setMinimumSize(
            QSize(
                min(maximum_width, max(self._MINIMUM_SIZE[0], hint.width())),
                min(
                    maximum_height,
                    max(self._MINIMUM_SIZE[1], hint.height()),
                ),
            )
        )

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.close()
            return
        super().keyPressEvent(event)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._session_id is not None:
            self._session.save_geometry(self._session_id, self.geometry())
            self._session.set_window_open(self._session_id, False)
        super().closeEvent(event)

    def _apply_window_theme(self, _theme_key: str = "") -> None:
        reveal_theme_change(
            self,
            self._theme_service,
            lambda: self.setStyleSheet(
                self._theme_service.stylesheet()
            ),
        )

    def _animate_opacity(
        self,
        target: QObject,
        property_name: bytes,
        duration_ms: int,
    ) -> QPropertyAnimation:
        animation = create_opacity_animation(
            target,
            property_name,
            self,
            duration_ms,
        )
        self._window_animations.append(animation)
        animation.finished.connect(
            lambda completed=animation: self._window_animations.remove(
                completed
            )
            if completed in self._window_animations
            else None
        )
        animation.start()
        return animation

    def _animate_window_entrance(self) -> None:
        self._animate_opacity(
            self,
            b"windowOpacity",
            FLOATING_WINDOW_ENTER_DURATION_MS,
        )
