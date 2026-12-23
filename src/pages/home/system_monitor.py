from collections import deque

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import (
    QCloseEvent,
    QResizeEvent,
    QShowEvent,
)
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from src.components.FloatingToolWindow import FloatingToolWindow
from src.pages.home.monitor_widgets import RingGauge, TrendChart, WaveMeter
from src.services.SystemMonitorService import (
    SystemMetrics,
    SystemMonitorService,
)
from src.services.ThemeService import ThemeService
from src.services.motion import (
    FLOATING_WINDOW_ENTER_DURATION_MS,
    METRIC_CARD_STAGGER_MS,
    widget_animations_enabled,
)


class _MetricCard(QFrame):
    def __init__(
        self,
        title: str,
        category: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("metricCard")
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )
        self.setMinimumHeight(232)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(14)

        header = QHBoxLayout()
        header.setSpacing(10)
        eyebrow = QLabel(category.upper(), self)
        eyebrow.setObjectName("metricCardEyebrow")
        header.addWidget(eyebrow)
        header.addStretch(1)
        self._state_label = QLabel("WAITING", self)
        self._state_label.setObjectName("metricCardState")
        self._state_label.setProperty("available", False)
        header.addWidget(self._state_label)
        self._available: bool | None = None
        layout.addLayout(header)

        title_label = QLabel(title, self)
        title_label.setObjectName("metricCardTitle")
        layout.addWidget(title_label)

        self.content_layout = QVBoxLayout()
        self.content_layout.setContentsMargins(0, 0, 0, 0)
        self.content_layout.setSpacing(12)
        layout.addLayout(self.content_layout, 1)

    def set_available(self, available: bool) -> None:
        if available == self._available:
            return
        self._available = available
        self._state_label.setText("LIVE" if available else "UNAVAILABLE")
        self._state_label.setProperty(
            "available",
            available,
        )
        self._state_label.style().unpolish(self._state_label)
        self._state_label.style().polish(self._state_label)


