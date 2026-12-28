
"""Shared Lunar touch effects and subtle background stars."""

import math
import random
import time
from collections import deque

from PyQt6.QtCore import (
    Qt, QObject, QEvent, QTimer,
    QPointF, QRect, QRectF
)

from PyQt6.QtGui import (
    QColor, QPainter, QPainterPath,
    QPen, QRegion
)

from PyQt6.QtWidgets import (
    QApplication, QWidget, QLabel,
    QAbstractButton, QAbstractItemView,
    QLineEdit, QTextEdit, QPlainTextEdit,
    QComboBox, QAbstractSpinBox,
    QAbstractSlider, QMenu, QFrame
)


GOLD = QColor("#d4b52c")


def star(p, x, y, radius):
    path = QPainterPath()

    for i in range(8):
        angle = -math.pi/2 + i*math.pi/4
        r = radius if i % 2 == 0 else radius*.25

        point = QPointF(
            x+math.cos(angle)*r,
            y+math.sin(angle)*r
        )

        if i == 0:
            path.moveTo(point)
        else:
            path.lineTo(point)

    path.closeSubpath()
    p.drawPath(path)


class TouchLayer(QWidget):

    MAX_BURSTS = 8
    DURATION = .85

    def __init__(self, window):
        super().__init__(window)

        self.window_ref = window
        self.bursts = deque(maxlen=self.MAX_BURSTS)

        self.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents
        )

        self.setAttribute(
            Qt.WidgetAttribute.WA_NoSystemBackground
        )

        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.setInterval(16)
        self.timer.timeout.connect(self.advance)

        self.hide()

    def add(self, point):
        from .visual_preferences import enabled
        if not enabled(self.window_ref, "lunar_touch_effects"):
            return
        mode = getattr(
            self.window_ref, "_lunar_motion", "full"
        )

        if mode == "off":
            return

        now = time.monotonic()

        # Merge extremely frequent clicks.
        if self.bursts:
            last = self.bursts[-1]

            if (
                now-last[2] < .055
                and abs(point.x()-last[0]) < 12
                and abs(point.y()-last[1]) < 12
            ):
                return

        self.bursts.append((
            point.x(), point.y(), now
        ))

        self.setGeometry(self.window_ref.rect())

        if self.isHidden():
            self.show()

        self.raise_()
        self.update()

        if not self.timer.isActive():
            self.timer.start()

    def clear(self):
        self.bursts.clear()
        self.timer.stop()
        self.hide()

    def advance(self):
        w = self.window_ref

        if (
            not w.isVisible()
            or w.isMinimized()
            or getattr(w, "_lunar_motion", "full") == "off"
        ):
            self.clear()
            return

        now = time.monotonic()

        duration = (
            .25 if getattr(w, "_lunar_motion", "full")
            == "reduced" else self.DURATION
        )

        dirty = QRegion()

        for x, y, started in self.bursts:
            dirty = dirty.united(QRegion(
                QRect(int(x)-52, int(y)-52, 105, 105)
            ))

        while (
            self.bursts
            and now-self.bursts[0][2] >= duration
        ):
            self.bursts.popleft()

        if not self.bursts:
            self.clear()
            return

        # Repaint only the regions containing effects.
        self.update(dirty)

    def paintEvent(self, event):
        p = QPainter(self)

        p.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        now = time.monotonic()

        reduced = (
            getattr(
                self.window_ref,
                "_lunar_motion", "full"
            ) == "reduced"
        )

        duration = .25 if reduced else self.DURATION

        for x, y, started in self.bursts:
            u = min(1., (now-started)/duration)

            if u >= 1:
                continue

            ease = 1-(1-u)**2

            radius = 4+ease*(15 if reduced else 38)

            p.setOpacity(.26*(1-u))
            p.setPen(QPen(GOLD, 1.0))
            p.setBrush(Qt.BrushStyle.NoBrush)

            p.drawEllipse(
                QPointF(x, y), radius, radius
            )

            if reduced:
                continue

            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(GOLD)

            for i in range(5):
                angle = i*math.tau/5+.3
                distance = 5+ease*31

                p.setOpacity(.60*(1-u))

                star(
                    p,
                    x+math.cos(angle)*distance,
                    y+math.sin(angle)*distance,
                    2.4*(1-u)+.3
                )

        p.end()




