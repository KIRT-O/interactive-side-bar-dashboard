import json
import logging
from datetime import date
from pathlib import Path

from PySide6.QtCore import QObject, Signal

_DEFAULT_BACKGROUND = "theme"
_BACKGROUNDS = ("theme", "black", "white")
_BACKGROUNDS_FILE_NAME = "backgrounds.json"


# Loads and saves one Markdown note per day in a folder at the given path.
class NoteService(QObject):
    changed = Signal()
    note_written = Signal(object)
    note_removed = Signal(object)
    persistence_error = Signal(str)

    def __init__(
        self,
        save_dir: str | Path,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._save_dir = Path(save_dir)
        self._note_days: set[date] = set()
        self._backgrounds: dict[date, str] = {}
        self._load()

    @property
    def save_dir(self) -> Path:
        return self._save_dir

    @property
    def note_days(self) -> frozenset[date]:
        return frozenset(self._note_days)

    def has_note(self, day: date) -> bool:
        return day in self._note_days

    def note_text(self, day: date) -> str:
        if day not in self._note_days:
            return ""
        try:
            return self._note_path(day).read_text(encoding="utf-8")
        except FileNotFoundError:
            self._note_days.discard(day)
            return ""
        except OSError as error:
            logging.error("Note for %s could not be read: %s", day, error)
            return ""

    def background(self, day: date) -> str:
        return self._backgrounds.get(day, _DEFAULT_BACKGROUND)

    def set_background(self, day: date, background: str) -> None:
        if background not in _BACKGROUNDS:
            raise ValueError(f"Unknown note background: {background}")
        if self.background(day) == background:
            return
        self._backgrounds[day] = background
        self._save_backgrounds()
        self.changed.emit()

    def create_note(self, day: date, today: date | None = None) -> bool:
        reference = today or date.today()
        if day > reference or day in self._note_days:
            return False
        if not self._write_note(day, ""):
            return False
        self._note_days.add(day)
        self.note_written.emit(day)
        self.changed.emit()
        return True

    def save_note(self, day: date, text: str) -> bool:
        if day not in self._note_days:
            return False
        if not self._write_note(day, text):
            return False
        self.note_written.emit(day)
        self.changed.emit()
        return True

    def delete_note(self, day: date) -> bool:
        if day not in self._note_days:
            return False
        try:
            self._note_path(day).unlink(missing_ok=True)
        except OSError as error:
            message = "The note could not be deleted."
            logging.error("%s %s", message, error)
            self.persistence_error.emit(message)
            return False
        self._note_days.discard(day)
        if day in self._backgrounds:
            del self._backgrounds[day]
            self._save_backgrounds()
        self.note_removed.emit(day)
        self.changed.emit()
        return True

    def _note_path(self, day: date) -> Path:
        return self._save_dir / f"{day.isoformat()}.md"

    def _backgrounds_path(self) -> Path:
        return self._save_dir / _BACKGROUNDS_FILE_NAME

    def _load(self) -> None:
        if not self._save_dir.is_dir():
            return
        try:
            entries = list(self._save_dir.iterdir())
        except OSError as error:
            logging.error("Notes folder could not be read: %s", error)
            return
        for entry in entries:
            if entry.suffix.lower() != ".md" or not entry.is_file():
                continue
            try:
                self._note_days.add(date.fromisoformat(entry.stem))
            except ValueError:
                logging.warning("Ignoring unknown note file %r.", entry.name)
        self._load_backgrounds()

    def _load_backgrounds(self) -> None:
        try:
            raw = self._backgrounds_path().read_text(encoding="utf-8")
        except FileNotFoundError:
            return
        except OSError as error:
            logging.error("Note backgrounds could not be read: %s", error)
            return
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as error:
            logging.warning(
                "Note backgrounds file is not valid JSON: %s", error
            )
            return
        if not isinstance(data, dict):
            logging.warning(
                "Note backgrounds file must contain a JSON object."
            )
            return
        for key, value in data.items():
            if not isinstance(key, str) or value not in _BACKGROUNDS:
                continue
            try:
                day = date.fromisoformat(key)
            except ValueError:
                logging.warning("Ignoring unknown note background day %r.", key)
                continue
            self._backgrounds[day] = value

    def _write_note(self, day: date, text: str) -> bool:
        path = self._note_path(day)
        if not self._write_text(path, text):
            return False
        return True

    def _save_backgrounds(self) -> None:
        payload = {
            day.isoformat(): background
            for day, background in sorted(self._backgrounds.items())
        }
        self._write_text(
            self._backgrounds_path(),
            json.dumps(payload, indent=2),
            error_message="Note settings could not be saved.",
        )

    def _write_text(
        self,
        path: Path,
        text: str,
        error_message: str = "The note could not be saved.",
    ) -> bool:
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_suffix(path.suffix + ".tmp")
            temporary.write_text(text, encoding="utf-8")
            temporary.replace(path)
        except OSError as error:
            logging.error("%s %s", error_message, error)
            self.persistence_error.emit(error_message)
            return False
        return True
