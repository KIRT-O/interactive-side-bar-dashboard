from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget


# Shares the common layout used by pages that are not implemented yet.
class PagePlaceholder(QFrame):
    def __init__(
        self,
        object_name: str,
        description: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName(object_name)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 24)
        layout.setSpacing(12)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        placeholder = QLabel(description, self)
        placeholder.setObjectName("pagePlaceholder")
        placeholder.setWordWrap(True)
        layout.addWidget(placeholder)
