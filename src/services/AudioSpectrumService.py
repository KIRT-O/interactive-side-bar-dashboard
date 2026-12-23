import logging
import threading

import numpy as np
from PySide6.QtCore import QObject, Signal

_LOGGER = logging.getLogger(__name__)

_SAMPLE_RATE = 48_000
# Larger blocks mean fewer wakeups in the capture loop and fewer FFTs.
# Smoothing values keep the same visual attack and release time.
_BLOCK_FRAMES = 2048
_BAND_COUNT = 7
_MIN_FREQUENCY = 45.0
_MAX_FREQUENCY = 12_000.0
_MIN_DB = -58.0
_MAX_DB = -6.0
_NOISE_FLOOR = 0.02
_RESPONSE_CURVE = 0.8
_ATTACK = 0.8
_RELEASE = 0.23


def _build_analysis() -> tuple[np.ndarray, np.ndarray]:
    window = np.hanning(_BLOCK_FRAMES)
    frequencies = np.fft.rfftfreq(_BLOCK_FRAMES, 1.0 / _SAMPLE_RATE)
    edges = np.geomspace(_MIN_FREQUENCY, _MAX_FREQUENCY, _BAND_COUNT + 1)
    bands = np.zeros((_BAND_COUNT, frequencies.shape[0]), dtype=np.float64)
    for index in range(_BAND_COUNT):
        mask = (frequencies >= edges[index]) & (
            frequencies < edges[index + 1]
        )
        if not np.any(mask):
            nearest = int(
                np.argmin(np.abs(frequencies - edges[index]))
            )
            mask = np.zeros_like(frequencies, dtype=bool)
            mask[nearest] = True
        bands[index][mask] = 1.0
    return window, bands


def _analyze_block(
    samples: np.ndarray,
    window: np.ndarray,
    bands: np.ndarray,
) -> np.ndarray:
    if samples.ndim > 1:
        samples = samples.mean(axis=1)
    if samples.shape[0] < _BLOCK_FRAMES:
        padded = np.zeros(_BLOCK_FRAMES, dtype=np.float64)
        padded[: samples.shape[0]] = samples
        samples = padded
    elif samples.shape[0] > _BLOCK_FRAMES:
        samples = samples[:_BLOCK_FRAMES]
    spectrum = np.abs(np.fft.rfft(samples * window)) * (
        2.0 / window.sum()
    )
    energy = np.sqrt(bands @ (spectrum * spectrum))
    decibels = 20.0 * np.log10(energy + 1e-7)
    levels = np.clip(
        (decibels - _MIN_DB) / (_MAX_DB - _MIN_DB),
        0.0,
        1.0,
    )
    levels[levels < _NOISE_FLOOR] = 0.0
    levels = levels ** _RESPONSE_CURVE
    return levels


# Captures the default speaker output and emits smoothed frequency levels.
class AudioSpectrumService(QObject):
    levels_changed = Signal(object)
    capture_failed = Signal(str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._lock = threading.Lock()
        self._consumers: set[str] = set()
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()

    # Starts loopback capture for the consumer and shares it with others.
    def set_consumer_active(self, consumer: str, active: bool) -> bool:
        thread_to_stop: threading.Thread | None = None
        capturing = False
        with self._lock:
            if active:
                self._consumers.add(consumer)
            else:
                self._consumers.discard(consumer)
            if self._consumers:
                if (
                    self._thread is None
                    or not self._thread.is_alive()
                ):
                    self._stop_event.clear()
                    self._thread = threading.Thread(
                        target=self._run,
                        args=(self._stop_event,),
                        name="AudioSpectrumCapture",
                        daemon=True,
                    )
                    self._thread.start()
                capturing = True
            else:
                self._stop_event.set()
                thread_to_stop = self._thread
                self._thread = None
        if (
            thread_to_stop is not None
            and thread_to_stop.is_alive()
        ):
            thread_to_stop.join(timeout=1.0)
        return capturing

    def _run(self, stop_event: threading.Event) -> None:
        try:
            import soundcard as sc
        except (ImportError, OSError) as error:
            _LOGGER.exception("Sound capture could not be loaded.")
            self.capture_failed.emit(
                f"Sound capture is unavailable: {error}"
            )
            return

        try:
            speaker = sc.default_speaker()
            if speaker is None:
                raise RuntimeError("No output device is available.")
            microphone = sc.get_microphone(
                id=str(speaker.name),
                include_loopback=True,
            )
            if microphone is None:
                raise RuntimeError(
                    "No speaker loopback device is available."
                )
            window, bands = _build_analysis()
            levels = np.zeros(_BAND_COUNT, dtype=np.float64)
            with microphone.recorder(
                samplerate=_SAMPLE_RATE,
                channels=2,
                blocksize=_BLOCK_FRAMES,
            ) as recorder:
                while not stop_event.is_set():
                    data = recorder.record(numframes=_BLOCK_FRAMES)
                    if data is None or len(data) == 0:
                        continue
                    target = _analyze_block(data, window, bands)
                    rising = target > levels
                    smoothed = np.where(
                        rising,
                        levels + (target - levels) * _ATTACK,
                        levels + (target - levels) * _RELEASE,
                    )
                    levels = smoothed
                    levels[levels < _NOISE_FLOOR] = 0.0
                    self.levels_changed.emit(tuple(levels.tolist()))
        except Exception as error:  # noqa: BLE001
            _LOGGER.exception("Sound capture stopped unexpectedly.")
            self.capture_failed.emit(
                f"Sound capture stopped: {error}"
            )


_SERVICE: AudioSpectrumService | None = None


def get_audio_spectrum_service() -> AudioSpectrumService:
    global _SERVICE
    if _SERVICE is None:
        _SERVICE = AudioSpectrumService()
    return _SERVICE
