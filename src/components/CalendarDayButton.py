from datetime import date

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QPainter, QPaintEvent, QPalette
from PySide6.QtWidgets import QPushButton, QSizePolicy, QWidget


# Shows one day in the streak calendar with its mark and note state.
class CalendarDayButton(QPushButton):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._day: date | None = None
        self._has_note = False
        self.setObjectName("calendarDayButton")
        self.setCheckable(True)
        self.setMinimumSize(28, 30)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.set_day(None, marked=False, today=False, enabled=False)

    @property
    def day(self) -> date | None:
        return self._day

    @property
    def has_note(self) -> bool:
        return self._has_note

    def set_day(
        self,
        day: date | None,
        *,
        marked: bool,
        today: bool,
        enabled: bool,
        has_note: bool = False,
    ) -> None:
        self._day = day
        self._has_note = day is not None and has_note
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
            note_state = ", has a note" if self._has_note else ""
            self.setAccessibleName(
                f"{day_name}, {state}{note_state}"
            )
            if not enabled:
                tooltip = "Future days cannot be marked."
            elif marked:
                tooltip = (
                    f"Remove the mark from {day_name}. "
                    "Right-click for note options."
                )
            else:
                tooltip = (
                    f"Mark {day_name}. Right-click for note options."
                )
            if self._has_note and enabled:
                tooltip = f"{tooltip} This day has a note."
            self.setToolTip(tooltip)
        self._repolish()

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        if not self._has_note or self._day is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(
            self.palette().color(QPalette.ColorRole.ButtonText)
        )
        painter.drawEllipse(
            QPointF(self.width() / 2, self.height() - 5),
            1.7,
            1.7,
        )

    def _repolish(self) -> None:
        style = self.style()
        style.unpolish(self)
        style.polish(self)
        self.update()
