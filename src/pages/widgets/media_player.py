import time

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QCloseEvent,
    QGuiApplication,
    QMouseEvent,
    QPainter,
    QPaintEvent,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QProgressBar,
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
from src.services.motion import (
    FEEDBACK_FADE_DURATION_MS,
    PAGE_TRANSITION_DURATION_MS,
    fade_in_widget,
    widget_animations_enabled,
)


class _MediaPlayerDragRegion(QFrame):
    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self._drag_offset: QPoint | None = None
        self.setCursor(Qt.CursorShape.SizeAllCursor)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            handle = self.window().windowHandle()
            if handle is not None and handle.startSystemMove():
                event.accept()
                return
            self._drag_offset = (
                event.globalPosition().toPoint()
                - self.window().frameGeometry().topLeft()
            )
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if (
            self._drag_offset is not None
            and event.buttons() & Qt.MouseButton.LeftButton
        ):
            self.window().move(
                event.globalPosition().toPoint() - self._drag_offset
            )
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = None
        super().mouseReleaseEvent(event)


class _MediaArtwork(QLabel):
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
        self.setObjectName("mediaPlayerArtwork")
        self.setFixedSize(88, 88)
        self.setAccessibleName("Album artwork")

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
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(self.rect()), 12, 12)
        painter.setClipPath(clip)
        if not self._pixmap.isNull():
            if self._scaled_pixmap.isNull():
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

        color = self._theme_service.accent_color
        painter.setPen(
            QPen(
                color,
                2.4,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin,
            )
        )
        painter.drawLine(QPointF(51, 24), QPointF(51, 57))
        painter.drawLine(QPointF(51, 24), QPointF(64, 21))
        painter.drawEllipse(QRectF(26, 53, 14, 10))
        painter.drawEllipse(QRectF(40, 49, 14, 10))


class _MediaControlButton(QPushButton):
    def __init__(
        self,
        theme_service: ThemeService,
        control: str,
        accessible_name: str,
        object_name: str,
        parent: QWidget,
    ) -> None:
        super().__init__("", parent)
        self._theme_service = theme_service
        self._control = control
        self._is_playing = False
        self.setObjectName(object_name)
        self.setAccessibleName(accessible_name)
        self.setToolTip(accessible_name)
        self.setEnabled(False)

    def set_playing(self, is_playing: bool) -> None:
        if self._is_playing == is_playing:
            return
        self._is_playing = is_playing
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = (
            self._theme_service.accent_color
            if self._control == "toggle"
            else self._theme_service.icon_color
        )
        center = self.rect().center()
        painter.setPen(
            QPen(
                color,
                2,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin,
            )
        )
        painter.setBrush(color)

        if self._control == "toggle" and self._is_playing:
            painter.drawRoundedRect(
                QRectF(center.x() - 7, center.y() - 8, 4, 16),
                1,
                1,
            )
            painter.drawRoundedRect(
                QRectF(center.x() + 3, center.y() - 8, 4, 16),
                1,
                1,
            )
            return

        path = QPainterPath()
        if self._control == "toggle":
            path.moveTo(center.x() - 5, center.y() - 9)
            path.lineTo(center.x() + 9, center.y())
            path.lineTo(center.x() - 5, center.y() + 9)
            path.closeSubpath()
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawPath(path)
            return

        if self._control == "previous":
            painter.drawLine(
                QPointF(center.x() - 9, center.y() - 7),
                QPointF(center.x() - 9, center.y() + 7),
            )
            path.moveTo(center.x() + 7, center.y() - 8)
            path.lineTo(center.x() - 2, center.y())
            path.lineTo(center.x() + 7, center.y() + 8)
            path.closeSubpath()
            path.moveTo(center.x() - 1, center.y() - 8)
            path.lineTo(center.x() - 10, center.y())
            path.lineTo(center.x() - 1, center.y() + 8)
            path.closeSubpath()
        else:
            painter.drawLine(
                QPointF(center.x() + 9, center.y() - 7),
                QPointF(center.x() + 9, center.y() + 7),
            )
            path.moveTo(center.x() - 7, center.y() - 8)
            path.lineTo(center.x() + 2, center.y())
            path.lineTo(center.x() - 7, center.y() + 8)
            path.closeSubpath()
            path.moveTo(center.x() + 1, center.y() - 8)
            path.lineTo(center.x() + 10, center.y())
            path.lineTo(center.x() + 1, center.y() + 8)
            path.closeSubpath()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPath(path)


