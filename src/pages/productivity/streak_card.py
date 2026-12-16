from datetime import date

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from src.components.StreakCalendar import StreakCalendar
from src.services.StreakService import StreakService


# Shows the streak title, count, mark-today button, and calendar.
class StreakCard(QFrame):
    day_context_requested = Signal(object, object)

    def __init__(
        self,
        streak_service: StreakService,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._service = streak_service
        self._today = date.today()
        self.setObjectName("streakCard")
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Maximum,
        )
        self.setMinimumWidth(240)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 20)
        layout.setSpacing(12)

        self._title_edit = QLineEdit(self)
        self._title_edit.setObjectName("streakTitleEdit")
        self._title_edit.setAccessibleName("Streak title")
        self._title_edit.setToolTip("Click to rename this streak")
        self._title_edit.setMaxLength(40)
        self._title_edit.setText(streak_service.title)
        self._title_edit.editingFinished.connect(self._commit_title)
        layout.addWidget(self._title_edit)

        stats = QHBoxLayout()
        stats.setContentsMargins(0, 0, 0, 0)
        stats.setSpacing(8)
        self._streak_value = QLabel(self)
        self._streak_value.setObjectName("streakValue")
        stats.addWidget(self._streak_value)
        caption = QLabel("day streak", self)
        caption.setObjectName("streakCaption")
        stats.addWidget(caption, 0, Qt.AlignmentFlag.AlignBottom)
        stats.addStretch(1)
        self._best_label = QLabel(self)
        self._best_label.setObjectName("streakBest")
        stats.addWidget(self._best_label, 0, Qt.AlignmentFlag.AlignBottom)
        layout.addLayout(stats)

        self._mark_button = QPushButton(self)
        self._mark_button.setObjectName("markTodayButton")
        self._mark_button.clicked.connect(self._mark_today)
        layout.addWidget(self._mark_button)

        self._calendar = StreakCalendar(self)
        self._calendar.day_clicked.connect(self._toggle_day)
        self._calendar.day_context_requested.connect(
            lambda day, position: self.day_context_requested.emit(
                day, position
            )
        )
        layout.addWidget(self._calendar)

        hint = QLabel(
            "Click a past day to mark or unmark it. "
            "Right-click a day to add, show, or delete its note.",
            self,
        )
        hint.setObjectName("streakHint")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        self._error_label = QLabel(self)
        self._error_label.setObjectName("streakError")
        self._error_label.setWordWrap(True)
        self._error_label.hide()
        layout.addWidget(self._error_label)

        streak_service.changed.connect(self._refresh)
        streak_service.persistence_error.connect(self._show_error)

        self._day_timer = QTimer(self)
        self._day_timer.setInterval(60_000)
        self._day_timer.timeout.connect(self._refresh)
        self._day_timer.start()
        self._refresh()

    def set_note_days(self, note_days: frozenset[date]) -> None:
        self._calendar.set_note_days(note_days)

    def _commit_title(self) -> None:
        self._service.set_title(self._title_edit.text())
        self._title_edit.setText(self._service.title)

    def _mark_today(self) -> None:
        self._service.mark_today(date.today())

    def _toggle_day(self, day: date) -> None:
        self._service.toggle_day(day)

    def _refresh(self) -> None:
        today = date.today()
        if today != self._today:
            self._today = today
            self._calendar.set_today(today)
        if not self._title_edit.hasFocus():
            self._title_edit.setText(self._service.title)

        self._calendar.set_marked_days(self._service.marked_days)
        count = self._service.current_streak(today)
        self._streak_value.setText(str(count))
        self._streak_value.setAccessibleName(f"{count} day streak")
        best = self._service.longest_streak()
        best_unit = "day" if best == 1 else "days"
        self._best_label.setText(f"Best: {best} {best_unit}")

        if self._service.is_marked(today):
            self._mark_button.setText("Today is marked")
            self._mark_button.setEnabled(False)
        else:
            self._mark_button.setText("Mark today")
            self._mark_button.setEnabled(True)

    def _show_error(self, message: str) -> None:
        self._error_label.setText(message)
        self._error_label.show()
