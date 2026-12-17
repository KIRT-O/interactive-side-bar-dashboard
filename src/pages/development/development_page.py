from PySide6.QtCore import Qt
from PySide6.QtGui import QShowEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from src.components.TerminalWidget import TerminalWidget
from src.pages.development.terminal_window import TerminalWindow
from src.services.ThemeService import ThemeService
from src.services.WindowSessionService import get_window_session


# Provides the Development tools surface and owns the PowerShell terminal.
class DevelopmentPage(QFrame):
    def __init__(
        self,
        theme_service: ThemeService,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("developmentPage")
        self._theme_service = theme_service
        self._terminal_window: TerminalWindow | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        self._panel = QFrame(self)
        self._panel.setObjectName("terminalPanel")
        # Let the layout split the page height evenly with the spacer below.
        self._panel.setSizePolicy(
            QSizePolicy.Policy.Preferred,
            QSizePolicy.Policy.Ignored,
        )
        panel_layout = QVBoxLayout(self._panel)
        panel_layout.setContentsMargins(16, 14, 16, 16)
        panel_layout.setSpacing(12)

        toolbar = QHBoxLayout()
        toolbar.setContentsMargins(0, 0, 0, 0)
        toolbar.setSpacing(10)

        heading_group = QVBoxLayout()
        heading_group.setSpacing(2)
        heading = QLabel("PowerShell", self._panel)
        heading.setObjectName("terminalHeading")
        heading_group.addWidget(heading)
        hint = QLabel(
            "Type one command and press Enter. Use Up and Down for history.",
            self._panel,
        )
        hint.setObjectName("terminalHint")
        hint.setWordWrap(True)
        heading_group.addWidget(hint)
        toolbar.addLayout(heading_group, 1)

        self._float_button = QPushButton("FLOAT WINDOW", self._panel)
        self._float_button.setObjectName("terminalFloatButton")
        self._float_button.setAccessibleName(
            "Open the terminal in a floating window"
        )
        self._float_button.setToolTip(
            "Open the terminal in a floating window"
        )
        self._float_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._float_button.clicked.connect(lambda: self._float_terminal())
        toolbar.addWidget(self._float_button, 0, Qt.AlignmentFlag.AlignVCenter)
        panel_layout.addLayout(toolbar)

        self._terminal = TerminalWidget(self._panel)
        panel_layout.addWidget(self._terminal, 1)

        self._placeholder = QLabel(
            "The terminal is open in a floating window.",
            self._panel,
        )
        self._placeholder.setObjectName("terminalPlaceholder")
        self._placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._placeholder.setWordWrap(True)
        self._placeholder.hide()
        panel_layout.addWidget(self._placeholder, 1)

        layout.addWidget(self._panel, 1)
        layout.addStretch(1)

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        self._terminal.start()

    def _float_terminal(self, animate: bool = True) -> None:
        if self._terminal_window is not None:
            self._terminal_window.show_floating(animate=animate)
            self._terminal.focus_input()
            return

        panel_layout = self._panel.layout()
        if panel_layout is not None:
            panel_layout.removeWidget(self._terminal)
        self._placeholder.show()

        self._terminal.start()
        window = TerminalWindow(self._theme_service, self)
        window.set_terminal(self._terminal)
        window.terminal_released.connect(self._terminal_released)
        window.destroyed.connect(self._terminal_window_destroyed)
        self._terminal_window = window
        window.show_floating(animate=animate)
        self._terminal.focus_input()

    def restore_open_windows(self) -> None:
        if get_window_session().was_window_open("development.terminal"):
            self._float_terminal(animate=False)

    def _terminal_released(self) -> None:
        panel_layout = self._panel.layout()
        if panel_layout is not None:
            panel_layout.addWidget(self._terminal, 1)
        self._placeholder.hide()
        self._terminal.show()

    def _terminal_window_destroyed(self, _object: object = None) -> None:
        self._terminal_window = None
