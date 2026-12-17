from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QGridLayout, QWidget

from src.pages.widgets.media_player import MediaPlayerTile
from src.pages.widgets.mini_media_player import MiniMediaPlayerTile
from src.services.ThemeService import ThemeService


# Composes the available widgets and their launch tiles.
class WidgetsPage(QFrame):
    def __init__(
        self,
        theme_service: ThemeService,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("widgetsPage")
        layout = QGridLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setHorizontalSpacing(16)
        layout.setVerticalSpacing(16)
        layout.setAlignment(
            Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft
        )
        layout.setColumnStretch(1, 1)
        self._media_player_tile = MediaPlayerTile(theme_service, self)
        layout.addWidget(self._media_player_tile, 0, 0)
        self._mini_media_player_tile = MiniMediaPlayerTile(
            theme_service,
            self,
        )
        layout.addWidget(self._mini_media_player_tile, 0, 1)

    def restore_open_windows(self) -> None:
        self._media_player_tile.restore_open_windows()
        self._mini_media_player_tile.restore_open_windows()
