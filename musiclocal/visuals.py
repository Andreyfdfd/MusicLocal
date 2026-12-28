"""Виджеты, общие для страниц и панели плеера."""

import math
from datetime import datetime
from pathlib import Path
from typing import Optional

from PyQt6.QtCore import QEasingCurve, QPropertyAnimation, QRectF, QTimer, Qt, pyqtSignal
from PyQt6.QtGui import (
    QColor, QCursor, QFont, QFontMetrics, QLinearGradient, QPainter,
    QPainterPath, QPen, QPixmap,
)
from PyQt6.QtWidgets import (
    QComboBox, QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QPushButton,
    QSizePolicy, QSlider, QStackedWidget, QStyle, QStyleOptionComboBox,
    QStyleOptionSlider, QStylePainter, QToolButton, QVBoxLayout, QWidget,
)

from .design import ACCENT, ACCENT_HOVER, BG, TEXT
from .ui_language import tr as _ui_tr_324, set_text as _ui_set_324


class ElidedLabel(QLabel):
    def __init__(self, text: str = "", color: str = TEXT, parent=None):
        super().__init__(parent)
        self._full_text = text or ""
        self._color = color
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._apply_color()
        self._refresh()

    def setText(self, text: str) -> None:
        text = text or ""
        if text == self._full_text:
            return
        self._full_text = text
        self._refresh()

    def full_text(self) -> str:
        return self._full_text

    def set_color(self, color: str) -> None:
        if color != self._color:
            self._color = color
            self._apply_color()
        self._refresh()

    def _apply_color(self) -> None:
        # Repolishing a stylesheet on every resize can trigger costly style
        # invalidations during hover/layout changes. Update it only on color changes.
        self.setStyleSheet(f"color: {self._color};")

    def setFont(self, font: QFont) -> None:
        super().setFont(font)
        self._refresh()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._refresh()

    def _refresh(self) -> None:
        metrics = QFontMetrics(self.font())
        text = metrics.elidedText(
            self._full_text,
            Qt.TextElideMode.ElideRight,
            max(0, self.width()),
        )
        if self.text() != text:
            super().setText(text)
        tooltip = self._full_text if text != self._full_text else ""
        if self.toolTip() != tooltip:
            self.setToolTip(tooltip)


class ClickableElidedLabel(ElidedLabel):
    clicked = pyqtSignal()

    def __init__(
        self,
        text: str = "",
        color: str = TEXT,
        parent=None,
        compact: bool = False,
    ):
        super().__init__(text, color, parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
        self.setMouseTracking(True)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._compact = bool(compact)
        self._text_hit_width = 0
        self._hover_text = False
        self._apply_color()

    def _update_text_hit_width(self) -> int:
        # The QLabel may fill the row for layout purposes; only the rendered
        # text and its small horizontal padding should intercept clicks.
        metrics = QFontMetrics(self.font())
        self._text_hit_width = min(
            self.width(), metrics.horizontalAdvance(self.text()) + 10
        )
        return self._text_hit_width

    def _apply_color(self) -> None:
        focused = self.hasFocus()
        if getattr(self, "_compact", False):
            background = "rgba(138,118,43,22)" if focused else "transparent"
            self.setStyleSheet(
                f"color: {self._color}; border: none; border-radius: 5px; padding: 0px; background: {background};"
            )
            self.update()
            return

        border = "#8a762b" if focused else "transparent"
        background = "rgba(255,255,255,8)" if focused else "transparent"
        self.setStyleSheet(
            f"color: {self._color}; border: 1px solid {border}; border-radius: 5px; padding: 2px 4px; background: {background};"
        )

    def _apply_hover(self) -> None:
        if getattr(self, "_compact", False):
            self.setStyleSheet(
                f"color: {self._color}; border: none; border-radius: 5px; padding: 0px; background: rgba(255,255,255,8);"
            )
            self.update()
            return

        border = "#8a762b" if self.hasFocus() else "#494950"
        self.setStyleSheet(
            f"color: {self._color}; border: 1px solid {border}; border-radius: 5px; padding: 2px 4px; background: rgba(255,255,255,8);"
        )

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        if getattr(self, "_compact", False) and self.hasFocus():
            painter = QPainter(self)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QColor("#8a762b"))
            painter.drawRoundedRect(self.rect().adjusted(0, 0, -1, -1), 5, 5)
            painter.end()

    def focusInEvent(self, event) -> None:
        self._apply_hover() if self._hover_text else self._apply_color()
        super().focusInEvent(event)

    def focusOutEvent(self, event) -> None:
        self._apply_hover() if self._hover_text else self._apply_color()
        super().focusOutEvent(event)

    def keyPressEvent(self, event) -> None:
        if event.key() in (
            Qt.Key.Key_Return,
            Qt.Key.Key_Enter,
            Qt.Key.Key_Space,
        ):
            self.clicked.emit()
            event.accept()
            return
        super().keyPressEvent(event)

    def enterEvent(self, event) -> None:
        self._update_text_hit_width()
        super().enterEvent(event)

    def mouseMoveEvent(self, event) -> None:
        hover_text = event.pos().x() <= self._update_text_hit_width()
        if hover_text != self._hover_text:
            self._hover_text = hover_text
            self._apply_hover() if hover_text else self._apply_color()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:
        self._hover_text = False
        self._apply_color()
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:
        if (
            event.button() == Qt.MouseButton.LeftButton
            and event.pos().x() <= self._update_text_hit_width()
        ):
            self.clicked.emit()
            event.accept()
            return
        # Let clicks in the empty area pass through to the row/container,
        # so they perform the normal track-open action instead.
        event.ignore()
        super().mousePressEvent(event)


class IconButton(QToolButton):
    def __init__(
        self,
        text: str,
        size: int = 40,
        tooltip: str = "",
        checkable: bool = False,
        parent=None,
    ):
        super().__init__(parent)
        self.setText(text)
        self.setFixedSize(size, size)
        self.setObjectName("IconButton")
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setToolTip(tooltip)
        self.setCheckable(checkable)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setFont(QFont("Segoe UI Symbol", 20))


class SeekSlider(QSlider):
    """Custom-painted rounded seek bar; no native QSlider frame or sub-page painting."""

    HANDLE_RADIUS = 9.0
    TRACK_HEIGHT = 7.0
    SIDE_PADDING = 11.0
    keyboard_seek = pyqtSignal(int)

    def __init__(self, parent=None, *, handle_radius=HANDLE_RADIUS, track_height=TRACK_HEIGHT):
        super().__init__(Qt.Orientation.Horizontal, parent)
        from .motion import Channel
        self.emphasis = Channel(self, self._redraw)
        self.handle_radius = handle_radius
        self.track_height = track_height
        self.setTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        # Prevent platform/Fusion frame and background painting. The entire
        # visible control is drawn by paintEvent below, independently of QSS.
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setAutoFillBackground(False)
        self.setMinimumHeight(30)

    def _redraw(self, _):
        self.update()

    def enterEvent(self, event):
        super().enterEvent(event)
        self.emphasis.to(1)

    def leaveEvent(self, event):
        self.emphasis.to(0)
        super().leaveEvent(event)

    def _track_bounds(self) -> tuple[float, float]:
        left = self.SIDE_PADDING
        right = max(left + 1.0, float(self.width()) - self.SIDE_PADDING)
        return left, right

    @staticmethod
    def _value_from_x(
        x: float,
        left: float,
        right: float,
        minimum: int,
        maximum: int,
        upside_down: bool = False,
    ) -> int:
        span = max(1, int(round(float(right) - float(left))))
        position = int(round(max(0.0, min(float(span), float(x) - float(left)))))
        return QStyle.sliderValueFromPosition(
            int(minimum), int(maximum), position, span, bool(upside_down)
        )

    def _set_from_mouse_x(self, x: float) -> None:
        option = QStyleOptionSlider()
        self.initStyleOption(option)
        left, right = self._track_bounds()
        self.setSliderPosition(
            self._value_from_x(
                x, left, right, self.minimum(), self.maximum(), option.upsideDown
            )
        )

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)

        left, right = self._track_bounds()
        width = max(1.0, right - left)
        center_y = self.height() / 2.0
        height = self.track_height * (.72 + .28*self.emphasis.value)
        track_top = center_y - height / 2.0
        track_rect = QRectF(left, track_top, width, height)
        track_radius = height / 2.0

        # Draw a single dark capsule as the unplayed region. No border, frame,
        # groove subcontrol or native style element is involved.
        painter.setBrush(QColor("#3b3a40"))
        painter.drawRoundedRect(track_rect, track_radius, track_radius)

        minimum = self.minimum()
        maximum = self.maximum()
        current = self.sliderPosition() if self.isSliderDown() else self.value()
        option = QStyleOptionSlider()
        self.initStyleOption(option)
        if maximum > minimum:
            pixel_position = QStyle.sliderPositionFromValue(
                minimum,
                maximum,
                current,
                int(round(width)),
                option.upsideDown,
            )
            handle_x = left + pixel_position
        else:
            handle_x = right if option.upsideDown else left
        handle_x = max(left, min(right, float(handle_x)))

        if handle_x > left:
            fill_rect = QRectF(
                left, track_top, max(0.1, handle_x - left), height
            )
            gradient = QLinearGradient(left, center_y, right, center_y)
            gradient.setColorAt(0.0, QColor("#e4c900"))
            gradient.setColorAt(1.0, QColor("#ffe45c"))
            painter.setBrush(gradient)
            painter.drawRoundedRect(fill_rect, track_radius, track_radius)

        # Dark outer ring gives the yellow thumb clear contrast without a
        # rectangular focus frame; hover/drag simply adds a lighter inner face.
        outer_radius = self.handle_radius + self.emphasis.value
        painter.setBrush(QColor("#19191c"))
        painter.drawEllipse(
            QRectF(
                handle_x - outer_radius,
                center_y - outer_radius,
                outer_radius * 2.0,
                outer_radius * 2.0,
            )
        )
        inner_radius = self.handle_radius - 1.0
        painter.setBrush(
            QColor("#ffe45c") if self.underMouse() or self.isSliderDown()
            else QColor("#ffdf00")
        )
        painter.drawEllipse(
            QRectF(
                handle_x - inner_radius,
                center_y - inner_radius,
                inner_radius * 2.0,
                inner_radius * 2.0,
            )
        )

        if self.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor("#8a762b"), 1.2))
            painter.drawRoundedRect(
                QRectF(self.rect()).adjusted(1.0, 2.0, -1.0, -2.0),
                8.0,
                8.0,
            )
        painter.end()

    def sliderChange(self, change) -> None:
        super().sliderChange(change)
        self.update()

    def enterEvent(self, event) -> None:
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.setSliderDown(True)
            self._set_from_mouse_x(event.position().x())
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self.isSliderDown() and event.buttons() & Qt.MouseButton.LeftButton:
            self._set_from_mouse_x(event.position().x())
            self.sliderMoved.emit(self.sliderPosition())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self.isSliderDown():
            self._set_from_mouse_x(event.position().x())
            self.setSliderDown(False)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event) -> None:
        before = self.value()
        super().keyPressEvent(event)
        if self.value() != before:
            self.keyboard_seek.emit(self.value())


