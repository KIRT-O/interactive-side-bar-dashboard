from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QPushButton, QSizePolicy, QWidget


# Shows one day in the streak calendar and shows its marked state.
class CalendarDayButton(QPushButton):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._day: date | None = None
        self.setObjectName("calendarDayButton")
        self.setCheckable(True)
        self.setMinimumSize(30, 30)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.set_day(None, marked=False, today=False, enabled=False)

    @property
    def day(self) -> date | None:
        return self._day

    def set_day(
        self,
        day: date | None,
        *,
        marked: bool,
        today: bool,
        enabled: bool,
    ) -> None:
        self._day = day
        self.setChecked(day is not None and marked)
        self.setEnabled(day is not None and enabled)
        self.setText(str(day.day) if day is not None else "")
        self.setProperty("today", day is not None and today)
        if day is None:
            self.setAccessibleName("")
            self.setToolTip("")
        else:
            day_name = f"{day.strftime('%B')} {day.day}, {day.year}"
            if today:
                day_name = f"{day_name}, today"
            state = "marked" if marked else "not marked"
            self.setAccessibleName(f"{day_name}, {state}")
            if not enabled:
                tooltip = "Future days cannot be marked."
            elif marked:
                tooltip = f"Remove the mark from {day_name}"
            else:
                tooltip = f"Mark {day_name}"
            self.setToolTip(tooltip)
        self._repolish()

    def _repolish(self) -> None:
        style = self.style()
        style.unpolish(self)
        style.polish(self)
        self.update()
