from pathlib import Path

from PySide6.QtCore import QStandardPaths, Qt
from PySide6.QtWidgets import QFrame, QGridLayout, QWidget

from src.pages.productivity.streak_card import StreakCard
from src.services.StreakService import StreakService

_STREAK_FILE_NAME = "streak.json"


def _default_streak_path() -> Path:
    data_dir = QStandardPaths.writableLocation(
        QStandardPaths.StandardLocation.AppDataLocation
    )
    base = Path(data_dir) if data_dir else Path.home() / ".interactive_sidebar"
    return base / "productivity" / _STREAK_FILE_NAME


# Composes the Productivity tools and owns the streak data service.
class ProductivityPage(QFrame):
    def __init__(
        self,
        streak_path: str | Path | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("productivityPage")
        self._streak_service = StreakService(
            Path(streak_path) if streak_path is not None else _default_streak_path(),
            parent=self,
        )

        layout = QGridLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setHorizontalSpacing(16)
        layout.setVerticalSpacing(16)
        layout.setAlignment(
            Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft
        )
        layout.setColumnStretch(1, 1)
        layout.setRowStretch(1, 1)

        self._streak_card = StreakCard(self._streak_service, self)
        layout.addWidget(self._streak_card, 0, 0)
