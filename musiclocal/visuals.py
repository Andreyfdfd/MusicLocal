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
        track_top = center_y - self.track_height / 2.0
        track_rect = QRectF(left, track_top, width, self.track_height)
        track_radius = self.track_height / 2.0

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
                left, track_top, max(0.1, handle_x - left), self.track_height
            )
            gradient = QLinearGradient(left, center_y, right, center_y)
            gradient.setColorAt(0.0, QColor("#e4c900"))
            gradient.setColorAt(1.0, QColor("#ffe45c"))
            painter.setBrush(gradient)
            painter.drawRoundedRect(fill_rect, track_radius, track_radius)

        # Dark outer ring gives the yellow thumb clear contrast without a
        # rectangular focus frame; hover/drag simply adds a lighter inner face.
        outer_radius = self.handle_radius + (1.0 if self.underMouse() else 0.0)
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

    def set_summary_text(self, text: str) -> None:
        text = str(text or "Очередь")
        if text != self._summary_text:
            self._summary_text = text
            self.update()

    def paintEvent(self, event) -> None:
        painter = QStylePainter(self)
        option = QStyleOptionComboBox()
        self.initStyleOption(option)
        option.currentText = self._summary_text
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
        self.setToolTip(tooltip)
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
        self.setToolTip(
            "Случайный порядок" if mode == "shuffle" else "Повтор: выключен"
        )

    def set_repeat_mode(self, mode: int) -> None:
        self.repeat_mode = max(0, min(2, int(mode)))
        self.setToolTip(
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
        self.setFixedSize(54, 54)
        self.setObjectName("PlayerPlayButton")
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setToolTip("Воспроизведение / пауза")

    def set_playing(self, playing: bool) -> None:
        playing = bool(playing)
        if self._playing != playing:
            self._playing = playing
            self.update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#17150c"))
        cx = self.width() / 2.0
        cy = self.height() / 2.0

        if self._playing:
            painter.drawRoundedRect(QRectF(cx - 7, cy - 9, 5, 18), 1.5, 1.5)
            painter.drawRoundedRect(QRectF(cx + 2, cy - 9, 5, 18), 1.5, 1.5)
        else:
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
        self.setCheckable(True)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setToolTip("Добавить в избранное")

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
    START_OPACITY = 0.90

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
