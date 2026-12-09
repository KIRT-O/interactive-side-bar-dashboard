import math
from collections.abc import Sequence

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPaintEvent,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import QSizePolicy, QWidget

from src.services.ThemeService import ThemeService


class RingGauge(QWidget):
    def __init__(
        self,
        accessible_name: str,
        theme_service: ThemeService,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._theme_service = theme_service
        self._value: float | None = None
        self.setAccessibleName(accessible_name)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setFixedSize(132, 132)

    def set_value(self, value: float | None) -> None:
        self._value = (
            max(0.0, min(value, 100.0)) if value is not None else None
        )
        self.setAccessibleDescription(
            f"{self._value:.0f} percent"
            if self._value is not None
            else "Usage unavailable"
        )
        self.update()

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(12, 12, -12, -12)
        painter.setPen(
            QPen(
                QColor(44, 53, 74),
                10,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
            )
        )
        painter.drawArc(rect, 225 * 16, -270 * 16)

        if self._value is not None and self._value > 0:
            painter.setPen(
                QPen(
                    self._theme_service.accent_color,
                    10,
                    Qt.PenStyle.SolidLine,
                    Qt.PenCapStyle.RoundCap,
                )
            )
            painter.drawArc(
                rect,
                225 * 16,
                -round(270 * 16 * self._value / 100),
            )

        painter.setPen(QColor("#EEF3F8"))
        font = painter.font()
        font.setPointSize(21)
        font.setWeight(QFont.Weight.Bold)
        painter.setFont(font)
        value_text = (
            f"{self._value:.0f}%"
            if self._value is not None
            else "—"
        )
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, value_text)


class WaveMeter(QWidget):
    def __init__(
        self,
        theme_service: ThemeService,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._theme_service = theme_service
        self._value: float | None = None
        self.setAccessibleName("Memory usage wave")
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )
        self.setMinimumHeight(116)

    def sizeHint(self) -> QSize:
        return QSize(300, 144)

    def set_value(self, value: float | None) -> None:
        self._value = (
            max(0.0, min(value, 100.0)) if value is not None else None
        )
        self.setAccessibleDescription(
            f"{self._value:.0f} percent memory used"
            if self._value is not None
            else "Memory usage unavailable"
        )
        self.update()

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        clip = QPainterPath()
        clip.addRoundedRect(rect, 16, 16)
        painter.setClipPath(clip)
        painter.fillPath(clip, QColor(15, 20, 35, 190))

        if self._value is None:
            painter.setPen(QColor("#9CAABD"))
            painter.drawText(
                rect,
                Qt.AlignmentFlag.AlignCenter,
                "Memory data unavailable",
            )
            return

        waterline = rect.bottom() - rect.height() * self._value / 100
        amplitude = min(7.0, rect.height() * 0.035)
        wave = QPainterPath()
        wave.moveTo(rect.left(), rect.bottom())
        wave.lineTo(rect.left(), waterline)
        steps = max(24, int(rect.width() / 4))
        for step in range(steps + 1):
            x = rect.left() + rect.width() * step / steps
            y = waterline + math.sin(step / steps * math.tau * 1.4) * amplitude
            wave.lineTo(x, y)
        wave.lineTo(rect.right(), rect.bottom())
        wave.closeSubpath()

        accent = self._theme_service.accent_color
        fill = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        fill.setColorAt(0, QColor(accent.red(), accent.green(), accent.blue(), 148))
        fill.setColorAt(1, QColor(accent.red(), accent.green(), accent.blue(), 45))
        painter.fillPath(wave, fill)

        painter.setPen(
            QPen(
                QColor(accent.red(), accent.green(), accent.blue(), 190),
                1.5,
            )
        )
        wave_top = QPainterPath()
        wave_top.moveTo(rect.left(), waterline)
        for step in range(steps + 1):
            x = rect.left() + rect.width() * step / steps
            y = waterline + math.sin(step / steps * math.tau * 1.4) * amplitude
            wave_top.lineTo(x, y)
        painter.drawPath(wave_top)

        painter.setClipping(False)
        painter.setPen(QColor("#F1F6FC"))
        font = painter.font()
        font.setPointSize(24)
        font.setWeight(QFont.Weight.Bold)
        painter.setFont(font)
        painter.drawText(
            rect.adjusted(0, 0, 0, -13),
            Qt.AlignmentFlag.AlignCenter,
            f"{self._value:.0f}%",
        )


class TrendChart(QWidget):
    def __init__(
        self,
        theme_service: ThemeService,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._theme_service = theme_service
        self._primary: tuple[float, ...] = ()
        self._secondary: tuple[float, ...] = ()
        self._maximum = 100.0
        self.setAccessibleName("Recent usage chart")
        self.setMinimumHeight(54)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )

    def set_series(
        self,
        primary: Sequence[float],
        maximum: float,
        secondary: Sequence[float] = (),
    ) -> None:
        self._primary = tuple(primary)
        self._secondary = tuple(secondary)
        self._maximum = max(maximum, 1.0)
        self.update()

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(1, 5, -1, -5)
        grid_pen = QPen(QColor(49, 58, 77), 1)
        grid_pen.setStyle(Qt.PenStyle.DotLine)
        painter.setPen(grid_pen)
        for fraction in (0.25, 0.5, 0.75):
            y = rect.top() + rect.height() * fraction
            painter.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))

        if self._primary:
            accent = self._theme_service.accent_color
            self._draw_series(painter, rect, self._primary, accent, True)
        if self._secondary:
            secondary_color = self._theme_service.accent_color.lighter(155)
            self._draw_series(
                painter,
                rect,
                self._secondary,
                secondary_color,
                False,
            )

    def _draw_series(
        self,
        painter: QPainter,
        rect: QRectF,
        values: Sequence[float],
        color: QColor,
        fill: bool,
    ) -> None:
        if not values:
            return
        path = QPainterPath()
        for index, value in enumerate(values):
            x = (
                rect.left()
                if len(values) == 1
                else rect.left() + rect.width() * index / (len(values) - 1)
            )
            fraction = max(0.0, min(value / self._maximum, 1.0))
            y = rect.bottom() - rect.height() * fraction
            if index == 0:
                path.moveTo(x, y)
            else:
                path.lineTo(x, y)

        if fill:
            area = QPainterPath(path)
            area.lineTo(rect.right(), rect.bottom())
            area.lineTo(rect.left(), rect.bottom())
            area.closeSubpath()
            fill_color = QColor(color)
            fill_color.setAlpha(32)
            painter.fillPath(area, fill_color)

        painter.setPen(
            QPen(color, 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        )
        painter.drawPath(path)
