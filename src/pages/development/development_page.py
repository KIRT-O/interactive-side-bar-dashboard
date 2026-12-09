from PySide6.QtWidgets import QWidget

from src.pages.page_placeholder import PagePlaceholder


# Provides the Development tools surface.
class DevelopmentPage(PagePlaceholder):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(
            "developmentPage",
            "Your development tools will appear here.",
            parent,
        )