# LUNAR_STARDUST_12
class StardustLayer(QWidget):

    COUNT = 48

    def __init__(self, window):
        super().__init__(window)

        self.window_ref = window

        self.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents
        )

        self.setAttribute(
            Qt.WidgetAttribute.WA_NoSystemBackground
        )

        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        rng = random.Random(1703)

        self.points = []

        for row in range(6):
            for col in range(8):
                self.points.append((
                    (col+rng.random())/8,
                    (row+rng.random())/6,
                    rng.uniform(1.0, 2.1),
                    rng.uniform(7.0, 18.0),
                    rng.uniform(.26, .48),
                    rng.uniform(11, 20)
                    if len(self.points) % 4 == 0
                    else rng.uniform(4, 9)
                ))

        self.safe_points = []
        self.elapsed = 0.0
        self.last_tick = time.monotonic()

        self.timer = QTimer(self)

        self.timer.setTimerType(
            Qt.TimerType.PreciseTimer
        )

        self.timer.setInterval(33)
        self.timer.timeout.connect(self.advance)

        self.hide()

    def frame_points(self):
        width = self.width()
        height = self.height()

        if width < 100 or height < 100:
            return []

        result = []
        margin = 30

        for nx, ny, radius, speed, alpha, tail in self.points:
            x = (
                (nx*(width+2*margin)
                 -self.elapsed*speed*.65)
                % (width+2*margin)
            )-margin

            y = (
                (ny*(height+2*margin)
                 +self.elapsed*speed)
                % (height+2*margin)
            )-margin

            result.append((
                x, y, radius, alpha, tail
            ))

        return result

    def dirty_region(self, points):
        dirty = QRegion()

        for x, y, radius, alpha, tail in points:
            left = math.floor(x-radius-3)
            top = math.floor(y-tail-radius-3)

            right = math.ceil(
                x+tail*.65+radius+3
            )

            bottom = math.ceil(y+radius+3)

            dirty = dirty.united(QRegion(
                QRect(
                    left,
                    top,
                    right-left+1,
                    bottom-top+1
                )
            ))

        return dirty

    def rebuild(self):
        w = self.window_ref

        self.setGeometry(w.rect())

        self.last_tick = time.monotonic()

        if (
            not w.isVisible()
            or w.isMinimized()
            or getattr(w, "_lunar_motion", "full") == "off"
        ):
            self.hide()
            return

        self.safe_points = self.frame_points()

        self.show()
        self.raise_()
        self.update()

    def advance(self):
        w = self.window_ref

        now = time.monotonic()

        dt = max(0.0, now-self.last_tick)
        self.last_tick = now

        mode = getattr(w, "_lunar_motion", "full")

        if (
            not w.isVisible()
            or w.isMinimized()
            or mode == "off"
        ):
            self.hide()
            return

        if mode == "full":
            self.elapsed += min(dt, .15)

        previous = self.safe_points
        self.safe_points = self.frame_points()

        if self.isHidden():
            self.show()
            self.raise_()

        # Redraw old and new positions to prevent trails
        # caused by stale pixels in the backing store.
        dirty = self.dirty_region(previous).united(
            self.dirty_region(self.safe_points)
        )

        if not dirty.isEmpty():
            self.update(dirty)

    def _sprite(self, radius, alpha, tail, mode, ratio):
        from PyQt6.QtGui import QLinearGradient, QPixmap
        image = QPixmap(round(28*ratio), round(32*ratio))
        image.setDevicePixelRatio(ratio)
        image.fill(Qt.GlobalColor.transparent)
        p = QPainter(image)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        x, y = 6, 25
        p.setOpacity(1.0)

        if mode == "full":
            # A short, tapered golden meteor trail.
            gradient = QLinearGradient(
                QPointF(x, y),
                QPointF(x+tail*.65, y-tail)
            )

            head = QColor("#d4b52c")
            head.setAlphaF(alpha*.85)

            tip = QColor("#d4b52c")
            tip.setAlphaF(0.0)

            gradient.setColorAt(0.0, head)
            gradient.setColorAt(1.0, tip)

            from PyQt6.QtGui import QBrush

            pen = QPen(QBrush(gradient), .9)

            pen.setCapStyle(
                Qt.PenCapStyle.RoundCap
            )

            p.setPen(pen)

            p.drawLine(
                QPointF(x, y),
                QPointF(x+tail*.65, y-tail)
            )

        # The star head remains a small, recognizable
        # four-point shape rather than a single pixel.
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#e7ca5e"))

        p.setOpacity(min(.75, alpha+.12))

        star(p, x, y, radius)

        p.end()
        return image

    def paintEvent(self, event):
        ratio = self.devicePixelRatioF()
        mode = getattr(self.window_ref, "_lunar_motion", "full")
        if getattr(self, "_sprite_key", None) != (mode, ratio):
            self._sprite_key = mode, ratio
            self._sprites = [self._sprite(r, a, tail, mode, ratio)
                             for _, _, r, _, a, tail in self.points]
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        area = event.rect()
        for (x, y, *_), image in zip(self.safe_points, self._sprites):
            if area.intersects(QRect(int(x)-6, int(y)-25, 30, 34)):
                p.drawPixmap(QPointF(x-6, y-25), image)
        p.end()


