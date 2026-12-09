from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QWidget


# Resizes the frameless window using the platform handler or a Qt fallback.
class _WindowResizeHandle(QWidget):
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
            width = min(
                window.maximumWidth(),
                max(window.minimumWidth(), width - delta.x()),
            )
            x = start.x() + start.width() - width
        elif self._edges & Qt.Edge.RightEdge:
            width = min(
                window.maximumWidth(),
                max(window.minimumWidth(), width + delta.x()),
            )

        if self._edges & Qt.Edge.TopEdge:
            height = max(window.minimumHeight(), height - delta.y())
            y = start.y() + start.height() - height
        elif self._edges & Qt.Edge.BottomEdge:
            height = max(window.minimumHeight(), height + delta.y())

        window.setGeometry(x, y, width, height)
