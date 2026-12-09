from collections.abc import Callable

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QFrame, QWidget


# Invisible top-area drag target for freely repositioning the sidebar.
class _SidebarDragHandle(QFrame):
    def __init__(
        self,
        move_window: Callable[[QPoint], None],
        finish_drag: Callable[[], None],
        parent: QWidget,
    ) -> None:
        super().__init__(parent)
        self._move_window = move_window
        self._finish_drag = finish_drag
        self._drag_offset: QPoint | None = None

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = (
                event.globalPosition().toPoint() - self.window().pos()
            )
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_offset is not None:
            self._move_window(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if (
            event.button() == Qt.MouseButton.LeftButton
            and self._drag_offset is not None
        ):
            self._drag_offset = None
            self._finish_drag()
            event.accept()
            return
        super().mouseReleaseEvent(event)
