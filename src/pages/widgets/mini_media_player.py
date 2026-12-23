import math

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QCloseEvent,
    QColor,
    QGuiApplication,
    QHideEvent,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
    QPixmap,
    QResizeEvent,
    QShowEvent,
)
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from src.components.AlwaysOnTopButton import (
    AlwaysOnTopButton,
    apply_always_on_top,
)
from src.components.CursorSpotlight import CursorSpotlightOverlay
from src.components.HomeToolTile import HomeToolTile
from src.components.ThemeReveal import reveal_theme_change
from src.components.WindowResizeHandles import WindowResizeHandles
from src.pages.widgets.media_player import (
    _MediaControlButton,
    _MediaPlayerDragRegion,
)
from src.services.AudioSpectrumService import (
    get_audio_spectrum_service,
)
from src.services.MediaSessionService import (
    MediaSessionService,
    MediaSessionSnapshot,
    get_media_session_service,
)
from src.services.ThemeService import ThemeService
from src.services.WindowSessionService import (
    available_window_geometry,
    get_window_session,
)
from src.services.motion import widget_animations_enabled


class _MiniArtwork(QWidget):
    def __init__(
        self,
        theme_service: ThemeService,
        parent: QWidget,
    ) -> None:
        super().__init__(parent)
        self._theme_service = theme_service
        self._pixmap = QPixmap()
        self._scaled_pixmap = QPixmap()
        self._artwork_data: bytes | None = None
        self._artwork_loaded = False
        self.setObjectName("miniMediaArtwork")
        self.setAccessibleName("Album artwork")
        self.setFixedSize(42, 42)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def set_artwork(self, artwork_data: bytes | None) -> None:
        if self._artwork_loaded and artwork_data == self._artwork_data:
            return
        self._artwork_loaded = True
        self._artwork_data = artwork_data
        self._pixmap = QPixmap()
        self._scaled_pixmap = QPixmap()
        if artwork_data:
            self._pixmap.loadFromData(artwork_data)
        self.setToolTip(
            "Current media artwork"
            if not self._pixmap.isNull()
            else "No artwork available"
        )
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect())
        radius = max(6.0, min(rect.width(), rect.height()) * 0.2)
        clip = QPainterPath()
        clip.addRoundedRect(rect, radius, radius)
        painter.setClipPath(clip)
        if not self._pixmap.isNull():
            if (
                self._scaled_pixmap.isNull()
                or self._scaled_pixmap.size() != self.size()
            ):
                self._scaled_pixmap = self._pixmap.scaled(
                    self.size(),
                    Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                    Qt.TransformationMode.SmoothTransformation,
                )
            scaled = self._scaled_pixmap
            x = (self.width() - scaled.width()) // 2
            y = (self.height() - scaled.height()) // 2
            painter.drawPixmap(x, y, scaled)
            return

        background = QColor(self._theme_service.accent_color)
        background.setAlpha(28)
        painter.fillRect(rect, background)
        scale = min(rect.width(), rect.height()) / 88.0
        painter.translate(rect.center())
        painter.scale(scale, scale)
        painter.translate(-44.0, -44.0)
        color = self._theme_service.accent_color
        painter.setPen(
            QPen(
                color,
                3.4,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin,
            )
        )
        painter.drawLine(QPointF(51, 24), QPointF(51, 57))
        painter.drawLine(QPointF(51, 24), QPointF(64, 21))
        painter.drawEllipse(QRectF(26, 53, 14, 10))
        painter.drawEllipse(QRectF(40, 49, 14, 10))


class _ElidedLabel(QLabel):
    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self._full_text = ""

    def setText(self, text: str) -> None:
        new_text = text or ""
        if new_text == self._full_text:
            return
        self._full_text = new_text
        self.setToolTip(self._full_text)
        self._apply_elision()

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._apply_elision()

    def _apply_elision(self) -> None:
        metrics = self.fontMetrics()
        elided = metrics.elidedText(
            self._full_text,
            Qt.TextElideMode.ElideRight,
            max(0, self.width()),
        )
        QLabel.setText(self, elided)


