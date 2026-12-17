import logging

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QHBoxLayout, QLayout, QWidget

from src.components.Sidebar import Sidebar
from src.pages.development.development_page import DevelopmentPage
from src.pages.gaming.gaming_page import GamingPage
from src.pages.home.home_page import HomePage
from src.pages.productivity.productivity_page import ProductivityPage
from src.pages.settings.settings_page import SettingsPage
from src.pages.widgets.widgets_page import WidgetsPage
from src.services.SidebarPlacementService import SidebarPlacementService
from src.services.ThemeService import ThemeService
from src.services.WindowSessionService import get_window_session
from .MainWindowController import MainWindowController


# Composes the top-level window from application components.
class MainWindow(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._theme_service = ThemeService(parent=self)
        self._placement_service = SidebarPlacementService(parent=self)
        self._session_service = get_window_session()
        self._session_windows_restored = False
        self._pages = {
            "home": HomePage(self._theme_service),
            "development": DevelopmentPage(self._theme_service),
            "gaming": GamingPage(),
            "productivity": ProductivityPage(self._theme_service),
            "settings": SettingsPage(
                self._theme_service, self._placement_service
            ),
            "widgets": WidgetsPage(self._theme_service),
        }
        self._window_controller = MainWindowController(
            self,
            self._theme_service,
            self._placement_service,
            self._session_service,
        )
        self._sidebar = Sidebar(
            move_window=self._window_controller.move_window,
            finish_drag=self._window_controller.finish_drag,
            set_window_width=self._window_controller.set_window_width,
            set_always_on_top=self._window_controller.set_always_on_top,
            always_on_top=bool(
                self._session_service.sidebar_value(
                    "always_on_top", False
                )
            ),
            theme_service=self._theme_service,
            placement_service=self._placement_service,
            pages=self._pages,
            parent=self,
        )

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)
        layout.addWidget(self._sidebar)

        self._window_controller.start()
        self._sidebar.restore_session_state()

    def closeEvent(self, event) -> None:
        self._session_service.begin_shutdown()
        super().closeEvent(event)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if not self._session_windows_restored:
            self._session_windows_restored = True
            QTimer.singleShot(0, self._restore_session_windows)

    def _restore_session_windows(self) -> None:
        for page in self._pages.values():
            restore = getattr(page, "restore_open_windows", None)
            if restore is None:
                continue
            try:
                restore()
            except Exception as error:
                logging.warning(
                    "A saved window could not be restored: %s", error
                )
