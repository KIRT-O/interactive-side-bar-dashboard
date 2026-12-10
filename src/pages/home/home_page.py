from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QGridLayout, QWidget

from src.components.HomeToolTile import HomeToolTile
from src.pages.home.power_controls import PowerControlsTile
from src.pages.home.quick_app_launcher import QuickAppLauncherTile
from src.pages.home.system_monitor import HardwareInfoWindow
from src.services.ThemeService import ThemeService


# Composes the Home tool tiles and owns the Hardware Info window.
class HomePage(QFrame):
    def __init__(
        self,
        theme_service: ThemeService,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("homePage")
        self._theme_service = theme_service
        self._monitor_window: HardwareInfoWindow | None = None

        layout = QGridLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setHorizontalSpacing(16)
        layout.setVerticalSpacing(16)
        layout.setAlignment(
            Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft
        )
        layout.setColumnStretch(1, 1)

        self._hardware_info_tile = HomeToolTile(
            theme_service,
            object_name="hardwareInfoTile",
            title="Hardware Info",
            description="Live CPU, GPU and memory metrics.",
            action_label="OPEN MONITOR",
            glyph="hardware",
            accessible_name="Open floating Hardware Info monitor",
            tooltip="Open live system usage and hardware sensors",
            parent=self,
        )
        self._power_controls_tile = PowerControlsTile(theme_service, self)
        self._quick_app_launcher_tile = QuickAppLauncherTile(
            theme_service,
            self,
        )
        layout.addWidget(self._hardware_info_tile, 0, 0)
        layout.addWidget(self._power_controls_tile, 0, 1)
        layout.addWidget(self._quick_app_launcher_tile, 1, 0)
        self._hardware_info_tile.clicked.connect(self._open_monitor)

    def _open_monitor(self) -> None:
        if self._monitor_window is None:
            monitor_window = HardwareInfoWindow(
                self._theme_service,
                self,
            )
            monitor_window.destroyed.connect(self._monitor_window_destroyed)
            self._monitor_window = monitor_window

        self._monitor_window.show_floating(
            animate=not self._hardware_info_tile.keyboard_activation
        )

    def _monitor_window_destroyed(self, _object: object = None) -> None:
        self._monitor_window = None
