import json
import logging
from datetime import date, timedelta
from pathlib import Path

from PySide6.QtCore import QObject, Signal

_DEFAULT_TITLE = "Daily streak"


# Loads and saves streak marks and title in a JSON file at the given path.
class StreakService(QObject):
    changed = Signal()
    persistence_error = Signal(str)

    def __init__(
        self,
        save_path: str | Path,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._save_path = Path(save_path)
        self._title = _DEFAULT_TITLE
        self._marked_days: set[date] = set()
        self._load()

    @property
    def save_path(self) -> Path:
        return self._save_path

    @property
    def title(self) -> str:
        return self._title

    @property
    def marked_days(self) -> frozenset[date]:
        return frozenset(self._marked_days)

    def is_marked(self, day: date) -> bool:
        return day in self._marked_days

    def set_title(self, title: str) -> None:
        new_title = title.strip() or _DEFAULT_TITLE
        if new_title == self._title:
            return
        self._title = new_title
        self._save()
        self.changed.emit()

    def mark_today(self, today: date | None = None) -> bool:
        day = today or date.today()
        if day in self._marked_days:
            return False
        self._marked_days.add(day)
        self._save()
        self.changed.emit()
        return True

    def toggle_day(self, day: date, today: date | None = None) -> bool:
        reference = today or date.today()
        if day > reference:
            return day in self._marked_days
        if day in self._marked_days:
            self._marked_days.remove(day)
            marked = False
        else:
            self._marked_days.add(day)
            marked = True
        self._save()
        self.changed.emit()
        return marked

    def current_streak(self, today: date | None = None) -> int:
        reference = today or date.today()
        if reference not in self._marked_days:
            reference -= timedelta(days=1)
        count = 0
        while reference in self._marked_days:
            count += 1
            reference -= timedelta(days=1)
        return count

    def longest_streak(self) -> int:
        best = 0
        run = 0
        previous: date | None = None
        for day in sorted(self._marked_days):
            if previous is not None and day == previous + timedelta(days=1):
                run += 1
            else:
                run = 1
            best = max(best, run)
            previous = day
        return best

    def _load(self) -> None:
        try:
            raw = self._save_path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return
        except OSError as error:
            logging.error("Streak data could not be read: %s", error)
            return
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as error:
            logging.warning("Streak file is not valid JSON: %s", error)
            return
        if not isinstance(data, dict):
            logging.warning("Streak file must contain a JSON object.")
            return

        title = data.get("title")
        if isinstance(title, str) and title.strip():
            self._title = title.strip()

        days = data.get("marked_days")
        if isinstance(days, list):
            for value in days:
                if not isinstance(value, str):
                    continue
                try:
                    self._marked_days.add(date.fromisoformat(value))
                except ValueError:
                    logging.warning(
                        "Ignoring unknown streak day %r.", value
                    )

    def _save(self) -> None:
        payload = {
            "title": self._title,
            "marked_days": sorted(
                day.isoformat() for day in self._marked_days
            ),
        }
        try:
            self._save_path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self._save_path.with_suffix(
                self._save_path.suffix + ".tmp"
            )
            temporary.write_text(
                json.dumps(payload, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
            temporary.replace(self._save_path)
        except OSError as error:
            message = "Streak data could not be saved."
            logging.error("%s %s", message, error)
            self.persistence_error.emit(message)
