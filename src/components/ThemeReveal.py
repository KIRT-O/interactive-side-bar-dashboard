from collections.abc import Callable

from PySide6.QtCore import (
    QPointF,
    Property,
    QPropertyAnimation,
    Qt,
)
from PySide6.QtGui import QColor, QPainter, QPaintEvent, QRadialGradient
from PySide6.QtWidgets import QWidget

from src.services.ThemeService import ThemeService
from src.services.motion import (
    THEME_REVEAL_DURATION_MS,
    ui_easing_curve,
    widget_animations_enabled,
)

_OVERLAY_ATTRIBUTE = "_theme_reveal_overlay"
_MAX_ALPHA = 72


# Paints a soft accent wave that grows from the control that changed the
# theme, so the new colors read as one movement instead of a hard swap.
class _ThemeRevealOverlay(QWidget):
    def __init__(
        self,
        window: QWidget,
        theme_service: ThemeService,
        centre: QPointF,
    ) -> None:
        super().__init__(window)
        self._accent = theme_service.accent_color
        self._centre = centre
        self._radius = 0.0
        self._full_radius = self._radius_to_farthest_corner()
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setGeometry(window.rect())
        self._animation = QPropertyAnimation(
            self,
            b"reveal_radius",
            self,
        )
        self._animation.setDuration(THEME_REVEAL_DURATION_MS)
        self._animation.setEasingCurve(ui_easing_curve())
        self._animation.setStartValue(0.0)
        self._animation.setEndValue(self._full_radius)
        self._animation.finished.connect(self._release)

    @Property(float)
    def reveal_radius(self) -> float:
        return self._radius

    @reveal_radius.setter
    def reveal_radius(self, radius: float) -> None:
        self._radius = radius
        self.update()

    def start(self) -> None:
        self.show()
        self.raise_()
        self._animation.start()

    def cancel(self) -> None:
        self._animation.stop()
        self._release()

    def paintEvent(self, _event: QPaintEvent) -> None:
        if self._radius <= 0.0 or self._full_radius <= 0.0:
            return
        # The wave fades as it grows, so the end of the animation is calm.
        alpha = round(
            _MAX_ALPHA * (1.0 - self._radius / self._full_radius)
        )
        if alpha <= 0:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        red, green, blue = (
            self._accent.red(),
            self._accent.green(),
            self._accent.blue(),
        )
        gradient = QRadialGradient(self._centre, self._radius)
        gradient.setColorAt(0.0, QColor(red, green, blue, alpha))
        gradient.setColorAt(0.65, QColor(red, green, blue, alpha // 2))
        gradient.setColorAt(1.0, QColor(red, green, blue, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(gradient)
        painter.drawEllipse(self._centre, self._radius, self._radius)

    def _radius_to_farthest_corner(self) -> float:
        width = self.width()
        height = self.height()
        corners = (
            (0.0, 0.0),
            (float(width), 0.0),
            (0.0, float(height)),
            (float(width), float(height)),
        )
        return max(
            (
                ((x - self._centre.x()) ** 2)
                + ((y - self._centre.y()) ** 2)
                for x, y in corners
            )
        ) ** 0.5

    def _release(self) -> None:
        window = self.parentWidget()
        if (
            window is not None
            and getattr(window, _OVERLAY_ATTRIBUTE, None) is self
        ):
            setattr(window, _OVERLAY_ATTRIBUTE, None)
        self.hide()
        self.deleteLater()


def reveal_theme_change(
    window: QWidget,
    theme_service: ThemeService,
    apply_theme: Callable[[], None],
) -> None:
    """Applies a theme and lets its accent spread over the window.

    The wave starts at the control the user pressed, so every themed
    window shows the same change coming from the same place.
    """
    previous = getattr(window, _OVERLAY_ATTRIBUTE, None)
    if previous is not None:
        previous.cancel()

    apply_theme()
    if not widget_animations_enabled() or not window.isVisible():
        return

    origin = theme_service.change_origin
    centre = (
        window.mapFromGlobal(origin).toPointF()
        if origin is not None
        else QPointF(window.rect().center())
    )
    overlay = _ThemeRevealOverlay(window, theme_service, centre)
    setattr(window, _OVERLAY_ATTRIBUTE, overlay)
    overlay.start()
