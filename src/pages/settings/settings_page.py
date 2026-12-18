from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QGridLayout,
    QLabel,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from src.services.SidebarPlacementService import SidebarPlacementService
from src.services.ThemeService import ThemeService

# Provides accessible controls for choosing accent, surface, and position.
class SettingsPage(QWidget):
    def __init__(
        self,
        theme_service: ThemeService,
        placement_service: SidebarPlacementService,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("settingsPage")
        self._theme_service = theme_service
        self._placement_service = placement_service
        self._theme_buttons: dict[str, QRadioButton] = {}
        self._surface_style_buttons: dict[str, QRadioButton] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        scroll_area = QScrollArea(self)
        scroll_area.setObjectName("settingsScroll")
        scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        scroll_area.viewport().setObjectName("settingsViewport")
        scroll_area.viewport().setAutoFillBackground(False)
        content = QWidget(scroll_area)
        content.setObjectName("settingsContent")
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(24, 20, 24, 24)
        content_layout.setSpacing(12)

        heading = QLabel("Accent palette", content)
        heading.setObjectName("settingsSectionTitle")
        content_layout.addWidget(heading)

        description = QLabel(
            "Choose the accent color used for highlights and selected controls. "
            "Monochrome uses plain white accents and turns off the cursor glow.",
            content,
        )
        description.setObjectName("settingsDescription")
        description.setWordWrap(True)
        content_layout.addWidget(description)

        self._theme_group = QButtonGroup(self)
        self._theme_group.setExclusive(True)
        theme_grid = QGridLayout()
        theme_grid.setContentsMargins(0, 0, 0, 0)
        theme_grid.setHorizontalSpacing(12)
        theme_grid.setVerticalSpacing(4)
        for index, (theme_key, label) in enumerate(
            theme_service.available_themes
        ):
            theme_name = "".join(
                part.title() for part in theme_key.split("_")
            )
            button = QRadioButton(label, content)
            button.setObjectName(f"theme{theme_name}Button")
            button.setAccessibleName(f"{label} theme")
            button.setToolTip(f"Use the {label} accent palette")
            button.setChecked(theme_key == theme_service.theme_key)
            button.toggled.connect(
                lambda checked, key=theme_key: self._select_theme(
                    key, checked
                )
            )
            self._theme_group.addButton(button)
            self._theme_buttons[theme_key] = button
            theme_grid.addWidget(button, index // 2, index % 2)
        content_layout.addLayout(theme_grid)

        surface_heading = QLabel("Surface style", content)
        surface_heading.setObjectName("settingsSectionTitle")
        content_layout.addWidget(surface_heading)

        surface_description = QLabel(
            "Glassmorphism adds layered, translucent surfaces and soft "
            "highlights. Clear Glass makes the window see-through glass "
            "with borders in your theme color. It has no color wash; the "
            "theme color stays on the buttons, borders and highlights.",
            content,
        )
        surface_description.setObjectName("settingsDescription")
        surface_description.setWordWrap(True)
        content_layout.addWidget(surface_description)

        self._surface_style_group = QButtonGroup(self)
        self._surface_style_group.setExclusive(True)
        for surface_key, label in theme_service.available_surface_styles:
            button = QRadioButton(label, content)
            button.setObjectName(
                f"surface{surface_key.title()}Button"
            )
            button.setAccessibleName(f"{label} surface style")
            button.setToolTip(f"Use the {label} surface style")
            button.setChecked(
                surface_key == theme_service.surface_style
            )
            button.toggled.connect(
                lambda checked, key=surface_key: self._select_surface_style(
                    key,
                    checked,
                )
            )
            self._surface_style_group.addButton(button)
            self._surface_style_buttons[surface_key] = button
            content_layout.addWidget(button)

        separator = QFrame(content)
        separator.setObjectName("settingsSeparator")
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setFixedHeight(1)
        content_layout.addSpacing(8)
        content_layout.addWidget(separator)
        content_layout.addSpacing(4)

        position_heading = QLabel("Sidebar position", content)
        position_heading.setObjectName("settingsSectionTitle")
        content_layout.addWidget(position_heading)

        position_description = QLabel(
            "Flip the sidebar to the other screen edge. The layout "
            "mirrors and docks to that edge.",
            content,
        )
        position_description.setObjectName("settingsDescription")
        position_description.setWordWrap(True)
        content_layout.addWidget(position_description)

        self._flip_button = QPushButton(content)
        self._flip_button.setObjectName("flipSidebarButton")
        self._flip_button.clicked.connect(self._placement_service.toggle_edge)
        content_layout.addWidget(
            self._flip_button, alignment=Qt.AlignmentFlag.AlignLeft
        )
        self._update_flip_button(placement_service.edge)

        self._settings_error = QLabel(content)
        self._settings_error.setObjectName("settingsError")
        self._settings_error.setWordWrap(True)
        self._settings_error.hide()
        content_layout.addWidget(self._settings_error)
        content_layout.addStretch(1)
        scroll_area.setWidget(content)
        layout.addWidget(scroll_area)

        theme_service.theme_changed.connect(self._set_selected_theme)
        theme_service.surface_style_changed.connect(
            self._set_selected_surface_style
        )
        theme_service.persistence_error.connect(self._show_settings_error)
        placement_service.edge_changed.connect(self._update_flip_button)
        placement_service.persistence_error.connect(
            self._show_settings_error
        )

    def _select_theme(self, theme_key: str, checked: bool) -> None:
        if checked:
            self._theme_service.set_theme(
                theme_key,
                origin=self._button_centre(self._theme_buttons[theme_key]),
            )

    @staticmethod
    def _button_centre(button: QWidget) -> QPoint:
        return button.mapToGlobal(button.rect().center())

    def _set_selected_theme(self, theme_key: str) -> None:
        button = self._theme_buttons.get(theme_key)
        if button is not None:
            button.setChecked(True)

    def _select_surface_style(
        self,
        surface_style: str,
        checked: bool,
    ) -> None:
        if checked:
            self._theme_service.set_surface_style(
                surface_style,
                origin=self._button_centre(
                    self._surface_style_buttons[surface_style]
                ),
            )

    def _set_selected_surface_style(self, surface_style: str) -> None:
        button = self._surface_style_buttons.get(surface_style)
        if button is not None:
            button.setChecked(True)

    def _update_flip_button(self, edge: str) -> None:
        if edge == "right":
            target_label = "left"
        else:
            target_label = "right"
        self._flip_button.setText(f"Move to {target_label} edge")
        self._flip_button.setAccessibleName(
            f"Move sidebar to {target_label} edge"
        )
        self._flip_button.setToolTip(
            f"Flip and dock the sidebar to the {target_label} edge"
        )

    def _show_settings_error(self, message: str) -> None:
        self._settings_error.setText(message)
        self._settings_error.show()
