import logging
import os
import shutil
from datetime import date
from pathlib import Path

from PySide6.QtCore import QStandardPaths, QTimer, Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from src.pages.productivity.notes_panel import NotesPanel
from src.pages.productivity.productivity_windows import ProductivityWindows
from src.pages.productivity.streak_card import StreakCard
from src.services.NoteService import NoteService
from src.services.StreakService import StreakService
from src.services.ThemeService import ThemeService

_STREAK_FILE_NAME = "streak.json"
_NOTES_DIR_NAME = "notes"


def _data_dir() -> Path:
    data_dir = QStandardPaths.writableLocation(
        QStandardPaths.StandardLocation.AppDataLocation
    )
    base = Path(data_dir) if data_dir else Path.home() / ".interactive_sidebar"
    target = base / "productivity"
    _migrate_legacy_data(target)
    return target


# Copies saves made by older builds that used the generic app name.
def _migrate_legacy_data(target: Path) -> None:
    if target.exists():
        return
    roaming = os.environ.get("APPDATA")
    if roaming:
        legacy = Path(roaming) / "python" / "productivity"
    else:
        legacy = Path.home() / ".interactive_sidebar" / "productivity"
    if not legacy.is_dir():
        return
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(legacy, target)
        logging.info("Copied old productivity saves to %s", target)
    except OSError as error:
        logging.warning("Old productivity saves could not be copied: %s", error)


def _default_streak_path() -> Path:
    return _data_dir() / _STREAK_FILE_NAME


def _default_notes_dir() -> Path:
    return _data_dir() / _NOTES_DIR_NAME


# Composes the Productivity tools and owns the streak and note services.
class ProductivityPage(QFrame):
    def __init__(
        self,
        theme_service: ThemeService | None = None,
        streak_path: str | Path | None = None,
        notes_dir: str | Path | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("productivityPage")
        self._theme_service = (
            theme_service
            if theme_service is not None
            else ThemeService(parent=self)
        )
        self._streak_service = StreakService(
            Path(streak_path) if streak_path is not None else _default_streak_path(),
            parent=self,
        )
        self._note_service = NoteService(
            Path(notes_dir) if notes_dir is not None else _default_notes_dir(),
            parent=self,
        )

        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.setSpacing(0)

        self._scroll_area = QScrollArea(self)
        self._scroll_area.setObjectName("productivityScroll")
        self._scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll_area.setWidgetResizable(True)
        self._scroll_area.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self._scroll_area.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        self._scroll_area.viewport().setObjectName("productivityViewport")
        self._scroll_area.viewport().setAutoFillBackground(False)

        content = QWidget(self._scroll_area)
        content.setObjectName("productivityContent")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(16)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        toolbar = QHBoxLayout()
        toolbar.setContentsMargins(0, 0, 0, 0)
        toolbar.setSpacing(8)
        self._calendar_button = QPushButton("Open calendar", content)
        self._calendar_button.setObjectName("openCalendarWindowButton")
        self._calendar_button.setAccessibleName(
            "Open the calendar as a floating window"
        )
        self._calendar_button.setToolTip(
            "Open the calendar as a floating window"
        )
        self._calendar_button.clicked.connect(self._open_calendar)
        toolbar.addWidget(self._calendar_button, 1)

        self._notes_button = QPushButton("Open notes", content)
        self._notes_button.setObjectName("openNotesWindowButton")
        self._notes_button.setAccessibleName(
            "Open the notes shown on the page as floating windows"
        )
        self._notes_button.clicked.connect(self._open_notes)
        toolbar.addWidget(self._notes_button, 1)
        layout.addLayout(toolbar)

        self._streak_card = StreakCard(self._streak_service, content)
        layout.addWidget(self._streak_card)
        self._notes_panel = NotesPanel(self._note_service, content)
        layout.addWidget(self._notes_panel)
        layout.addStretch(1)

        self._scroll_area.setWidget(content)
        outer_layout.addWidget(self._scroll_area)

        self._windows = ProductivityWindows(
            self._theme_service,
            self._streak_service,
            self._note_service,
            self._notes_panel,
            self,
            self,
        )
        self._streak_card.day_context_requested.connect(
            self._windows.show_day_menu
        )
        self._notes_panel.card_shown.connect(self._scroll_to_card)
        self._note_service.changed.connect(self._refresh_note_days)
        self._notes_panel.shown_changed.connect(self._update_notes_button)
        self._refresh_note_days()
        self._update_notes_button()

    def restore_open_windows(self) -> None:
        self._windows.restore_open_windows()

    def _open_calendar(self) -> None:
        self._windows.open_calendar()

    def _open_notes(self) -> None:
        self._windows.open_all_notes()

    def _refresh_note_days(self) -> None:
        self._streak_card.set_note_days(self._note_service.note_days)

    def _update_notes_button(self) -> None:
        has_shown = bool(self._notes_panel.shown_days)
        self._notes_button.setEnabled(has_shown)
        if has_shown:
            tooltip = "Open the notes shown on the page as floating windows"
        else:
            tooltip = "Show a note on the page first, then open it here"
        self._notes_button.setToolTip(tooltip)

    def _scroll_to_card(self, card: QWidget) -> None:
        QTimer.singleShot(
            0,
            lambda: self._scroll_area.ensureWidgetVisible(card, 0, 24),
        )