class QueueComboBox(QComboBox):
    """Dropdown lists tracks; its closed face shows a stable queue summary."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._summary_text = "Очередь"

    popup_list = None

    def showPopup(self):
        if self.popup_list is None:
            return super().showPopup()
        from .collection_design import track_entry
        view = self.popup_list
        view.entries(track_entry(track, i) for i, track in enumerate(self.tracks))
        bounds = self.screen().availableGeometry()
        width = min(560, bounds.width())
        height = min(420, max(64, len(self.tracks) * 62), bounds.height())
        origin = self.mapToGlobal(self.rect().topRight())
        view.setGeometry(max(bounds.left(), min(origin.x(), bounds.right()) - width + 1),
                         max(bounds.top(), origin.y() - height), width, height)
        view.show()
        view.reveal.to(1, "reveal", restart=0)
        view.setFocus()
        view.setCurrentIndex(view.entry_model.index(self.currentIndex()))
        view.scrollTo(view.currentIndex(), view.ScrollHint.PositionAtCenter)

    def set_summary_text(self, text: str) -> None:
        text = str(text or "Очередь")
        if text != self._summary_text:
            self._summary_text = text
            self.update()

    def paintEvent(self, event) -> None:
        painter = QStylePainter(self)
        option = QStyleOptionComboBox()
        self.initStyleOption(option)
        option.currentText = _ui_tr_324(self._summary_text)
        painter.drawComplexControl(QStyle.ComplexControl.CC_ComboBox, option)
        painter.drawControl(QStyle.ControlElement.CE_ComboBoxLabel, option)


class TransportButton(QToolButton):
    """Draw crisp previous/next glyphs with vector geometry, independent of fonts."""

    def __init__(self, direction: str, tooltip: str, parent=None):
        super().__init__(parent)
        if direction not in {"previous", "next"}:
            raise ValueError("direction must be 'previous' or 'next'")
        self.direction = direction
        self.setFixedSize(46, 46)
        self.setObjectName("PlayerTransportButton")
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        _ui_set_324(self, "setToolTip", tooltip)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def paintEvent(self, event) -> None:
        # Let Qt paint the circular hover/pressed surface using the stylesheet.
        super().paintEvent(event)

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)
        color = QColor(ACCENT_HOVER if self.underMouse() else "#d5d5dc")
        if self.isDown():
            color = QColor("#ffffff")
        painter.setBrush(color)

        cx = self.width() / 2.0
        cy = self.height() / 2.0
        glyph = QPainterPath()

        if self.direction == "previous":
            glyph.moveTo(cx - 7, cy)
            glyph.lineTo(cx + 3, cy - 9)
            glyph.lineTo(cx + 3, cy + 9)
            bar_x = cx + 6
        else:
            glyph.moveTo(cx + 7, cy)
            glyph.lineTo(cx - 3, cy - 9)
            glyph.lineTo(cx - 3, cy + 9)
            bar_x = cx - 9

        glyph.closeSubpath()
        painter.drawPath(glyph)
        painter.drawRoundedRect(QRectF(bar_x, cy - 9, 3, 18), 1.3, 1.3)
        painter.end()


class PlayerModeButton(QToolButton):
    """Small vector-drawn shuffle/repeat control, independent of symbol fonts."""

    def __init__(self, mode: str, parent=None):
        super().__init__(parent)
        if mode not in {"shuffle", "repeat"}:
            raise ValueError("mode must be 'shuffle' or 'repeat'")
        self.mode = mode
        self.repeat_mode = 0
        self.setFixedSize(40, 40)
        self.setObjectName("ShuffleButton" if mode == "shuffle" else "RepeatButton")
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCheckable(mode == "shuffle")
        _ui_set_324(self, "setToolTip",
            "Случайный порядок" if mode == "shuffle" else "Повтор: выключен"
        )

    def set_repeat_mode(self, mode: int) -> None:
        self.repeat_mode = max(0, min(2, int(mode)))
        _ui_set_324(self, "setToolTip",
            {
                0: "Повтор: выключен",
                1: "Повтор: очередь",
                2: "Повтор: один трек",
            }.get(self.repeat_mode, "Повтор")
        )
        self.update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        active = self.isChecked() if self.mode == "shuffle" else self.repeat_mode > 0
        if self.underMouse():
            icon_color = ACCENT_HOVER
        elif active:
            icon_color = ACCENT
        else:
            icon_color = "#c1c1c9"
        color = QColor(icon_color)
        pen = QPen(
            color,
            2.0,
            Qt.PenStyle.SolidLine,
            Qt.PenCapStyle.RoundCap,
            Qt.PenJoinStyle.RoundJoin,
        )
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        cx = self.width() / 2.0
        cy = self.height() / 2.0

        if self.mode == "shuffle":
            upper = QPainterPath()
            upper.moveTo(cx - 10, cy - 7)
            upper.cubicTo(cx - 3, cy - 7, cx + 2, cy + 7, cx + 9, cy + 7)
            lower = QPainterPath()
            lower.moveTo(cx - 10, cy + 7)
            lower.cubicTo(cx - 3, cy + 7, cx + 2, cy - 7, cx + 9, cy - 7)
            painter.drawPath(upper)
            painter.drawPath(lower)

            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(color)
            arrow_down = QPainterPath()
            arrow_down.moveTo(cx + 4, cy + 3)
            arrow_down.lineTo(cx + 10, cy + 7)
            arrow_down.lineTo(cx + 4, cy + 11)
            arrow_down.closeSubpath()
            arrow_up = QPainterPath()
            arrow_up.moveTo(cx + 4, cy - 11)
            arrow_up.lineTo(cx + 10, cy - 7)
            arrow_up.lineTo(cx + 4, cy - 3)
            arrow_up.closeSubpath()
            painter.drawPath(arrow_down)
            painter.drawPath(arrow_up)
        else:
            top = QPainterPath()
            top.moveTo(cx - 8, cy - 2)
            top.lineTo(cx - 8, cy - 7)
            top.lineTo(cx + 6, cy - 7)
            top.lineTo(cx + 9, cy - 4)
            bottom = QPainterPath()
            bottom.moveTo(cx + 8, cy + 2)
            bottom.lineTo(cx + 8, cy + 7)
            bottom.lineTo(cx - 6, cy + 7)
            bottom.lineTo(cx - 9, cy + 4)
            painter.drawPath(top)
            painter.drawPath(bottom)

            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(color)
            top_arrow = QPainterPath()
            top_arrow.moveTo(cx + 5, cy - 8)
            top_arrow.lineTo(cx + 10, cy - 4)
            top_arrow.lineTo(cx + 5, cy)
            top_arrow.closeSubpath()
            bottom_arrow = QPainterPath()
            bottom_arrow.moveTo(cx - 5, cy)
            bottom_arrow.lineTo(cx - 10, cy + 4)
            bottom_arrow.lineTo(cx - 5, cy + 8)
            bottom_arrow.closeSubpath()
            painter.drawPath(top_arrow)
            painter.drawPath(bottom_arrow)

            if self.repeat_mode == 2:
                font = QFont("Segoe UI", 8)
                font.setWeight(QFont.Weight.Bold)
                painter.setFont(font)
                painter.drawText(
                    QRectF(cx + 1, cy + 1, 12, 12),
                    int(Qt.AlignmentFlag.AlignCenter),
                    "1",
                )

        painter.end()


class PlayerPlayButton(QToolButton):
    """Circular play/pause button with a crisp, font-independent glyph."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._playing = False
        from .motion import Channel
        self.blend = Channel(self, self._redraw)
        self.setFixedSize(54, 54)
        self.setObjectName("PlayerPlayButton")
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        _ui_set_324(self, "setToolTip", "Воспроизведение / пауза")

    def set_playing(self, playing: bool) -> None:
        playing = bool(playing)
        if self._playing != playing:
            self._playing = playing
            self.blend.to(float(playing), "focus")
            self.update()

    def _redraw(self, _):
        self.update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#17150c"))
        cx = self.width() / 2.0
        cy = self.height() / 2.0

        if self.blend.value:
            painter.setOpacity(self.blend.value)
            painter.drawRoundedRect(QRectF(cx - 7, cy - 9, 5, 18), 1.5, 1.5)
            painter.drawRoundedRect(QRectF(cx + 2, cy - 9, 5, 18), 1.5, 1.5)
        if self.blend.value < 1:
            painter.setOpacity(1-self.blend.value)
            triangle = QPainterPath()
            triangle.moveTo(cx - 5, cy - 10)
            triangle.lineTo(cx + 10, cy)
            triangle.lineTo(cx - 5, cy + 10)
            triangle.closeSubpath()
            painter.drawPath(triangle)
        painter.end()


