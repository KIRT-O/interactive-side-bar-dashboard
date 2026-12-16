import calendar
from datetime import date

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.components.CalendarDayButton import CalendarDayButton

_WEEKDAYS = ("Mo", "Tu", "We", "Th", "Fr", "Sa", "Su")
_WEEK_COUNT = 6
_DAY_COUNT = _WEEK_COUNT * len(_WEEKDAYS)


# Shows one month of days and lets the user pick a day to toggle.
class StreakCalendar(QWidget):
    day_clicked = Signal(object)
    day_context_requested = Signal(object, object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._today = date.today()
        self._marked_days: frozenset[date] = frozenset()
        self._note_days: frozenset[date] = frozenset()
        self._month = date(self._today.year, self._today.month, 1)
        self._calendar = calendar.Calendar(firstweekday=0)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(8)
        self._previous_button = QPushButton("‹", self)
        self._previous_button.setObjectName("calendarNavButton")
        self._previous_button.setAccessibleName("Previous month")
        self._previous_button.setToolTip("Show the previous month")
        self._previous_button.clicked.connect(
            lambda: self._shift_month(-1)
        )
        header.addWidget(self._previous_button)

        self._month_label = QLabel(self)
        self._month_label.setObjectName("calendarMonthLabel")
        self._month_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header.addWidget(self._month_label, 1)

        self._next_button = QPushButton("›", self)
        self._next_button.setObjectName("calendarNavButton")
        self._next_button.setAccessibleName("Next month")
        self._next_button.setToolTip("Show the next month")
        self._next_button.clicked.connect(
            lambda: self._shift_month(1)
        )
        header.addWidget(self._next_button)
        layout.addLayout(header)

        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(4)
        grid.setVerticalSpacing(4)
        for column, name in enumerate(_WEEKDAYS):
            label = QLabel(name, self)
            label.setObjectName("calendarWeekdayLabel")
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            grid.addWidget(label, 0, column)
            grid.setColumnStretch(column, 1)

        self._day_buttons: list[CalendarDayButton] = []
        for index in range(_DAY_COUNT):
            button = CalendarDayButton(self)
            button.clicked.connect(
                lambda _checked=False, day_button=button: (
                    self._handle_day_click(day_button)
                )
            )
            button.setContextMenuPolicy(
                Qt.ContextMenuPolicy.CustomContextMenu
            )
            button.customContextMenuRequested.connect(
                lambda point, day_button=button: (
                    self._handle_day_context(day_button, point)
                )
            )
            self._day_buttons.append(button)
            grid.addWidget(
                button,
                index // len(_WEEKDAYS) + 1,
                index % len(_WEEKDAYS),
            )
        layout.addLayout(grid)
        self.refresh()

    @property
    def month(self) -> date:
        return self._month

    def set_marked_days(self, marked_days: frozenset[date]) -> None:
        self._marked_days = marked_days
        self.refresh()

    def set_note_days(self, note_days: frozenset[date]) -> None:
        if note_days == self._note_days:
            return
        self._note_days = note_days
        self.refresh()

    def set_today(self, today: date) -> None:
        self._today = today
        current = date(today.year, today.month, 1)
        if (self._month.year, self._month.month) > (
            current.year,
            current.month,
        ):
            self._month = current
        self.refresh()

    def refresh(self) -> None:
        self._month_label.setText(
            f"{calendar.month_name[self._month.month]} {self._month.year}"
        )
        self._update_nav_buttons()
        weeks = self._calendar.monthdayscalendar(
            self._month.year, self._month.month
        )
        while len(weeks) < _WEEK_COUNT:
            weeks.append([0] * len(_WEEKDAYS))

        index = 0
        for week in weeks:
            for day_number in week:
                button = self._day_buttons[index]
                if day_number == 0:
                    button.set_day(
                        None,
                        marked=False,
                        today=False,
                        enabled=False,
                    )
                else:
                    day = date(
                        self._month.year,
                        self._month.month,
                        day_number,
                    )
                    button.set_day(
                        day,
                        marked=day in self._marked_days,
                        today=day == self._today,
                        enabled=day <= self._today,
                        has_note=day in self._note_days,
                    )
                index += 1

    def _shift_month(self, offset: int) -> None:
        month_index = (
            self._month.year * 12 + self._month.month - 1 + offset
        )
        year, month = divmod(month_index, 12)
        self._month = date(year, month + 1, 1)
        self.refresh()

    def _update_nav_buttons(self) -> None:
        current = date(self._today.year, self._today.month, 1)
        self._next_button.setEnabled(self._month < current)

    def _handle_day_click(self, button: CalendarDayButton) -> None:
        if button.day is not None:
            self.day_clicked.emit(button.day)

    def _handle_day_context(
        self,
        button: CalendarDayButton,
        point: QPoint,
    ) -> None:
        if button.day is None or not button.isEnabled():
            return
        self.day_context_requested.emit(
            button.day,
            button.mapToGlobal(point),
        )

