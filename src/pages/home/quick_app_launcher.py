from PySide6.QtCore import QProcess, QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QLabel,
    QScrollArea,
    QStyle,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from src.components.FloatingToolWindow import FloatingToolWindow
from src.components.HomeToolTile import HomeToolTile
from src.pages.home.quick_app_launcher_apps import (
    QUICK_APPS,
    QuickAppEntry,
)
from src.services.ThemeService import ThemeService
from src.services.motion import hover_animations_enabled


# Shows configured app shortcuts in the shared translucent window shell.
class QuickAppLauncherWindow(FloatingToolWindow):
    _APP_COLUMNS = 4
    _APP_BUTTON_SIZE = 84
    _MINIMUM_SIZE = (640, 360)

    def __init__(
        self,
        theme_service: ThemeService,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(
            theme_service,
            "QUICK ACCESS",
            "Quick App Launcher",
            "0 APPS",
            parent,
        )
        self.setObjectName("quickAppLauncherWindow")
        self.status_label.setObjectName("quickAppLauncherStatus")
        self._hover_effects_enabled = hover_animations_enabled()
        self._app_buttons: list[QToolButton] = []

        surface = QFrame(self.content_widget)
        surface.setObjectName("quickAppLauncherSurface")
        surface_layout = QVBoxLayout(surface)
        surface_layout.setContentsMargins(24, 22, 24, 24)
        surface_layout.setSpacing(12)

        self._configuration_notice = QLabel(surface)
        self._configuration_notice.setObjectName(
            "quickAppLauncherNotice"
        )
        self._configuration_notice.setWordWrap(True)
        self._configuration_notice.hide()
        surface_layout.addWidget(self._configuration_notice)

        self._scroll_area = QScrollArea(surface)
        self._scroll_area.setObjectName("quickAppLauncherScroll")
        self._scroll_area.setWidgetResizable(True)
        self._scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll_area.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self._apps_container = QWidget(self._scroll_area)
        self._apps_container.setObjectName("quickAppLauncherGrid")
        self._apps_layout = QGridLayout(self._apps_container)
        self._apps_layout.setContentsMargins(8, 8, 8, 8)
        self._apps_layout.setHorizontalSpacing(12)
        self._apps_layout.setVerticalSpacing(12)
        self._apps_layout.setAlignment(
            Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft
        )
        self._scroll_area.setWidget(self._apps_container)
        surface_layout.addWidget(self._scroll_area, 1)

        self._feedback_label = QLabel(surface)
        self._feedback_label.setObjectName("quickAppLauncherFeedback")
        self._feedback_label.setWordWrap(True)
        self._feedback_label.hide()
        surface_layout.addWidget(self._feedback_label)
        self.content_layout.addWidget(surface, 1)

        self._build_app_grid()

    def _build_app_grid(self) -> None:
        if not QUICK_APPS:
            empty_state = QLabel(
                "No apps added yet.\n"
                "Add entries to quick_app_launcher_apps.py, then restart.",
                self._apps_container,
            )
            empty_state.setObjectName("quickAppLauncherEmptyState")
            empty_state.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._apps_layout.addWidget(empty_state, 0, 0)
            return

        configuration_issues = 0
        for index, app in enumerate(QUICK_APPS):
            button, has_configuration_issue = self._create_app_button(
                app,
                index,
            )
            self._app_buttons.append(button)
            self._apps_layout.addWidget(
                button,
                index // self._APP_COLUMNS,
                index % self._APP_COLUMNS,
                Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft,
            )
            if has_configuration_issue:
                configuration_issues += 1

        app_count = len(self._app_buttons)
        self.status_label.setText(
            f"{app_count} APP{'S' if app_count != 1 else ''}"
        )
        if configuration_issues:
            self._configuration_notice.setText(
                f"{configuration_issues} app entr"
                f"{'ies need' if configuration_issues != 1 else 'y needs'} "
                "setup. Hover over affected buttons for details, then update "
                "quick_app_launcher_apps.py."
            )
            self._configuration_notice.show()

    def _create_app_button(
        self,
        app: QuickAppEntry,
        index: int,
    ) -> tuple[QToolButton, bool]:
        executable = app.executable_path.expanduser()
        icon_path = app.icon_path.expanduser()
        executable_available = (
            executable.is_file()
            and executable.suffix.casefold() == ".exe"
        )
        icon = QIcon(str(icon_path))
        icon_available = icon_path.is_file() and not icon.isNull()
        if not icon_available:
            icon = self.style().standardIcon(
                QStyle.StandardPixmap.SP_DesktopIcon
            )

        button = QToolButton(self._apps_container)
        button.setObjectName(f"quickAppButton{index}")
        button.setProperty("quickAppButton", True)
        button.setAccessibleName(f"Launch {app.name}")
        button.setToolButtonStyle(
            Qt.ToolButtonStyle.ToolButtonTextUnderIcon
        )
        button.setText(app.name)
        button.setIcon(icon)
        button.setIconSize(QSize(32, 32))
        button.setFixedSize(
            self._APP_BUTTON_SIZE,
            self._APP_BUTTON_SIZE,
        )
        button.setProperty(
            "hoverEffectsEnabled",
            self._hover_effects_enabled,
        )
        button.setEnabled(executable_available)

        issues = []
        if not executable_available:
            issues.append(
                "Executable not found or not an .exe. Update "
                f"executable_path in quick_app_launcher_apps.py: "
                f"{executable}"
            )
        if not icon_available:
            issues.append(
                "Icon not found; showing a generic icon. Update icon_path "
                f"in quick_app_launcher_apps.py: {icon_path}"
            )
        button.setToolTip(
            "\n".join(issues) if issues else f"Launch {app.name}"
        )
        if issues:
            button.setAccessibleDescription("; ".join(issues))
        button.clicked.connect(
            lambda _checked=False, selected=app: self._launch_app(selected)
        )
        return button, bool(issues)

    def _launch_app(self, app: QuickAppEntry) -> None:
        executable = app.executable_path.expanduser()
        if (
            not executable.is_file()
            or executable.suffix.casefold() != ".exe"
        ):
            self._show_launch_feedback(
                f"Could not open {app.name}: the .exe file is unavailable. "
                "Update executable_path in quick_app_launcher_apps.py.",
                failed=True,
            )
            return

        absolute_executable = executable.resolve()
        try:
            started, _process_id = QProcess.startDetached(
                str(absolute_executable),
                [],
                str(absolute_executable.parent),
            )
        except (OSError, RuntimeError) as error:
            self._show_launch_feedback(
                f"Could not open {app.name}: {error}",
                failed=True,
            )
            return

        if not started:
            self._show_launch_feedback(
                f"Could not start {app.name}. Check its executable_path "
                "in quick_app_launcher_apps.py.",
                failed=True,
            )
            return

        self.status_label.setText("OPENED")
        self._show_launch_feedback(f"Started {app.name}.")

    def _show_launch_feedback(
        self,
        message: str,
        failed: bool = False,
    ) -> None:
        self._feedback_label.setText(message)
        self._feedback_label.setProperty("failed", failed)
        self._feedback_label.style().unpolish(self._feedback_label)
        self._feedback_label.style().polish(self._feedback_label)
        if failed:
            self.status_label.setText("ERROR")
        self._feedback_label.show()


# Opens and owns the Home tile's Quick App Launcher window.
class QuickAppLauncherTile(HomeToolTile):
    def __init__(
        self,
        theme_service: ThemeService,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(
            theme_service,
            object_name="quickAppLauncherTile",
            title="Quick App Launcher",
            description="Open your configured apps.",
            action_label="LAUNCH APPS",
            glyph="launcher",
            accessible_name="Open Quick App Launcher",
            tooltip="Open your configured applications",
            parent=parent,
        )
        self.setProperty(
            "hoverEffectsEnabled",
            hover_animations_enabled(),
        )
        self._launcher_window: QuickAppLauncherWindow | None = None
        self.clicked.connect(self._open_launcher)

    def _open_launcher(self) -> None:
        if self._launcher_window is None:
            window = QuickAppLauncherWindow(
                self._theme_service,
                self,
            )
            window.destroyed.connect(self._launcher_window_destroyed)
            self._launcher_window = window

        self._launcher_window.show_floating(
            animate=not self.keyboard_activation
        )

    def _launcher_window_destroyed(self, _object: object = None) -> None:
        self._launcher_window = None