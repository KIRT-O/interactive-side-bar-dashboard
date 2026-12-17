import logging
import weakref

from PySide6.QtCore import QCoreApplication, QObject, QRect, QSettings
from PySide6.QtGui import QGuiApplication


# Remembers sidebar state and floating window state between launches.
# Values changed during a run stay in memory and are written when the app quits,
# so a fresh window in the same process never inherits live edits.
class WindowSessionService(QObject):
    _SIDEBAR_KEYS = (
        "expanded",
        "active_page",
        "always_on_top",
        "docked",
        "x",
        "y",
        "height",
    )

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
        self._persisted_sidebar = self._load_sidebar()
        self._persisted_windows = self._load_windows()
        self._sidebar_updates: dict[str, object] = {}
        self._window_updates: dict[str, dict[str, object]] = {}
        self._live_windows: dict[str, weakref.ReferenceType] = {}
        self._shutting_down = False
        application = QCoreApplication.instance()
        if application is not None:
            application.aboutToQuit.connect(self.flush)

    # ---- Sidebar -------------------------------------------------------

    def sidebar_value(self, key: str, default: object = None) -> object:
        return self._persisted_sidebar.get(key, default)

    def update_sidebar(self, key: str, value: object) -> None:
        if key not in self._SIDEBAR_KEYS:
            raise ValueError(f"Unknown sidebar session key: {key}")
        self._sidebar_updates[key] = value

    # ---- Floating windows ---------------------------------------------

    def window_geometry(self, window_id: str) -> QRect | None:
        geometry = self._window_value(window_id, "geometry")
        if not isinstance(geometry, QRect):
            return None
        return geometry

    def has_saved_geometry(self, window_id: str) -> bool:
        return self.window_geometry(window_id) is not None

    def save_geometry(self, window_id: str, geometry: QRect) -> None:
        self._update_window(window_id, "geometry", QRect(geometry))

    def window_always_on_top(self, window_id: str) -> bool:
        return bool(self._window_value(window_id, "always_on_top", False))

    def save_always_on_top(self, window_id: str, enabled: bool) -> None:
        self._update_window(window_id, "always_on_top", bool(enabled))

    def was_window_open(self, window_id: str) -> bool:
        return bool(self._persisted_windows.get(window_id, {}).get("open", False))

    def open_window_ids(self, prefix: str = "") -> list[str]:
        return sorted(
            window_id
            for window_id, record in self._persisted_windows.items()
            if record.get("open", False)
            and window_id.startswith(prefix)
        )

    def set_window_open(self, window_id: str, is_open: bool) -> None:
        self._update_window(window_id, "open", bool(is_open))

    def register_window(self, window_id: str, window: QObject) -> None:
        self._live_windows[window_id] = weakref.ref(window)

    # ---- Persistence ---------------------------------------------------

    # Called before the sidebar closes. Qt closes child windows right after,
    # so snapshot the open ones first and ignore those close events.
    def begin_shutdown(self) -> None:
        if self._shutting_down:
            return
        self._shutting_down = True
        self._snapshot_visible_windows()

    def flush(self) -> None:
        if not self._shutting_down:
            self._snapshot_visible_windows()
        sidebar = {
            key: self._sidebar_updates.get(
                key, self._persisted_sidebar.get(key)
            )
            for key in self._SIDEBAR_KEYS
            if self._sidebar_updates.get(key, self._persisted_sidebar.get(key))
            is not None
        }
        windows: dict[str, dict[str, object]] = {
            window_id: dict(record)
            for window_id, record in self._persisted_windows.items()
        }
        for window_id, updates in self._window_updates.items():
            record = windows.setdefault(window_id, {})
            record.update(updates)

        try:
            self._settings.beginGroup("sidebar")
            for key in self._SIDEBAR_KEYS:
                self._settings.remove(key)
            for key, value in sidebar.items():
                self._settings.setValue(key, value)
            self._settings.endGroup()

            self._settings.remove("windows")
            self._settings.beginGroup("windows")
            for window_id, record in windows.items():
                self._settings.beginGroup(window_id)
                geometry = record.get("geometry")
                if isinstance(geometry, QRect):
                    self._settings.setValue(
                        "geometry",
                        ",".join(
                            str(part)
                            for part in (
                                geometry.x(),
                                geometry.y(),
                                geometry.width(),
                                geometry.height(),
                            )
                        ),
                    )
                if "always_on_top" in record:
                    self._settings.setValue(
                        "always_on_top",
                        bool(record["always_on_top"]),
                    )
                if "open" in record:
                    self._settings.setValue("open", bool(record["open"]))
                self._settings.endGroup()
            self._settings.endGroup()
            self._settings.sync()
        except Exception as error:  # pragma: no cover - defensive
            logging.warning("Session state could not be saved: %s", error)

    def _load_sidebar(self) -> dict[str, object]:
        values: dict[str, object] = {}
        self._settings.beginGroup("sidebar")
        for key in self._SIDEBAR_KEYS:
            if not self._settings.contains(key):
                continue
            if key in ("expanded", "always_on_top", "docked"):
                values[key] = self._settings.value(key, type=bool)
            elif key in ("x", "y", "height"):
                try:
                    values[key] = int(self._settings.value(key))
                except (TypeError, ValueError):
                    continue
            else:
                values[key] = str(self._settings.value(key, type=str))
        self._settings.endGroup()
        return values

    def _load_windows(self) -> dict[str, dict[str, object]]:
        windows: dict[str, dict[str, object]] = {}
        self._settings.beginGroup("windows")
        for window_id in self._settings.childGroups():
            self._settings.beginGroup(window_id)
            record: dict[str, object] = {}
            if self._settings.contains("geometry"):
                parts = str(self._settings.value("geometry")).split(",")
                if len(parts) == 4:
                    try:
                        x, y, width, height = (int(part) for part in parts)
                        if width > 0 and height > 0:
                            record["geometry"] = QRect(x, y, width, height)
                    except ValueError:
                        pass
            if self._settings.contains("always_on_top"):
                record["always_on_top"] = self._settings.value(
                    "always_on_top", type=bool
                )
            if self._settings.contains("open"):
                record["open"] = self._settings.value("open", type=bool)
            windows[window_id] = record
            self._settings.endGroup()
        self._settings.endGroup()
        return windows

    def _snapshot_visible_windows(self) -> None:
        for window_id, reference in list(self._live_windows.items()):
            window = reference()
            try:
                visible = window is not None and window.isVisible()
                if not visible:
                    continue
                geometry = QRect(window.geometry())
            except RuntimeError:
                # The C++ object was already deleted (WA_DeleteOnClose).
                self._live_windows.pop(window_id, None)
                continue
            updates = self._window_updates.setdefault(window_id, {})
            updates["geometry"] = geometry
            updates["open"] = True

    def _window_value(
        self,
        window_id: str,
        key: str,
        default: object = None,
    ) -> object:
        updates = self._window_updates.get(window_id, {})
        if key in updates:
            return updates[key]
        record = self._persisted_windows.get(window_id, {})
        return record.get(key, default)

    def _update_window(self, window_id: str, key: str, value: object) -> None:
        if self._shutting_down:
            return
        self._window_updates.setdefault(window_id, {})[key] = value


_default_service: WindowSessionService | None = None


def get_window_session() -> WindowSessionService:
    global _default_service
    if _default_service is None:
        _default_service = WindowSessionService()
    return _default_service


# Places a saved rectangle on a currently available screen, or returns None.
def available_window_geometry(
    geometry: QRect,
    bounds: QRect,
    minimum_visible: int = 60,
) -> QRect | None:
    screens = QGuiApplication.screens()
    if not screens:
        return None

    width = max(1, min(geometry.width(), bounds.width()))
    height = max(1, min(geometry.height(), bounds.height()))
    visible = min(minimum_visible, width, height)

    target_screen = None
    for screen in screens:
        area = screen.availableGeometry()
        candidate = QRect(geometry.x(), geometry.y(), width, height)
        intersection = candidate.intersected(area)
        if intersection.width() >= visible and intersection.height() >= visible:
            target_screen = area
            break
    if target_screen is None:
        return None

    x = max(
        target_screen.left() - width + visible,
        min(geometry.x(), target_screen.right() - visible + 1),
    )
    y = max(
        target_screen.top() - height + visible,
        min(geometry.y(), target_screen.bottom() - visible + 1),
    )
    return QRect(x, y, width, height)
