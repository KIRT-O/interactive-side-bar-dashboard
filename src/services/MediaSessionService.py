import asyncio
import logging
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from PySide6.QtCore import (
    QMetaObject,
    QObject,
    QThread,
    QTimer,
    Qt,
    Signal,
    Slot,
)

_LOGGER = logging.getLogger(__name__)
_POLL_INTERVAL_MS = 1000
_API_TIMEOUT_SECONDS = 3
_MAX_ARTWORK_BYTES = 4_000_000
_MAX_EXTRAPOLATION_MS = 24 * 60 * 60 * 1000


# Adds the time since the app last wrote its timeline to the reported position.
def _extrapolate_position_ms(
    raw_position_ms: int,
    last_updated_utc: datetime | None,
    is_playing: bool,
    now_utc: datetime,
) -> int:
    if not is_playing or last_updated_utc is None:
        return raw_position_ms
    if last_updated_utc.tzinfo is None:
        last_updated_utc = last_updated_utc.replace(tzinfo=timezone.utc)
    elapsed_ms = round(
        (now_utc - last_updated_utc).total_seconds() * 1000
    )
    if 0 <= elapsed_ms <= _MAX_EXTRAPOLATION_MS:
        return raw_position_ms + elapsed_ms
    return raw_position_ms


@dataclass(frozen=True)
class MediaSessionSnapshot:
    title: str
    artist: str
    album_title: str
    position_ms: int
    duration_ms: int
    is_playing: bool
    can_play_pause: bool
    can_skip_next: bool
    can_skip_previous: bool
    artwork: bytes | None


