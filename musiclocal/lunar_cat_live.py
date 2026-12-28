
"""Living Lunar mascot for the overview page."""

import math
import time
from collections import deque

from PyQt6.QtCore import Qt, QPointF, QRectF, QRect, QTimer
from PyQt6.QtGui import (
    QColor, QPainter, QPainterPath, QPen
)
from PyQt6.QtWidgets import QWidget, QSizePolicy

from .lunar_cat import CatIllustration


def smooth(value):
    value = max(0.0, min(1.0, value))
    return value * value * (3.0 - 2.0 * value)


# LUNAR_CAT_LIVE_11
class SunLayer(QWidget):
    """Transparent animation layer, clipped behind history."""

    def __init__(self, overview, mascot, history):
        super().__init__(overview)

        self.overview = overview
        self.mascot = mascot
        self.history = history

        self.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents
        )

        self.setAttribute(
            Qt.WidgetAttribute.WA_NoSystemBackground
        )

        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.hide()


    def sync_frame(self):
        phase = self.mascot.game_phase

        if phase < 0 or phase >= 5.2:
            self.hide()
            return

        cat = self.mascot

        scale = min(
            cat.width()/360,
            cat.height()/250
        )

        if scale <= 0:
            self.hide()
            return

        origin = cat.mapTo(
            self.overview,
            cat.rect().topLeft()
        )

        cx = origin.x() + cat.width()/2
        cy = origin.y() + cat.height()/2

        radius = max(5.0, 15*scale)

        start_x = cx + (42-180)*scale
        y = cy + (204-125)*scale

        history_origin = self.history.mapTo(
            self.overview,
            self.history.rect().topLeft()
        )

        history_right = (
            history_origin.x() + self.history.width()
        )

        if phase < 0.8:
            alpha = smooth(phase/0.8)
            x = start_x + 12*scale*(1-alpha)

        elif phase < 2.0:
            alpha = 1.0
            x = start_x

        else:
            alpha = 1.0

            progress = min(
                1.0,
                (phase-2.0)/3.2
            )

            # Fast initial push, then gradual slowdown.
            progress = 1.0-(1.0-progress)**2

            target_x = history_right-radius-4

            x = start_x + (
                target_x-start_x
            )*progress

        # Allocate only the rectangle occupied by the sun.
        padding = radius + 3

        left = math.floor(x-padding)
        top = math.floor(y-padding)
        size = math.ceil(padding*2)+1

        bounds = QRect(
            left, top, size, size
        )

        # Clip behind the history panel.
        visible_area = QRect(
            history_right,
            0,
            max(
                0,
                self.overview.width()-history_right
            ),
            self.overview.height()
        )

        bounds = bounds.intersected(visible_area)

        if bounds.isEmpty():
            self.hide()
            return

        self._sun_x = x-bounds.x()
        self._sun_y = y-bounds.y()
        self._sun_radius = radius
        self._sun_alpha = alpha

        self._sun_rotation = (
            (x-start_x)/max(radius, 1)
        )*180/math.pi

        if self.geometry() != bounds:
            self.setGeometry(bounds)

        if self.isHidden():
            self.show()
            self.raise_()

        self.update()

    def paintEvent(self, event):
        if not hasattr(self, "_sun_radius"):
            return

        p = QPainter(self)

        p.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        p.setOpacity(self._sun_alpha)

        p.translate(
            self._sun_x,
            self._sun_y
        )

        p.rotate(self._sun_rotation)

        r = self._sun_radius

        # The same flat golden palette as the original moon.
        gold = QColor("#d4b52c")
        dark_gold = QColor("#b89b25")

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(gold)

        p.drawEllipse(
            QPointF(0, 0), r, r
        )

        # Subtle surface marks make rotation visible.
        # No yarn lines, glow, or heavy outline.
        p.setBrush(dark_gold)

        p.drawEllipse(
            QPointF(-r*.31, -r*.28),
            r*.15, r*.12
        )

        p.drawEllipse(
            QPointF(r*.32, r*.21),
            r*.11, r*.09
        )

        p.drawEllipse(
            QPointF(-r*.08, r*.47),
            r*.07, r*.07
        )

        p.end()


