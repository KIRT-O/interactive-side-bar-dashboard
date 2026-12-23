from PySide6.QtCore import (
    QChildEvent,
    QEvent,
    QObject,
    QPoint,
    QPointF,
    QRect,
    Qt,
    QTimer,
)
from PySide6.QtGui import (
    QColor,
    QCursor,
    QMouseEvent,
    QPaintEvent,
    QPainter,
    QPainterPath,
    QPixmap,
    QRadialGradient,
)
from PySide6.QtWidgets import QWidget

from src.services.ThemeService import ThemeService

SPOTLIGHT_RADIUS = 180
_SPOTLIGHT_PIXMAP_LIMIT = 16
_SPOTLIGHT_PIXMAPS: dict[tuple[int, int, int, int, int], QPixmap] = {}


# The glow depends only on the accent color and the radius, so it is rendered
# once and reused for every pointer move and repaint.
def _spotlight_pixmap(color: QColor, radius: int, ratio: float) -> QPixmap:
    key = (
        color.red(),
        color.green(),
        color.blue(),
        radius,
        round(ratio * 100),
    )
    cached = _SPOTLIGHT_PIXMAPS.get(key)
    if cached is not None:
        return cached

    size = max(1, round(radius * 2 * ratio))
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    pixmap.setDevicePixelRatio(ratio)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    glow = QRadialGradient(
        QPointF(radius, radius),
        radius,
    )
    center = QColor(color)
    center.setAlpha(24)
    edge = QColor(color)
    edge.setAlpha(0)
    glow.setColorAt(0, center)
    glow.setColorAt(
        0.55,
        QColor(center.red(), center.green(), center.blue(), 10),
    )
    glow.setColorAt(1, edge)
    painter.fillRect(0, 0, radius * 2, radius * 2, glow)
    painter.end()

    if len(_SPOTLIGHT_PIXMAPS) >= _SPOTLIGHT_PIXMAP_LIMIT:
        _SPOTLIGHT_PIXMAPS.clear()
    _SPOTLIGHT_PIXMAPS[key] = pixmap
    return pixmap


def spotlight_damage_rect(
    widget: QWidget,
    previous_position: QPoint | None,
    position: QPoint | None,
) -> QRect:
    if previous_position == position:
        return QRect()

    damage = QRect()
    for point in (previous_position, position):
        if point is None:
            continue
        point_damage = QRect(
            point.x() - SPOTLIGHT_RADIUS,
            point.y() - SPOTLIGHT_RADIUS,
            SPOTLIGHT_RADIUS * 2,
            SPOTLIGHT_RADIUS * 2,
        )
        damage = (
            point_damage if damage.isNull() else damage.united(point_damage)
        )
    return damage.intersected(widget.rect())


def paint_cursor_spotlight(
    widget: QWidget,
    position: QPoint | None,
    color: QColor,
    corner_radius: int = 24,
) -> None:
    if position is None:
        return

    clip = QPainterPath()
    clip.addRoundedRect(widget.rect(), corner_radius, corner_radius)
    painter = QPainter(widget)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setClipPath(clip)
    painter.setCompositionMode(
        QPainter.CompositionMode.CompositionMode_Screen
    )
    glow = _spotlight_pixmap(
        color,
        SPOTLIGHT_RADIUS,
        widget.devicePixelRatioF(),
    )
    painter.drawPixmap(
        QPointF(
            position.x() - SPOTLIGHT_RADIUS,
            position.y() - SPOTLIGHT_RADIUS,
        ),
        glow,
    )
    painter.end()


# Adds the themed cursor glow to floating windows and standalone dialogs.
class CursorSpotlightOverlay(QWidget):
    def __init__(
        self,
        root_widget: QWidget,
        surface: QWidget,
        theme_service: ThemeService,
        corner_radius: int = 24,
    ) -> None:
        super().__init__(surface)
        self.setObjectName("cursorSpotlightOverlay")
        self._root_widget = root_widget
        self._corner_radius = corner_radius
        self._theme_service = theme_service
        self._spotlight_position: QPoint | None = None
        self._spotlight_enabled = theme_service.spotlight_enabled
        self._spotlight_color = theme_service.accent_color
        self._watched_widgets: list[QWidget] = []
        self._watch_timer = QTimer(self)
        self._watch_timer.setSingleShot(True)
        self._watch_timer.timeout.connect(self._watch_widget_tree)

        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setGeometry(surface.rect())
        self.lower()
        self._watch_widget_tree()
        theme_service.theme_changed.connect(self._update_theme)

    @property
    def spotlight_position(self) -> QPoint | None:
        if self._spotlight_position is None:
            return None
        return QPoint(self._spotlight_position)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if (
            event.type() == QEvent.Type.ChildAdded
            and isinstance(event, QChildEvent)
            and isinstance(event.child(), QWidget)
        ):
            if not self._watch_timer.isActive():
                self._watch_timer.start(0)
        elif (
            event.type() == QEvent.Type.Resize
            and watched is self.parentWidget()
            and isinstance(watched, QWidget)
        ):
            self.setGeometry(watched.rect())
        elif (
            event.type() == QEvent.Type.MouseMove
            and isinstance(event, QMouseEvent)
        ):
            self._set_global_position(event.globalPosition().toPoint())
        elif event.type() == QEvent.Type.Leave:
            self._set_global_position(QCursor.pos())
        return super().eventFilter(watched, event)

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        paint_cursor_spotlight(
            self,
            self._spotlight_position,
            self._spotlight_color,
            self._corner_radius,
        )

    def _watch_widget_tree(self) -> None:
        self._watch_widget(self._root_widget)

    def _watch_widget(self, widget: QWidget) -> None:
        if widget is self:
            return
        if widget not in self._watched_widgets:
            self._watched_widgets.append(widget)
            widget.setMouseTracking(True)
            widget.installEventFilter(self)
        for child in widget.children():
            if isinstance(child, QWidget):
                self._watch_widget(child)

    def _set_global_position(self, global_position: QPoint) -> None:
        if not self._spotlight_enabled:
            return
        local_position = self.mapFromGlobal(global_position)
        position = (
            local_position
            if self.rect().contains(local_position)
            else None
        )
        if position == self._spotlight_position:
            return

        damage = spotlight_damage_rect(
            self,
            self._spotlight_position,
            position,
        )
        self._spotlight_position = position
        if not damage.isNull():
            self.update(damage)

    def _update_theme(self, _theme_key: str = "") -> None:
        self._spotlight_enabled = self._theme_service.spotlight_enabled
        self._spotlight_color = self._theme_service.accent_color
        if not self._spotlight_enabled:
            self._spotlight_position = None
        self.update()