# Runs WinRT queries away from the GUI thread and reports snapshots by signal.
class _MediaSessionWorker(QObject):
    snapshot_changed = Signal(object)
    error_occurred = Signal(str)
    command_failed = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self._session_manager_type: Any = None
        self._playback_status_type: Any = None
        self._data_reader_type: Any = None
        self._poll_timer: QTimer | None = None
        self._last_error: str | None = None
        self._artwork_key: tuple[str, str, str, str, int] | None = None
        self._artwork: bytes | None = None
        self._last_snapshot: MediaSessionSnapshot | None = None
        self._loop: asyncio.AbstractEventLoop | None = None

    @Slot()
    def start(self) -> None:
        if sys.platform != "win32":
            self._report_error(
                "Windows media controls are available only on Windows."
            )
            return

        try:
            from winrt.windows.media.control import (
                GlobalSystemMediaTransportControlsSessionManager,
                GlobalSystemMediaTransportControlsSessionPlaybackStatus,
            )
            from winrt.windows.storage.streams import DataReader
        except (ImportError, OSError):
            _LOGGER.exception("PyWinRT media-control bindings are unavailable.")
            self._report_error(
                "Windows media controls could not be loaded. "
                "Reinstall the application dependencies."
            )
            return

        self._session_manager_type = (
            GlobalSystemMediaTransportControlsSessionManager
        )
        self._playback_status_type = (
            GlobalSystemMediaTransportControlsSessionPlaybackStatus
        )
        self._data_reader_type = DataReader
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)
        self._poll_timer = QTimer(self)
        self._poll_timer.setInterval(_POLL_INTERVAL_MS)
        self._poll_timer.timeout.connect(self.refresh)
        self._poll_timer.start()
        self.refresh()

    @Slot()
    def shutdown(self) -> None:
        # The poll timer lives in the worker thread; stop it from there.
        if self._poll_timer is not None:
            self._poll_timer.stop()
            self._poll_timer.deleteLater()
            self._poll_timer = None

    def dispose(self) -> None:
        if self._loop is not None and not self._loop.is_running():
            self._loop.close()
        self._loop = None
        asyncio.set_event_loop(None)

    def _run_async(self, coroutine: Any) -> Any:
        if self._loop is None:
            self._loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self._loop)
        return self._loop.run_until_complete(coroutine)

    @Slot()
    def refresh(self) -> None:
        if self._session_manager_type is None:
            self.start()
            return
        try:
            snapshot = self._run_async(self._read_current_session())
        except (OSError, RuntimeError, TimeoutError) as error:
            _LOGGER.exception("Could not read the current media session.")
            self._report_error(
                f"Could not read Windows media controls: {error}"
            )
            return

        self._last_error = None
        if snapshot is not None and snapshot.is_playing:
            self._last_snapshot = snapshot
            self.snapshot_changed.emit(snapshot)
            return
        if snapshot == self._last_snapshot:
            return
        self._last_snapshot = snapshot
        self.snapshot_changed.emit(snapshot)

    @Slot(str)
    def execute_command(self, command: str) -> None:
        if self._session_manager_type is None:
            self.command_failed.emit(
                "Windows media controls are not available."
            )
            return
        try:
            succeeded = self._run_async(self._send_command(command))
        except (OSError, RuntimeError, TimeoutError, ValueError) as error:
            _LOGGER.exception("Could not send media command %s.", command)
            self.command_failed.emit(
                f"The media command failed: {error}"
            )
            return

        if not succeeded:
            self.command_failed.emit(
                "The current media app did not accept that command."
            )
        self.refresh()

    async def _read_current_session(
        self,
    ) -> MediaSessionSnapshot | None:
        manager = await asyncio.wait_for(
            self._session_manager_type.request_async(),
            timeout=_API_TIMEOUT_SECONDS,
        )
        session = manager.get_current_session()
        if session is None:
            self._artwork_key = None
            self._artwork = None
            return None

        properties = await asyncio.wait_for(
            session.try_get_media_properties_async(),
            timeout=_API_TIMEOUT_SECONDS,
        )
        title = properties.title or properties.subtitle or "Unknown track"
        artist = (
            properties.artist
            or properties.album_artist
            or "Unknown artist"
        )
        album_title = properties.album_title or ""
        playback = session.get_playback_info()
        controls = playback.controls if playback is not None else None
        is_playing = (
            playback is not None
            and playback.playback_status
            == self._playback_status_type.PLAYING
        )

        timeline = session.get_timeline_properties()
        duration_ms = 0
        position_ms = 0
        if timeline is not None:
            duration_ms = max(
                0,
                round(
                    (timeline.end_time - timeline.start_time).total_seconds()
                    * 1000
                ),
            )
            raw_position_ms = max(
                0,
                round(
                    (timeline.position - timeline.start_time).total_seconds()
                    * 1000
                ),
            )
            position_ms = max(
                0,
                _extrapolate_position_ms(
                    raw_position_ms,
                    timeline.last_updated_time,
                    is_playing,
                    datetime.now(timezone.utc),
                ),
            )
            if duration_ms:
                position_ms = min(position_ms, duration_ms)
        can_play_pause = controls is not None and (
            controls.is_play_pause_toggle_enabled
            or (
                controls.is_pause_enabled
                if is_playing
                else controls.is_play_enabled
            )
        )
        artwork_key = (
            session.source_app_user_model_id,
            title,
            artist,
            album_title,
            properties.track_number,
        )
        if artwork_key != self._artwork_key:
            self._artwork_key = artwork_key
            self._artwork = await self._read_artwork(properties.thumbnail)

        return MediaSessionSnapshot(
            title=title,
            artist=artist,
            album_title=album_title,
            position_ms=position_ms,
            duration_ms=duration_ms,
            is_playing=is_playing,
            can_play_pause=bool(can_play_pause),
            can_skip_next=bool(
                controls is not None and controls.is_next_enabled
            ),
            can_skip_previous=bool(
                controls is not None and controls.is_previous_enabled
            ),
            artwork=self._artwork,
        )

    async def _read_artwork(self, thumbnail: Any) -> bytes | None:
        if thumbnail is None:
            return None

        stream = None
        reader = None
        try:
            stream = await asyncio.wait_for(
                thumbnail.open_read_async(),
                timeout=_API_TIMEOUT_SECONDS,
            )
            size = int(stream.size)
            if size <= 0 or size > _MAX_ARTWORK_BYTES:
                return None
            reader = self._data_reader_type(
                stream.get_input_stream_at(0)
            )
            await asyncio.wait_for(
                reader.load_async(size),
                timeout=_API_TIMEOUT_SECONDS,
            )
            return bytes(reader.read_buffer(size))
        except (OSError, RuntimeError, TimeoutError, ValueError):
            _LOGGER.exception("Could not read the current media artwork.")
            return None
        finally:
            if reader is not None:
                reader.close()
            if stream is not None:
                stream.close()

    async def _send_command(self, command: str) -> bool:
        manager = await asyncio.wait_for(
            self._session_manager_type.request_async(),
            timeout=_API_TIMEOUT_SECONDS,
        )
        session = manager.get_current_session()
        if session is None:
            return False

        if command == "previous":
            operation = session.try_skip_previous_async()
        elif command == "next":
            operation = session.try_skip_next_async()
        elif command == "toggle":
            playback = session.get_playback_info()
            controls = playback.controls if playback is not None else None
            is_playing = (
                playback is not None
                and playback.playback_status
                == self._playback_status_type.PLAYING
            )
            if (
                controls is not None
                and is_playing
                and controls.is_pause_enabled
            ):
                operation = session.try_pause_async()
            elif (
                controls is not None
                and not is_playing
                and controls.is_play_enabled
            ):
                operation = session.try_play_async()
            else:
                operation = session.try_toggle_play_pause_async()
        else:
            raise ValueError(f"Unknown media command: {command}")

        return bool(
            await asyncio.wait_for(
                operation,
                timeout=_API_TIMEOUT_SECONDS,
            )
        )

    def _report_error(self, message: str) -> None:
        if message == self._last_error:
            return
        self._last_error = message
        self.error_occurred.emit(message)


