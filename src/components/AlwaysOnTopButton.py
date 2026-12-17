from PySide6.QtCore import Qt
from PySide6.QtWidgets import QPushButton, QWidget


# Turns the native always-on-top window flag on or off without losing geometry.
def apply_always_on_top(window: QWidget, enabled: bool) -> None:
    current = bool(window.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)
    if current == enabled:
        return
    geometry = window.geometry()
    was_visible = window.isVisible()
    window.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, enabled)
    if was_visible:
        window.setGeometry(geometry)
        window.show()
        if enabled:
            window.raise_()


# Checkable pin button shared by floating windows.
class AlwaysOnTopButton(QPushButton):
    def __init__(
        self,
        window_title: str,
        object_name: str,
        parent: QWidget,
    ) -> None:
        super().__init__("PIN", parent)
        self._window_title = window_title
        self.setObjectName(object_name)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.update_labels()

    def update_labels(self) -> None:
        if self.isChecked():
            self.setToolTip(
                f"Stop keeping {self._window_title} on top of other windows"
            )
            self.setAccessibleName(
                f"Keep {self._window_title} always on top (on)"
            )
        else:
            self.setToolTip(
                f"Keep {self._window_title} on top of other windows"
            )
            self.setAccessibleName(
                f"Keep {self._window_title} always on top (off)"
            )