class _MiniEqualizer(QWidget):
    _BAR_PATTERN = (0.92, 0.86, 0.5, 0.95, 0.74, 0.36, 0.16)
    _BAR_GAP = 4.0
    _TIMER_MS = 120

    def __init__(
        self,
        theme_service: ThemeService,
        parent: QWidget,
    ) -> None:
        super().__init__(parent)
        self._theme_service = theme_service
        self._playing = False
        self._phase = 0.0
        self._real_audio = False
        self._levels = (0.0,) * len(self._BAR_PATTERN)
        self._consumer_id = f"mini_equalizer_{id(self)}"
        self.setObjectName("miniMediaEqualizer")
        self.setFixedWidth(54)
        self.setMinimumHeight(18)
        self.setSizePolicy(
            QSizePolicy.Policy.Fixed,
            QSizePolicy.Policy.Expanding,
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._timer = QTimer(self)
        self._timer.setInterval(self._TIMER_MS)
        self._timer.timeout.connect(self._advance)
        self._audio_service = get_audio_spectrum_service()
        self._audio_service.levels_changed.connect(self._on_levels)
        self._audio_service.capture_failed.connect(
            self._on_capture_failed
        )

    def set_playing(self, playing: bool) -> None:
        if self._playing == playing:
            return
        self._playing = playing
        if not playing:
            self._phase = 0.0
            self._timer.stop()
            self._release_audio()
            self.update()
            return
        self._start_animation()
        self.update()

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        if self._playing:
            self._start_animation()

    def hideEvent(self, event: QHideEvent) -> None:
        self._timer.stop()
        self._release_audio()
        super().hideEvent(event)

    def _start_animation(self) -> None:
        if not widget_animations_enabled() or not self.isVisible():
            return
        capturing = self._audio_service.set_consumer_active(
            self._consumer_id,
            True,
        )
        if capturing:
            self._real_audio = True
            self._timer.stop()
            return
        self._real_audio = False
        self._timer.start()

    def _release_audio(self) -> None:
        self._real_audio = False
        self._levels = (0.0,) * len(self._BAR_PATTERN)
        self._audio_service.set_consumer_active(
            self._consumer_id,
            False,
        )

    def _on_levels(self, levels: object) -> None:
        if not self._playing or not self._real_audio:
            return
        if not isinstance(levels, tuple):
            return
        count = len(self._BAR_PATTERN)
        if len(levels) != count:
            return
        self._levels = tuple(float(value) for value in levels)
        self.update()

    def _on_capture_failed(self, _message: str) -> None:
        if not self._playing or not self._real_audio:
            return
        self._real_audio = False
        if widget_animations_enabled() and self.isVisible():
            self._timer.start()
        self.update()

    def _advance(self) -> None:
        self._phase += 0.75
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self._theme_service.icon_color)
        width = float(self.width())
        height = float(self.height())
        pad_y = 2.0
        usable = max(1.0, height - pad_y * 2.0)
        count = len(self._BAR_PATTERN)
        gap = self._BAR_GAP
        bar_width = max(2.0, (width - gap * (count - 1)) / count)
        total = count * bar_width + gap * (count - 1)
        x = (width - total) / 2.0
        for index, base in enumerate(self._BAR_PATTERN):
            fraction = base
            if self._playing:
                if self._real_audio:
                    fraction = self._levels[index]
                else:
                    wave = 0.68 + 0.32 * math.sin(
                        self._phase + index * 1.15
                    )
                    fraction = base * wave
            bar_height = max(bar_width, fraction * usable)
            top = (height - bar_height) / 2.0
            painter.drawRoundedRect(
                QRectF(x, top, bar_width, bar_height),
                bar_width / 2.0,
                bar_width / 2.0,
            )
            x += bar_width + gap


