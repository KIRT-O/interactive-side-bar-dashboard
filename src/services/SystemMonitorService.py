import csv
import logging
import math
import os
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import psutil
from PySide6.QtCore import QObject, QRunnable, QThreadPool, QTimer, Signal, Slot


@dataclass(frozen=True)
class SystemMetrics:
    cpu_percent: float
    cpu_frequency_mhz: float | None
    cpu_cores: int
    cpu_threads: int
    gpu_name: str | None
    gpu_percent: float | None
    gpu_memory_used_mb: float | None
    gpu_memory_total_mb: float | None
    gpu_temperature_c: float | None
    memory_percent: float
    memory_used_bytes: int
    memory_total_bytes: int
    disk_percent: float
    disk_used_bytes: int
    disk_total_bytes: int
    disk_mount: str
    system_temperature_c: float | None
    download_bytes_per_second: float
    upload_bytes_per_second: float
    received_total_bytes: int
    sent_total_bytes: int


@dataclass(frozen=True)
class _GpuMetrics:
    name: str
    utilization_percent: float | None
    memory_used_mb: float | None
    memory_total_mb: float | None
    temperature_c: float | None


class _NetworkCounters(Protocol):
    bytes_recv: int
    bytes_sent: int


class _SystemMetricsReader:
    def __init__(self) -> None:
        try:
            psutil.cpu_percent(interval=None)
        except (OSError, psutil.Error) as error:
            logging.debug("CPU usage baseline is unavailable: %s", error)
        self._previous_network: _NetworkCounters | None = None
        self._previous_sample_time: float | None = None
        self._nvidia_smi = self._find_nvidia_smi()

    def read(self) -> SystemMetrics:
        now = time.monotonic()
        network = psutil.net_io_counters()
        if network is None:
            raise RuntimeError("Network counters are unavailable.")

        previous_network = self._previous_network
        previous_time = self._previous_sample_time
        elapsed = (
            max(now - previous_time, 0.001)
            if previous_time is not None
            else 1.0
        )
        download_rate = (
            max(0, network.bytes_recv - previous_network.bytes_recv) / elapsed
            if previous_network is not None
            else 0.0
        )
        upload_rate = (
            max(0, network.bytes_sent - previous_network.bytes_sent) / elapsed
            if previous_network is not None
            else 0.0
        )
        self._previous_network = network
        self._previous_sample_time = now

        memory = psutil.virtual_memory()
        disk_mount = Path.home().anchor or str(Path.home())
        disk = psutil.disk_usage(disk_mount)
        cpu_frequency = psutil.cpu_freq()
        gpu = self._read_gpu_metrics()

        return SystemMetrics(
            cpu_percent=psutil.cpu_percent(interval=None),
            cpu_frequency_mhz=(
                cpu_frequency.current if cpu_frequency is not None else None
            ),
            cpu_cores=psutil.cpu_count(logical=False)
            or psutil.cpu_count(logical=True)
            or 1,
            cpu_threads=psutil.cpu_count(logical=True) or 1,
            gpu_name=gpu.name if gpu is not None else None,
            gpu_percent=(
                gpu.utilization_percent if gpu is not None else None
            ),
            gpu_memory_used_mb=(
                gpu.memory_used_mb if gpu is not None else None
            ),
            gpu_memory_total_mb=(
                gpu.memory_total_mb if gpu is not None else None
            ),
            gpu_temperature_c=(
                gpu.temperature_c if gpu is not None else None
            ),
            memory_percent=memory.percent,
            memory_used_bytes=memory.used,
            memory_total_bytes=memory.total,
            disk_percent=disk.percent,
            disk_used_bytes=disk.used,
            disk_total_bytes=disk.total,
            disk_mount=disk_mount,
            system_temperature_c=self._read_system_temperature(),
            download_bytes_per_second=download_rate,
            upload_bytes_per_second=upload_rate,
            received_total_bytes=network.bytes_recv,
            sent_total_bytes=network.bytes_sent,
        )

    def _read_gpu_metrics(self) -> _GpuMetrics | None:
        if self._nvidia_smi is None:
            return None

        try:
            result = subprocess.run(
                [
                    self._nvidia_smi,
                    "--query-gpu=name,utilization.gpu,memory.used,"
                    "memory.total,temperature.gpu",
                    "--format=csv,noheader,nounits",
                ],
                capture_output=True,
                check=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                text=True,
                timeout=0.8,
            )
        except (OSError, subprocess.SubprocessError) as error:
            logging.debug("GPU telemetry is unavailable: %s", error)
            return None

        if result.returncode != 0:
            logging.debug(
                "GPU telemetry command failed: %s", result.stderr.strip()
            )
            return None

        try:
            row = next(csv.reader(result.stdout.splitlines()))
            if len(row) != 5:
                raise ValueError("Unexpected GPU telemetry output.")
            return _GpuMetrics(
                name=row[0].strip(),
                utilization_percent=self._parse_optional_number(row[1]),
                memory_used_mb=self._parse_optional_number(row[2]),
                memory_total_mb=self._parse_optional_number(row[3]),
                temperature_c=self._parse_optional_number(row[4]),
            )
        except (StopIteration, csv.Error, ValueError) as error:
            logging.warning("Could not parse GPU telemetry: %s", error)
            return None

    @staticmethod
    def _parse_optional_number(value: str) -> float | None:
        value = value.strip()
        if value.casefold() in {"n/a", "not supported"}:
            return None
        number = float(value)
        return number if math.isfinite(number) else None

    @staticmethod
    def _read_system_temperature() -> float | None:
        try:
            sensors = psutil.sensors_temperatures()
        except (AttributeError, NotImplementedError) as error:
            logging.debug("System temperature sensors are unavailable: %s", error)
            return None
        except (OSError, psutil.Error) as error:
            logging.debug("Could not read system temperature sensors: %s", error)
            return None

        readings = (
            reading.current
            for name, entries in sensors.items()
            if not any(
                token in name.casefold()
                for token in ("gpu", "nvidia", "amdgpu")
            )
            for reading in entries
            if reading.current is not None
            and math.isfinite(reading.current)
        )
        return max(readings, default=None)

    @staticmethod
    def _find_nvidia_smi() -> str | None:
        executable = shutil.which("nvidia-smi")
        if executable is not None:
            return executable
        if os.name != "nt":
            return None

        for environment_key in ("ProgramW6432", "ProgramFiles"):
            program_files = os.environ.get(environment_key)
            if program_files is None:
                continue
            candidate = (
                Path(program_files)
                / "NVIDIA Corporation"
                / "NVSMI"
                / "nvidia-smi.exe"
            )
            if candidate.is_file():
                return str(candidate)
        return None


