from PySide6.QtWidgets import QWidget

from src.pages.page_placeholder import PagePlaceholder


# Provides the Gaming dashboard surface.
class GamingPage(PagePlaceholder):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(
            "gamingPage",
            "Your gaming dashboard will appear here.",
            parent,
        )