class PlayerFavoriteButton(QToolButton):
    """Compact heart toggle for the currently playing library track."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(38, 40)
        self.setObjectName("PlayerFavoriteButton")
        from .motion import Channel
        self.beat = Channel(self, self._redraw, 1)
        self.clicked.connect(self._react)
        self.setCheckable(True)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setToolTip("Добавить в избранное")



    def _react(self):
        from .motion import mode
        if mode(self) == "full":
            self.beat.to(1, "reveal", spring=True, restart=.68)

    def _redraw(self, _):
        self.update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        color = QColor(
            ACCENT if self.isChecked()
            else "#e1c94b" if self.underMouse()
            else "#a5a5ae"
        )
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)

        cx = self.width() / 2.0
        cy = self.height() / 2.0
        painter.translate(cx, cy)
        painter.scale(self.beat.value, self.beat.value)
        painter.translate(-cx, -cy)
        heart = QPainterPath()
        heart.moveTo(cx, cy + 10)
        heart.cubicTo(cx - 3, cy + 7, cx - 11, cy + 1, cx - 11, cy - 5)
        heart.cubicTo(cx - 11, cy - 12, cx - 3, cy - 13, cx, cy - 7)
        heart.cubicTo(cx + 3, cy - 13, cx + 11, cy - 12, cx + 11, cy - 5)
        heart.cubicTo(cx + 11, cy + 1, cx + 3, cy + 7, cx, cy + 10)
        heart.closeSubpath()
        painter.drawPath(heart)
        painter.end()


class PlayerBarTrackArea(QFrame):
    clicked = pyqtSignal()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


class WaveBackground(QWidget):
    """One organic golden surface with fluid contour and soft moving light."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self.solid_background = False
        self._lunar_painter = None
        self.setAutoFillBackground(False)
        self._ambient_phase = 0.0
        self._ambient_timer = QTimer(self)
        self._ambient_timer.setInterval(50)
        self._ambient_timer.timeout.connect(self._advance_ambient)

    def set_lunar_painter(self, draw, interval: int) -> None:
        self._lunar_painter = draw
        period = interval if draw is not None else 50
        if self._ambient_timer.interval() != period:
            self._ambient_timer.setInterval(period)

    def set_ambient_enabled(self, enabled: bool) -> None:
        enabled = bool(enabled)
        if enabled and not self._ambient_timer.isActive():
            self._ambient_timer.start()
        elif not enabled and self._ambient_timer.isActive():
            self._ambient_timer.stop()

    def _advance_ambient(self) -> None:
        # A full cycle is slow and seamless (~52 seconds), independent of
        # timer jitter. Keep repaint cadence modest for low CPU usage.
        self._ambient_phase = (self._ambient_phase + 0.006) % (2.0 * math.pi)
        self.update()

    @staticmethod
    def _contour_y(x_ratio: float, phase: float, height: float) -> float:
        # Two low-frequency travelling components create natural, non-uniform
        # movement without looking like a repeated sine-wave wallpaper.
        flow = x_ratio * 2.0 * math.pi
        wave = (
            0.62 * math.sin(flow * 0.88 - phase)
            + 0.27 * math.sin(flow * 0.52 + phase * 0.72 + 1.1)
            + 0.11 * math.sin(flow * 0.31 - phase * 1.18 + 2.0)
        )
        return height * (0.66 + 0.105 * wave)

    @staticmethod
    def _make_contour(width: float, height: float, phase: float) -> QPainterPath:
        # Catmull-Rom interpolation converted to cubic Bezier segments for a
        # smooth silhouette; only one path is filled, not stacked wave bands.
        count = 8
        points = [
            (width * i / count, WaveBackground._contour_y(i / count, phase, height))
            for i in range(count + 1)
        ]
        path = QPainterPath()
        path.moveTo(points[0][0], points[0][1])
        for i in range(count):
            p0 = points[max(0, i - 1)]
            p1 = points[i]
            p2 = points[i + 1]
            p3 = points[min(count, i + 2)]
            dx = (p2[0] - p0[0]) / 6.0
            dy = (p2[1] - p0[1]) / 6.0
            ex = (p3[0] - p1[0]) / 6.0
            ey = (p3[1] - p1[1]) / 6.0
            path.cubicTo(p1[0] + dx, p1[1] + dy,
                         p2[0] - ex, p2[1] - ey,
                         p2[0], p2[1])
        path.lineTo(width, height)
        path.lineTo(0, height)
        path.closeSubpath()
        return path

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        if self.solid_background:
            painter.fillRect(self.rect(), QColor(BG))
            painter.end()
            return
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        width = max(1, self.width())
        height = max(1, self.height())
        if self._lunar_painter is not None:
            painter.fillRect(self.rect(), QColor(BG))
            self._lunar_painter(painter, width, height)
            painter.end()
            return

        base = QLinearGradient(0, 0, width, height)
        base.setColorAt(0.0, QColor("#1b1b20"))
        base.setColorAt(0.48, QColor("#17171c"))
        base.setColorAt(1.0, QColor("#19191d"))
        painter.fillRect(self.rect(), base)

        active = self._ambient_timer.isActive()
        phase = self._ambient_phase if active else 0.0
        contour = self._make_contour(width, height, phase)
        painter.save()
        painter.setClipPath(contour)

        # Gentle vertical amber depth, with a wide travelling highlight.
        gold = QLinearGradient(0, height * 0.42, 0, height)
        gold.setColorAt(0.0, QColor(255, 220, 0, 2))
        gold.setColorAt(0.24, QColor(225, 185, 0, 18))
        gold.setColorAt(0.58, QColor(196, 151, 0, 35))
        gold.setColorAt(1.0, QColor(155, 119, 0, 45))
        painter.fillRect(self.rect(), gold)

        if active:
            travel = (phase / (2.0 * math.pi)) * width
            shimmer = QLinearGradient(-width * 0.85 + travel, height * 0.32,
                                     width * 0.85 + travel, height * 0.94)
            shimmer.setColorAt(0.0, QColor(255, 221, 0, 0))
            shimmer.setColorAt(0.38, QColor(255, 226, 36, 8))
            shimmer.setColorAt(0.50, QColor(255, 238, 92, 24))
            shimmer.setColorAt(0.62, QColor(255, 224, 18, 9))
            shimmer.setColorAt(1.0, QColor(255, 220, 0, 0))
            painter.fillRect(self.rect(), shimmer)

        painter.restore()
        painter.end()


class AnimatedStackedWidget(QStackedWidget):
    """QStackedWidget with a short, low-key fade-in when the visible page changes."""

    FADE_DURATION_MS = 150
    START_OPACITY = 0.82

    def __init__(self, parent=None):
        super().__init__(parent)
        self._transition_widget = None
        self._transition_effect = None
        self._transition_animation = None
        self._duration = self.FADE_DURATION_MS

    def set_transition_duration(self, duration: int) -> None:
        self._clear_transition()
        self._duration = duration

    def setCurrentWidget(self, widget: QWidget) -> None:
        if widget is self.currentWidget():
            return

        self._clear_transition()
        if not self._duration:
            super().setCurrentWidget(widget)
            return
        effect = QGraphicsOpacityEffect(widget)
        effect.setOpacity(self.START_OPACITY)
        widget.setGraphicsEffect(effect)
        super().setCurrentWidget(widget)

        animation = QPropertyAnimation(effect, b"opacity", self)
        animation.setDuration(self._duration)
        animation.setStartValue(self.START_OPACITY)
        animation.setEndValue(1.0)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        animation.finished.connect(self._finish_transition)

        self._transition_widget = widget
        self._transition_effect = effect
        self._transition_animation = animation
        animation.start()

    def _clear_transition(self) -> None:
        animation = self._transition_animation
        widget = self._transition_widget
        effect = self._transition_effect
        self._transition_animation = None
        self._transition_widget = None
        self._transition_effect = None

        if animation is not None:
            animation.stop()
            animation.deleteLater()

        if widget is not None:
            try:
                if widget.graphicsEffect() is effect:
                    widget.setGraphicsEffect(None)
            except RuntimeError:
                pass

    def _finish_transition(self) -> None:
        self._clear_transition()