class LunarInteraction(QObject):

    def __init__(self, window):
        super().__init__(window)

        self.window_ref = window

        self.stardust = StardustLayer(window)
        self.touch = TouchLayer(window)

        self.refresh_timer = QTimer(self)
        self.refresh_timer.setSingleShot(True)
        self.refresh_timer.setInterval(100)
        self.refresh_timer.timeout.connect(self.refresh)

        QApplication.instance().installEventFilter(self)

        window.stack.currentChanged.connect(
            self.schedule_refresh
        )

        self.schedule_refresh()

    def shutdown(self):
        QApplication.instance().removeEventFilter(self)
        self.refresh_timer.stop()
        self.stardust.timer.stop()
        self.touch.clear()

    def schedule_refresh(self, *args):
        if self.window_ref._closing:
            return
        self.stardust.hide()
        self.refresh_timer.start()

    def refresh(self):
        from .visual_preferences import enabled
        w = self.window_ref
        if not enabled(w, "lunar_stardust"):
            self.stardust.timer.stop()
            self.stardust.hide()
            return

        if not w.isVisible() or w.isMinimized():
            self.stardust.timer.stop()
            self.stardust.hide()
            return

        self.stardust.rebuild()

        if getattr(w, "_lunar_motion", "full") == "full":
            self.stardust.timer.start()
        else:
            self.stardust.timer.stop()

        if not self.touch.isHidden():
            self.touch.raise_()

    def react_cat(self, global_point):
        from .visual_preferences import enabled
        if not enabled(self.window_ref, "lunar_cat_interaction") or not enabled(self.window_ref, "lunar_cat_animation"):
            return
        from .lunar_cat_live import LiveLunarCat

        cat = self.window_ref.findChild(LiveLunarCat)

        if cat is None or not cat.isVisible():
            return

        local = cat.mapFromGlobal(global_point)

        scale = min(
            cat.width()/360,
            cat.height()/250
        )

        if scale <= 0:
            return

        x = (
            (local.x()-cat.width()/2)/scale+180
        )

        y = (
            (local.y()-cat.height()/2)/scale+125
        )

        # Only the immediate vicinity of the mascot.
        if (
            35 <= x <= 320
            and 10 <= y <= 240
        ):
            cat.react_to_click(x)

    def eventFilter(self, source, event):
        w = self.window_ref

        kind = event.type()
        if kind not in (QEvent.Type.Resize, QEvent.Type.Show, QEvent.Type.Hide,
                        QEvent.Type.WindowStateChange, QEvent.Type.MouseButtonPress,
                        QEvent.Type.Enter, QEvent.Type.FocusIn):
            return False
        if not isinstance(source, QWidget):
            return False

        if source.window() is not w:
            return False

        if kind in (QEvent.Type.Enter, QEvent.Type.FocusIn, QEvent.Type.MouseButtonPress):
            from .motion import attach
            if attach(source):
                if kind != QEvent.Type.MouseButtonPress:
                    source._flow_feedback.focus.to(1)
                return False
        if kind in (
            QEvent.Type.Resize,
            QEvent.Type.Show,
            QEvent.Type.WindowStateChange
        ) and source is w:
            self.schedule_refresh()

        if kind == QEvent.Type.Hide and source is w:
            self.touch.clear()
            self.stardust.timer.stop()
            self.stardust.hide()

        if kind == QEvent.Type.MouseButtonPress:
            if event.button() != Qt.MouseButton.LeftButton:
                return False

            if (
                QApplication.activeModalWidget() is not None
                or QApplication.activePopupWidget() is not None
            ):
                return False

            point = event.globalPosition().toPoint()

            self.touch.add(w.mapFromGlobal(point))
            self.react_cat(point)

        # Never consume input events.
        return False
