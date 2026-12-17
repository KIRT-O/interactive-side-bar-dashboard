from PySide6.QtCore import Signal
from PySide6.QtWidgets import QWidget

from src.components.FloatingToolWindow import FloatingToolWindow
from src.pages.productivity.streak_card import StreakCard
from src.services.NoteService import NoteService
from src.services.StreakService import StreakService
from src.services.ThemeService import ThemeService


# Shows the streak calendar and note marks in a floating window.
class CalendarWindow(FloatingToolWindow):
    day_context_requested = Signal(object, object)

    _DEFAULT_SIZE = (400, 560)
    _MINIMUM_SIZE = (320, 460)

    def __init__(
        self,
        streak_service: StreakService,
        note_service: NoteService,
        theme_service: ThemeService,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(
            theme_service,
            "PRODUCTIVITY",
            "Calendar",
            "STREAK",
            parent,
            window_id="productivity.calendar",
        )
        self.setObjectName("calendarWindow")
        self.setAccessibleName("Floating streak calendar")
        self._note_service = note_service
        self.content_layout.setContentsMargins(24, 22, 24, 24)
        self.content_layout.setSpacing(14)

        self.card = StreakCard(streak_service, self.content_widget)
        self.card.set_note_days(note_service.note_days)
        self.card.day_context_requested.connect(self.day_context_requested)
        self.content_layout.addWidget(self.card)
        self.content_layout.addStretch(1)
        note_service.changed.connect(self._refresh_note_days)

    def _refresh_note_days(self) -> None:
        self.card.set_note_days(self._note_service.note_days)
