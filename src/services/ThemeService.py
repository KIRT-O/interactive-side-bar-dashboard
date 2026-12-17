import logging
from pathlib import Path

from PySide6.QtCore import QObject, QPoint, QSettings, Signal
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
    "cyberpunk": {
        "label": "Cyberpunk",
        "accent": "#FF9A4A",
        "selected": "#4E321C",
        "hover": "#3A2919",
    },
    "red": {
        "label": "Neon Crimson",
        "accent": "#FF4A5E",
        "selected": "#4A1C24",
        "hover": "#37161C",
    },
    "deep_blue": {
        "label": "Deep Blue",
        "accent": "#5D9CFF",
        "selected": "#1B3157",
        "hover": "#172945",
    },
    "deep_purple": {
        "label": "Deep Purple",
        "accent": "#B794FF",
        "selected": "#392A57",
        "hover": "#2B2142",
    },
    "deep_green": {
        "label": "Deep Green",
        "accent": "#55E6A5",
        "selected": "#193E34",
        "hover": "#153128",
    },
    "mono": {
        "label": "Monochrome",
        "accent": "#FFFFFF",
        "selected": "#2E2E2E",
        "hover": "#242424",
    },
}

# Themes that turn off the colored cursor glow for a plain look.
_NO_SPOTLIGHT_THEMES = frozenset({"mono"})

_SURFACE_STYLES = {
    "classic": {
        "surface_background": "rgba(12, 15, 29, 184)",
        "card_background": "rgba(18, 23, 39, 200)",
        "panel_background": "rgba(12, 15, 29, 248)",
        "surface_border": "none",
        "surface_border_color": "rgba(@ACCENT_RGB@, 70)",
        "card_border_color": "rgba(@ACCENT_RGB@, 38)",
        "panel_border_color": "rgba(@ACCENT_RGB@, 90)",
    },
    # Clear glass look: true see-through neutral veils with white borders.
    # No color wash and no blur, so the desktop behind shows through.
    "clear": {
        "surface_background": "rgba(8, 11, 20, 148)",
        "card_background": "rgba(16, 22, 36, 166)",
        "panel_background": "rgba(12, 16, 28, 200)",
        "surface_border": "1px solid rgba(255, 255, 255, 100)",
        "surface_border_color": "rgba(255, 255, 255, 110)",
        "card_border_color": "rgba(255, 255, 255, 56)",
        "panel_border_color": "rgba(255, 255, 255, 92)",
    },
    "glassmorphism": {
        "surface_background": (
            "qlineargradient(x1:0, y1:0, x2:1, y2:1, "
            "stop:0 rgba(22, 30, 47, 242), "
            "stop:0.28 rgba(16, 23, 39, 236), "
            "stop:1 rgba(10, 15, 28, 228))"
        ),
        "card_background": (
            "qlineargradient(x1:0, y1:0, x2:1, y2:1, "
            "stop:0 rgba(26, 36, 55, 242), "
            "stop:1 rgba(14, 21, 36, 234))"
        ),
        "panel_background": (
            "qlineargradient(x1:0, y1:0, x2:1, y2:1, "
            "stop:0 rgba(29, 41, 64, 246), "
            "stop:1 rgba(13, 20, 35, 240))"
        ),
        "surface_border": "1px solid rgba(230, 241, 255, 72)",
        "surface_border_color": "rgba(230, 241, 255, 80)",
        "card_border_color": "rgba(230, 241, 255, 48)",
        "panel_border_color": "rgba(230, 241, 255, 78)",
    },
}

_PALETTE = {
    "text_primary": "#E8EEF5",
    "text_secondary": "#E0E8F1",
    "text_heading": "#EEF3F8",
    "text_active": "#F1F6FC",
    "text_error": "#FF91D8",
    "icon": "#D3DEEA",
}


# Stores the selected accent and surface style for the shared application UI.
class ThemeService(QObject):
    theme_changed = Signal(str)
    surface_style_changed = Signal(str)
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
        # The stylesheet is split by area under style/. Files are merged in
        # alphabetical order, so a later file can override an earlier one.
        style_dir = Path(__file__).resolve().parents[1] / "style"
        self._stylesheet_template = "\n\n".join(
            path.read_text(encoding="utf-8")
            for path in sorted(style_dir.glob("*.qss"))
        )
        self._theme_key = self._load_theme_key()
        self._surface_style = self._load_surface_style()
        self._change_origin: QPoint | None = None

    @property
    def theme_key(self) -> str:
        return self._theme_key

    @property
    def change_origin(self) -> QPoint | None:
        """Global point of the control that last changed the theme."""
        return self._change_origin

    @property
    def surface_style(self) -> str:
        return self._surface_style

    @property
    def accent_color(self) -> QColor:
        return QColor(_THEMES[self._theme_key]["accent"])

    @property
    def icon_color(self) -> QColor:
        return QColor(_PALETTE["icon"])

    @property
    def spotlight_enabled(self) -> bool:
        return self._theme_key not in _NO_SPOTLIGHT_THEMES

    @property
    def active_icon_color(self) -> QColor:
        return self.accent_color

    @property
    def available_themes(self) -> tuple[tuple[str, str], ...]:
        return tuple(
            (key, values["label"]) for key, values in _THEMES.items()
        )

    @property
    def available_surface_styles(self) -> tuple[tuple[str, str], ...]:
        return (
            ("classic", "Classic"),
            ("glassmorphism", "Glassmorphism"),
            ("clear", "Clear Glass"),
        )

    def set_theme(
        self,
        theme_key: str,
        origin: QPoint | None = None,
    ) -> None:
        if theme_key not in _THEMES:
            raise ValueError(f"Unknown sidebar theme: {theme_key}")
        if theme_key == self._theme_key:
            return

        self._theme_key = theme_key
        self._change_origin = origin
        self._save_value("appearance/theme", theme_key)
        self.theme_changed.emit(theme_key)

    def set_surface_style(
        self,
        surface_style: str,
        origin: QPoint | None = None,
    ) -> None:
        if surface_style not in _SURFACE_STYLES:
            raise ValueError(f"Unknown surface style: {surface_style}")
        if surface_style == self._surface_style:
            return

        self._surface_style = surface_style
        self._change_origin = origin
        self._save_value("appearance/surface_style", surface_style)
        self.surface_style_changed.emit(surface_style)
        self.theme_changed.emit(self._theme_key)

    def stylesheet(self) -> str:
        theme = _THEMES[self._theme_key]
        accent = QColor(theme["accent"])
        surface = _SURFACE_STYLES[self._surface_style]
        replacements = {
            "@SURFACE_BACKGROUND@": surface["surface_background"],
            "@CARD_BACKGROUND@": surface["card_background"],
            "@PANEL_BACKGROUND@": surface["panel_background"],
            "@SURFACE_BORDER@": surface["surface_border"],
            "@SURFACE_BORDER_COLOR@": surface["surface_border_color"],
            "@CARD_BORDER_COLOR@": surface["card_border_color"],
            "@PANEL_BORDER_COLOR@": surface["panel_border_color"],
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
            theme_name = "".join(
                part.title() for part in theme_key.split("_")
            )
            object_name = f"theme{theme_name}Button"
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

    def _load_surface_style(self) -> str:
        surface_style = self._settings.value(
            "appearance/surface_style",
            "classic",
            type=str,
        )
        if surface_style in ("hyperglass", "acrylic"):
            # The old live-capture style is now the clear glass style.
            return "clear"
        if surface_style not in _SURFACE_STYLES:
            logging.warning(
                "Unknown saved surface style %r; using Classic.",
                surface_style,
            )
            return "classic"
        return surface_style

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
