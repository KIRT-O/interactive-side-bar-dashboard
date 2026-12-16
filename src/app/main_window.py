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
from .MainWindowController import MainWindowController


# Composes the top-level window from application components.
class MainWindow(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._theme_service = ThemeService(parent=self)
        self._placement_service = SidebarPlacementService(parent=self)
        self._pages = {
            "home": HomePage(self._theme_service),
            "development": DevelopmentPage(),
            "gaming": GamingPage(),
            "productivity": ProductivityPage(self._theme_service),
            "settings": SettingsPage(
                self._theme_service, self._placement_service
            ),
            "widgets": WidgetsPage(self._theme_service),
        }
        self._window_controller = MainWindowController(
            self, self._theme_service, self._placement_service
        )
        self._sidebar = Sidebar(
            move_window=self._window_controller.move_window,
            finish_drag=self._window_controller.finish_drag,
            set_window_width=self._window_controller.set_window_width,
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
