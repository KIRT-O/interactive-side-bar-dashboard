from datetime import date

from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QWidget

from src.components.FloatingToolWindow import FloatingToolWindow
from src.pages.productivity.note_card import NoteCard
from src.services.NoteService import NoteService
from src.services.ThemeService import ThemeService


# Shows one day's note in its own movable, resizable floating window.
class NoteWindow(FloatingToolWindow):
    _DEFAULT_SIZE = (440, 460)
    _MINIMUM_SIZE = (320, 300)

    def __init__(
        self,
        day: date,
        note_service: NoteService,
        theme_service: ThemeService,
        parent: QWidget | None = None,
    ) -> None:
        today = date.today()
        eyebrow = "TODAY'S NOTE" if day == today else "DAILY NOTE"
        title = (
            f"Today · {day.strftime('%b')} {day.day}"
            if day == today
            else f"{day.strftime('%b')} {day.day}, {day.year}"
        )
        super().__init__(
            theme_service,
            eyebrow,
            title,
            "MARKDOWN",
            parent,
            window_id=f"productivity.note.{day.isoformat()}",
        )
        self.setObjectName("noteWindow")
        self.setAccessibleName(f"Note for {title}")
        self._day = day
        self._service = note_service
        self._closing = False
        self.content_layout.setContentsMargins(22, 20, 22, 22)
        self.content_layout.setSpacing(14)

        self.card = NoteCard(
            day,
            note_service,
            self.content_widget,
            floating=True,
        )
        self.content_layout.addWidget(self.card, 1)

    @property
    def day(self) -> date:
        return self._day

    def focus_editor(self) -> None:
        self.card.focus_editor()

    def closeEvent(self, event: QCloseEvent) -> None:
        if not self._closing:
            self._closing = True
            self.card.flush()
            if self._service.has_note(self._day) and not (
                self._service.note_text(self._day).strip()
            ):
                self._service.delete_note(self._day)
        super().closeEvent(event)