# Owns the media worker lifecycle and exposes its commands to the UI.
class MediaSessionService(QObject):
    snapshot_changed = Signal(object)
    error_occurred = Signal(str)
    command_failed = Signal(str)
    _command_requested = Signal(str)
    _refresh_requested = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._thread: QThread | None = None
        self._worker: _MediaSessionWorker | None = None
        self._active_consumers = 0

    def start(self) -> None:
        self._active_consumers += 1
        if self._thread is not None:
            return

        self._thread = QThread(self)
        self._worker = _MediaSessionWorker()
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.start)
        self._thread.finished.connect(self._worker.deleteLater)
        self._worker.snapshot_changed.connect(self.snapshot_changed)
        self._worker.error_occurred.connect(self.error_occurred)
        self._worker.command_failed.connect(self.command_failed)
        self._command_requested.connect(self._worker.execute_command)
        self._refresh_requested.connect(self._worker.refresh)
        self._thread.start()

    def send_command(self, command: str) -> None:
        if self._thread is not None and self._thread.isRunning():
            self._command_requested.emit(command)
            return
        self.error_occurred.emit("Media controls are not running.")

    def request_refresh(self) -> None:
        if self._thread is not None and self._thread.isRunning():
            self._refresh_requested.emit()
            return
        self.error_occurred.emit("Media controls are not running.")

    def stop(self) -> bool:
        self._active_consumers = max(0, self._active_consumers - 1)
        if self._active_consumers > 0:
            return True
        if self._thread is None or not self._thread.isRunning():
            self._thread = None
            return True

        if self._worker is not None:
            try:
                QMetaObject.invokeMethod(
                    self._worker,
                    "shutdown",
                    Qt.ConnectionType.BlockingQueuedConnection,
                )
            except RuntimeError:
                pass
        self._thread.requestInterruption()
        self._thread.quit()
        if not self._thread.wait(5000):
            _LOGGER.error("Media-session worker did not stop in time.")
            return False
        try:
            if self._worker is not None:
                self._worker.dispose()
        except RuntimeError:
            pass
        self._thread = None
        return True


_SERVICE: MediaSessionService | None = None


# Shares one WinRT poller between every media window.
def get_media_session_service() -> MediaSessionService:
    global _SERVICE
    if _SERVICE is None:
        _SERVICE = MediaSessionService()
    return _SERVICE