class LiveLunarCat(CatIllustration):

    WAIT_SECONDS = 60.0
    GAME_SECONDS = 6.0

    def __init__(self, overview, history):
        super().__init__(overview)

        self.overview = overview
        self.history = history

        self.variant = "home_live"

        self.setObjectName("LunarLiveMascot")
        self.setAccessibleName("Lunar Cat")

        self.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents
        )

        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        self.setMinimumHeight(0)
        self.setMaximumHeight(310)

        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding
        )

        self.reaction_clicks = deque(maxlen=6)
        self.reaction_mood = "idle"
        self.reaction_until = 0.0
        self.reaction_started = 0.0
        self.reaction_gaze = 0.0

        self.elapsed = 0.0
        self.last_tick = time.monotonic()
        self.game_phase = -1.0

        self.timer.setTimerType(
            Qt.TimerType.PreciseTimer
        )

        self.timer.setInterval(33)

        self.sun_layer = SunLayer(
            overview, self, history
        )

    def set_motion(self, enabled):
        super().set_motion(enabled)

        self.last_tick = time.monotonic()

        if not self.motion:
            self.game_phase = -1.0
            self.sun_layer.hide()

    def showEvent(self, event):
        self.last_tick = time.monotonic()
        super().showEvent(event)

    def hideEvent(self, event):
        self.sun_layer.hide()
        self.last_tick = time.monotonic()
        super().hideEvent(event)


    def _tick(self):
        now = time.monotonic()

        dt = max(0.0, now-self.last_tick)
        self.last_tick = now

        mode = getattr(
            self.window(),
            "_lunar_motion",
            "full"
        )

        from .visual_preferences import enabled
        if mode != "full" or not enabled(self, "lunar_cat_animation"):
            self.motion = False
            self.game_phase = -1.0
            self.sun_layer.hide()
            self.timer.stop()
            self.update()
            return

        self.motion = True

        if (
            not self.isVisible()
            or self.window().isMinimized()
            or self.height() < 100
        ):
            self.sun_layer.hide()
            return

        # Use elapsed time rather than frame count.
        # Avoid large jumps after suspension.
        self.elapsed += min(dt, 0.25)

        cycle = (
            self.WAIT_SECONDS
            + self.GAME_SECONDS
        )

        if self.elapsed >= cycle:
            self.elapsed %= cycle

        playing = (
            self.elapsed >= self.WAIT_SECONDS
        )

        interval = 16 if playing else 33

        if self.timer.interval() != interval:
            self.timer.setInterval(interval)

        if playing:
            self.game_phase = (
                self.elapsed-self.WAIT_SECONDS
            )

            self.sun_layer.sync_frame()

        else:
            self.game_phase = -1.0

            if not self.sun_layer.isHidden():
                self.sun_layer.hide()

        self.update()



    def notice_favorite(self):
        from .visual_preferences import enabled
        if (self.isVisible() and self.motion and self.game_phase < 0
                and self.reaction_mood == "idle" and enabled(self, "lunar_cat_interaction")
                and enabled(self, "lunar_cat_animation")):
            self.reaction_started = time.monotonic()
            self.reaction_until = self.reaction_started + .82
            self.reaction_gaze = -.7
            self.reaction_mood = "curious"
            self.update()

    def react_to_click(self, x):
        from .visual_preferences import enabled
        if not enabled(self, "lunar_cat_interaction") or not enabled(self, "lunar_cat_animation"):
            return
        if getattr(
            self.window(), "_lunar_motion", "full"
        ) != "full":
            return

        now = time.monotonic()

        # Never interrupt the sun animation.
        if self.game_phase >= 0:
            return

        # Annoyance has a fixed duration.
        # Extra clicks cannot restart or extend it.
        if (
            self.reaction_mood == "annoyed"
            and now < self.reaction_until
        ):
            return

        while (
            self.reaction_clicks
            and now-self.reaction_clicks[0] > 3.0
        ):
            self.reaction_clicks.popleft()

        if (
            self.reaction_clicks
            and now-self.reaction_clicks[-1] < .08
        ):
            return

        self.reaction_clicks.append(now)

        count = len(self.reaction_clicks)

        self.reaction_gaze = max(
            -1., min(1., (x-183.5)/70)
        )

        if count >= 6:
            mood = "annoyed"
            duration = 3.5
            self.reaction_clicks.clear()

        elif count >= 3:
            mood = "surprised"
            duration = 1.6

        else:
            mood = "curious"
            duration = 1.3

        if mood != self.reaction_mood:
            self.reaction_started = now

        self.reaction_mood = mood
        self.reaction_until = now+duration

        self.update()

    def personality_state(self):
        if (
            not self.motion
            or self.game_phase >= 0
            or time.monotonic() >= self.reaction_until
        ):
            self.reaction_mood = "idle"
            return "idle", 0.0

        elapsed = (
            time.monotonic()-self.reaction_started
        )

        gaze = self.reaction_gaze*smooth(
            elapsed/.15
        )

        return self.reaction_mood, gaze

    def paint_live_paw(self, p, gold, dark):
        phase = self.game_phase

        if phase < 0.8 or phase >= 3.2:
            return

        if phase < 2.0:
            extension = smooth(
                (phase-0.8)/1.2
            )

            push = 0.0

        elif phase < 2.25:
            extension = 1.0

            push = smooth(
                (phase-2.0)/0.25
            )

        else:
            extension = 1.0-smooth(
                (phase-2.25)/0.95
            )

            push = extension

        if extension <= 0:
            return

        p.save()

        # Rounded black paw emerging from behind the moon.
        # The original crescent is drawn above this path.

        tip_x = (
            145
            - 79*extension
            - 13*push
        )

        tip_y = (
            184 + 20*extension
        )

        paw = QPainterPath(
            QPointF(153, 177)
        )

        paw.cubicTo(
            133,
            180,
            tip_x+25,
            tip_y-9,
            tip_x,
            tip_y
        )

        pen = QPen(dark, 17)

        pen.setCapStyle(
            Qt.PenCapStyle.RoundCap
        )

        pen.setJoinStyle(
            Qt.PenJoinStyle.RoundJoin
        )

        p.setPen(pen)

        p.setBrush(
            Qt.BrushStyle.NoBrush
        )

        p.drawPath(paw)

        # Rounded paw tip, without a golden outline.
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(dark)

        p.drawEllipse(
            QPointF(tip_x-2, tip_y),
            10, 9
        )

        p.restore()