# Shows live hardware readings in a floating, translucent dashboard.
class HardwareInfoWindow(FloatingToolWindow):
    _CHART_SAMPLE_COUNT = 48
    _DEFAULT_SIZE = (1320, 840)
    _MINIMUM_SIZE = (600, 440)
    _USE_CONTENT_MINIMUM = False

    def __init__(
        self,
        theme_service: ThemeService,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(
            theme_service,
            "SYSTEM OVERVIEW",
            "Hardware Info",
            "STARTING",
            parent,
            window_id="home.hardware_info",
        )
        self.setObjectName("hardwareMonitorWindow")
        self.status_label.setObjectName("monitorLiveStatus")
        self.close_button.setObjectName("monitorCloseButton")
        self._live_status = self.status_label
        self._theme_service = theme_service
        self._cpu_history: deque[float] = deque(
            maxlen=self._CHART_SAMPLE_COUNT
        )
        self._network_history: deque[tuple[float, float]] = deque(
            maxlen=self._CHART_SAMPLE_COUNT
        )
        self._cards: list[QWidget] = []
        self._grid_columns = 0

        central_widget = self.content_widget
        root_layout = self.content_layout

        self._error_message = QLabel(central_widget)
        self._error_message.setObjectName("monitorError")
        self._error_message.setWordWrap(True)
        self._error_message.hide()
        root_layout.addWidget(self._error_message)

        self._scroll_area = QScrollArea(central_widget)
        self._scroll_area.setObjectName("metricsScroll")
        self._scroll_area.setWidgetResizable(True)
        self._scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll_area.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self._cards_container = QWidget(self._scroll_area)
        self._cards_container.setObjectName("metricsGrid")
        self._cards_grid = QGridLayout(self._cards_container)
        self._cards_grid.setContentsMargins(0, 0, 0, 0)
        self._cards_grid.setHorizontalSpacing(16)
        self._cards_grid.setVerticalSpacing(16)
        self._build_cards()
        self._card_entrance_effects: list[QGraphicsOpacityEffect] = []
        if widget_animations_enabled():
            for card in self._cards:
                effect = QGraphicsOpacityEffect(card)
                effect.setOpacity(0.0)
                card.setGraphicsEffect(effect)
                self._card_entrance_effects.append(effect)
        self._card_entrance_started = False
        self._scroll_area.setWidget(self._cards_container)
        root_layout.addWidget(self._scroll_area, 1)

        self._footer = QLabel(
            "Metrics are read locally from this device.",
            central_widget,
        )
        self._footer.setObjectName("monitorFooter")
        root_layout.addWidget(self._footer)

        self._monitor_service = SystemMonitorService(self)
        self._monitor_service.metrics_updated.connect(self._render_metrics)
        self._monitor_service.error_occurred.connect(self._show_error)
        self._theme_service.theme_changed.connect(
            self._refresh_theme_widgets
        )
        self._monitor_service.start()
        self._layout_cards()

    def show_floating(self, animate: bool = True) -> None:
        first_show = not self.isVisible()
        super().show_floating(animate=animate)
        if (
            first_show
            and not self._card_entrance_started
        ):
            self._card_entrance_started = True
            if not animate:
                for effect in self._card_entrance_effects:
                    effect.setOpacity(1.0)
                return
            for index, (card, effect) in enumerate(
                zip(self._cards, self._card_entrance_effects)
            ):
                if index == 0:
                    self._start_card_entrance(card, effect)
                    continue
                timer = QTimer(self)
                timer.setSingleShot(True)
                timer.timeout.connect(
                    lambda target_card=card,
                    target_effect=effect,
                    entrance_timer=timer: self._start_card_entrance(
                        target_card,
                        target_effect,
                        entrance_timer,
                    )
                )
                timer.start(index * METRIC_CARD_STAGGER_MS)

    def _start_card_entrance(
        self,
        card: QWidget,
        effect: QGraphicsOpacityEffect,
        timer: QTimer | None = None,
    ) -> None:
        animation = self._animate_opacity(
            effect,
            b"opacity",
            FLOATING_WINDOW_ENTER_DURATION_MS,
        )
        animation.finished.connect(
            lambda: QTimer.singleShot(
                0,
                card,
                lambda: self._release_card_effect(card, effect),
            )
        )
        if timer is not None:
            timer.deleteLater()

    @staticmethod
    def _release_card_effect(
        card: QWidget,
        effect: QGraphicsOpacityEffect,
    ) -> None:
        # Drop the effect after the entrance fade. A live opacity effect forces
        # every metrics repaint to render the card through an extra pixmap.
        if card.graphicsEffect() is effect:
            card.setGraphicsEffect(None)

    def _build_cards(self) -> None:
        cpu_card = _MetricCard("CPU", "Processor", self._cards_container)
        self._cpu_gauge = RingGauge("CPU utilization", self._theme_service)
        cpu_details = QVBoxLayout()
        cpu_details.setSpacing(10)
        self._cpu_frequency = self._add_stat(
            cpu_details,
            "Frequency",
            "cpuFrequency",
        )
        self._cpu_cores = self._add_stat(
            cpu_details,
            "Cores / threads",
            "cpuCores",
        )
        cpu_row = QHBoxLayout()
        cpu_row.setSpacing(12)
        cpu_row.addWidget(self._cpu_gauge, 0, Qt.AlignmentFlag.AlignVCenter)
        cpu_row.addLayout(cpu_details, 1)
        self._cpu_chart = TrendChart(self._theme_service, cpu_card)
        self._cpu_chart.setMinimumHeight(52)
        cpu_card.content_layout.addLayout(cpu_row)
        cpu_card.content_layout.addWidget(self._cpu_chart, 1)
        self._cpu_card = cpu_card

        gpu_card = _MetricCard("GPU", "Graphics", self._cards_container)
        self._gpu_gauge = RingGauge("GPU utilization", self._theme_service)
        self._gpu_name = QLabel("Waiting for GPU telemetry…", gpu_card)
        self._gpu_name.setObjectName("metricHint")
        self._gpu_name.setWordWrap(True)
        gpu_row = QHBoxLayout()
        gpu_row.setSpacing(12)
        gpu_row.addWidget(self._gpu_gauge, 0, Qt.AlignmentFlag.AlignVCenter)
        gpu_details = QVBoxLayout()
        gpu_details.setSpacing(8)
        gpu_details.addWidget(self._gpu_name)
        self._gpu_memory = self._add_stat(
            gpu_details,
            "Memory",
            "gpuMemory",
        )
        self._gpu_temperature = self._add_stat(
            gpu_details,
            "Temperature",
            "gpuTemperature",
        )
        gpu_row.addLayout(gpu_details, 1)
        gpu_card.content_layout.addLayout(gpu_row, 1)
        self._gpu_card = gpu_card

        memory_card = _MetricCard("Memory", "System", self._cards_container)
        self._memory_card = memory_card
        self._memory_wave = WaveMeter(self._theme_service, memory_card)
        memory_card.content_layout.addWidget(self._memory_wave, 1)
        self._memory_summary = QLabel("Collecting memory data…", memory_card)
        self._memory_summary.setObjectName("metricValue")
        memory_card.content_layout.addWidget(self._memory_summary)

        disk_card = _MetricCard("Disk", "System drive", self._cards_container)
        self._disk_card = disk_card
        self._disk_gauge = RingGauge("Disk space used", self._theme_service)
        disk_row = QHBoxLayout()
        disk_row.setSpacing(12)
        disk_row.addWidget(self._disk_gauge, 0, Qt.AlignmentFlag.AlignVCenter)
        disk_details = QVBoxLayout()
        disk_details.setSpacing(8)
        self._disk_mount = QLabel("Locating system drive…", disk_card)
        self._disk_mount.setObjectName("metricValue")
        self._disk_mount.setWordWrap(True)
        disk_details.addWidget(self._disk_mount)
        self._disk_used = self._add_stat(disk_details, "Used", "diskUsed")
        self._disk_free = self._add_stat(disk_details, "Free", "diskFree")
        disk_row.addLayout(disk_details, 1)
        disk_card.content_layout.addLayout(disk_row, 1)

        temperature_card = _MetricCard(
            "Temperature",
            "Thermal sensors",
            self._cards_container,
        )
        self._temperature_card = temperature_card
        self._system_temperature, self._system_temperature_bar = (
            self._add_temperature_row(temperature_card, "System sensor")
        )
        self._gpu_temperature_value, self._gpu_temperature_bar = (
            self._add_temperature_row(temperature_card, "GPU sensor")
        )
        self._temperature_hint = QLabel(
            "Temperatures appear when exposed by the OS or GPU driver.",
            temperature_card,
        )
        self._temperature_hint.setObjectName("metricHint")
        self._temperature_hint.setWordWrap(True)
        temperature_card.content_layout.addStretch(1)
        temperature_card.content_layout.addWidget(self._temperature_hint)

        network_card = _MetricCard(
            "Network",
            "Live traffic",
            self._cards_container,
        )
        self._network_card = network_card
        rates = QHBoxLayout()
        rates.setSpacing(18)
        self._download_rate = self._add_rate(
            rates,
            "DOWNLOAD",
            "networkDownload",
        )
        self._upload_rate = self._add_rate(
            rates,
            "UPLOAD",
            "networkUpload",
        )
        network_card.content_layout.addLayout(rates)
        self._network_chart = TrendChart(self._theme_service, network_card)
        self._network_chart.setMinimumHeight(70)
        network_card.content_layout.addWidget(self._network_chart, 1)
        self._network_totals = QLabel(
            "Totals will appear after the first sample.",
            network_card,
        )
        self._network_totals.setObjectName("metricHint")
        network_card.content_layout.addWidget(self._network_totals)

        self._cards = [
            cpu_card,
            gpu_card,
            memory_card,
            disk_card,
            temperature_card,
            network_card,
        ]
        for card in self._cards:
            card.setParent(self._cards_container)

    @staticmethod
    def _add_stat(
        layout: QVBoxLayout,
        label_text: str,
        object_name: str,
    ) -> QLabel:
        row = QHBoxLayout()
        row.setSpacing(8)
        label = QLabel(label_text)
        label.setObjectName("metricLabel")
        value = QLabel("—")
        value.setObjectName(object_name)
        value.setAlignment(Qt.AlignmentFlag.AlignRight)
        value.setAccessibleName(label_text)
        row.addWidget(label, 1)
        row.addWidget(value)
        layout.addLayout(row)
        return value

    @staticmethod
    def _add_temperature_row(
        card: _MetricCard,
        label_text: str,
    ) -> tuple[QLabel, QProgressBar]:
        row = QVBoxLayout()
        row.setSpacing(7)
        heading = QHBoxLayout()
        label = QLabel(label_text, card)
        label.setObjectName("metricLabel")
        value = QLabel("Unavailable", card)
        value.setObjectName("temperatureValue")
        heading.addWidget(label)
        heading.addStretch(1)
        heading.addWidget(value)
        row.addLayout(heading)

        bar = QProgressBar(card)
        bar.setObjectName("temperatureBar")
        bar.setRange(0, 110)
        bar.setTextVisible(False)
        bar.setValue(0)
        row.addWidget(bar)
        card.content_layout.addLayout(row)
        return value, bar

    @staticmethod
    def _add_rate(
        layout: QHBoxLayout,
        label_text: str,
        object_name: str,
    ) -> QLabel:
        column = QVBoxLayout()
        column.setSpacing(4)
        label = QLabel(label_text)
        label.setObjectName("metricCardEyebrow")
        value = QLabel("—")
        value.setObjectName(object_name)
        column.addWidget(label)
        column.addWidget(value)
        layout.addLayout(column, 1)
        return value

    def _layout_cards(self) -> None:
        width = self._scroll_area.viewport().width()
        columns = 3 if width >= 1120 else 2 if width >= 720 else 1
        if columns == self._grid_columns:
            return

        self._grid_columns = columns
        for card in self._cards:
            self._cards_grid.removeWidget(card)
        for index, card in enumerate(self._cards):
            self._cards_grid.addWidget(card, index // columns, index % columns)
        for column in range(3):
            self._cards_grid.setColumnStretch(
                column,
                1 if column < columns else 0,
            )
        for row in range(6):
            self._cards_grid.setRowStretch(row, 1 if row < 6 // columns else 0)

    def _render_metrics(self, metrics: SystemMetrics) -> None:
        self._error_message.hide()
        self._live_status.setText("LIVE · UPDATED JUST NOW")

        self._cpu_card.set_available(True)
        self._cpu_gauge.set_value(metrics.cpu_percent)
        self._cpu_frequency.setText(
            self._format_frequency(metrics.cpu_frequency_mhz)
        )
        self._cpu_cores.setText(
            f"{metrics.cpu_cores} / {metrics.cpu_threads}"
        )
        self._cpu_history.append(metrics.cpu_percent)
        self._cpu_chart.set_series(self._cpu_history, 100)

        gpu_available = any(
            value is not None
            for value in (
                metrics.gpu_percent,
                metrics.gpu_memory_used_mb,
                metrics.gpu_memory_total_mb,
                metrics.gpu_temperature_c,
            )
        )
        self._gpu_card.set_available(gpu_available)
        self._gpu_gauge.set_value(metrics.gpu_percent)
        self._gpu_name.setText(
            (
                metrics.gpu_name
                if gpu_available or metrics.gpu_name is None
                else f"{metrics.gpu_name} · telemetry unavailable"
            )
            if metrics.gpu_name is not None
            else "No supported GPU telemetry provider was detected."
        )
        self._gpu_memory.setText(
            self._format_gpu_memory(
                metrics.gpu_memory_used_mb,
                metrics.gpu_memory_total_mb,
            )
        )
        self._gpu_temperature.setText(
            self._format_temperature(metrics.gpu_temperature_c)
        )

        self._memory_wave.set_value(metrics.memory_percent)
        self._memory_card.set_available(True)
        self._memory_summary.setText(
            f"{self._format_bytes(metrics.memory_used_bytes)} used  /  "
            f"{self._format_bytes(metrics.memory_total_bytes)} total"
        )

        self._disk_gauge.set_value(metrics.disk_percent)
        self._disk_card.set_available(True)
        self._disk_mount.setText(metrics.disk_mount)
        self._disk_used.setText(self._format_bytes(metrics.disk_used_bytes))
        free_bytes = max(0, metrics.disk_total_bytes - metrics.disk_used_bytes)
        self._disk_free.setText(self._format_bytes(free_bytes))

        system_temperature_available = metrics.system_temperature_c is not None
        gpu_temperature_available = metrics.gpu_temperature_c is not None
        self._system_temperature.setText(
            self._format_temperature(metrics.system_temperature_c)
        )
        self._gpu_temperature_value.setText(
            self._format_temperature(metrics.gpu_temperature_c)
        )
        self._system_temperature_bar.setValue(
            self._temperature_bar_value(metrics.system_temperature_c)
        )
        self._gpu_temperature_bar.setValue(
            self._temperature_bar_value(metrics.gpu_temperature_c)
        )
        self._system_temperature_bar.setVisible(system_temperature_available)
        self._gpu_temperature_bar.setVisible(gpu_temperature_available)
        self._temperature_hint.setText(
            "No temperature sensors are exposed by this system."
            if not system_temperature_available
            and not gpu_temperature_available
            else "Sensor values are reported by the OS and GPU driver."
        )
        self._temperature_card.set_available(
            system_temperature_available or gpu_temperature_available
        )

        self._download_rate.setText(
            self._format_rate(metrics.download_bytes_per_second)
        )
        self._network_card.set_available(True)
        self._upload_rate.setText(
            self._format_rate(metrics.upload_bytes_per_second)
        )
        self._network_totals.setText(
            f"Received {self._format_bytes(metrics.received_total_bytes)}"
            f"   ·   Sent {self._format_bytes(metrics.sent_total_bytes)}"
        )
        self._network_history.append(
            (
                metrics.download_bytes_per_second,
                metrics.upload_bytes_per_second,
            )
        )
        peak_rate = max(
            1024.0,
            max(
                max(download, upload)
                for download, upload in self._network_history
            ),
        )
        self._network_chart.set_series(
            [download for download, _upload in self._network_history],
            peak_rate,
            [upload for _download, upload in self._network_history],
        )

    def _show_error(self, message: str) -> None:
        self._live_status.setText("METRICS INTERRUPTED")
        self._error_message.setText(
            f"System metrics could not be refreshed: {message}"
        )
        self._error_message.show()

    def _refresh_theme_widgets(self, _theme_key: str) -> None:
        self._cpu_gauge.update()
        self._gpu_gauge.update()
        self._memory_wave.update()
        self._cpu_chart.update()
        self._network_chart.update()

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._layout_cards()
        QTimer.singleShot(0, self._layout_cards)

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        self._layout_cards()
        QTimer.singleShot(0, self._layout_cards)

    def closeEvent(self, event: QCloseEvent) -> None:
        self._monitor_service.stop()
        super().closeEvent(event)

    @staticmethod
    def _format_bytes(value: int) -> str:
        units = ("B", "KB", "MB", "GB", "TB")
        amount = float(value)
        for unit in units:
            if amount < 1024 or unit == units[-1]:
                if unit == "B":
                    return f"{int(amount)} B"
                return f"{amount:.1f} {unit}"
            amount /= 1024
        return f"{amount:.1f} TB"

    @classmethod
    def _format_rate(cls, value: float) -> str:
        return f"{cls._format_bytes(int(value))}/s"

    @classmethod
    def _format_gpu_memory(
        cls,
        used_mb: float | None,
        total_mb: float | None,
    ) -> str:
        if used_mb is None or total_mb is None:
            return "Unavailable"
        return (
            f"{cls._format_bytes(int(used_mb * 1024 * 1024))} / "
            f"{cls._format_bytes(int(total_mb * 1024 * 1024))}"
        )

    @staticmethod
    def _format_temperature(value: float | None) -> str:
        return f"{value:.0f}°C" if value is not None else "Unavailable"

    @staticmethod
    def _temperature_bar_value(value: float | None) -> int:
        return max(0, min(round(value), 110)) if value is not None else 0

    @staticmethod
    def _format_frequency(value_mhz: float | None) -> str:
        if value_mhz is None:
            return "Unavailable"
        return (
            f"{value_mhz / 1000:.2f} GHz"
            if value_mhz >= 1000
            else f"{value_mhz:.0f} MHz"
        )
