from PySide6.QtCore import Signal
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QFrame, QVBoxLayout, QWidget

from src.components.FloatingToolWindow import FloatingToolWindow
from src.components.TerminalWidget import TerminalWidget
from src.services.ThemeService import ThemeService


# Shows the shared terminal widget inside the floating tool shell.
class TerminalWindow(FloatingToolWindow):
    terminal_released = Signal()

    _DEFAULT_SIZE = (680, 480)
    _MINIMUM_SIZE = (460, 320)

    def __init__(
        self,
        theme_service: ThemeService,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(
            theme_service,
            "DEVELOPMENT",
            "Terminal",
            "POWERSHELL",
            parent,
            window_id="development.terminal",
        )
        self.setObjectName("terminalWindow")
        self.setAccessibleName("Floating PowerShell terminal")
        self.content_layout.setContentsMargins(24, 22, 24, 24)
        self.content_layout.setSpacing(12)
        self._terminal: TerminalWidget | None = None

        self._surface = QFrame(self.content_widget)
        self._surface.setObjectName("terminalPanel")
        self._surface_layout = QVBoxLayout(self._surface)
        self._surface_layout.setContentsMargins(16, 16, 16, 16)
        self._surface_layout.setSpacing(0)
        self.content_layout.addWidget(self._surface, 1)

    def set_terminal(self, terminal: TerminalWidget) -> None:
        self._terminal = terminal
        self._surface_layout.addWidget(terminal, 1)
        terminal.show()
        terminal.focus_input()

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._terminal is not None:
            terminal = self._terminal
            self._terminal = None
            self._surface_layout.removeWidget(terminal)
            terminal.setParent(None)
            self.terminal_released.emit()
        super().closeEvent(event)
