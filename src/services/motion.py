from PySide6.QtCore import (
    QEasingCurve,
    QObject,
    QPointF,
    QPropertyAnimation,
)
from PySide6.QtWidgets import QApplication, QStyle

PANEL_EXPAND_DURATION_MS = 220
PANEL_COLLAPSE_DURATION_MS = 160
ICON_FEEDBACK_DURATION_MS = 120
PAGE_TRANSITION_DURATION_MS = 180
FLOATING_WINDOW_ENTER_DURATION_MS = 220
METRIC_CARD_STAGGER_MS = 45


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
