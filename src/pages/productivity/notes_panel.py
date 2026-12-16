from datetime import date

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.pages.productivity.note_card import NoteCard
from src.services.NoteService import NoteService


# Lists the open note cards and owns the note actions under the calendar.
class NotesPanel(QWidget):
    card_shown = Signal(object)
    shown_changed = Signal()

    def __init__(
        self,
        note_service: NoteService,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("notesPanel")
        self._service = note_service
        self._cards: dict[date, NoteCard] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(8)
        heading = QLabel("Notes", self)
        heading.setObjectName("notesHeading")
        header.addWidget(heading)
        header.addStretch(1)
        self._add_today_button = QPushButton("Add today's note", self)
        self._add_today_button.setObjectName("addTodayNoteButton")
        self._add_today_button.setAccessibleName(
            "Add a note for today"
        )
        self._add_today_button.setToolTip(
            "Create a note for today under the calendar"
        )
        self._add_today_button.clicked.connect(self._add_today)
        header.addWidget(self._add_today_button)
        layout.addLayout(header)

        self._empty_label = QLabel(
            "No notes shown. Add today's note, or right-click a day "
            "on the calendar.",
            self,
        )
        self._empty_label.setObjectName("notesEmpty")
        self._empty_label.setWordWrap(True)
        layout.addWidget(self._empty_label)

        self._cards_container = QWidget(self)
        self._cards_container.setObjectName("notesCards")
        self._cards_layout = QVBoxLayout(self._cards_container)
        self._cards_layout.setContentsMargins(0, 0, 0, 0)
        self._cards_layout.setSpacing(12)
        layout.addWidget(self._cards_container)

        self._error_label = QLabel(self)
        self._error_label.setObjectName("notesError")
        self._error_label.setWordWrap(True)
        self._error_label.hide()
        layout.addWidget(self._error_label)

        note_service.persistence_error.connect(self._show_error)
        note_service.note_removed.connect(self._note_removed)
        application = QApplication.instance()
        if application is not None:
            application.aboutToQuit.connect(self._flush_all)
        self._update_empty_state()

    @property
    def shown_days(self) -> tuple[date, ...]:
        return tuple(sorted(self._cards))

    def add_note(self, day: date) -> None:
        if day > date.today():
            return
        if not self._service.has_note(day) and not self._service.create_note(
            day
        ):
            return
        card = self._ensure_card(day)
        card.focus_editor()
        self.card_shown.emit(card)

    def show_note(self, day: date) -> None:
        if not self._service.has_note(day):
            return
        card = self._ensure_card(day)
        self.card_shown.emit(card)

    def delete_note(self, day: date) -> None:
        if self._service.delete_note(day):
            self._remove_card(day)

    def _add_today(self) -> None:
        self.add_note(date.today())

    def _ensure_card(self, day: date) -> NoteCard:
        card = self._cards.get(day)
        if card is not None:
            card.show()
            return card
        card = NoteCard(day, self._service, self._cards_container)
        card.close_requested.connect(self._hide_card)
        position = sum(1 for other_day in self._cards if other_day > day)
        self._cards_layout.insertWidget(position, card)
        self._cards[day] = card
        self._update_empty_state()
        self.shown_changed.emit()
        return card

    def _hide_card(self, day: date) -> None:
        card = self._cards.get(day)
        if card is None:
            return
        card.flush()
        if not self._service.note_text(day).strip():
            self._service.delete_note(day)
        self._remove_card(day)

    def _note_removed(self, day: date) -> None:
        if day in self._cards:
            self._remove_card(day)

    def _remove_card(self, day: date) -> None:
        card = self._cards.pop(day, None)
        if card is None:
            return
        card.hide()
        card.setParent(None)
        card.deleteLater()
        self._update_empty_state()
        self.shown_changed.emit()

    def _update_empty_state(self) -> None:
        self._empty_label.setVisible(not self._cards)

    def _flush_all(self) -> None:
        for card in self._cards.values():
            card.flush()

    def _show_error(self, message: str) -> None:
        self._error_label.setText(message)
        self._error_label.show()