class YearlyRecapPage(QWidget):
    """Swipe-like annual recap slides backed by real listening-history totals."""

    year_selected = pyqtSignal(int)
    playback_requested = pyqtSignal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        # The yearly recap is transparent over MainWindow.content_background.
        # It deliberately does not own another wave widget/timer: the same
        # WaveBackground instance and phase stay alive behind every stacked page.
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self._data: dict = {}
        self._slides: list[dict] = []
        self._slide_index = 0

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 12, 28, 24)
        root.setSpacing(14)

        header = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(3)
        eyebrow = QLabel("LOCAL MUSIC  ·  ЛИЧНАЯ СТАТИСТИКА")
        eyebrow.setObjectName("YearRecapEyebrow")
        titles.addWidget(eyebrow)
        heading = QLabel("Итоги года")
        heading.setObjectName("PageTitle")
        titles.addWidget(heading)
        header.addLayout(titles)
        header.addStretch()

        self.year_combo = QComboBox()
        self.year_combo.setObjectName("Combo")
        self.year_combo.setMinimumWidth(112)
        self.year_combo.setToolTip("Выбрать год")
        self.year_combo.currentTextChanged.connect(self._year_changed)
        header.addWidget(self.year_combo)
        root.addLayout(header)

        self.slide_card = QFrame()
        self.slide_card.setObjectName("YearRecapCard")
        card_layout = QVBoxLayout(self.slide_card)
        card_layout.setContentsMargins(38, 30, 38, 28)
        card_layout.setSpacing(14)
        card_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.slide_kicker = QLabel("ТВОЯ МУЗЫКА")
        self.slide_kicker.setObjectName("YearRecapKicker")
        self.slide_kicker.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_layout.addWidget(self.slide_kicker)

        self.slide_title = QLabel("Собираем твои итоги…")
        self.slide_title.setObjectName("YearRecapTitle")
        self.slide_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.slide_title.setWordWrap(True)
        card_layout.addWidget(self.slide_title)

        self.slide_value = QLabel("")
        self.slide_value.setObjectName("YearRecapValue")
        self.slide_value.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.slide_value.setWordWrap(True)
        card_layout.addWidget(self.slide_value)

        self.slide_details = QLabel("")
        self.slide_details.setObjectName("YearRecapDetails")
        self.slide_details.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.slide_details.setWordWrap(True)
        card_layout.addWidget(self.slide_details)

        self.cover = QLabel()
        self.cover.setObjectName("YearRecapCover")
        self.cover.setFixedSize(184, 184)
        self.cover.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cover.hide()
        card_layout.addWidget(self.cover, 0, Qt.AlignmentFlag.AlignCenter)

        self.tracks_frame = QFrame()
        self.tracks_frame.setObjectName("YearRecapTracks")
        self.tracks_layout = QVBoxLayout(self.tracks_frame)
        self.tracks_layout.setContentsMargins(0, 4, 0, 4)
        self.tracks_layout.setSpacing(8)
        self.tracks_frame.hide()
        card_layout.addWidget(self.tracks_frame)

        root.addWidget(self.slide_card, 1)

        controls = QHBoxLayout()
        self.previous_button = QPushButton("← Назад")
        self.previous_button.setObjectName("GhostButton")
        self.previous_button.clicked.connect(self.previous_slide)
        controls.addWidget(self.previous_button)

        controls.addStretch()
        self.progress_label = QLabel("— / —")
        self.progress_label.setObjectName("MutedText")
        controls.addWidget(self.progress_label)
        controls.addStretch()

        self.next_button = QPushButton("Дальше →")
        self.next_button.setObjectName("AccentButton")
        self.next_button.clicked.connect(self.next_slide)
        controls.addWidget(self.next_button)
        root.addLayout(controls)

        self.playback_note = QLabel(
            "Во время просмотра играет подборка твоих самых прослушиваемых треков."
        )
        self.playback_note.setObjectName("DimText")
        self.playback_note.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(self.playback_note)

        self._slide_effect = QGraphicsOpacityEffect(self.slide_card)
        self.slide_card.setGraphicsEffect(self._slide_effect)
        self._slide_animation = QPropertyAnimation(self._slide_effect, b"opacity", self)
        self._slide_animation.setDuration(150)
        self._slide_animation.setEasingCurve(QEasingCurve.Type.OutCubic)

        self.setStyleSheet(
            """
            #YearRecapCard {
                /* Semi-transparent dark glass lets the shared live wave show
                   through without competing with the slide text and artwork. */
                background: rgba(17, 15, 10, 104);
                border: 1px solid rgba(112, 91, 34, 178);
                border-radius: 24px;
            }
            #YearRecapEyebrow, #YearRecapKicker {
                color: #e4c64c;
                font-size: 11px;
                font-weight: 800;
                letter-spacing: 2px;
            }
            #YearRecapTitle {
                color: #ffffff;
                font-size: 30px;
                font-weight: 850;
            }
            #YearRecapValue {
                color: #ffdf00;
                font-size: 46px;
                font-weight: 900;
            }
            #YearRecapDetails {
                color: #c1c0c8;
                font-size: 14px;
                font-weight: 550;
            }
            #YearRecapCover {
                background: #101014;
                border: 1px solid #554822;
                border-radius: 14px;
            }
            #YearRecapTracks {
                background: rgba(0, 0, 0, 35);
                border: 1px solid #3c382b;
                border-radius: 14px;
            }
            #YearRecapTrackLine {
                color: #e5e3eb;
                font-size: 13px;
                padding: 5px 10px;
            }
            """
        )
        self.set_loading()

    def _year_changed(self, value: str) -> None:
        try:
            year = int(value)
        except (TypeError, ValueError):
            return
        self.year_selected.emit(year)

    def selected_year(self) -> Optional[int]:
        try:
            return int(self.year_combo.currentText())
        except (TypeError, ValueError):
            return None

    def set_years(self, years: list[int], selected_year: int) -> None:
        values = sorted({int(year) for year in years}, reverse=True)
        if not values:
            values = [int(selected_year)]
        self.year_combo.blockSignals(True)
        self.year_combo.clear()
        for year in values:
            self.year_combo.addItem(str(year), year)
        index = self.year_combo.findData(int(selected_year))
        if index < 0:
            index = 0
        self.year_combo.setCurrentIndex(index)
        self.year_combo.blockSignals(False)

    def set_loading(self) -> None:
        self.slide_kicker.setText("ПОДОЖДИ НЕМНОГО")
        self.slide_title.setText("Собираем твои музыкальные итоги…")
        self.slide_value.clear()
        self.slide_details.setText("Смотрим историю прослушиваний за выбранный год.")
        self.cover.hide()
        self.tracks_frame.hide()
        self.previous_button.setEnabled(False)
        self.next_button.setEnabled(False)
        self.progress_label.setText("…")
        self.playback_note.setText("Подготовка годовой подборки…")

    def set_error(self, message: str) -> None:
        self._slides = [{
            "kicker": "НЕ УДАЛОСЬ ЗАГРУЗИТЬ ИТОГИ",
            "title": "История прослушиваний временно недоступна",
            "value": "",
            "details": str(message or "Попробуй открыть итоги ещё раз."),
        }]
        self._slide_index = 0
        self._render_slide(animate=False)
        self.playback_note.setText("Фоновая подборка не запущена.")

    @staticmethod
    def _duration_label(milliseconds: int) -> str:
        minutes = max(0, int(milliseconds or 0)) // 60_000
        hours, minutes = divmod(minutes, 60)
        if hours:
            return f"{hours} ч {minutes:02d} мин" if minutes else f"{hours} ч"
        return f"{minutes} мин" if minutes else "меньше минуты"

    @staticmethod
    def _format_number(value: int) -> str:
        return f"{int(value or 0):,}".replace(",", " ")

    def _build_slides(self, data: dict) -> list[dict]:
        year = int(data.get("year") or 0)
        if not data.get("has_data"):
            return [{
                "kicker": f"ТВОЙ {year} ГОД",
                "title": "Пока нет итогов прослушивания",
                "value": "",
                "details": "В этом году пока не сохранилось ни одной сессии прослушивания.\n"
                           "Когда музыка будет звучать через Local Music, здесь появятся твои итоги.",
            }]

        summary = data.get("summary") or {}
        total_ms = int(summary.get("listened_ms") or 0)
        total_label = self._duration_label(total_ms)
        intro_details = (
            f"{self._format_number(summary.get('tracks', 0))} треков  ·  "
            f"{self._format_number(summary.get('artists', 0))} исполнителей  ·  "
            f"{self._format_number(summary.get('sessions', 0))} включений"
        )
        slides = [
            {
                "kicker": f"LOCAL MUSIC  ·  {year}",
                "title": "Это был твой год в музыке",
                "value": total_label,
                "details": intro_details,
            },
            {
                "kicker": "СКОЛЬКО МУЗЫКИ БЫЛО В ТВОЁМ ГОДУ",
                "title": "Музыка была рядом",
                "value": total_label,
                "details": (
                    f"За год состоялось {self._format_number(summary.get('sessions', 0))} "
                    f"сессий прослушивания."
                ),
            },
        ]

        top_artist = data.get("top_artist")
        if top_artist:
            slides.append({
                "kicker": "ИСПОЛНИТЕЛЬ ГОДА",
                "title": str(top_artist.get("artist") or "Неизвестный исполнитель"),
                "value": self._duration_label(top_artist.get("listened_ms", 0)),
                "details": (
                    f"{self._format_number(top_artist.get('tracks', 0))} разных треков  ·  "
                    f"{self._format_number(top_artist.get('sessions', 0))} включений"
                ),
            })

        top_track = data.get("top_track")
        if top_track:
            slides.append({
                "kicker": "ТРЕК ГОДА",
                "title": str(top_track.get("track_name") or "Неизвестный трек"),
                "value": self._duration_label(top_track.get("listened_ms", 0)),
                "details": (
                    f"{top_track.get('artist') or 'Неизвестный исполнитель'}  ·  "
                    f"{top_track.get('album') or 'Без названия'}  ·  "
                    f"{self._format_number(top_track.get('sessions', 0))} включений"
                ),
                "cover_path": top_track.get("cover_path", ""),
            })

        top_album = data.get("top_album")
        if top_album:
            slides.append({
                "kicker": "АЛЬБОМ ГОДА",
                "title": str(top_album.get("album") or "Без названия"),
                "value": self._duration_label(top_album.get("listened_ms", 0)),
                "details": (
                    f"{top_album.get('artist') or 'Неизвестный исполнитель'}  ·  "
                    f"{self._format_number(top_album.get('tracks', 0))} разных треков"
                ),
                "cover_path": top_album.get("cover_path", ""),
            })

        top_genres = data.get("top_genres") or []
        if top_genres:
            first_genre = top_genres[0]
            slides.append({
                "kicker": "ТВОЙ ГЛАВНЫЙ ЖАНР",
                "title": str(first_genre.get("genre") or "Разное"),
                "value": self._duration_label(first_genre.get("listened_ms", 0)),
                "details": (
                    f"В этом жанре звучало {self._format_number(first_genre.get('tracks', 0))} "
                    "разных треков."
                ),
            })

        top_day = data.get("top_day")
        if top_day:
            day_label = str(top_day.get("date") or "")
            try:
                day_label = datetime.strptime(day_label, "%Y-%m-%d").strftime("%d.%m.%Y")
            except ValueError:
                pass
            slides.append({
                "kicker": "САМЫЙ МУЗЫКАЛЬНЫЙ ДЕНЬ",
                "title": day_label,
                "value": self._duration_label(top_day.get("listened_ms", 0)),
                "details": (
                    f"{self._format_number(top_day.get('sessions', 0))} сессий за один день."
                ),
            })

        top_artists = data.get("top_artists") or []
        if len(top_artists) > 1:
            slides.append({
                "kicker": "ТВОЯ ПЯТЁРКА ИСПОЛНИТЕЛЕЙ",
                "title": "Кого ты слушал чаще всего",
                "value": "",
                "details": "",
                "tracks": [
                    {
                        "title": item.get("artist", "Неизвестный исполнитель"),
                        "artist": "",
                        "listened_ms": item.get("listened_ms", 0),
                    }
                    for item in top_artists[:5]
                ],
            })

        top_tracks = data.get("top_tracks") or []
        if top_tracks:
            slides.append({
                "kicker": "ТВОЙ САУНДТРЕК ГОДА",
                "title": "Песни, которые звучали чаще всего",
                "value": "",
                "details": "Подборка играет в фоне, пока ты листаешь итоги.",
                "tracks": [
                    {
                        "title": item.get("track_name", "Неизвестный трек"),
                        "artist": item.get("artist", "Неизвестный исполнитель"),
                        "listened_ms": item.get("listened_ms", 0),
                    }
                    for item in top_tracks[:5]
                ],
            })

        slides.append({
            "kicker": f"СПАСИБО ЗА {year} ГОД",
            "title": "До новых музыкальных открытий",
            "value": total_label,
            "details": "Твои итоги останутся в истории Local Music.",
        })
        return slides

    def set_data(self, data: dict) -> None:
        self._data = dict(data or {})
        self._slides = self._build_slides(self._data)
        self._slide_index = 0
        self._render_slide(animate=False)
        self.playback_note.setText(
            "В фоне играет твоя подборка самых прослушиваемых песен."
            if self._data.get("has_data")
            else "Когда появится история прослушиваний, здесь будет музыкальная подборка."
        )
        self.playback_requested.emit(self._data)

    def _clear_tracks(self) -> None:
        while self.tracks_layout.count():
            item = self.tracks_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def _render_slide(self, *, animate: bool = True) -> None:
        if not self._slides:
            return
        slide = self._slides[self._slide_index]
        self.slide_kicker.setText(str(slide.get("kicker") or ""))
        self.slide_title.setText(str(slide.get("title") or ""))
        self.slide_value.setText(str(slide.get("value") or ""))
        self.slide_value.setVisible(bool(slide.get("value")))
        self.slide_details.setText(str(slide.get("details") or ""))
        self.slide_details.setVisible(bool(slide.get("details")))

        cover_path = str(slide.get("cover_path") or "")
        pixmap = QPixmap(cover_path) if cover_path and Path(cover_path).is_file() else QPixmap()
        if not pixmap.isNull():
            self.cover.setPixmap(
                pixmap.scaled(
                    184, 184,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
            self.cover.show()
        else:
            self.cover.clear()
            self.cover.hide()

        self._clear_tracks()
        tracks = slide.get("tracks") or []
        for index, item in enumerate(tracks, 1):
            title = str(item.get("title") or "Неизвестный трек")
            artist = str(item.get("artist") or "")
            duration = self._duration_label(item.get("listened_ms", 0))
            line = QLabel(
                f"{index:02d}   {title}"
                + (f"  ·  {artist}" if artist else "")
                + f"     —     {duration}"
            )
            line.setObjectName("YearRecapTrackLine")
            line.setWordWrap(True)
            self.tracks_layout.addWidget(line)
        self.tracks_frame.setVisible(bool(tracks))

        total = len(self._slides)
        self.progress_label.setText(f"{self._slide_index + 1:02d} / {total:02d}")
        self.previous_button.setEnabled(self._slide_index > 0)
        self.next_button.setEnabled(self._slide_index < total - 1)
        self.next_button.setText("Завершить →" if self._slide_index == total - 1 else "Дальше →")
        if animate:
            self._slide_animation.stop()
            self._slide_animation.setStartValue(0.78)
            self._slide_animation.setEndValue(1.0)
            self._slide_animation.start()
        else:
            self._slide_effect.setOpacity(1.0)

    def next_slide(self) -> None:
        if self._slide_index < len(self._slides) - 1:
            self._slide_index += 1
            self._render_slide()

    def previous_slide(self) -> None:
        if self._slide_index > 0:
            self._slide_index -= 1
            self._render_slide()

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Right:
            self.next_slide()
            event.accept()
            return
        if event.key() == Qt.Key.Key_Left:
            self.previous_slide()
            event.accept()
            return
        super().keyPressEvent(event)



# Lunar Recap Experience 1.0
class YearlyRecapPage(YearlyRecapPage):
    def __init__(self, parent=None):
        super().__init__(parent)

        from .lunar_cat import CatIllustration

        self.cat = CatIllustration(self.slide_card)
        self.cat.setMaximumHeight(190)
        self.slide_card.layout().insertWidget(2, self.cat)
        self.cat.hide()

        self._ready = False
        self._slide_animation.finished.connect(self._unlock)

        self.play_button = QPushButton("Включить подборку года")
        self.play_button.setObjectName("GhostButton")
        self.play_button.clicked.connect(
            lambda: self.playback_requested.emit(self._data)
        )
        self.layout().insertWidget(
            self.layout().count()-1, self.play_button
        )
        self.play_button.hide()

        self.playback_note.setText(
            "Музыка включается по желанию."
        )

        for label in (
            self.slide_title,
            self.slide_value,
            self.slide_details,
            self.slide_kicker
        ):
            label.setTextFormat(Qt.TextFormat.PlainText)

    def _build_slides(self, data):
        from .lunar_mix import labels
        from .lunar_flow import MOON_PATH

        e = data.get("extended")

        if not e:
            return super()._build_slides(data)

        year = e["year"]

        if not e["has_data"]:
            return super()._build_slides({
                "year": year,
                "has_data": False
            })

        fmt = self._format_number
        dur = self._duration_label
        total = e["listened_ms"]

        tracks = e["top_tracks"]
        artists = e["top_artists"]
        albums = e["top_albums"]

        t = tracks[0] if tracks else {}
        a = artists[0] if artists else {}
        b = albums[0] if albums else {}

        act = e["activity"]
        disc = e["discoveries"]
        portrait = e["portrait"]

        def scene(title, value="", details="", **kw):
            return dict(
                title=title,
                value=value,
                details=details,
                kicker=f"LUNAR RECAP · {year}",
                **kw
            )

        def ranking(items, key):
            return [
                dict(
                    title=x.get(key) or "Без названия",
                    artist=x.get("artist", "") if key != "artist" else "",
                    listened_ms=x["listened_ms"]
                )
                for x in items[:5]
            ]

        def peak(key):
            item = act.get(key) or {}
            return item.get("label", item.get("date", "—"))

        minutes = total // 60000
        days, rem = divmod(minutes, 1440)
        hours, mins = divmod(rem, 60)

        return [
            scene(
                "Твой музыкальный год",
                str(year),
                "История, которую написал ты",
                cover_path=str(MOON_PATH)
            ),
            scene(
                "Время, проведённое с музыкой",
                fmt(minutes) + " минут",
                f"{days} д · {hours} ч · {mins} мин\n"
                f"{fmt(e['sessions'])} сессий · "
                f"{dur(e['average_active_day_ms'])} за активный день",
                counter=minutes
            ),
            scene(
                "Твоя музыкальная вселенная",
                fmt(e["unique_tracks"]) + " композиций",
                f"{fmt(e['unique_artists'])} исполнителей · "
                f"{fmt(e['unique_albums'])} альбомов"
            ),
            scene(
                "Композиция года",
                t.get("track_name", "—"),
                f"{t.get('artist', '')} · "
                f"{dur(t.get('listened_ms', 0))} · "
                f"{t.get('sessions', 0)} сессий",
                cover_path=t.get("cover_path", "")
            ),
            scene(
                "Топ-5 композиций",
                tracks=ranking(tracks, "track_name")
            ),
            scene(
                "Исполнитель года",
                a.get("artist", "—"),
                f"{dur(a.get('listened_ms', 0))} · "
                f"{a.get('tracks', 0)} композиций\n"
                f"{(a.get('top_track') or {}).get('track_name', '')}"
            ),
            scene(
                "Топ-5 исполнителей",
                tracks=ranking(artists, "artist")
            ),
            scene(
                "Альбом года",
                b.get("album", "—"),
                f"{b.get('artist', '')} · "
                f"{dur(b.get('listened_ms', 0))}",
                cover_path=b.get("cover_path", ""),
                tracks=ranking(albums[1:], "album")
            ),
            scene(
                "Созвездие жанров",
                labels().get(e["genres"][0]["id"], "Разное")
                if e["genres"] else "—",
                tracks=[
                    dict(
                        title=labels().get(x["id"], x["id"])
                        + f" · {x['share']:.0%}",
                        listened_ms=x["listened_ms"]
                    )
                    for x in e["genres"][:5]
                ]
            ),
            scene(
                "Ритм твоего года",
                peak("top_month"),
                f"{peak('top_weekday')} · {peak('top_day_period')}\n"
                f"Самый музыкальный день: {peak('top_day')}\n"
                "По времени начала сессий",
                tracks=[
                    dict(
                        title=x["label"],
                        listened_ms=x["listened_ms"]
                    )
                    for x in sorted(
                        act["months"],
                        key=lambda x: -x["listened_ms"]
                    )[:3]
                    if x["listened_ms"]
                ]
            ),
            scene(
                "Музыкальные открытия",
                fmt(disc["tracks"]) + " композиций",
                f"{disc['artists']} исполнителей впервые "
                "в сохранённой истории\n"
                f"{(disc.get('top_artist') or {}).get('artist', '')}"
            ),
            scene(
                "Твой музыкальный портрет",
                portrait["title"],
                portrait["message"],
                cat=True
            ),
            scene(
                "До встречи на Луне!",
                dur(total),
                "Мяу! Спасибо, что разделил этот год со мной. "
                "Услышимся в следующем!",
                cat=True
            )
        ]

    def set_loading(self):
        super().set_loading()

        if hasattr(self, "cat"):
            self._slide_animation.stop()
            self._ready = False
            self._slides = []
            self.cat.hide()
            self.play_button.hide()
            self._slide_effect.setOpacity(1.)

    def set_data(self, data):
        self._data = dict(data or {})
        self._slides = self._build_slides(self._data)
        self._slide_index = 0

        self.playback_note.setText(
            "Музыка включается по желанию."
        )
        self._render_slide()

    def _render_slide(self, *, animate=True):
        self._ready = False
        self._slide_animation.stop()

        super()._render_slide(animate=False)

        if not self._slides:
            return

        slide = self._slides[self._slide_index]

        self.cat.variant = "recap"
        self.cat.setVisible(bool(slide.get("cat")))

        self.previous_button.hide()
        self.next_button.hide()
        self.play_button.hide()
        self.year_combo.setEnabled(False)

        self.next_button.setText(
            "Сначала"
            if self._slide_index == len(self._slides)-1
            else "Дальше →"
        )

        mode = getattr(self.window(), "_lunar_motion", "full")

        duration = (
            4200 if animate and mode == "full"
            else 180 if animate and mode == "reduced"
            else 0
        )

        self._slide_animation.setDuration(duration)
        self._slide_animation.setStartValue(0.)
        self._slide_animation.setEndValue(1.)
        self._slide_animation.start()

    def _unlock(self):
        self._ready = True

        self.previous_button.setVisible(self._slide_index > 0)
        self.previous_button.setEnabled(self._slide_index > 0)

        self.next_button.show()
        self.next_button.setEnabled(bool(self._slides))

        self.year_combo.setEnabled(True)
        self.play_button.setVisible(
            bool(self._data.get("has_data"))
        )

    def next_slide(self):
        if not self._ready or not self._slides:
            return

        self._slide_index = (
            self._slide_index + 1
        ) % len(self._slides)

        self._render_slide()

    def previous_slide(self):
        if self._ready and self._slide_index > 0:
            super().previous_slide()

    def hideEvent(self, event):
        self._slide_animation.stop()
        super().hideEvent(event)

    def showEvent(self, event):
        super().showEvent(event)

        if self._slides and not self._ready:
            self._render_slide()



# LUNAR_RECAP_EXPERIENCE_11

from PyQt6.QtCore import (
    QVariantAnimation as _RecapAnimation,
    QRectF as _RecapRect,
    Qt as _RecapQt,
    QTimer as _RecapTimer,
)
from PyQt6.QtGui import (
    QPainter as _RecapPainter,
    QPixmap as _RecapPixmap,
    QColor as _RecapColor,
)
from PyQt6.QtWidgets import (
    QWidget as _RecapWidget,
    QGraphicsOpacityEffect as _RecapOpacity,
    QLabel as _RecapLabel,
)


def _recap_ease(value):
    value = max(0.0, min(1.0, float(value)))
    return value * value * (3.0 - 2.0 * value)


class _LunarRecapWipe(_RecapWidget):

    def __init__(self, parent):
        super().__init__(parent)

        from .lunar_flow import MOON_PATH

        self.moon = _RecapPixmap(str(MOON_PATH))
        self.before = _RecapPixmap()
        self.after = _RecapPixmap()
        self.cat_image = _RecapPixmap()
        self.progress = 0.0
        self.direction = 1

        self.setAttribute(
            _RecapQt.WidgetAttribute.WA_TransparentForMouseEvents
        )

        self.hide()

    def paintEvent(self, event):
        p = _RecapPainter(self)

        p.setRenderHint(
            _RecapPainter.RenderHint.Antialiasing
        )
        p.setRenderHint(
            _RecapPainter.RenderHint.SmoothPixmapTransform
        )

        w = self.width()
        h = self.height()
        t = _recap_ease(self.progress)

        bounds = _RecapRect(0, 0, w, h)

        p.fillRect(bounds, _RecapColor("#111114"))

        if not self.before.isNull():
            p.drawPixmap(
                bounds,
                self.before,
                _RecapRect(self.before.rect())
            )

        edge = w * (1.0 - t) if self.direction > 0 else w * t

        p.save()

        if self.direction > 0:
            p.setClipRect(_RecapRect(edge, 0, w-edge, h))
        else:
            p.setClipRect(_RecapRect(0, 0, edge, h))

        p.fillRect(bounds, _RecapColor("#111114"))

        if not self.after.isNull():
            p.drawPixmap(
                bounds,
                self.after,
                _RecapRect(self.after.rect())
            )

        p.restore()

        if not self.moon.isNull():
            size = h * 1.04

            x = (
                w + size / 2 - (w + size) * t
                if self.direction > 0
                else -size / 2 + (w + size) * t
            )

            p.save()
            p.translate(x, h / 2)
            p.rotate(-self.direction * 360.0 * t)

            target = _RecapRect(
                -size/2, -size/2, size, size
            )

            p.drawPixmap(
                target,
                self.moon,
                _RecapRect(self.moon.rect())
            )

            p.restore()

        if not self.cat_image.isNull():
            size = min(h * .23, 150)
            offset = size * 1.3
            x = edge + offset if self.direction > 0 else edge-offset
            bounce = abs(__import__("math").sin(t * 34)) * 9

            p.drawPixmap(
                _RecapRect(
                    x-size/2,
                    h-size-18-bounce,
                    size,
                    size
                ),
                self.cat_image,
                _RecapRect(self.cat_image.rect())
            )

        p.end()


class YearlyRecapPage(YearlyRecapPage):

    def __init__(self, parent=None):
        self._recap11_initialized = False
        super().__init__(parent)

        self._recap11_initialized = True
        self._recap11_busy = False
        self._recap11_effects = {}
        self._recap11_images = []
        self._recap11_text = []
        self._recap11_controls = []

        self._slide_animation.stop()

        # Remove the old whole-card opacity effect.
        self.slide_card.setGraphicsEffect(None)

        # The previous renderer still expects this attribute.
        # Keep a detached compatibility effect.
        self._slide_effect = _RecapOpacity(self)
        self._slide_effect.setOpacity(1.0)

        self._recap11_intro = _RecapAnimation(self)
        self._recap11_intro.valueChanged.connect(
            self._recap11_intro_frame
        )
        self._recap11_intro.finished.connect(
            self._recap11_finish
        )

        self._recap11_transition = _RecapAnimation(self)
        self._recap11_transition.valueChanged.connect(
            self._recap11_wipe_frame
        )
        self._recap11_transition.finished.connect(
            self._recap11_wipe_finished
        )

        self._recap11_wipe = _LunarRecapWipe(self)

        self._recap11_symbol = _RecapLabel()
        self._recap11_symbol.setAlignment(
            _RecapQt.AlignmentFlag.AlignCenter
        )
        self._recap11_symbol.setFixedHeight(94)
        self._recap11_symbol.hide()

        self.slide_card.layout().insertWidget(
            0, self._recap11_symbol
        )

        self._recap11_original_moon = self._recap11_wipe.moon

        if self._recap11_original_moon.isNull():
            raise RuntimeError("Original Lunar moon asset not found")

    def _recap11_mode(self):
        return getattr(self.window(), "_lunar_motion", "full")

    def _recap11_opacity(self, widget, value):
        effect = widget.graphicsEffect()

        if not isinstance(effect, _RecapOpacity):
            effect = _RecapOpacity(widget)
            widget.setGraphicsEffect(effect)

        effect.setOpacity(max(0.0, min(1.0, value)))

    def _recap11_stop(self):
        if not self._recap11_initialized:
            return

        self._recap11_intro.stop()
        self._recap11_transition.stop()
        self._recap11_wipe.hide()
        self._recap11_busy = False

        for widget in (
            self._recap11_images
            + self._recap11_text
            + self._recap11_controls
        ):
            try:
                self._recap11_opacity(widget, 1.0)
            except RuntimeError:
                pass

        self._recap11_images = []
        self._recap11_text = []
        self._recap11_controls = []

    def _recap11_prepare(self):
        self._recap11_stop()
        self._slide_animation.stop()

        # Render through Experience 1.0, but without its fade.
        super()._render_slide(animate=False)
        self._slide_animation.stop()

        if not self._slides:
            return False

        self._ready = False
        self._recap11_busy = True

        self._recap11_symbol.hide()

        images = []

        if not self.cover.isHidden():
            images.append(self.cover)

        if not self.cat.isHidden():
            images.append(self.cat)

        if not images:
            moon = self._recap11_original_moon.scaled(
                88, 88,
                _RecapQt.AspectRatioMode.KeepAspectRatio,
                _RecapQt.TransformationMode.SmoothTransformation
            )

            self._recap11_symbol.setPixmap(moon)
            self._recap11_symbol.show()
            images.append(self._recap11_symbol)

        self._recap11_images = images

        self._recap11_text = [
            widget for widget in (
                self.slide_kicker,
                self.slide_title,
                self.slide_value,
                self.slide_details,
                self.tracks_frame
            )
            if not widget.isHidden()
        ]

        self._recap11_controls = [
            self.previous_button,
            self.next_button,
            self.play_button
        ]

        self.previous_button.setVisible(self._slide_index > 0)
        self.next_button.show()
        self.play_button.setVisible(
            bool(self._data.get("has_data"))
        )

        for widget in self._recap11_controls:
            widget.setEnabled(False)
            self._recap11_opacity(widget, 0.0)

        self.year_combo.setEnabled(False)

        for widget in self._recap11_images + self._recap11_text:
            self._recap11_opacity(widget, 0.0)

        self.slide_card.layout().activate()
        self.layout().activate()

        return True

    def _recap11_intro_frame(self, value):
        t = float(value)

        image_alpha = _recap_ease(t / 2000.0)

        for widget in self._recap11_images:
            self._recap11_opacity(widget, image_alpha)

        # Stagger the text instead of fading the entire card.
        count = max(1, len(self._recap11_text))

        for index, widget in enumerate(self._recap11_text):
            delay = 2000.0 + index * (1000.0 / count)

            alpha = _recap_ease(
                (t-delay) / (4000.0-delay)
            )

            self._recap11_opacity(widget, alpha)

        controls_alpha = _recap_ease(
            (t-5000.0) / 300.0
        )

        for widget in self._recap11_controls:
            self._recap11_opacity(widget, controls_alpha)

    def _recap11_start_intro(self):
        mode = self._recap11_mode()

        duration = (
            5300 if mode == "full"
            else 450 if mode == "reduced"
            else 0
        )

        if duration == 0:
            self._recap11_intro_frame(5300)
            self._recap11_finish()
            return

        self._recap11_intro.setStartValue(0.0)
        self._recap11_intro.setEndValue(5300.0)
        self._recap11_intro.setDuration(duration)
        self._recap11_intro.start()

    def _recap11_finish(self):
        if not self._recap11_initialized:
            return

        self._recap11_intro_frame(5300)
        self._recap11_busy = False

        super()._unlock()

        self.play_button.setEnabled(True)

    def _unlock(self):
        # Ignore the old animation's completion signal.
        if not self._recap11_initialized:
            return

        if not self._recap11_busy:
            super()._unlock()

    def _render_slide(self, *, animate=True):
        if not self._recap11_initialized:
            return super()._render_slide(animate=animate)

        if not self._recap11_prepare():
            return

        if animate:
            self._recap11_start_intro()
        else:
            self._recap11_finish()

    def _recap11_wipe_frame(self, value):
        self._recap11_wipe.progress = float(value)
        self._recap11_wipe.update()

    def _recap11_wipe_finished(self):
        self._recap11_wipe.hide()
        self._recap11_wipe.before = _RecapPixmap()
        self._recap11_wipe.after = _RecapPixmap()
        self._recap11_wipe.cat_image = _RecapPixmap()
        self._recap11_start_intro()

    def _recap11_navigate(self, direction):
        if (
            self._recap11_busy
            or not self._ready
            or not self._slides
        ):
            return

        total = len(self._slides)
        destination = self._slide_index + direction

        if destination < 0:
            return

        destination %= total

        mode = self._recap11_mode()

        if mode != "full":
            self._slide_index = destination
            self._render_slide()
            return

        self._recap11_wipe.hide()

        before = self.grab()

        self._slide_index = destination

        if not self._recap11_prepare():
            return

        after = self.grab()

        wipe = self._recap11_wipe

        wipe.setGeometry(self.rect())
        wipe.before = before
        wipe.after = after
        wipe.direction = direction
        wipe.progress = 0.0

        wipe.cat_image = _RecapPixmap()

        # Only the portrait and closing scenes.
        if total == 13 and destination in (11, 12):
            if not self.cat.isHidden():
                self._recap11_opacity(self.cat, 1.0)
                wipe.cat_image = self.cat.grab()
                self._recap11_opacity(self.cat, 0.0)

        wipe.show()
        wipe.raise_()

        self._recap11_transition.setStartValue(0.0)
        self._recap11_transition.setEndValue(1.0)
        self._recap11_transition.setDuration(1800)
        self._recap11_transition.start()

    def next_slide(self):
        self._recap11_navigate(1)

    def previous_slide(self):
        self._recap11_navigate(-1)

    def set_loading(self):
        if self._recap11_initialized:
            self._recap11_stop()
            self._recap11_symbol.hide()
            self.year_combo.setEnabled(True)

        super().set_loading()

    def hideEvent(self, event):
        if self._recap11_initialized:
            self._recap11_stop()
            self._ready = False

        super().hideEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)

        if self._recap11_initialized:
            self._recap11_wipe.setGeometry(self.rect())



# LUNAR_RECAP_FINAL_10

import math as _rf_math
import re as _rf_re

from PyQt6.QtCore import (
    Qt as _RFQt,
    QPointF as _RFPoint,
    QRectF as _RFRect
)

from PyQt6.QtGui import (
    QColor as _RFColor,
    QPainter as _RFPainter,
    QPainterPath as _RFPath,
    QPen as _RFPen,
    QPixmap as _RFPixmap
)

from PyQt6.QtWidgets import (
    QWidget as _RFWidget,
    QLabel as _RFLabel,
    QSizePolicy as _RFSizePolicy
)


def _rf_crescent(size=768):
    """Clean transparent vector crescent."""

    image = _RFPixmap(size, size)
    image.fill(_RFQt.GlobalColor.transparent)

    p = _RFPainter(image)

    p.setRenderHint(
        _RFPainter.RenderHint.Antialiasing
    )

    p.scale(size/200, size/200)

    outer = _RFPath()
    outer.addEllipse(_RFRect(6, 6, 188, 188))

    inner = _RFPath()
    inner.addEllipse(_RFRect(57, -12, 169, 169))

    p.setPen(_RFQt.PenStyle.NoPen)
    p.setBrush(_RFColor("#d4b52c"))

    p.drawPath(outer.subtracted(inner))
    p.end()

    return image


def _rf_star(p, x, y, radius):
    path = _RFPath()

    for i in range(8):
        angle = i*_rf_math.pi/4
        r = radius if i % 2 == 0 else radius*.23

        point = _RFPoint(
            x+_rf_math.cos(angle)*r,
            y+_rf_math.sin(angle)*r
        )

        if i == 0:
            path.moveTo(point)
        else:
            path.lineTo(point)

    path.closeSubpath()
    p.drawPath(path)


class _RecapFinalChart(_RFWidget):
    """Animated visual summaries using actual recap data."""

    def __init__(self, parent=None):
        super().__init__(parent)

        self.kind = ""
        self.items = []
        self.progress = 0.0

        self.setMinimumHeight(155)
        self.setMaximumHeight(190)

        self.setSizePolicy(
            _RFSizePolicy.Policy.Expanding,
            _RFSizePolicy.Policy.Preferred
        )

        self.setAttribute(
            _RFQt.WidgetAttribute.WA_TransparentForMouseEvents
        )

        self.hide()

    def configure(self, kind, items):
        self.kind = kind
        self.items = list(items)
        self.progress = 0.0

        self.setVisible(bool(self.items))
        self.update()

    def paintEvent(self, event):
        if not self.items:
            return

        p = _RFPainter(self)

        p.setRenderHint(
            _RFPainter.RenderHint.Antialiasing
        )

        w = self.width()
        h = self.height()

        progress = max(
            0.0, min(1.0, self.progress)
        )

        gold = _RFColor("#d4b52c")
        muted = _RFColor("#b8b8c0")

        if self.kind == "genres":
            self._genres(
                p, w, h, progress, gold, muted
            )

        elif self.kind == "months":
            self._months(
                p, w, h, progress, gold, muted
            )

        p.end()

    def _genres(self, p, w, h, progress, gold, muted):
        items = self.items[:5]

        if not items:
            return

        spacing = w/(len(items)+1)

        positions = []

        for i, item in enumerate(items):
            x = spacing*(i+1)

            y = h*.43 + (
                _rf_math.sin(i*1.7)*h*.13
            )

            positions.append((x, y))

        # Connect the genre stars as a constellation.
        p.setOpacity(.25*progress)
        p.setPen(_RFPen(gold, 1))

        for a, b in zip(
            positions, positions[1:]
        ):
            p.drawLine(
                _RFPoint(*a), _RFPoint(*b)
            )

        for i, item in enumerate(items):
            x, y = positions[i]

            local = _recap_ease(
                progress*1.7-i*.12
            )

            share = max(
                0.0, min(1.0, item["share"])
            )

            radius = 5+share*25

            p.setOpacity(local*.16)
            p.setPen(_RFQt.PenStyle.NoPen)
            p.setBrush(gold)

            p.drawEllipse(
                _RFPoint(x, y),
                radius*1.8,
                radius*1.8
            )

            p.setOpacity(local)
            p.setBrush(gold)

            _rf_star(
                p, x, y, radius*local
            )

            p.setPen(gold)

            p.drawText(
                _RFRect(x-spacing/2, y+radius+7, spacing, 22),
                int(_RFQt.AlignmentFlag.AlignCenter),
                f"{share:.0%}"
            )

            p.setPen(muted)

            p.drawText(
                _RFRect(x-spacing/2, y+radius+29, spacing, 22),
                int(_RFQt.AlignmentFlag.AlignCenter),
                item["label"]
            )

    def _months(self, p, w, h, progress, gold, muted):
        items = self.items[:12]

        maximum = max(
            1,
            max(
                x["listened_ms"]
                for x in items
            )
        )

        left = 20
        available = max(1, w-40)
        step = available/len(items)

        baseline = h-29
        chart_height = h-54

        p.setOpacity(.22)
        p.setPen(_RFPen(gold, 1))

        p.drawLine(
            _RFPoint(left, baseline),
            _RFPoint(w-left, baseline)
        )

        for i, item in enumerate(items):
            local = _recap_ease(
                progress*1.6-i*.045
            )

            value = (
                item["listened_ms"]/maximum
            )

            height = chart_height*value*local

            x = left+i*step
            bar_width = min(24, step*.55)

            p.setOpacity(.85)
            p.setPen(_RFQt.PenStyle.NoPen)
            p.setBrush(gold)

            if height > 0:
                p.drawRoundedRect(
                    _RFRect(
                        x+(step-bar_width)/2,
                        baseline-height,
                        bar_width,
                        height
                    ),
                    3, 3
                )

            p.setOpacity(local)
            p.setPen(muted)

            p.drawText(
                _RFRect(x, baseline+4, step, 20),
                int(_RFQt.AlignmentFlag.AlignCenter),
                item["label"][:3]
            )


class YearlyRecapPage(YearlyRecapPage):

    def __init__(self, parent=None):
        self._rf_initialized = False

        super().__init__(parent)

        self._rf_moon = _rf_crescent()

        # Replace the square PNG only inside the recap.
        # The application's original brand asset is unchanged.
        self._recap11_wipe.moon = self._rf_moon
        self._recap11_original_moon = self._rf_moon

        self._rf_chart = _RecapFinalChart(
            self.slide_card
        )

        layout = self.slide_card.layout()

        index = layout.indexOf(self.tracks_frame)

        if index < 0:
            index = layout.count()

        layout.insertWidget(index, self._rf_chart)

        self._rf_rows = []
        self._rf_pixmaps = {}
        self._rf_sizes = {}
        self._rf_value = ""
        self._rf_counter = None

        self._rf_initialized = True

    def _rf_reset_images(self):
        for widget, pixmap in getattr(
            self, "_rf_pixmaps", {}
        ).items():
            try:
                widget.setPixmap(pixmap)
            except RuntimeError:
                pass

        self._rf_pixmaps = {}
        self._rf_sizes = {}

    def _recap11_prepare(self):
        if not self._rf_initialized:
            return super()._recap11_prepare()

        self._rf_reset_images()
        self._rf_chart.hide()
        self._rf_rows = []

        if not super()._recap11_prepare():
            return False

        slide = self._slides[self._slide_index]

        self._rf_value = self.slide_value.text()
        self._rf_counter = slide.get("counter")

        # Animate simple numeric statistics as counters.
        if self._rf_counter is None:
            match = _rf_re.match(
                r"^([\d\s\u00a0\u202f]+)(\s+\D.*)$",
                self._rf_value
            )

            if match:
                digits = "".join(
                    c for c in match.group(1)
                    if c.isdigit()
                )

                if digits:
                    self._rf_counter = int(digits)

        if (
            len(self._slides) == 13
            and self._slide_index == 0
        ):
            moon = self._rf_moon.scaled(
                184, 184,
                _RFQt.AspectRatioMode.KeepAspectRatio,
                _RFQt.TransformationMode.SmoothTransformation
            )

            self.cover.setPixmap(moon)

        for widget in self._recap11_images:
            if isinstance(widget, _RFLabel):
                pixmap = widget.pixmap()

                if pixmap is not None and not pixmap.isNull():
                    self._rf_pixmaps[widget] = _RFPixmap(
                        pixmap
                    )

                    self._rf_sizes[widget] = (
                        pixmap.width(),
                        pixmap.height()
                    )

        # Animate individual ranking rows.
        rows = self.tracks_frame.layout()

        if rows is not None:
            for i in range(rows.count()):
                widget = rows.itemAt(i).widget()

                if widget is not None:
                    self._rf_rows.append(widget)
                    self._recap11_opacity(widget, 0.0)

        extended = self._data.get("extended") or {}

        if len(self._slides) == 13 and extended:
            if self._slide_index == 8:
                from .lunar_mix import labels

                names = labels()

                self._rf_chart.configure(
                    "genres",
                    [
                        {
                            "label": names.get(
                                x["id"], x["id"]
                            ),
                            "share": x["share"]
                        }
                        for x in extended.get(
                            "genres", []
                        )[:5]
                    ]
                )

            elif self._slide_index == 9:
                activity = extended.get(
                    "activity", {}
                )

                self._rf_chart.configure(
                    "months",
                    activity.get("months", [])
                )

        self.slide_card.layout().activate()

        return True

    def _recap11_intro_frame(self, value):
        super()._recap11_intro_frame(value)

        if not self._rf_initialized:
            return

        t = float(value)

        mode = self._recap11_mode()

        image_progress = _recap_ease(
            t/2000.0
        )

        # Scale the pixmap inside its existing label.
        # Do not resize the layout or cause text jumps.
        if mode == "full":
            factor = .72+.28*image_progress
        else:
            factor = 1.0

        for widget, pixmap in self._rf_pixmaps.items():
            width, height = self._rf_sizes[widget]

            if factor >= .999:
                widget.setPixmap(pixmap)

            else:
                widget.setPixmap(
                    pixmap.scaled(
                        max(1, int(width*factor)),
                        max(1, int(height*factor)),
                        _RFQt.AspectRatioMode.KeepAspectRatio,
                        _RFQt.TransformationMode.SmoothTransformation
                    )
                )

        # Numeric counters finish before controls appear.
        if self._rf_counter is not None:
            progress = _recap_ease(
                (t-2450)/1550
            )

            if progress >= 1.0:
                self.slide_value.setText(
                    self._rf_value
                )

            else:
                value = round(
                    self._rf_counter*progress
                )

                text = _rf_re.sub(
                    r"^[\d\s\u00a0\u202f]+",
                    self._format_number(value)+" ",
                    self._rf_value,
                    count=1
                )

                self.slide_value.setText(text)

        # Ranking rows appear in order.
        for i, widget in enumerate(self._rf_rows):
            alpha = _recap_ease(
                (t-2750-i*180)/450
            )

            self._recap11_opacity(
                widget, alpha
            )

        if not self._rf_chart.isHidden():
            self._rf_chart.progress = _recap_ease(
                (t-2200)/1800
            )

            self._rf_chart.update()

    def _recap11_finish(self):
        super()._recap11_finish()

        if not self._rf_initialized:
            return

        self._rf_reset_images()

        if self._rf_counter is not None:
            self.slide_value.setText(
                self._rf_value
            )

        for widget in self._rf_rows:
            self._recap11_opacity(widget, 1.0)

        self._rf_chart.progress = 1.0
        self._rf_chart.update()

    def set_loading(self):
        if self._rf_initialized:
            self._rf_reset_images()
            self._rf_chart.hide()
            self._rf_rows = []
            self._rf_counter = None

        super().set_loading()

# LUNAR_CINEMATIC_INTEGRATION_50
# Preserve the legacy implementation for rollback.
LegacyYearlyRecapPage = YearlyRecapPage

from .recap_cinematic.page import (
    YearlyRecapPage as YearlyRecapPage
)
