import logging

from PySide6.QtCore import QObject, QSettings, Signal

_EDGES = ("left", "right")


# Stores which screen edge the sidebar docks to and mirrors it on change.
class SidebarPlacementService(QObject):
    edge_changed = Signal(str)
    persistence_error = Signal(str)

    def __init__(
        self,
        settings: QSettings | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._settings = (
            settings
            if settings is not None
            else QSettings("InteractiveSideBar", "InteractiveSideBar")
        )
        self._edge = self._load_edge()

    @property
    def edge(self) -> str:
        return self._edge

    @property
    def is_right(self) -> bool:
        return self._edge == "right"

    def set_edge(self, edge: str) -> None:
        if edge not in _EDGES:
            raise ValueError(f"Unknown sidebar edge: {edge}")
        if edge == self._edge:
            return

        self._edge = edge
        self._save_value("placement/edge", edge)
        self.edge_changed.emit(edge)

    def toggle_edge(self) -> None:
        self.set_edge("right" if self._edge == "left" else "left")

    def _load_edge(self) -> str:
        edge = self._settings.value("placement/edge", "left", type=str)
        if edge not in _EDGES:
            logging.warning(
                "Unknown saved sidebar edge %r; using left.", edge
            )
            return "left"
        return edge

    def _save_value(self, key: str, value: str) -> None:
        self._settings.setValue(key, value)
        self._settings.sync()
        status = self._settings.status()
        if status != QSettings.Status.NoError:
            message = "Sidebar position could not be saved."
            logging.error("%s QSettings status: %s", message, status)
            self.persistence_error.emit(message)
