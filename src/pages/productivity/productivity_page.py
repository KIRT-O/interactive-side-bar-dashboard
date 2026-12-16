import logging
import os
import shutil
from datetime import date
from pathlib import Path

from PySide6.QtCore import QPoint, QStandardPaths, QTimer, Qt
from PySide6.QtWidgets import QFrame, QScrollArea, QVBoxLayout, QWidget

from src.pages.productivity.day_context_menu import DayContextMenu
from src.pages.productivity.notes_panel import NotesPanel
from src.pages.productivity.streak_card import StreakCard
from src.services.NoteService import NoteService
from src.services.StreakService import StreakService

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
        streak_path: str | Path | None = None,
        notes_dir: str | Path | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("productivityPage")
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

        self._streak_card = StreakCard(self._streak_service, content)
        layout.addWidget(self._streak_card)
        self._notes_panel = NotesPanel(self._note_service, content)
        layout.addWidget(self._notes_panel)
        layout.addStretch(1)

        self._scroll_area.setWidget(content)
        outer_layout.addWidget(self._scroll_area)

        self._streak_card.day_context_requested.connect(
            self._show_day_menu
        )
        self._notes_panel.card_shown.connect(self._scroll_to_card)
        self._note_service.changed.connect(self._refresh_note_days)
        self._refresh_note_days()

    def _refresh_note_days(self) -> None:
        self._streak_card.set_note_days(self._note_service.note_days)

    def _show_day_menu(self, day: date, position: QPoint) -> None:
        menu = DayContextMenu(
            day,
            self._note_service.has_note(day),
            self,
        )
        menu.add_requested.connect(self._notes_panel.add_note)
        menu.show_requested.connect(self._notes_panel.show_note)
        menu.delete_requested.connect(self._notes_panel.delete_note)
        menu.popup(position)

    def _scroll_to_card(self, card: QWidget) -> None:
        QTimer.singleShot(
            0,
            lambda: self._scroll_area.ensureWidgetVisible(card, 0, 24),
        )
