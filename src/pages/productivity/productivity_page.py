from PySide6.QtWidgets import QWidget

from src.pages.page_placeholder import PagePlaceholder


# Provides the Productivity tools surface.
class ProductivityPage(PagePlaceholder):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(
            "productivityPage",
            "Your productivity tools will appear here.",
            parent,
        )