# Shows and controls the active Windows media session in a movable mini-window.
class MediaPlayerWindow(QWidget):
    _WINDOW_SIZE = (560, 270)
    _MINIMUM_SIZE = (442, 260)
    _SESSION_ID = "widgets.media_player"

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
        self.setObjectName("mediaPlayerWindow")
        self.setWindowTitle("Media Player")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMaximumSize(*self._WINDOW_SIZE)
        self.setMinimumSize(*self._MINIMUM_SIZE)
        self._theme_service = theme_service
        self._session = get_window_session()
        self._session.register_window(self._SESSION_ID, self)
        self._media_service = (
            media_service or get_media_session_service()
        )
        self._current_snapshot: MediaSessionSnapshot | None = None
        self._persistent_error = False
        self._display_position_ms = 0
        self._display_duration_ms = 0
        self._display_playing = False
        self._snapshot_monotonic = time.monotonic()
        self._build_content()
        self._progress_timer = QTimer(self)
        self._progress_timer.setInterval(250)
        self._progress_timer.timeout.connect(self._advance_progress)
        self._media_service.snapshot_changed.connect(self._render_snapshot)
        self._media_service.error_occurred.connect(self._show_error)
        self._media_service.command_failed.connect(self._show_command_error)
        theme_service.theme_changed.connect(self._apply_theme)
        self._apply_theme()
        self._spotlight_overlay = CursorSpotlightOverlay(
            self,
            self._surface,
            theme_service,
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
        self._surface.setObjectName("mediaPlayerSurface")
        self._surface.setAttribute(
            Qt.WidgetAttribute.WA_StyledBackground,
            True,
        )
        window_layout.addWidget(self._surface)

        layout = QVBoxLayout(self._surface)
        layout.setContentsMargins(22, 18, 22, 20)
        layout.setSpacing(13)

        header = QHBoxLayout()
        header.setSpacing(10)
        self._drag_region = _MediaPlayerDragRegion(self._surface)
        self._drag_region.setObjectName("mediaPlayerDragRegion")
        drag_layout = QHBoxLayout(self._drag_region)
        drag_layout.setContentsMargins(0, 0, 0, 0)
        self._header_title = QLabel("MEDIA PLAYER", self._drag_region)
        self._header_title.setObjectName("mediaPlayerEyebrow")
        self._header_title.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents
        )
        drag_layout.addWidget(self._header_title)
        drag_layout.addStretch(1)
        self._playback_state = QLabel("CONNECTING", self._drag_region)
        self._playback_state.setObjectName("mediaPlayerStatus")
        self._playback_state.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents
        )
        drag_layout.addWidget(self._playback_state)
        header.addWidget(self._drag_region, 1)

        self.pin_button = AlwaysOnTopButton(
            "Media Player",
            "mediaPlayerPinButton",
            self._surface,
        )
        self.pin_button.toggled.connect(self._toggle_always_on_top)
        header.addWidget(self.pin_button)

        close_button = QPushButton("X", self._surface)
        close_button.setObjectName("mediaPlayerCloseButton")
        close_button.setAccessibleName("Close Media Player")
        close_button.setToolTip("Close Media Player")
        close_button.clicked.connect(self.close)
        header.addWidget(close_button)
        layout.addLayout(header)

        self._state_panel = QWidget(self._surface)
        self._state_panel.setObjectName("mediaPlayerStatePanel")
        state_layout = QVBoxLayout(self._state_panel)
        state_layout.setContentsMargins(8, 8, 8, 8)
        state_layout.setSpacing(7)
        self._state_title = QLabel("Checking for media…", self._state_panel)
        self._state_title.setObjectName("mediaPlayerStateTitle")
        self._state_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        state_layout.addWidget(self._state_title)
        self._state_detail = QLabel(
            "Open a media app to see what is playing here.",
            self._state_panel,
        )
        self._state_detail.setObjectName("mediaPlayerStateDetail")
        self._state_detail.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._state_detail.setWordWrap(True)
        state_layout.addWidget(self._state_detail)
        self._retry_button = QPushButton("Refresh", self._state_panel)
        self._retry_button.setObjectName("mediaPlayerRetryButton")
        self._retry_button.setAccessibleName("Refresh media session")
        self._retry_button.clicked.connect(
            self._media_service.request_refresh
        )
        state_layout.addWidget(
            self._retry_button,
            0,
            Qt.AlignmentFlag.AlignHCenter,
        )
        layout.addWidget(self._state_panel, 1)

        self._media_panel = QWidget(self._surface)
        self._media_panel.setObjectName("mediaPlayerMediaPanel")
        media_layout = QVBoxLayout(self._media_panel)
        media_layout.setContentsMargins(0, 0, 0, 0)
        media_layout.setSpacing(12)

        details = QHBoxLayout()
        details.setSpacing(16)
        self._artwork = _MediaArtwork(
            self._theme_service,
            self._media_panel,
        )
        details.addWidget(self._artwork)

        metadata = QVBoxLayout()
        metadata.setSpacing(4)
        self._track_title = QLabel(self._media_panel)
        self._track_title.setObjectName("mediaPlayerTrackTitle")
        self._track_title.setWordWrap(True)
        metadata.addWidget(self._track_title)
        self._track_artist = QLabel(self._media_panel)
        self._track_artist.setObjectName("mediaPlayerTrackArtist")
        self._track_artist.setWordWrap(True)
        metadata.addWidget(self._track_artist)
        self._album_title = QLabel(self._media_panel)
        self._album_title.setObjectName("mediaPlayerAlbumTitle")
        self._album_title.setWordWrap(True)
        metadata.addWidget(self._album_title)
        metadata.addStretch(1)
        details.addLayout(metadata, 1)
        media_layout.addLayout(details)

        progress_row = QHBoxLayout()
        progress_row.setSpacing(10)
        self._position_label = QLabel("0:00", self._media_panel)
        self._position_label.setObjectName("mediaPlayerTime")
        self._progress = QProgressBar(self._media_panel)
        self._progress.setObjectName("mediaPlayerProgress")
        self._progress.setTextVisible(False)
        self._progress.setRange(0, 1)
        progress_row.addWidget(self._position_label)
        progress_row.addWidget(self._progress, 1)
        self._duration_label = QLabel("0:00", self._media_panel)
        self._duration_label.setObjectName("mediaPlayerTime")
        progress_row.addWidget(self._duration_label)
        media_layout.addLayout(progress_row)

        self._feedback = QLabel(self._media_panel)
        self._feedback.setObjectName("mediaPlayerFeedback")
        self._feedback.setWordWrap(True)
        self._feedback.hide()
        media_layout.addWidget(self._feedback)

        controls = QHBoxLayout()
        controls.setSpacing(13)
        controls.addStretch(1)
        self._previous_button = self._create_control_button(
            "previous",
            "Previous track",
            "mediaPlayerPreviousButton",
        )
        self._previous_button.clicked.connect(
            lambda: self._request_command("previous")
        )
        controls.addWidget(self._previous_button)
        self._toggle_button = self._create_control_button(
            "toggle",
            "Play",
            "mediaPlayerToggleButton",
        )
        self._toggle_button.setProperty("primaryControl", True)
        self._toggle_button.clicked.connect(
            lambda: self._request_command("toggle")
        )
        controls.addWidget(self._toggle_button)
        self._next_button = self._create_control_button(
            "next",
            "Next track",
            "mediaPlayerNextButton",
        )
        self._next_button.clicked.connect(
            lambda: self._request_command("next")
        )
        controls.addWidget(self._next_button)
        controls.addStretch(1)
        media_layout.addLayout(controls)
        layout.addWidget(self._media_panel, 1)
        self._media_panel.hide()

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
            self._media_panel,
        )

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
                raise RuntimeError("A display is required to show Media Player.")

            bounds = screen.availableGeometry()
            saved_geometry = self._session.window_geometry(self._SESSION_ID)
            restored = (
                available_window_geometry(saved_geometry, bounds)
                if saved_geometry is not None
                else None
            )
            if restored is not None:
                self.setGeometry(restored)
            else:
                width = min(self.width(), bounds.width())
                height = min(self.height(), bounds.height())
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
        self._progress_timer.stop()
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
            self._display_playing = False
            self._display_duration_ms = 0
            self._progress_timer.stop()
            self._feedback.hide()
            self._show_state(
                "No media to play",
                "Open a media app to see and control its playback here.",
                status="NO MEDIA",
            )
            return

        if not self._persistent_error:
            self._feedback.hide()
        self._state_panel.hide()
        self._show_media_panel()
        self._playback_state.setText(
            "PLAYING" if snapshot.is_playing else "PAUSED"
        )
        self._track_title.setText(snapshot.title)
        self._track_artist.setText(snapshot.artist)
        self._album_title.setText(snapshot.album_title)
        self._album_title.setVisible(bool(snapshot.album_title))
        self._toggle_button.set_playing(snapshot.is_playing)
        self._toggle_button.setAccessibleName(
            "Pause" if snapshot.is_playing else "Play"
        )
        self._toggle_button.setToolTip(
            "Pause playback" if snapshot.is_playing else "Start playback"
        )
        self._toggle_button.setEnabled(snapshot.can_play_pause)
        self._previous_button.setEnabled(snapshot.can_skip_previous)
        self._next_button.setEnabled(snapshot.can_skip_next)
        duration = max(0, snapshot.duration_ms)
        position = min(max(0, snapshot.position_ms), duration or 0)
        self._display_position_ms = position
        self._display_duration_ms = duration
        self._display_playing = snapshot.is_playing
        self._snapshot_monotonic = time.monotonic()
        self._progress.setRange(0, max(1, duration))
        self._progress.setValue(position)
        self._position_label.setText(self._format_time(position))
        self._duration_label.setText(self._format_time(duration))
        if snapshot.is_playing and duration > 0:
            if not self._progress_timer.isActive():
                self._progress_timer.start()
        else:
            self._progress_timer.stop()
        self._set_artwork(snapshot.artwork)

    def _advance_progress(self) -> None:
        if (
            not self._display_playing
            or self._display_duration_ms <= 0
            or self._current_snapshot is None
        ):
            return
        elapsed_ms = round(
            (time.monotonic() - self._snapshot_monotonic) * 1000
        )
        position = min(
            self._display_duration_ms,
            self._display_position_ms + max(0, elapsed_ms),
        )
        self._progress.setValue(position)
        self._position_label.setText(self._format_time(position))

    def _show_error(self, message: str) -> None:
        if self._current_snapshot is not None:
            self._show_command_error(message)
            return
        self._show_state(
            "Media controls unavailable",
            message,
            status="UNAVAILABLE",
            retry=True,
        )

    def _show_command_error(self, message: str) -> None:
        self._persistent_error = True
        was_visible = self._feedback.isVisible()
        self._feedback.setText(message)
        self._feedback.show()
        if not was_visible:
            self._fade_in(self._feedback, FEEDBACK_FADE_DURATION_MS)

    def _show_state(
        self,
        title: str,
        detail: str,
        status: str = "CONNECTING",
        retry: bool = False,
    ) -> None:
        self._media_panel.hide()
        self._state_title.setText(title)
        self._state_detail.setText(detail)
        self._playback_state.setText(status)
        self._retry_button.setVisible(retry)
        if self._state_panel.isHidden():
            self._state_panel.show()
            self._fade_in(
                self._state_panel,
                PAGE_TRANSITION_DURATION_MS,
            )

    def _show_media_panel(self) -> None:
        if self._media_panel.isHidden():
            self._media_panel.show()
            self._fade_in(
                self._media_panel,
                PAGE_TRANSITION_DURATION_MS,
            )

    def _fade_in(self, widget: QWidget, duration_ms: int) -> None:
        if not widget_animations_enabled():
            return
        fade_in_widget(widget, self, duration_ms)

    def _request_command(self, command: str) -> None:
        self._persistent_error = False
        self._feedback.hide()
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

    @staticmethod
    def _format_time(milliseconds: int) -> str:
        total_seconds = max(0, milliseconds // 1000)
        minutes, seconds = divmod(total_seconds, 60)
        return f"{minutes}:{seconds:02d}"


# Reuses the Home tile styling to launch the movable media player.
class MediaPlayerTile(HomeToolTile):
    def __init__(
        self,
        theme_service: ThemeService,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(
            theme_service,
            object_name="mediaPlayerTile",
            title="Media Player",
            description="See and control your current playback.",
            action_label="OPEN PLAYER",
            glyph="media",
            accessible_name="Open the floating Media Player",
            tooltip="Show current media and playback controls",
            parent=parent,
        )
        self._theme_service = theme_service
        self._media_window: MediaPlayerWindow | None = None
        self.clicked.connect(self._open_media_player)

    def _open_media_player(self) -> None:
        if self._media_window is None:
            window = MediaPlayerWindow(
                self._theme_service,
                self.window(),
            )
            window.destroyed.connect(self._media_window_destroyed)
            self._media_window = window
        self._media_window.show_player()

    def restore_open_windows(self) -> None:
        if get_window_session().was_window_open(
            MediaPlayerWindow._SESSION_ID
        ):
            self._open_media_player()

    def _media_window_destroyed(self, _object: object = None) -> None:
        self._media_window = None