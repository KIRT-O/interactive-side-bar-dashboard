import logging
from pathlib import Path

from PySide6.QtCore import QObject, QSettings, Signal
from PySide6.QtGui import QColor

_THEMES = {
    "blue": {
        "label": "Cyber Cyan",
        "accent": "#57F7FF",
        "selected": "#16434E",
        "hover": "#13333D",
    },
    "green": {
        "label": "Neon Lime",
        "accent": "#C6FF00",
        "selected": "#3A4B12",
        "hover": "#2B3A10",
    },
    "purple": {
        "label": "Neon Magenta",
        "accent": "#FF4FD8",
        "selected": "#4A1E45",
        "hover": "#371A33",
    },
}

_PALETTE = {
    "surface_rgb": "12, 15, 29",
    "surface_alpha": "184",
    "text_primary": "#E8EEF5",
    "text_secondary": "#E0E8F1",
    "text_heading": "#EEF3F8",
    "text_active": "#F1F6FC",
    "text_error": "#FF91D8",
    "icon": "#D3DEEA",
}


# Stores the selected neon accent and renders the shared sidebar stylesheet.
class ThemeService(QObject):
    theme_changed = Signal(str)
    persistence_error = Signal(str)

    def __init__(
        self,
        settings: QSettings | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._settings = (
            settings
            if settings is not None
            else QSettings("InteractiveSideBar", "InteractiveSideBar")
        )
        self._stylesheet_template = (
            Path(__file__).resolve().parents[1]
            / "style"
            / "sidebar.qss"
        ).read_text(encoding="utf-8")
        self._theme_key = self._load_theme_key()

    @property
    def theme_key(self) -> str:
        return self._theme_key

    @property
    def accent_color(self) -> QColor:
        return QColor(_THEMES[self._theme_key]["accent"])

    @property
    def icon_color(self) -> QColor:
        return QColor(_PALETTE["icon"])

    @property
    def active_icon_color(self) -> QColor:
        return self.accent_color

    @property
    def available_themes(self) -> tuple[tuple[str, str], ...]:
        return tuple(
            (key, values["label"]) for key, values in _THEMES.items()
        )

    def set_theme(self, theme_key: str) -> None:
        if theme_key not in _THEMES:
            raise ValueError(f"Unknown sidebar theme: {theme_key}")
        if theme_key == self._theme_key:
            return

        self._theme_key = theme_key
        self._save_value("appearance/theme", theme_key)
        self.theme_changed.emit(theme_key)

    def stylesheet(self) -> str:
        theme = _THEMES[self._theme_key]
        accent = QColor(theme["accent"])
        replacements = {
            "@SURFACE_RGB@": _PALETTE["surface_rgb"],
            "@SURFACE_ALPHA@": _PALETTE["surface_alpha"],
            "@TEXT_PRIMARY@": _PALETTE["text_primary"],
            "@TEXT_SECONDARY@": _PALETTE["text_secondary"],
            "@TEXT_HEADING@": _PALETTE["text_heading"],
            "@TEXT_ACTIVE@": _PALETTE["text_active"],
            "@TEXT_ERROR@": _PALETTE["text_error"],
            "@ICON_COLOR@": _PALETTE["icon"],
            "@ACCENT@": theme["accent"],
            "@ACCENT_RGB@": (
                f"{accent.red()}, {accent.green()}, {accent.blue()}"
            ),
            "@ACCENT_SURFACE@": theme["selected"],
            "@ACCENT_HOVER@": theme["hover"],
        }
        stylesheet = self._stylesheet_template
        for token, value in replacements.items():
            stylesheet = stylesheet.replace(token, value)
        theme_indicators = []
        for theme_key, values in _THEMES.items():
            object_name = f"theme{theme_key.title()}Button"
            accent_color = values["accent"]
            theme_indicators.append(
                f"QRadioButton#{object_name}::indicator {{\n"
                f"    border: 2px solid {accent_color};\n"
                "}\n"
                f"QRadioButton#{object_name}::indicator:checked {{\n"
                f"    background-color: {accent_color};\n"
                "}"
            )
        return stylesheet.replace(
            "@THEME_INDICATORS@", "\n\n".join(theme_indicators)
        )

    def _load_theme_key(self) -> str:
        theme_key = self._settings.value(
            "appearance/theme", "blue", type=str
        )
        if theme_key not in _THEMES:
            logging.warning(
                "Unknown saved sidebar theme %r; using Cyber Cyan.",
                theme_key,
            )
            return "blue"
        return theme_key

    def _save_value(self, key: str, value: str) -> None:
        self._settings.setValue(key, value)
        self._settings.sync()
        status = self._settings.status()
        if status != QSettings.Status.NoError:
            message = "Appearance settings could not be saved."
            logging.error(
                "%s QSettings status: %s", message, status
            )
            self.persistence_error.emit(message)
