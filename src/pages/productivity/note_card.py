from datetime import date

from PySide6.QtCore import QEvent, QObject, QPoint, QTimer, Qt, Signal
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QSizePolicy,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from src.services.NoteService import NoteService

_SAVE_DELAY_MS = 450

_BACKGROUND_OPTIONS = (
    ("Theme", "theme"),
    ("Black", "black"),
    ("White", "white"),
)

_PLACEHOLDER_COLORS = {
    "theme": QColor(224, 232, 241, 140),
    "black": QColor(237, 237, 237, 120),
    "white": QColor(60, 60, 60, 140),
}


# Shows and edits the Markdown note for one day as a standalone card.
class NoteCard(QFrame):
    close_requested = Signal(object)

    def __init__(
        self,
        day: date,
        note_service: NoteService,
        parent: QWidget | None = None,
        floating: bool = False,
    ) -> None:
        super().__init__(parent)
        self._day = day
        self._service = note_service
        self._floating = floating
        self._preview = False
        self._dirty = False
        self._markdown = ""
        self.setObjectName("noteCard")
        if floating:
            self.setProperty("floating", True)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding
            if floating
            else QSizePolicy.Policy.Maximum,
        )
        self.setMinimumWidth(240)
        self.setAccessibleName(
            f"Note for {day.strftime('%B')} {day.day}, {day.year}"
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 16)
        layout.setSpacing(10)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(6)
        self._day_label = QLabel(self._day_text(), self)
        self._day_label.setObjectName("noteDayLabel")
        self._day_label.setToolTip(
            f"Note for {day.strftime('%A')}, "
            f"{day.strftime('%B')} {day.day}, {day.year}"
        )
        header.addWidget(self._day_label, 1)
        header.addStretch(1)

        self._preview_button = QPushButton("Preview", self)
        self._preview_button.setObjectName("notePreviewButton")
        self._preview_button.setAccessibleName("Preview note")
        self._preview_button.setToolTip("Show the note as Markdown")
        self._preview_button.clicked.connect(self._toggle_preview)
        header.addWidget(self._preview_button)

        self._close_button = QPushButton("×", self)
        self._close_button.setObjectName("noteCloseButton")
        self._close_button.setAccessibleName(
            f"Hide note for {day.strftime('%B')} {day.day}"
        )
        self._close_button.setToolTip(
            "Hide this note. The note stays saved."
        )
        self._close_button.clicked.connect(self._request_close)
        header.addWidget(self._close_button)
        layout.addLayout(header)
        if floating:
            self._day_label.hide()
            self._close_button.hide()

        toolbar = QHBoxLayout()
        toolbar.setContentsMargins(0, 0, 0, 0)
        toolbar.setSpacing(6)
        background_label = QLabel("Background", self)
        background_label.setObjectName("noteFieldLabel")
        toolbar.addWidget(background_label)
        self._background_mode = self._service.background(day)
        self._background_button = QPushButton(self)
        self._background_button.setObjectName("noteBackgroundButton")
        self._background_button.setToolTip(
            "Choose the note background: the sidebar theme, black, or white"
        )
        self._background_button.clicked.connect(
            self._show_background_menu
        )
        toolbar.addWidget(self._background_button)
        toolbar.addStretch(1)
        layout.addLayout(toolbar)

        self._editor = QTextEdit(self)
        self._editor.setObjectName("noteEditor")
        self._editor.setAccessibleName(f"Note text for {day.isoformat()}")
        self._editor.setAcceptRichText(False)
        self._editor.setTabChangesFocus(True)
        self._editor.setMinimumHeight(120)
        if not floating:
            self._editor.setMaximumHeight(170)
        else:
            self._editor.setSizePolicy(
                QSizePolicy.Policy.Expanding,
                QSizePolicy.Policy.Expanding,
            )
        self._editor.setPlaceholderText(
            "Write your note in Markdown.\n"
            "# Heading\n"
            "**bold**  *italic*\n"
            "- list item"
        )
        self._editor.installEventFilter(self)
        layout.addWidget(self._editor, 1)

        text = self._service.note_text(day)
        self._markdown = text
        self._editor.setPlainText(text)
        self._editor.textChanged.connect(self._queue_save)
        self._service.note_written.connect(self._sync_text)
        self._update_background_button()
        self._apply_background(self._background_mode)

        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(_SAVE_DELAY_MS)
        self._save_timer.timeout.connect(self.flush)

    @property
    def day(self) -> date:
        return self._day

    def focus_editor(self) -> None:
        if self._preview:
            self._toggle_preview()
        self._editor.setFocus()

    def flush(self) -> None:
        self._save_timer.stop()
        if not self._dirty:
            return
        text = (
            self._markdown
            if self._preview
            else self._editor.toPlainText()
        )
        saved = self._service.save_note(self._day, text)
        self._dirty = not saved

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if (
            watched is self._editor
            and event.type() == QEvent.Type.FocusOut
        ):
            self.flush()
        return super().eventFilter(watched, event)

    def _sync_text(self, day: date) -> None:
        if day != self._day or not self._service.has_note(day):
            return
        text = self._service.note_text(day)
        current = (
            self._markdown
            if self._preview
            else self._editor.toPlainText()
        )
        if current == text or self._dirty or self._editor.hasFocus():
            return
        self._save_timer.stop()
        self._markdown = text
        self._editor.blockSignals(True)
        if self._preview:
            self._editor.setMarkdown(text)
        else:
            self._editor.setPlainText(text)
        self._editor.blockSignals(False)

    def _day_text(self) -> str:
        if self._day == date.today():
            return f"Today · {self._day.strftime('%b')} {self._day.day}"
        return (
            f"{self._day.strftime('%b')} "
            f"{self._day.day}, {self._day.year}"
        )

    def _queue_save(self) -> None:
        if self._preview:
            return
        self._dirty = True
        self._save_timer.start()

    def _toggle_preview(self) -> None:
        if self._preview:
            self._preview = False
            self._editor.blockSignals(True)
            self._editor.setReadOnly(False)
            self._editor.setPlainText(self._markdown)
            self._editor.blockSignals(False)
            self._preview_button.setText("Preview")
            self._preview_button.setAccessibleName("Preview note")
            self._preview_button.setToolTip(
                "Show the note as Markdown"
            )
            self._editor.setFocus()
            return

        self.flush()
        self._markdown = self._editor.toPlainText()
        self._preview = True
        self._editor.setReadOnly(True)
        self._editor.setMarkdown(self._markdown)
        self._preview_button.setText("Edit")
        self._preview_button.setAccessibleName("Edit note")
        self._preview_button.setToolTip("Edit the Markdown text")

    def _update_background_button(self) -> None:
        label = next(
            option_label
            for option_label, mode in _BACKGROUND_OPTIONS
            if mode == self._background_mode
        )
        self._background_button.setText(f"{label} ▾")
        self._background_button.setAccessibleName(
            f"Note background: {label}"
        )

    def _show_background_menu(self) -> None:
        menu = QMenu(self)
        menu.setObjectName("noteBackgroundMenu")
        menu.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        menu.aboutToHide.connect(menu.deleteLater)
        for label, mode in _BACKGROUND_OPTIONS:
            action_text = (
                f"✓ {label}" if mode == self._background_mode else label
            )
            action = menu.addAction(action_text)
            action.setToolTip(f"Use the {label.lower()} background")
            action.triggered.connect(
                lambda _checked=False, selected=mode: self._set_background(
                    selected
                )
            )
        menu.popup(
            self._background_button.mapToGlobal(
                QPoint(0, self._background_button.height() + 4)
            )
        )

    def _set_background(self, mode: str) -> None:
        if mode == self._background_mode:
            return
        self._background_mode = mode
        self._service.set_background(self._day, mode)
        self._update_background_button()
        self._apply_background(mode)

    def _apply_background(self, mode: str) -> None:
        self.setProperty("noteBackground", mode)
        placeholder = _PLACEHOLDER_COLORS.get(
            mode, _PLACEHOLDER_COLORS["theme"]
        )
        palette = self._editor.palette()
        palette.setColor(QPalette.ColorRole.PlaceholderText, placeholder)
        self._editor.setPalette(palette)
        style = self.style()
        for widget in [self, *self.findChildren(QWidget)]:
            style.unpolish(widget)
            style.polish(widget)
        self.update()

    def _request_close(self) -> None:
        self.flush()
        self.close_requested.emit(self._day)
