from PySide6.QtWidgets import QHBoxLayout, QLayout, QWidget

from src.components.SettingsPage import SettingsPage
from src.components.Sidebar import Sidebar
from src.services.ThemeService import ThemeService
from .MainWindowController import MainWindowController


# Composes the top-level window from application components.
class MainWindow(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._theme_service = ThemeService(parent=self)
        self._settings_page = SettingsPage(self._theme_service)
        self._window_controller = MainWindowController(self, self._theme_service)
        self._sidebar = Sidebar(
            move_window=self._window_controller.move_window,
            finish_drag=self._window_controller.finish_drag,
            set_window_width=self._window_controller.set_window_width,
            theme_service=self._theme_service,
            settings_page=self._settings_page,
            parent=self,
        )

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)
        layout.addWidget(self._sidebar)

        self._window_controller.start()
