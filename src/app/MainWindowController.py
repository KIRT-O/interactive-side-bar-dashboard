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

from ._WindowResizeHandle import _WindowResizeHandle
from src.services.ThemeService import ThemeService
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
    _RESIZE_EDGE_SIZE = 6
    _RESIZE_CORNER_SIZE = 12

    def __init__(
        self,
        window: QWidget,
        theme_service: ThemeService,
    ) -> None:
        super().__init__(window)
        self._window = window
        self._theme_service = theme_service
        self._resize_handles: dict[str, _WindowResizeHandle] = {}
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
        self._apply_stylesheet()
        self._window.installEventFilter(self)
        self._create_resize_handles()
        self._width_animation = QVariantAnimation(self)
        self._width_animation.valueChanged.connect(self._apply_animated_width)
        self._width_animation.finished.connect(self._finish_width_animation)

    def start(self) -> None:
        self._window.setMaximumWidth(
            round(self._RAIL_WIDTH * self._WIDTH_RESIZE_LIMIT_RATIO)
        )
        self._window.resize(self._RAIL_WIDTH, self._screen_geometry.height())
        self._window.move(self._screen_geometry.topLeft())
        self._position_resize_handles()

    def _apply_stylesheet(self) -> None:
        self._window.setStyleSheet(self._theme_service.stylesheet())

    def _on_theme_changed(self, _theme_key: str) -> None:
        self._apply_stylesheet()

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
            self._window.resize(width, self._window.height())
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

    def finish_drag(self) -> None:
        if abs(self._window.x() - self._screen_geometry.left()) <= self._RAIL_WIDTH:
            self._window.move(self._screen_geometry.left(), self._window.y())

    def _apply_animated_width(self, width: object) -> None:
        self._window.resize(int(width), self._window.height())

    def _finish_width_animation(self) -> None:
        width = self._pending_width
        maximum_width = self._pending_maximum_width
        on_finished = self._pending_completion
        self._pending_width = None
        self._pending_maximum_width = None
        self._pending_completion = None

        if width is None or maximum_width is None:
            return

        self._window.resize(width, self._window.height())
        self._window.setMaximumWidth(maximum_width)
        if on_finished is not None:
            on_finished()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        window = getattr(self, "_window", None)
        if (
            window is not None
            and watched is window
            and event.type() == QEvent.Type.Resize
        ):
            self._position_resize_handles()
        return super().eventFilter(watched, event)

    def _create_resize_handles(self) -> None:
        resize_specs = (
            ("top", Qt.Edge.TopEdge, Qt.CursorShape.SizeVerCursor),
            ("bottom", Qt.Edge.BottomEdge, Qt.CursorShape.SizeVerCursor),
            ("left", Qt.Edge.LeftEdge, Qt.CursorShape.SizeHorCursor),
            ("right", Qt.Edge.RightEdge, Qt.CursorShape.SizeHorCursor),
            (
                "topLeft",
                Qt.Edge.TopEdge | Qt.Edge.LeftEdge,
                Qt.CursorShape.SizeFDiagCursor,
            ),
            (
                "topRight",
                Qt.Edge.TopEdge | Qt.Edge.RightEdge,
                Qt.CursorShape.SizeBDiagCursor,
            ),
            (
                "bottomLeft",
                Qt.Edge.BottomEdge | Qt.Edge.LeftEdge,
                Qt.CursorShape.SizeBDiagCursor,
            ),
            (
                "bottomRight",
                Qt.Edge.BottomEdge | Qt.Edge.RightEdge,
                Qt.CursorShape.SizeFDiagCursor,
            ),
        )
        for name, edges, cursor in resize_specs:
            handle = _WindowResizeHandle(edges, cursor, self._window)
            handle.setObjectName(f"resizeHandle{name.title()}")
            self._resize_handles[name] = handle

    def _position_resize_handles(self) -> None:
        edge = self._RESIZE_EDGE_SIZE
        corner = self._RESIZE_CORNER_SIZE
        width = self._window.width()
        height = self._window.height()
        middle_width = max(0, width - 2 * corner)
        middle_height = max(0, height - 2 * corner)
        geometries = {
            "top": QRect(corner, 0, middle_width, edge),
            "bottom": QRect(corner, height - edge, middle_width, edge),
            "left": QRect(0, corner, edge, middle_height),
            "right": QRect(width - edge, corner, edge, middle_height),
            "topLeft": QRect(0, 0, corner, corner),
            "topRight": QRect(width - corner, 0, corner, corner),
            "bottomLeft": QRect(0, height - corner, corner, corner),
            "bottomRight": QRect(width - corner, height - corner, corner, corner),
        }
        for name, geometry in geometries.items():
            handle = self._resize_handles.get(name)
            if handle is not None:
                handle.setGeometry(geometry)
                handle.raise_()
