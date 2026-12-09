from PySide6.QtWidgets import (
    QButtonGroup,
    QLabel,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from src.services.ThemeService import ThemeService


# Provides accessible controls for choosing the sidebar accent theme.
class SettingsPage(QWidget):
    def __init__(
        self,
        theme_service: ThemeService,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("settingsPage")
        self._theme_service = theme_service
        self._theme_buttons: dict[str, QRadioButton] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 24)
        layout.setSpacing(12)

        heading = QLabel("Color theme", self)
        heading.setObjectName("settingsSectionTitle")
        layout.addWidget(heading)

        description = QLabel(
            "Choose a neon accent color for the sidebar.",
            self,
        )
        description.setObjectName("settingsDescription")
        description.setWordWrap(True)
        layout.addWidget(description)

        self._theme_group = QButtonGroup(self)
        self._theme_group.setExclusive(True)
        for theme_key, label in theme_service.available_themes:
            button = QRadioButton(label, self)
            button.setObjectName(f"theme{theme_key.title()}Button")
            button.setAccessibleName(f"{label} theme")
            button.setToolTip(f"Use the {label.lower()} accent theme")
            button.setChecked(theme_key == theme_service.theme_key)
            button.toggled.connect(
                lambda checked, key=theme_key: self._select_theme(
                    key, checked
                )
            )
            self._theme_group.addButton(button)
            self._theme_buttons[theme_key] = button
            layout.addWidget(button)

        self._settings_error = QLabel(self)
        self._settings_error.setObjectName("settingsError")
        self._settings_error.setWordWrap(True)
        self._settings_error.hide()
        layout.addWidget(self._settings_error)
        layout.addStretch(1)

        theme_service.theme_changed.connect(self._set_selected_theme)
        theme_service.persistence_error.connect(self._show_settings_error)

    def _select_theme(self, theme_key: str, checked: bool) -> None:
        if checked:
            self._theme_service.set_theme(theme_key)

    def _set_selected_theme(self, theme_key: str) -> None:
        button = self._theme_buttons.get(theme_key)
        if button is not None:
            button.setChecked(True)

    def _show_settings_error(self, message: str) -> None:
        self._settings_error.setText(message)
        self._settings_error.show()
