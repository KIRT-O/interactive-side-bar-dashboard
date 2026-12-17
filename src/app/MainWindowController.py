from collections.abc import Callable
from PySide6.QtCore import (
    QAbstractAnimation,
    QEvent,
    QObject,
    QPoint,
    QRect,
    Qt,
    QVariantAnimation,
)
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QWidget

from src.components.AlwaysOnTopButton import apply_always_on_top
from src.components.ThemeReveal import reveal_theme_change
from src.components.WindowResizeHandles import WindowResizeHandles
from src.services.SidebarPlacementService import SidebarPlacementService
from src.services.ThemeService import ThemeService
from src.services.WindowSessionService import WindowSessionService
from src.services.motion import (
    PANEL_COLLAPSE_DURATION_MS,
    PANEL_EXPAND_DURATION_MS,
    ui_easing_curve,
    widget_animations_enabled,
)


# Owns top-level window movement, sizing, and resize-handle geometry.
class MainWindowController(QObject):
    _RAIL_WIDTH = 48
    _WIDTH_RESIZE_LIMIT_RATIO = 1.15

    def __init__(
        self,
        window: QWidget,
        theme_service: ThemeService,
        placement_service: SidebarPlacementService,
        session_service: WindowSessionService | None = None,
    ) -> None:
        super().__init__(window)
        self._window = window
        self._theme_service = theme_service
        self._placement_service = placement_service
        self._session_service = session_service or WindowSessionService()
        self._docked = True
        self._dock_geometry: QRect | None = None
        self._pending_width: int | None = None
        self._pending_maximum_width: int | None = None
        self._pending_completion: Callable[[], None] | None = None

        screen = QGuiApplication.primaryScreen()
        if screen is None:
            raise RuntimeError("A primary display is required to show the sidebar.")

        self._screen_geometry = screen.availableGeometry()
        self._window.setObjectName("dashboardWindow")
        self._window.setWindowTitle("Interactive Side Bar")
        self._window.setWindowFlags(
            Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint
        )
        self._window.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        minimum_height = (self._screen_geometry.height() + 1) // 2
        self._window.setMinimumSize(self._RAIL_WIDTH, minimum_height)
        self._theme_service.theme_changed.connect(self._on_theme_changed)
        self._placement_service.edge_changed.connect(
            self._on_edge_changed
        )
        self._apply_stylesheet()
        self._resize_handles = WindowResizeHandles(self._window)
        self._window.installEventFilter(self)
        self._width_animation = QVariantAnimation(self)
        self._width_animation.valueChanged.connect(self._apply_animated_width)
        self._width_animation.finished.connect(self._finish_width_animation)

    def start(self) -> None:
        self._window.setMaximumWidth(
            round(self._RAIL_WIDTH * self._WIDTH_RESIZE_LIMIT_RATIO)
        )
        saved_height = self._session_service.sidebar_value("height", None)
        height = self._screen_geometry.height()
        if isinstance(saved_height, int):
            height = max(
                self._window.minimumHeight(),
                min(saved_height, self._screen_geometry.height()),
            )
        self._window.resize(self._RAIL_WIDTH, height)
        self._window.move(
            self._screen_geometry.left(), self._screen_geometry.top()
        )
        self._restore_geometry()
        if self._session_service.sidebar_value("always_on_top", False):
            apply_always_on_top(self._window, True)

    def _restore_geometry(self) -> None:
        geometry = self._available_geometry()
        docked = bool(
            self._session_service.sidebar_value("docked", True)
        )
        saved_y = self._session_service.sidebar_value("y", None)
        saved_x = self._session_service.sidebar_value("x", None)
        if docked:
            self._docked = True
            self._align_to_edge(self._placement_service.edge, geometry)
            if isinstance(saved_y, int):
                self._window.move(
                    self._window.x(),
                    self._clamp_vertical(saved_y, geometry),
                )
        else:
            self._docked = False
            self._dock_geometry = None
            x = saved_x if isinstance(saved_x, int) else geometry.left()
            y = saved_y if isinstance(saved_y, int) else geometry.top()
            self._window.move(
                self._clamp_horizontal(x, geometry),
                self._clamp_vertical(y, geometry),
            )
        self._save_sidebar_position()

    def _clamp_vertical(self, y: int, geometry: QRect) -> int:
        visible = min(80, self._window.height())
        return max(
            geometry.top() - self._window.height() + visible,
            min(y, geometry.bottom() - visible + 1),
        )

    def _clamp_horizontal(self, x: int, geometry: QRect) -> int:
        visible = min(self._RAIL_WIDTH, self._window.width())
        return max(
            geometry.left() - self._window.width() + visible,
            min(x, geometry.right() - visible + 1),
        )

    def _apply_stylesheet(self) -> None:
        self._window.setStyleSheet(self._theme_service.stylesheet())

    def _on_theme_changed(self, _theme_key: str) -> None:
        reveal_theme_change(
            self._window,
            self._theme_service,
            self._apply_stylesheet,
        )

    def set_window_width(
        self,
        width: int,
        on_finished: Callable[[], None] | None = None,
        animate: bool = True,
    ) -> None:
        if self._width_animation.state() != QAbstractAnimation.State.Stopped:
            self._width_animation.stop()

        current_width = self._window.width()
        maximum_width = round(width * self._WIDTH_RESIZE_LIMIT_RATIO)
        self._pending_width = None
        self._pending_maximum_width = None
        self._pending_completion = None

        if not animate or not widget_animations_enabled() or width == current_width:
            self._window.setMaximumWidth(maximum_width)
            self._resize_keeping_edge(width)
            if on_finished is not None:
                on_finished()
            return

        if width > current_width:
            self._window.setMaximumWidth(maximum_width)

        self._pending_width = width
        self._pending_maximum_width = maximum_width
        self._pending_completion = on_finished
        self._width_animation.setDuration(
            PANEL_EXPAND_DURATION_MS
            if width > current_width
            else PANEL_COLLAPSE_DURATION_MS
        )
        self._width_animation.setEasingCurve(ui_easing_curve())
        self._width_animation.setStartValue(current_width)
        self._width_animation.setEndValue(width)
        self._width_animation.start()

    def move_window(self, position: QPoint) -> None:
        self._window.move(position)
        self._save_sidebar_position()

    def finish_drag(self) -> None:
        geometry = self._available_geometry()
        left_gap = abs(self._window.x() - geometry.left())
        right_gap = abs(
            (self._window.x() + self._window.width())
            - (geometry.left() + geometry.width())
        )
        if left_gap <= self._RAIL_WIDTH and left_gap <= right_gap:
            self._docked = True
            self._placement_service.set_edge("left")
            self._align_to_edge("left", geometry)
        elif right_gap <= self._RAIL_WIDTH:
            self._docked = True
            self._placement_service.set_edge("right")
            self._align_to_edge("right", geometry)
        else:
            self._docked = False
            self._dock_geometry = None
        self._save_sidebar_position()

    def _save_sidebar_position(self) -> None:
        self._session_service.update_sidebar("docked", self._docked)
        self._session_service.update_sidebar("x", self._window.x())
        self._session_service.update_sidebar("y", self._window.y())
        self._session_service.update_sidebar(
            "height", self._window.height()
        )

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if watched is self._window and event.type() == QEvent.Type.Resize:
            self._save_sidebar_position()
        return super().eventFilter(watched, event)

    def set_always_on_top(self, enabled: bool) -> None:
        apply_always_on_top(self._window, enabled)
        self._session_service.update_sidebar("always_on_top", enabled)

    def _on_edge_changed(self, edge: str) -> None:
        self._docked = True
        self._align_to_edge(edge, self._available_geometry())
        self._save_sidebar_position()

    def _available_geometry(self) -> QRect:
        screen = self._window.screen()
        if screen is None:
            return self._screen_geometry
        return screen.availableGeometry()

    # Keep the pinned dock screen while the window resizes and straddles
    # another display.
    def _align_to_edge(self, edge: str, geometry: QRect) -> None:
        self._dock_geometry = geometry
        if edge == "right":
            x = geometry.left() + geometry.width() - self._window.width()
        else:
            x = geometry.left()
        self._window.move(x, self._window.y())

    def _resize_keeping_edge(self, width: int) -> None:
        self._window.resize(width, self._window.height())
        if (
            self._docked
            and self._placement_service.is_right
            and self._dock_geometry is not None
        ):
            self._align_to_edge("right", self._dock_geometry)

    def _apply_animated_width(self, width: object) -> None:
        self._resize_keeping_edge(int(width))

    def _finish_width_animation(self) -> None:
        width = self._pending_width
        maximum_width = self._pending_maximum_width
        on_finished = self._pending_completion
        self._pending_width = None
        self._pending_maximum_width = None
        self._pending_completion = None

        if width is None or maximum_width is None:
            return

        self._resize_keeping_edge(width)
        self._window.setMaximumWidth(maximum_width)
        if on_finished is not None:
            on_finished()
