from PySide6.QtCore import QEvent, QObject, QPoint, QRect, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QWidget


# Resizes the frameless window using the platform handler or a Qt fallback.
class WindowResizeHandle(QWidget):
    def __init__(
        self,
        edges: Qt.Edges,
        cursor: Qt.CursorShape,
        parent: QWidget,
    ) -> None:
        super().__init__(parent)
        self._edges = edges
        self._start_geometry: QRect | None = None
        self._start_global_position: QPoint | None = None
        self.setCursor(cursor)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            window_handle = self.window().windowHandle()
            if (
                window_handle is not None
                and window_handle.startSystemResize(self._edges)
            ):
                event.accept()
                return

            self._start_geometry = self.window().geometry()
            self._start_global_position = event.globalPosition().toPoint()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if (
            self._start_geometry is not None
            and self._start_global_position is not None
        ):
            self._resize_from_pointer(event.globalPosition().toPoint())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if (
            event.button() == Qt.MouseButton.LeftButton
            and self._start_geometry is not None
        ):
            self._start_geometry = None
            self._start_global_position = None
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def _resize_from_pointer(self, global_position: QPoint) -> None:
        if self._start_geometry is None or self._start_global_position is None:
            return

        window = self.window()
        start = self._start_geometry
        delta = global_position - self._start_global_position
        x, y = start.x(), start.y()
        width, height = start.width(), start.height()

        if self._edges & Qt.Edge.LeftEdge:
            width = self._clamp(
                width - delta.x(),
                window.minimumWidth(),
                window.maximumWidth(),
            )
            x = start.x() + start.width() - width
        elif self._edges & Qt.Edge.RightEdge:
            width = self._clamp(
                width + delta.x(),
                window.minimumWidth(),
                window.maximumWidth(),
            )

        if self._edges & Qt.Edge.TopEdge:
            height = self._clamp(
                height - delta.y(),
                window.minimumHeight(),
                window.maximumHeight(),
            )
            y = start.y() + start.height() - height
        elif self._edges & Qt.Edge.BottomEdge:
            height = self._clamp(
                height + delta.y(),
                window.minimumHeight(),
                window.maximumHeight(),
            )

        window.setGeometry(x, y, width, height)

    @staticmethod
    def _clamp(value: int, minimum: int, maximum: int) -> int:
        return max(minimum, min(maximum, value))


# Creates and keeps the eight edge and corner handles aligned with a window.
class WindowResizeHandles(QObject):
    _EDGE_SIZE = 6
    _CORNER_SIZE = 12
    _RESIZE_SPECS = (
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

    def __init__(
        self,
        window: QWidget,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent if parent is not None else window)
        self._window = window
        self._handles: dict[str, WindowResizeHandle] = {}
        for name, edges, cursor in self._RESIZE_SPECS:
            handle = WindowResizeHandle(edges, cursor, window)
            handle.setObjectName(f"resizeHandle{name.title()}")
            self._handles[name] = handle
        window.installEventFilter(self)
        self.reposition()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if (
            watched is self._window
            and event.type() in (QEvent.Type.Resize, QEvent.Type.Show)
        ):
            self.reposition()
        return super().eventFilter(watched, event)

    def reposition(self) -> None:
        width = self._window.width()
        height = self._window.height()
        edge = self._EDGE_SIZE
        corner_width = min(self._CORNER_SIZE, width // 2)
        corner_height = min(self._CORNER_SIZE, height // 2)
        middle_width = max(0, width - 2 * corner_width)
        middle_height = max(0, height - 2 * corner_height)
        geometries = {
            "top": QRect(corner_width, 0, middle_width, edge),
            "bottom": QRect(
                corner_width,
                height - edge,
                middle_width,
                edge,
            ),
            "left": QRect(0, corner_height, edge, middle_height),
            "right": QRect(width - edge, corner_height, edge, middle_height),
            "topLeft": QRect(0, 0, corner_width, corner_height),
            "topRight": QRect(
                width - corner_width,
                0,
                corner_width,
                corner_height,
            ),
            "bottomLeft": QRect(
                0,
                height - corner_height,
                corner_width,
                corner_height,
            ),
            "bottomRight": QRect(
                width - corner_width,
                height - corner_height,
                corner_width,
                corner_height,
            ),
        }
        for name, geometry in geometries.items():
            handle = self._handles.get(name)
            if handle is not None:
                handle.setGeometry(geometry)
                handle.raise_()
