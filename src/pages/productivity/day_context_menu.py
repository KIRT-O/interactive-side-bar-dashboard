from datetime import date

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QMenu, QWidget


# Shows the note actions for one calendar day in the sidebar style.
class DayContextMenu(QMenu):
    add_requested = Signal(object)
    show_requested = Signal(object)
    delete_requested = Signal(object)

    def __init__(
        self,
        day: date,
        has_note: bool,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._day = day
        self.setObjectName("calendarDayMenu")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.aboutToHide.connect(self.deleteLater)

        add_action = self.addAction("Add note")
        add_action.setToolTip("Add a note for this day")
        add_action.triggered.connect(
            lambda: self.add_requested.emit(self._day)
        )

        self._show_action = self.addAction("Show note")
        self._show_action.setToolTip(
            "Show this note in the sidebar and in a floating window"
        )
        self._show_action.setEnabled(has_note)
        self._show_action.triggered.connect(
            lambda: self.show_requested.emit(self._day)
        )

        self._delete_action = self.addAction("Delete note")
        self._delete_action.setToolTip("Delete this note")
        self._delete_action.setEnabled(has_note)
        self._delete_action.triggered.connect(
            lambda: self.delete_requested.emit(self._day)
        )
