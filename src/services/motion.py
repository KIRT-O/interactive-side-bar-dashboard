from PySide6.QtCore import (
    QEasingCurve,
    QObject,
    QPointF,
    QPropertyAnimation,
    QTimer,
)
from PySide6.QtWidgets import (
    QApplication,
    QGraphicsOpacityEffect,
    QStyle,
    QWidget,
)

PANEL_EXPAND_DURATION_MS = 220
PANEL_COLLAPSE_DURATION_MS = 160
ICON_FEEDBACK_DURATION_MS = 120
PAGE_TRANSITION_DURATION_MS = 180
FLOATING_WINDOW_ENTER_DURATION_MS = 220
METRIC_CARD_STAGGER_MS = 45
FEEDBACK_FADE_DURATION_MS = 150
THEME_REVEAL_DURATION_MS = 360


def widget_animations_enabled() -> bool:
    application = QApplication.instance()
    return application is not None and bool(
        application.style().styleHint(QStyle.StyleHint.SH_Widget_Animate)
    )


def hover_animations_enabled() -> bool:
    application = QApplication.instance()
    return (
        widget_animations_enabled()
        and application is not None
        and application.styleHints().useHoverEffects()
    )


def ui_easing_curve() -> QEasingCurve:
    curve = QEasingCurve(QEasingCurve.Type.BezierSpline)
    curve.addCubicBezierSegment(
        QPointF(0.23, 1.0),
        QPointF(0.32, 1.0),
        QPointF(1.0, 1.0),
    )
    return curve


def create_opacity_animation(
    target: QObject,
    property_name: bytes,
    parent: QObject,
    duration_ms: int,
) -> QPropertyAnimation:
    animation = QPropertyAnimation(target, property_name, parent)
    animation.setDuration(duration_ms)
    animation.setStartValue(0.0)
    animation.setEndValue(1.0)
    animation.setEasingCurve(ui_easing_curve())
    return animation


def fade_in_widget(
    widget: QWidget,
    owner: QObject,
    duration_ms: int,
) -> QPropertyAnimation:
    """Fades a widget in and drops the graphics effect when it finishes."""
    effect = QGraphicsOpacityEffect(widget)
    effect.setOpacity(0.0)
    widget.setGraphicsEffect(effect)
    animation = create_opacity_animation(
        effect,
        b"opacity",
        owner,
        duration_ms,
    )
    animation.finished.connect(
        lambda: _release_fade(widget, effect, animation)
    )
    animation.start()
    return animation


def _release_fade(
    widget: QWidget,
    effect: QGraphicsOpacityEffect,
    animation: QPropertyAnimation,
) -> None:
    animation.deleteLater()
    # The effect owns the animation target, so remove it after the signal
    # returns and the animation can no longer read from it.
    QTimer.singleShot(0, lambda: _drop_effect(widget, effect))


def _drop_effect(
    widget: QWidget,
    effect: QGraphicsOpacityEffect,
) -> None:
    if widget.graphicsEffect() is effect:
        widget.setGraphicsEffect(None)