class _MetricsTaskSignals(QObject):
    completed = Signal(object)
    failed = Signal(str)


class _MetricsTask(QRunnable):
    def __init__(self, reader: _SystemMetricsReader) -> None:
        super().__init__()
        self.setAutoDelete(False)
        self.signals = _MetricsTaskSignals()
        self._reader = reader

    def run(self) -> None:
        try:
            metrics = self._reader.read()
        except (OSError, psutil.Error, RuntimeError) as error:
            logging.exception("Unable to read system metrics.")
            self.signals.failed.emit(str(error))
            return
        self.signals.completed.emit(metrics)


# Polls hardware metrics off the UI thread and delivers immutable snapshots.
class SystemMonitorService(QObject):
    metrics_updated = Signal(object)
    error_occurred = Signal(str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._reader = _SystemMetricsReader()
        self._thread_pool = QThreadPool(self)
        self._thread_pool.setMaxThreadCount(1)
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._queue_refresh)
        self._active_task: _MetricsTask | None = None

    def start(self) -> None:
        if self._timer.isActive():
            return
        self._timer.start()
        self._queue_refresh()

    def stop(self) -> None:
        self._timer.stop()
        self._thread_pool.waitForDone()
        self._active_task = None

    @Slot()
    def _queue_refresh(self) -> None:
        if self._active_task is not None:
            return
        task = _MetricsTask(self._reader)
        task.signals.completed.connect(self._handle_metrics)
        task.signals.failed.connect(self._handle_error)
        self._active_task = task
        self._thread_pool.start(task)

    @Slot(object)
    def _handle_metrics(self, metrics: SystemMetrics) -> None:
        self._active_task = None
        self.metrics_updated.emit(metrics)

    @Slot(str)
    def _handle_error(self, message: str) -> None:
        self._active_task = None
        self.error_occurred.emit(message)
