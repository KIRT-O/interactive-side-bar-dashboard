from collections.abc import Callable, Mapping

from PySide6.QtCore import (
    QEvent,
    QObject,
    QPoint,
    QPointF,
    QPropertyAnimation,
    QRectF,
    QSize,
    Qt,
)
from PySide6.QtGui import (
    QColor,
    QIcon,
    QMouseEvent,
    QPainter,
    QPaintEvent,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
    QTransform,
)
from PySide6.QtWidgets import (
    QBoxLayout,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QLayout,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from src.app._SidebarDragHandle import _SidebarDragHandle
from src.components.AnimatedIconButton import AnimatedIconButton
from src.components.CursorSpotlight import (
    paint_cursor_spotlight,
    spotlight_damage_rect,
)
from src.services.SidebarPlacementService import SidebarPlacementService
from src.services.ThemeService import ThemeService
from src.services.WindowSessionService import get_window_session
from src.services.motion import (
    PAGE_TRANSITION_DURATION_MS,
    create_opacity_animation,
    hover_animations_enabled,
    ui_easing_curve,
    widget_animations_enabled,
)


# Builds the rounded navigation rail and its placeholder page panel.
class Sidebar(QWidget):
    _RAIL_WIDTH = 48
    _EXPANDED_RAIL_WIDTH = 160
    _PAGE_PANEL_WIDTH = 320
    _PAGE_DEFINITIONS = (
        ("home", "Home"),
        ("development", "Development"),
        ("gaming", "Gaming"),
        ("productivity", "Productivity"),
        ("widgets", "Widgets"),
        ("settings", "Settings"),
    )

    def __init__(
        self,
        move_window: Callable[[QPoint], None],
        finish_drag: Callable[[], None],
        set_window_width: Callable[
            [int, Callable[[], None] | None, bool], None
        ],
        set_always_on_top: Callable[[bool], None],
        always_on_top: bool,
        theme_service: ThemeService,
        placement_service: SidebarPlacementService,
        pages: Mapping[str, QWidget],
        parent: QWidget,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("sidebarSurface")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._set_window_width = set_window_width
        self._set_always_on_top = set_always_on_top
        self._always_on_top = always_on_top
        self._session = get_window_session()
        self._theme_service = theme_service
        self._placement_service = placement_service
        self._flipped = False
        self._navigation_expanded = False
        self._active_page: str | None = None
        self._hover_effects_enabled = hover_animations_enabled()
        self._page_buttons: dict[str, AnimatedIconButton] = {}
        self._pages = dict(pages)
        self._page_transition_overlay: QLabel | None = None
        self._page_transition_animation: QPropertyAnimation | None = None
        self._spotlight_position: QPoint | None = None
        self._spotlight_enabled = theme_service.spotlight_enabled
        self._spotlight_color = theme_service.accent_color

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)
        self._layout = layout

        self._activity_bar = QFrame(self)
        self._activity_bar.setObjectName("activityBar")
        self._activity_bar.setFixedWidth(self._RAIL_WIDTH)
        activity_layout = QVBoxLayout(self._activity_bar)
        activity_layout.setContentsMargins(2, 8, 2, 8)
        activity_layout.setSpacing(4)
        activity_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        drag_handle = _SidebarDragHandle(
            move_window, finish_drag, self._activity_bar
        )
        drag_handle.setObjectName("dragHandle")
        drag_handle.setAccessibleName("Move sidebar")
        drag_handle.setToolTip("Drag to move sidebar")
        drag_handle.setFixedHeight(18)
        activity_layout.addWidget(drag_handle)

        self._navigation_toggle = AnimatedIconButton(
            QSize(18, 18), self._activity_bar
        )
        self._navigation_toggle.setObjectName("navigationToggle")
        self._navigation_toggle.setProperty(
            "hoverEffectsEnabled", self._hover_effects_enabled
        )
        self._navigation_toggle.setFixedSize(28, 28)
        self._navigation_toggle.setToolTip("Expand navigation")
        self._navigation_toggle.setAccessibleName("Expand page navigation")
        self._navigation_toggle.setIcon(
            self._create_navigation_toggle_icon(pointing_left=False)
        )
        self._navigation_toggle.clicked.connect(self._toggle_navigation)
        toggle_layout = QHBoxLayout()
        toggle_layout.setContentsMargins(0, 0, 0, 0)
        toggle_layout.addStretch(1)
        toggle_layout.addWidget(self._navigation_toggle)
        activity_layout.addLayout(toggle_layout)

        self._always_on_top_button = AnimatedIconButton(
            QSize(18, 18), self._activity_bar
        )
        self._always_on_top_button.setObjectName("alwaysOnTopButton")
        self._always_on_top_button.setProperty(
            "hoverEffectsEnabled", self._hover_effects_enabled
        )
        self._always_on_top_button.setCheckable(True)
        self._always_on_top_button.setChecked(always_on_top)
        self._always_on_top_button.setFixedSize(28, 28)
        self._always_on_top_button.setIcon(
            self._create_always_on_top_icon()
        )
        self._always_on_top_button.toggled.connect(
            self._toggle_always_on_top
        )
        self._update_always_on_top_labels()
        always_on_top_layout = QHBoxLayout()
        always_on_top_layout.setContentsMargins(0, 0, 0, 0)
        always_on_top_layout.addStretch(1)
        always_on_top_layout.addWidget(self._always_on_top_button)
        activity_layout.addLayout(always_on_top_layout)

        self._section_title = QLabel("Pages", self._activity_bar)
        self._section_title.setObjectName("navigationSectionTitle")
        self._section_title.hide()
        activity_layout.addWidget(self._section_title)

        for page_key, label in self._PAGE_DEFINITIONS[:-1]:
            button = self._create_page_button(page_key, label)
            activity_layout.addWidget(button)

        activity_layout.addStretch(1)
        settings_key, settings_label = self._PAGE_DEFINITIONS[-1]
        activity_layout.addWidget(
            self._create_page_button(settings_key, settings_label)
        )

        self._page_panel = QFrame(self)
        self._page_panel.setObjectName("pagePanel")
        self._page_panel.setMinimumWidth(0)
        self._page_panel.setMaximumWidth(self._PAGE_PANEL_WIDTH)
        self._page_panel.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding
        )
        page_layout = QVBoxLayout(self._page_panel)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.setSpacing(0)

        page_header = _SidebarDragHandle(
            move_window, finish_drag, self._page_panel
        )
        page_header.setObjectName("pageDragHandle")
        page_header.setAccessibleName("Move sidebar")
        page_header.setToolTip("Drag to move sidebar")
        page_header.setFixedHeight(22)
        header_layout = QHBoxLayout(page_header)
        header_layout.setContentsMargins(24, 0, 24, 0)
        self._page_header = page_header
        self._page_title = QLabel()
        self._page_title.setObjectName("pageTitle")
        self._page_title.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents
        )
        header_layout.addWidget(self._page_title)
        page_layout.addWidget(page_header)

        self._page_stack = QStackedWidget(self._page_panel)
        self._page_stack.setObjectName("pageStack")
        for page_key, _label in self._PAGE_DEFINITIONS:
            self._page_stack.addWidget(self._pages[page_key])
        page_layout.addWidget(self._page_stack)

        self._page_panel.hide()
        layout.addWidget(self._activity_bar)
        layout.addWidget(self._page_panel)
        theme_service.theme_changed.connect(self._update_theme)
        placement_service.edge_changed.connect(self._apply_edge)
        self._apply_edge(placement_service.edge)
        self.setMouseTracking(True)
        for child in self.findChildren(QWidget):
            child.setMouseTracking(True)
            child.installEventFilter(self)

    def _create_page_button(
        self, page_key: str, label: str
    ) -> AnimatedIconButton:
        button = AnimatedIconButton(QSize(24, 24), self._activity_bar)
        button.setObjectName(
            "homeButton" if page_key == "home" else f"{page_key}Button"
        )
        button.setProperty("hoverEffectsEnabled", self._hover_effects_enabled)
        button.setCheckable(True)
        button.setFixedSize(self._RAIL_WIDTH - 4, 44)
        button.setAccessibleName(f"Open {label} page")
        button.setToolTip(label)
        button.setIcon(self._create_page_icon(page_key))
        button.clicked.connect(
            lambda checked, key=page_key, source=button: self._select_page(
                key, checked, source
            )
        )
        self._page_buttons[page_key] = button
        return button

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if (
            event.type() == QEvent.Type.MouseMove
            and isinstance(event, QMouseEvent)
        ):
            self._set_spotlight_position(
                event.globalPosition().toPoint()
            )
        return super().eventFilter(watched, event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        self._set_spotlight_position(event.globalPosition().toPoint())
        super().mouseMoveEvent(event)

    def leaveEvent(self, event: QEvent) -> None:
        damage = spotlight_damage_rect(
            self,
            self._spotlight_position,
            None,
        )
        self._spotlight_position = None
        if not damage.isNull():
            self.update(damage)
        super().leaveEvent(event)

    # Keep the glow inside the sidebar even during captured pointer movement.
    def _set_spotlight_position(self, global_position: QPoint) -> None:
        if not self._spotlight_enabled:
            return
        local_position = self.mapFromGlobal(global_position)
        position = (
            local_position if self.rect().contains(local_position) else None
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

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        if not self._spotlight_enabled:
            return
        paint_cursor_spotlight(
            self,
            self._spotlight_position,
            self._spotlight_color,
        )

    def _update_theme(self, _theme_key: str) -> None:
        self._spotlight_enabled = self._theme_service.spotlight_enabled
        self._spotlight_color = self._theme_service.accent_color
        if not self._spotlight_enabled:
            self._spotlight_position = None
        for page_key, button in self._page_buttons.items():
            button.setIcon(self._create_page_icon(page_key))
        self._navigation_toggle.setIcon(
            self._create_navigation_toggle_icon(
                pointing_left=self._navigation_expanded != self._flipped
            )
        )
        self._always_on_top_button.setIcon(
            self._create_always_on_top_icon()
        )
        self.update()

    def _apply_edge(self, edge: str) -> None:
        flipped = edge == "right"
        if flipped == self._flipped:
            return
        self._flipped = flipped
        direction = (
            QBoxLayout.Direction.RightToLeft
            if flipped
            else QBoxLayout.Direction.LeftToRight
        )
        self._layout.setDirection(direction)
        self._activity_bar.setLayoutDirection(
            Qt.LayoutDirection.RightToLeft
            if flipped
            else Qt.LayoutDirection.LeftToRight
        )
        self._page_header.setLayoutDirection(
            Qt.LayoutDirection.RightToLeft
            if flipped
            else Qt.LayoutDirection.LeftToRight
        )
        self._page_title.setAlignment(
            (
                Qt.AlignmentFlag.AlignRight
                if flipped
                else Qt.AlignmentFlag.AlignLeft
            )
            | Qt.AlignmentFlag.AlignVCenter
        )
        self._page_panel.setProperty("flipped", flipped)
        self._page_panel.style().unpolish(self._page_panel)
        self._page_panel.style().polish(self._page_panel)
        self._navigation_toggle.setIcon(
            self._create_navigation_toggle_icon(
                pointing_left=self._navigation_expanded != self._flipped
            )
        )
        self.update()

    # Draws consistent, replaceable page icons until final assets are added.
    def _create_page_icon(self, page_key: str) -> QIcon:
        icon = QIcon()
        icon.addPixmap(
            self._draw_page_icon(page_key, self._theme_service.icon_color)
        )
        icon.addPixmap(
            self._draw_page_icon(
                page_key, self._theme_service.active_icon_color
            ),
            QIcon.Mode.Selected,
        )
        return icon

    def _create_always_on_top_icon(self) -> QIcon:
        icon = QIcon()
        icon.addPixmap(
            self._draw_always_on_top_icon(self._theme_service.icon_color),
            QIcon.Mode.Normal,
            QIcon.State.Off,
        )
        icon.addPixmap(
            self._draw_always_on_top_icon(
                self._theme_service.active_icon_color
            ),
            QIcon.Mode.Normal,
            QIcon.State.On,
        )
        icon.addPixmap(
            self._draw_always_on_top_icon(
                self._theme_service.active_icon_color
            ),
            QIcon.Mode.Active,
        )
        return icon

    @staticmethod
    def _draw_always_on_top_icon(color: QColor) -> QPixmap:
        pixmap = QPixmap(18, 18)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(
            QPen(
                color,
                1.8,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin,
            )
        )
        # Upright push-pin outline in a 24-unit box, scaled into 18px and tilted.
        pin = QPainterPath()
        pin.moveTo(9.4, 5.5)
        pin.lineTo(9.4, 4.2)
        pin.quadTo(9.4, 1.8, 12, 1.8)
        pin.quadTo(14.6, 1.8, 14.6, 4.2)
        pin.lineTo(14.6, 5.5)
        pin.lineTo(14.6, 11.0)
        pin.quadTo(14.6, 12.0, 16.0, 12.7)
        pin.lineTo(17.0, 13.3)
        pin.quadTo(18.0, 13.8, 18.0, 15.0)
        pin.lineTo(18.0, 15.6)
        pin.quadTo(18.0, 17.2, 16.4, 17.2)
        pin.lineTo(7.6, 17.2)
        pin.quadTo(6.0, 17.2, 6.0, 15.6)
        pin.lineTo(6.0, 15.0)
        pin.quadTo(6.0, 13.8, 7.0, 13.3)
        pin.lineTo(8.0, 12.7)
        pin.quadTo(9.4, 12.0, 9.4, 11.0)
        pin.closeSubpath()
        pin.moveTo(12.0, 17.2)
        pin.lineTo(12.0, 22.5)

        transform = QTransform()
        transform.translate(9.0, 9.0)
        transform.rotate(45.0)
        transform.scale(0.66, 0.66)
        transform.translate(-12.0, -12.15)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(transform.map(pin))
        painter.end()
        return pixmap

    def _toggle_always_on_top(self, checked: bool) -> None:
        self._always_on_top = checked
        self._set_always_on_top(checked)
        self._session.update_sidebar("always_on_top", checked)
        self._update_always_on_top_labels()

    def _update_always_on_top_labels(self) -> None:
        if self._always_on_top:
            self._always_on_top_button.setToolTip(
                "Stop keeping the sidebar on top"
            )
            self._always_on_top_button.setAccessibleName(
                "Keep sidebar always on top (on)"
            )
        else:
            self._always_on_top_button.setToolTip(
                "Keep the sidebar on top of other windows"
            )
            self._always_on_top_button.setAccessibleName(
                "Keep sidebar always on top (off)"
            )

    def restore_session_state(self) -> None:
        expanded = bool(self._session.sidebar_value("expanded", False))
        expanded_changed = expanded != self._navigation_expanded
        if expanded_changed:
            self._set_navigation_expanded(expanded)
        active_page = self._session.sidebar_value("active_page", None)
        if isinstance(active_page, str) and active_page in self._pages:
            button = self._page_buttons[active_page]
            button.setChecked(True)
            button.setAccessibleName(f"Close {button.toolTip()} page")
            self._active_page = active_page
            self._page_title.setText(button.toolTip())
            self._page_stack.setCurrentWidget(self._pages[active_page])
            self._update_window_width(animate=False)
        elif expanded_changed:
            self._update_window_width(animate=False)

    def _create_navigation_toggle_icon(
        self, pointing_left: bool
    ) -> QIcon:
        icon = QIcon()
        icon.addPixmap(
            self._draw_navigation_toggle_icon(
                pointing_left, self._theme_service.icon_color
            ),
            QIcon.Mode.Normal,
        )
        icon.addPixmap(
            self._draw_navigation_toggle_icon(
                pointing_left, self._theme_service.active_icon_color
            ),
            QIcon.Mode.Active,
        )
        return icon

    def _draw_navigation_toggle_icon(
        self,
        pointing_left: bool,
        color: QColor,
    ) -> QPixmap:
        pixmap = QPixmap(18, 18)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(
            QPen(
                color,
                1.8,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin,
            )
        )

        path = QPainterPath()
        if pointing_left:
            path.moveTo(14, 9)
            path.lineTo(5, 9)
            path.lineTo(9, 5)
            path.moveTo(5, 9)
            path.lineTo(9, 13)
        else:
            path.moveTo(4, 9)
            path.lineTo(13, 9)
            path.lineTo(9, 5)
            path.moveTo(13, 9)
            path.lineTo(9, 13)
        painter.drawPath(path)
        painter.end()
        return pixmap

    @staticmethod
    def _draw_page_icon(page_key: str, color: QColor) -> QPixmap:
        pixmap = QPixmap(24, 24)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(
            QPen(
                color,
                1.8,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin,
            )
        )
        painter.setBrush(Qt.BrushStyle.NoBrush)

        if page_key == "home":
            path = QPainterPath()
            path.moveTo(3, 11)
            path.lineTo(12, 3)
            path.lineTo(21, 11)
            path.moveTo(5.5, 9.5)
            path.lineTo(5.5, 20)
            path.lineTo(18.5, 20)
            path.lineTo(18.5, 9.5)
            painter.drawPath(path)
            painter.drawLine(10, 20, 10, 14)
            painter.drawLine(10, 14, 14, 14)
            painter.drawLine(14, 14, 14, 20)
        elif page_key == "development":
            painter.drawRoundedRect(QRectF(3, 4, 18, 13), 2, 2)
            painter.drawLine(12, 17, 12, 20)
            painter.drawLine(8, 21, 16, 21)
        elif page_key == "gaming":
            path = QPainterPath()
            path.moveTo(7, 7)
            path.lineTo(17, 7)
            path.cubicTo(19, 7, 20.5, 9, 21, 11)
            path.lineTo(22, 17)
            path.cubicTo(22.5, 19.5, 20, 20.5, 18, 19)
            path.lineTo(15.5, 16.5)
            path.lineTo(8.5, 16.5)
            path.lineTo(6, 19)
            path.cubicTo(4, 20.5, 1.5, 19.5, 2, 17)
            path.lineTo(3, 11)
            path.cubicTo(3.5, 9, 5, 7, 7, 7)
            path.closeSubpath()
            painter.drawPath(path)
            painter.drawLine(5.5, 12, 9.5, 12)
            painter.drawLine(7.5, 10, 7.5, 14)
            painter.drawEllipse(QRectF(14, 10, 2, 2))
            painter.drawEllipse(QRectF(17, 12, 2, 2))
        elif page_key == "productivity":
            path = QPainterPath()
            path.moveTo(6, 3)
            path.lineTo(15, 3)
            path.lineTo(19, 7)
            path.lineTo(19, 21)
            path.lineTo(6, 21)
            path.closeSubpath()
            path.moveTo(15, 3)
            path.lineTo(15, 7)
            path.lineTo(19, 7)
            painter.drawPath(path)
            painter.drawLine(9, 11, 16, 11)
            painter.drawLine(9, 14, 16, 14)
            painter.drawLine(9, 17, 16, 17)
        elif page_key == "widgets":
            for x, y in ((4, 4), (14, 4), (4, 14), (14, 14)):
                painter.drawRoundedRect(QRectF(x, y, 6, 6), 1.5, 1.5)
        elif page_key == "settings":
            painter.drawEllipse(QRectF(6, 6, 12, 12))
            painter.drawEllipse(QRectF(10, 10, 4, 4))
            for angle in range(0, 360, 45):
                painter.save()
                painter.translate(12, 12)
                painter.rotate(angle)
                painter.drawLine(0, -7, 0, -10)
                painter.restore()

        painter.end()
        return pixmap

    def _toggle_navigation(self, _checked: bool = False) -> None:
        self._set_navigation_expanded(not self._navigation_expanded)
        self._session.update_sidebar(
            "expanded", self._navigation_expanded
        )
        self._update_window_width(
            animate=not self._navigation_toggle.keyboard_activation
        )

    def _set_navigation_expanded(self, expanded: bool) -> None:
        self._navigation_expanded = expanded
        self._activity_bar.setFixedWidth(
            self._EXPANDED_RAIL_WIDTH if expanded else self._RAIL_WIDTH
        )
        self._section_title.setVisible(expanded)

        for page_key, label in self._PAGE_DEFINITIONS:
            button = self._page_buttons[page_key]
            button.setText(label if expanded else "")
            button.setFixedWidth(
                self._EXPANDED_RAIL_WIDTH - 16
                if expanded
                else self._RAIL_WIDTH - 4
            )

        self._navigation_toggle.setIcon(
            self._create_navigation_toggle_icon(
                pointing_left=expanded != self._flipped
            )
        )
        accessible_action = "Collapse" if expanded else "Expand"
        self._navigation_toggle.setAccessibleName(
            f"{accessible_action} page navigation"
        )
        self._navigation_toggle.setToolTip(f"{accessible_action} navigation")

    def _select_page(
        self,
        page_key: str,
        selected: bool,
        source: AnimatedIconButton,
    ) -> None:
        self._clear_page_transition()
        for other_button in self._page_buttons.values():
            if other_button is not source:
                other_button.setChecked(False)
                other_button.setAccessibleName(
                    f"Open {other_button.toolTip()} page"
                )

        page_label = source.toolTip()
        source.setAccessibleName(
            f"{'Close' if selected else 'Open'} {page_label} page"
        )
        if selected:
            previous_page = self._page_stack.currentWidget()
            should_animate = (
                previous_page is not self._pages[page_key]
                and self._page_stack.isVisible()
                and not source.keyboard_activation
                and widget_animations_enabled()
            )
            previous_image = (
                previous_page.grab() if should_animate else None
            )
            self._active_page = page_key
            self._page_title.setText(page_label)
            self._page_stack.setCurrentWidget(self._pages[page_key])
            if previous_image is not None and not previous_image.isNull():
                self._animate_page_transition(previous_image)
        elif self._active_page == page_key:
            self._active_page = None

        self._session.update_sidebar("active_page", self._active_page)
        self._update_window_width(animate=not source.keyboard_activation)

    def _animate_page_transition(self, previous_image: QPixmap) -> None:
        self._clear_page_transition()
        overlay = QLabel(self._page_stack)
        overlay.setObjectName("pageTransitionOverlay")
        overlay.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        overlay.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        overlay.setStyleSheet("background: transparent; border: none;")
        overlay.setPixmap(previous_image)
        overlay.setScaledContents(True)
        overlay.setGeometry(self._page_stack.rect())

        effect = QGraphicsOpacityEffect(overlay)
        effect.setOpacity(1.0)
        overlay.setGraphicsEffect(effect)
        overlay.show()
        overlay.raise_()

        animation = create_opacity_animation(
            effect,
            b"opacity",
            self,
            PAGE_TRANSITION_DURATION_MS,
        )
        animation.setStartValue(1.0)
        animation.setEndValue(0.0)
        animation.setEasingCurve(ui_easing_curve())
        animation.finished.connect(
            lambda: self._finish_page_transition(overlay, animation)
        )
        self._page_transition_overlay = overlay
        self._page_transition_animation = animation
        animation.start()

    def _clear_page_transition(self) -> None:
        if self._page_transition_animation is not None:
            self._page_transition_animation.stop()
            self._page_transition_animation.deleteLater()
            self._page_transition_animation = None
        if self._page_transition_overlay is not None:
            self._page_transition_overlay.hide()
            self._page_transition_overlay.deleteLater()
            self._page_transition_overlay = None

    def _finish_page_transition(
        self,
        overlay: QLabel,
        animation: QPropertyAnimation,
    ) -> None:
        if self._page_transition_overlay is not overlay:
            return
        self._page_transition_overlay = None
        self._page_transition_animation = None
        overlay.deleteLater()
        animation.deleteLater()

    def _update_window_width(self, animate: bool) -> None:
        rail_width = (
            self._EXPANDED_RAIL_WIDTH
            if self._navigation_expanded
            else self._RAIL_WIDTH
        )
        page_is_open = self._active_page is not None
        target_width = rail_width + (
            self._PAGE_PANEL_WIDTH if page_is_open else 0
        )

        if page_is_open:
            self._page_panel.show()
            on_finished = None
        elif animate and not self._page_panel.isHidden():
            on_finished = self._page_panel.hide
        else:
            self._page_panel.hide()
            on_finished = None

        self._set_window_width(target_width, on_finished, animate)
