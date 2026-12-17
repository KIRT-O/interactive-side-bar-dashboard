from datetime import date

from PySide6.QtCore import QObject, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication, QWidget

from src.pages.productivity.calendar_window import CalendarWindow
from src.pages.productivity.day_context_menu import DayContextMenu
from src.pages.productivity.note_window import NoteWindow
from src.pages.productivity.notes_panel import NotesPanel
from src.services.NoteService import NoteService
from src.services.StreakService import StreakService
from src.services.ThemeService import ThemeService
from src.services.WindowSessionService import get_window_session


# Opens and owns the floating Calendar and Note windows for the page.
class ProductivityWindows(QObject):
    _CASCADE_STEP = 28
    _CASCADE_COUNT = 6

    def __init__(
        self,
        theme_service: ThemeService,
        streak_service: StreakService,
        note_service: NoteService,
        notes_panel: NotesPanel,
        menu_parent: QWidget,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._theme_service = theme_service
        self._streak_service = streak_service
        self._note_service = note_service
        self._notes_panel = notes_panel
        self._menu_parent = menu_parent
        self._calendar_window: CalendarWindow | None = None
        self._note_windows: dict[date, NoteWindow] = {}
        note_service.note_removed.connect(self._close_note_window)
        application = QApplication.instance()
        if application is not None:
            application.aboutToQuit.connect(self._flush_notes)

    def restore_open_windows(self) -> None:
        session = get_window_session()
        if session.was_window_open("productivity.calendar"):
            self.open_calendar(animate=False)
        prefix = "productivity.note."
        for window_id in session.open_window_ids(prefix):
            try:
                day = date.fromisoformat(window_id.removeprefix(prefix))
            except ValueError:
                continue
            if self._note_service.has_note(day):
                self.open_note(day, animate=False)

    def open_calendar(self, animate: bool = True) -> None:
        if self._calendar_window is None:
            window = CalendarWindow(
                self._streak_service,
                self._note_service,
                self._theme_service,
                self._menu_parent,
            )
            window.day_context_requested.connect(self.show_day_menu)
            window.destroyed.connect(
                lambda _object=None, calendar_window=window: (
                    self._forget_calendar(calendar_window)
                )
            )
            self._calendar_window = window
        self._calendar_window.show_floating(animate=animate)

    def add_note(self, day: date, animate: bool = True) -> None:
        if day > date.today():
            return
        if not self._note_service.has_note(day) and not (
            self._note_service.create_note(day)
        ):
            return
        self._notes_panel.show_note(day)
        self.open_note(day, animate=animate, focus=True)

    def show_note(self, day: date, animate: bool = True) -> None:
        if not self._note_service.has_note(day):
            return
        self._notes_panel.show_note(day)
        self.open_note(day, animate=animate)

    def open_note(
        self,
        day: date,
        animate: bool = True,
        focus: bool = False,
    ) -> None:
        if not self._note_service.has_note(day):
            return
        window = self._note_windows.get(day)
        if window is None:
            window = NoteWindow(
                day,
                self._note_service,
                self._theme_service,
                self._menu_parent,
            )
            index = len(self._note_windows) % self._CASCADE_COUNT
            window.destroyed.connect(
                lambda _object=None, note_day=day, note_window=window: (
                    self._forget_note_window(note_day, note_window)
                )
            )
            window_id = f"productivity.note.{day.isoformat()}"
            has_saved_geometry = get_window_session().has_saved_geometry(
                window_id
            )
            self._note_windows[day] = window
            window.show_floating(animate=animate)
            if not has_saved_geometry:
                self._cascade(window, index)
        else:
            window.show_floating(animate=animate)
        if focus:
            window.focus_editor()

    def open_all_notes(self, animate: bool = True) -> None:
        for day in self._notes_panel.shown_days:
            if self._note_service.has_note(day):
                self.open_note(day, animate=animate)

    def delete_note(self, day: date) -> None:
        self._note_service.delete_note(day)

    def show_day_menu(self, day: date, position: object) -> None:
        menu = DayContextMenu(
            day,
            self._note_service.has_note(day),
            self._menu_parent,
        )
        menu.add_requested.connect(self.add_note)
        menu.show_requested.connect(self.show_note)
        menu.delete_requested.connect(self.delete_note)
        menu.popup(position)

    def _cascade(self, window: NoteWindow, index: int) -> None:
        if index == 0:
            return
        screen = window.screen() or QGuiApplication.primaryScreen()
        if screen is None:
            return
        area = screen.availableGeometry()
        offset = index * self._CASCADE_STEP
        x = min(window.x() + offset, area.right() - window.width() + 1)
        y = min(window.y() + offset, area.bottom() - window.height() + 1)
        window.move(max(x, area.left()), max(y, area.top()))

    def _close_note_window(self, day: date) -> None:
        window = self._note_windows.get(day)
        if window is not None and window.isVisible():
            QTimer.singleShot(0, window.close)

    def _flush_notes(self) -> None:
        for window in self._note_windows.values():
            window.card.flush()

    def _forget_calendar(self, window: CalendarWindow) -> None:
        if self._calendar_window is window:
            self._calendar_window = None

    def _forget_note_window(self, day: date, window: NoteWindow) -> None:
        if self._note_windows.get(day) is window:
            del self._note_windows[day]
