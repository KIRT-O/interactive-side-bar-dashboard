from PySide6.QtWidgets import QWidget

from src.components.HomeToolTile import HomeToolTile
from src.pages.home.power_controls_window import PowerControlsWindow
from src.services.ThemeService import ThemeService


# Opens and owns the Home tile's modeless Power Controls window.
class PowerControlsTile(HomeToolTile):
    def __init__(
        self,
        theme_service: ThemeService,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(
            theme_service,
            object_name="powerControlsTile",
            title="Power Controls",
            description="Shutdown, restart, sleep and hibernate.",
            action_label="OPEN CONTROLS",
            glyph="power",
            accessible_name="Open Power Controls",
            tooltip="Open system power actions",
            parent=parent,
        )
        self._power_window: PowerControlsWindow | None = None
        self.clicked.connect(lambda: self.open_window())

    def open_window(self, animate: bool = True) -> None:
        if self._power_window is None:
            window = PowerControlsWindow(
                self._theme_service,
                self,
            )
            window.destroyed.connect(self._power_window_destroyed)
            self._power_window = window

        self._power_window.show_floating(
            animate=animate and not self.keyboard_activation
        )

    def _power_window_destroyed(self, _object: object = None) -> None:
        self._power_window = None