# Shows and controls the active media session in a compact horizontal window.
class MiniMediaPlayerWindow(QWidget):
    _DEFAULT_SIZE = (388, 60)
    _MINIMUM_SIZE = (348, 50)
    _MAXIMUM_SIZE = (520, 84)
    _SESSION_ID = "widgets.mini_media_player"
    _SURFACE_MARGIN = 8

    def __init__(
        self,
        theme_service: ThemeService,
        parent: QWidget | None = None,
        media_service: MediaSessionService | None = None,
    ) -> None:
        super().__init__(
            parent,
            Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint,
        )
        self.setObjectName("miniMediaPlayerWindow")
        self.setWindowTitle("Mini Media Player")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumSize(*self._MINIMUM_SIZE)
        self.setMaximumSize(*self._MAXIMUM_SIZE)
        self._theme_service = theme_service
        self._session = get_window_session()
        self._session.register_window(self._SESSION_ID, self)
        self._media_service = (
            media_service or get_media_session_service()
        )
        self._current_snapshot: MediaSessionSnapshot | None = None
        self._persistent_error = False
        self._build_content()
        self._update_artwork_size()
        self._media_service.snapshot_changed.connect(self._render_snapshot)
        self._media_service.error_occurred.connect(self._show_error)
        self._media_service.command_failed.connect(self._show_command_error)
        theme_service.theme_changed.connect(self._apply_theme)
        self._apply_theme()
        self._spotlight_overlay = CursorSpotlightOverlay(
            self,
            self._surface,
            theme_service,
            corner_radius=14,
        )
        self._resize_handles = WindowResizeHandles(self)
        pinned = self._session.window_always_on_top(self._SESSION_ID)
        self.pin_button.blockSignals(True)
        self.pin_button.setChecked(pinned)
        self.pin_button.blockSignals(False)
        self.pin_button.update_labels()
        if pinned:
            apply_always_on_top(self, True)
        self._media_service.start()

    def _build_content(self) -> None:
        window_layout = QVBoxLayout(self)
        window_layout.setContentsMargins(0, 0, 0, 0)
        self._surface = QFrame(self)
        self._surface.setObjectName("miniMediaSurface")
        self._surface.setAttribute(
            Qt.WidgetAttribute.WA_StyledBackground,
            True,
        )
        window_layout.addWidget(self._surface)

        layout = QHBoxLayout(self._surface)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(7)

        self._drag_region = _MediaPlayerDragRegion(self._surface)
        self._drag_region.setObjectName("miniMediaDragRegion")
        drag_layout = QHBoxLayout(self._drag_region)
        drag_layout.setContentsMargins(0, 0, 0, 0)
        drag_layout.setSpacing(9)

        self._artwork = _MiniArtwork(self._theme_service, self._drag_region)
        drag_layout.addWidget(
            self._artwork,
            0,
            Qt.AlignmentFlag.AlignVCenter,
        )

        text_column = QVBoxLayout()
        text_column.setContentsMargins(0, 0, 0, 0)
        text_column.setSpacing(1)
        text_column.addStretch(1)
        self._title_label = _ElidedLabel(self._drag_region)
        self._title_label.setObjectName("miniMediaTrackTitle")
        self._title_label.setAccessibleName("Track title")
        self._title_label.setMinimumWidth(56)
        self._title_label.setSizePolicy(
            QSizePolicy.Policy.Ignored,
            QSizePolicy.Policy.Preferred,
        )
        text_column.addWidget(self._title_label)
        self._artist_label = _ElidedLabel(self._drag_region)
        self._artist_label.setObjectName("miniMediaTrackArtist")
        self._artist_label.setAccessibleName("Track artist")
        self._artist_label.setMinimumWidth(56)
        self._artist_label.setSizePolicy(
            QSizePolicy.Policy.Ignored,
            QSizePolicy.Policy.Preferred,
        )
        text_column.addWidget(self._artist_label)
        text_column.addStretch(1)
        drag_layout.addLayout(text_column, 1)
        layout.addWidget(self._drag_region, 1)

        controls = QHBoxLayout()
        controls.setContentsMargins(0, 0, 0, 0)
        controls.setSpacing(2)
        self._previous_button = self._create_control_button(
            "previous",
            "Previous track",
            "miniMediaPreviousButton",
        )
        self._previous_button.clicked.connect(
            lambda: self._request_command("previous")
        )
        controls.addWidget(self._previous_button)
        self._toggle_button = self._create_control_button(
            "toggle",
            "Play",
            "miniMediaToggleButton",
        )
        self._toggle_button.setProperty("primaryControl", True)
        self._toggle_button.clicked.connect(
            lambda: self._request_command("toggle")
        )
        controls.addWidget(self._toggle_button)
        self._next_button = self._create_control_button(
            "next",
            "Next track",
            "miniMediaNextButton",
        )
        self._next_button.clicked.connect(
            lambda: self._request_command("next")
        )
        controls.addWidget(self._next_button)
        layout.addLayout(controls)

        self._equalizer = _MiniEqualizer(self._theme_service, self._surface)
        layout.addWidget(self._equalizer)

        self.pin_button = AlwaysOnTopButton(
            "Mini Media Player",
            "miniMediaPinButton",
            self._surface,
        )
        self.pin_button.toggled.connect(self._toggle_always_on_top)
        layout.addWidget(self.pin_button)

        close_button = QPushButton("×", self._surface)
        close_button.setObjectName("miniMediaCloseButton")
        close_button.setAccessibleName("Close Mini Media Player")
        close_button.setToolTip("Close Mini Media Player")
        close_button.clicked.connect(self.close)
        layout.addWidget(close_button)

    def _create_control_button(
        self,
        control: str,
        accessible_name: str,
        object_name: str,
    ) -> _MediaControlButton:
        return _MediaControlButton(
            self._theme_service,
            control,
            accessible_name,
            object_name,
            self._surface,
        )

    def _update_artwork_size(self) -> None:
        side = max(
            28,
            min(54, self.height() - self._SURFACE_MARGIN * 2),
        )
        self._artwork.setFixedSize(side, side)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._update_artwork_size()

    def _toggle_always_on_top(self, checked: bool) -> None:
        apply_always_on_top(self, checked)
        self.pin_button.update_labels()
        self._session.save_always_on_top(self._SESSION_ID, checked)

    def show_player(self) -> None:
        if not self.isVisible():
            parent = self.parentWidget()
            owner = parent.window() if parent is not None else None
            screen = owner.screen() if owner is not None else None
            if screen is None:
                screen = QGuiApplication.primaryScreen()
            if screen is None:
                raise RuntimeError(
                    "A display is required to show Mini Media Player."
                )

            bounds = screen.availableGeometry()
            saved_geometry = self._session.window_geometry(self._SESSION_ID)
            restored = (
                available_window_geometry(saved_geometry, bounds)
                if saved_geometry is not None
                else None
            )
            if restored is not None:
                width = max(
                    self._MINIMUM_SIZE[0],
                    min(self._MAXIMUM_SIZE[0], restored.width()),
                )
                height = max(
                    self._MINIMUM_SIZE[1],
                    min(self._MAXIMUM_SIZE[1], restored.height()),
                )
                x = max(
                    bounds.left(),
                    min(restored.x(), bounds.right() - width + 1),
                )
                y = max(
                    bounds.top(),
                    min(restored.y(), bounds.bottom() - height + 1),
                )
                self.setGeometry(x, y, width, height)
            else:
                width = min(self._DEFAULT_SIZE[0], bounds.width())
                height = min(self._DEFAULT_SIZE[1], bounds.height())
                self.setGeometry(
                    bounds.center().x() - width // 2,
                    bounds.center().y() - height // 2,
                    width,
                    height,
                )
        self.show()
        self.raise_()
        self.activateWindow()
        self._session.set_window_open(self._SESSION_ID, True)

    def closeEvent(self, event: QCloseEvent) -> None:
        if not self._media_service.stop():
            self._show_error(
                "Media controls are still stopping. Try closing again."
            )
            event.ignore()
            return
        self._session.save_geometry(self._SESSION_ID, self.geometry())
        self._session.set_window_open(self._SESSION_ID, False)
        super().closeEvent(event)

    def _render_snapshot(
        self,
        snapshot: MediaSessionSnapshot | None,
    ) -> None:
        self._current_snapshot = snapshot
        if snapshot is None:
            self._persistent_error = False
            self._title_label.setText("No media to play")
            self._artist_label.setText("Open a media app")
            self._toggle_button.set_playing(False)
            for button in (
                self._previous_button,
                self._toggle_button,
                self._next_button,
            ):
                button.setEnabled(False)
            self._equalizer.set_playing(False)
            self._set_artwork(None)
            return

        if not self._persistent_error:
            self._artist_label.setText(snapshot.artist)
        self._title_label.setText(snapshot.title)
        self._toggle_button.set_playing(snapshot.is_playing)
        self._equalizer.set_playing(snapshot.is_playing)
        self._toggle_button.setAccessibleName(
            "Pause" if snapshot.is_playing else "Play"
        )
        self._toggle_button.setToolTip(
            "Pause playback" if snapshot.is_playing else "Start playback"
        )
        self._toggle_button.setEnabled(snapshot.can_play_pause)
        self._previous_button.setEnabled(snapshot.can_skip_previous)
        self._next_button.setEnabled(snapshot.can_skip_next)
        self._set_artwork(snapshot.artwork)

    def _show_error(self, message: str) -> None:
        if self._current_snapshot is not None:
            self._show_command_error(message)
            return
        self._persistent_error = False
        self._title_label.setText("Media unavailable")
        self._artist_label.setText(message)
        self._toggle_button.set_playing(False)
        for button in (
            self._previous_button,
            self._toggle_button,
            self._next_button,
        ):
            button.setEnabled(False)
        self._equalizer.set_playing(False)
        self._set_artwork(None)

    def _show_command_error(self, message: str) -> None:
        self._persistent_error = True
        self._artist_label.setText(message)

    def _request_command(self, command: str) -> None:
        self._persistent_error = False
        if self._current_snapshot is not None:
            self._artist_label.setText(self._current_snapshot.artist)
        self._media_service.send_command(command)

    def _set_artwork(self, artwork_data: bytes | None) -> None:
        self._artwork.set_artwork(artwork_data)

    def _apply_theme(self, _theme_key: str = "") -> None:
        reveal_theme_change(
            self,
            self._theme_service,
            lambda: self.setStyleSheet(
                self._theme_service.stylesheet()
            ),
        )


# Reuses the Home tile styling to launch the compact media player.
class MiniMediaPlayerTile(HomeToolTile):
    def __init__(
        self,
        theme_service: ThemeService,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(
            theme_service,
            object_name="miniMediaPlayerTile",
            title="Mini Player",
            description="Small player to keep on the desktop.",
            action_label="OPEN MINI",
            glyph="media",
            accessible_name="Open the floating Mini Media Player",
            tooltip="Open the compact media player",
            parent=parent,
        )
        self._theme_service = theme_service
        self._mini_window: MiniMediaPlayerWindow | None = None
        self.clicked.connect(self._open_mini_player)

    def _open_mini_player(self) -> None:
        if self._mini_window is None:
            window = MiniMediaPlayerWindow(
                self._theme_service,
                self.window(),
            )
            window.destroyed.connect(self._mini_window_destroyed)
            self._mini_window = window
        self._mini_window.show_player()

    def restore_open_windows(self) -> None:
        if get_window_session().was_window_open(
            MiniMediaPlayerWindow._SESSION_ID
        ):
            self._open_mini_player()

    def _mini_window_destroyed(self, _object: object = None) -> None:
        self._mini_window = None
