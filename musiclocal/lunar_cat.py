from . import ui_language as _ui
"""Reusable Lunar Cat empty-state illustration."""

import math
import time

from PyQt6.QtCore import Qt, QPointF, QRectF, QTimer
from PyQt6.QtGui import (
    QColor, QPainter, QPainterPath, QPen, QFont
)
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QPushButton
)

from . import lunar_flow as flow


class CatIllustration(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.setMinimumHeight(190)
        self.setMaximumHeight(310)

        self.motion = True
        self.variant = "playlist"
        self.started = time.monotonic()

        self.timer = QTimer(self)
        self.timer.setInterval(50)
        self.timer.timeout.connect(self._tick)

    def set_motion(self, enabled):
        from .visual_preferences import enabled as preference_enabled
        if not preference_enabled(self, "lunar_cat_animation"):
            enabled = False
        self.motion = (
            enabled is True or enabled == "full"
        )

        if self.motion and self.isVisible():
            self.timer.start()
        else:
            self.timer.stop()

        self.update()

    def _tick(self):
        if self.isVisible() and not self.window().isMinimized():
            self.update()

    def showEvent(self, event):
        super().showEvent(event)

        mode = getattr(
            self.window(), "_lunar_motion", "full"
        )
        self.set_motion(mode)

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        t = time.monotonic() - self.started if self.motion else 0
        scale = min(self.width()/360, self.height()/250)

        p.translate(
            self.width()/2,
            self.height()/2
        )

        p.scale(scale, scale)
        p.translate(-180, -125)

        gold = QColor("#d4b52c")
        bright = QColor("#ffdf00")
        dark = QColor("#0c0c0f")

        # Quiet orbital background.
        p.setBrush(Qt.BrushStyle.NoBrush)

        for radius, alpha in ((112, 22), (103, 42)):
            color = QColor(gold)
            color.setAlpha(alpha)
            p.setPen(QPen(color, 1))
            p.drawEllipse(
                QPointF(180, 119), radius, radius
            )

        p.save()
        p.translate(0, math.sin(t*.8)*2)

        # Optional live mascot animation.
        paw_hook = getattr(self, "paint_live_paw", None)
        if callable(paw_hook):
            paw_hook(p, gold, dark)

        # Crescent moon.
        outer = QPainterPath()
        outer.addEllipse(QRectF(86, 23, 188, 188))

        inner = QPainterPath()
        inner.addEllipse(QRectF(137, 5, 169, 169))

        moon = outer.subtracted(inner)

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(gold)
        p.drawPath(moon)

        # Cat silhouette.
        body = QPainterPath()
        body.moveTo(143, 191)
        body.cubicTo(126, 166, 139, 137, 148, 127)
        body.lineTo(145, 96)
        body.lineTo(166, 111)
        body.quadTo(183, 104, 199, 112)
        body.lineTo(222, 95)
        body.lineTo(219, 128)
        body.cubicTo(235, 153, 222, 176, 205, 179)
        body.lineTo(210, 191)
        body.closeSubpath()

        p.setBrush(dark)
        p.setPen(QPen(gold, 1.6))
        p.drawPath(body)

        # Animated tail.
        mood_reader = getattr(
            self, "personality_state", None
        )

        mood, gaze = (
            mood_reader()
            if callable(mood_reader)
            else ("idle", 0.0)
        )

        sway = math.sin(t*1.6)*8

        if mood == "annoyed":
            sway = math.sin(t*8.0)*12

        tail = QPainterPath(QPointF(205, 185))
        tail.cubicTo(
            248, 213,
            276+sway, 173,
            252+sway, 160
        )
        tail.quadTo(
            239+sway, 154,
            243+sway, 169
        )

        pen = QPen(gold, 5)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)

        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(tail)

        # Eyes and occasional blink.
        blinking = self.motion and t % 5.5 > 5.25

        p.setPen(QPen(bright, 1.8))

        for x in (165, 202):
            eye = QPainterPath(QPointF(x-5, 137))

            if mood == "annoyed":
                eye = QPainterPath(
                    QPointF(
                        x-5,
                        131 if x < 180 else 137
                    )
                )

                eye.lineTo(
                    x+5,
                    137 if x < 180 else 131
                )

            elif mood in ("curious", "surprised"):
                p.save()
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(bright)

                p.drawEllipse(
                    QPointF(x+gaze*3, 135),
                    3.5,
                    6 if mood == "surprised" else 4.5
                )

                p.restore()
                continue

            elif blinking:
                eye.lineTo(x+5, 137)
            elif self.variant == "search_welcome":
                p.save()
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(bright)
                p.drawEllipse(
                    QPointF(x, 135), 3.5, 5
                )
                p.restore()
                continue
            else:
                eye.quadTo(x, 130, x+5, 137)

            p.drawPath(eye)

        nose = QPainterPath(QPointF(180, 146))
        nose.lineTo(187, 146)
        nose.lineTo(183.5, 150)
        nose.lineTo(180, 146)
        p.drawPath(nose)

        mouth = QPainterPath(QPointF(175, 153))
        mouth.quadTo(179, 158, 183.5, 150)
        mouth.quadTo(188, 158, 192, 153)
        p.drawPath(mouth)

        p.setPen(QPen(gold, .9))

        for y in (146, 153):
            p.drawLine(
                QPointF(151, y),
                QPointF(136, y-3)
            )
            p.drawLine(
                QPointF(216, y),
                QPointF(231, y-3)
            )

        p.restore()

        self.paint_accessory(p, gold, bright, dark)

        # Small stars.
        for x, y, radius in (
            (74, 47, 4),
            (287, 60, 5),
            (299, 112, 2),
            (65, 138, 2)
        ):
            p.setPen(QPen(gold, 1.2))
            p.drawLine(
                QPointF(x-radius, y),
                QPointF(x+radius, y)
            )
            p.drawLine(
                QPointF(x, y-radius),
                QPointF(x, y+radius)
            )

        p.end()


    # LUNAR_CAT_COLLECTION

    def paint_accessory(self, p, gold, bright, dark):
        p.save()
        p.setPen(QPen(gold, 1.8))
        p.setBrush(Qt.BrushStyle.NoBrush)

        if self.variant == "update":
            p.setBrush(gold)
            p.drawRoundedRect(QRectF(155,164,58,43),4,4)
            p.setBrush(bright)
            p.drawRoundedRect(QRectF(151,158,66,12),3,3)
            p.drawRect(QRectF(181,159,7,48))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QRectF(166,144,18,14))
            p.drawEllipse(QRectF(184,144,18,14))
        elif self.variant == "favorites":
            heart = QPainterPath()
            heart.moveTo(184, 207)
            heart.cubicTo(143, 180, 145, 153, 165, 157)
            heart.quadTo(178, 157, 184, 170)
            heart.quadTo(190, 157, 203, 157)
            heart.cubicTo(223, 153, 225, 180, 184, 207)
            heart.closeSubpath()

            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(bright)
            p.drawPath(heart)

            p.setPen(QPen(gold, 1))
            p.setBrush(dark)
            p.drawEllipse(QPointF(154, 183), 8, 6)
            p.drawEllipse(QPointF(214, 183), 8, 6)

        elif self.variant == "history":
            for i in range(5):
                x = 70+i*21
                y = 222-(i%2)*12

                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(gold)
                p.drawEllipse(QPointF(x,y), 4, 3)

                for dx in (-4,0,4):
                    p.drawEllipse(
                        QPointF(x+dx,y-6), 1.7, 2
                    )

        elif self.variant == "search":
            p.save()
            p.translate(207, 142)
            p.rotate(-24)

            p.setPen(QPen(dark, 1.5))
            p.setBrush(gold)
            p.drawRoundedRect(
                QRectF(0,-8,68,16), 3, 3
            )

            p.setBrush(bright)
            p.drawRoundedRect(
                QRectF(54,-12,16,24), 3, 3
            )

            p.setBrush(dark)
            p.drawRoundedRect(
                QRectF(-4,-6,9,12), 2, 2
            )

            p.restore()

        elif self.variant == "tracks":
            p.setPen(QPen(bright, 4))
            p.drawArc(
                QRectF(137,101,92,86),
                0,180*16
            )

            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(bright)

            for x in (132,220):
                p.drawRoundedRect(
                    QRectF(x,133,14,30), 5, 5
                )

        elif self.variant == "albums":
            p.setPen(QPen(gold, 1.5))
            p.setBrush(dark)
            p.drawEllipse(QPointF(184,184), 33,33)

            p.setBrush(Qt.BrushStyle.NoBrush)

            for r in (26,20,14):
                p.setPen(QPen(QColor("#51472a"),1))
                p.drawEllipse(QPointF(184,184),r,r)

            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(bright)
            p.drawEllipse(QPointF(184,184),9,9)

            p.setBrush(dark)
            p.drawEllipse(QPointF(184,184),2,2)

        elif self.variant == "artists":
            p.setPen(QPen(gold,2.5))

            p.drawLine(
                QPointF(265,143),
                QPointF(265,218)
            )
            p.drawLine(
                QPointF(246,218),
                QPointF(284,218)
            )

            p.setBrush(bright)
            p.drawRoundedRect(
                QRectF(254,107,22,42),10,10
            )

            p.setPen(QPen(dark,1))

            for y in range(113,131,5):
                p.drawLine(
                    QPointF(258,y),
                    QPointF(272,y)
                )

        elif self.variant == "genres":
            for strand in range(5):
                wave = QPainterPath()

                for x in range(25,336,3):
                    y = 205+strand*7+math.sin(
                        x*.045+strand*.35
                    )*8

                    if x == 25:
                        wave.moveTo(x,y)
                    else:
                        wave.lineTo(x,y)

                color = QColor(gold)
                color.setAlpha(130-strand*17)

                p.setPen(QPen(color,1.3))
                p.drawPath(wave)

        elif self.variant in (
            "playlist_detail", "search_welcome"
        ):
            p.setPen(QPen(bright,3))

            p.drawLine(
                QPointF(260,105),
                QPointF(260,151)
            )

            p.drawLine(
                QPointF(260,105),
                QPointF(281,113)
            )

            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(bright)
            p.drawEllipse(QPointF(252,151),9,6)

        p.restore()


class LunarCat(QWidget):
    def __init__(
        self,
        title="Мяу... А где вся музыка?",
        message="Я уже занял место на Луне,\n"
                "а ты ещё не создал ни одного плейлиста.",
        button_text="",
        callback=None,
        parent=None,
        variant="playlist"
    ):
        super().__init__(parent)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 8, 15, 16)
        layout.setSpacing(10)

        layout.addStretch(1)

        self.illustration = CatIllustration(self)
        self.illustration.variant = variant
        layout.addWidget(self.illustration, 1)

        heading = _ui.bind(QLabel(title), title)
        heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        heading.setWordWrap(True)
        heading.setStyleSheet(
            "color: #ffdf00; font-size: 26px;"
            "font-weight: 650; background: transparent;"
        )
        layout.addWidget(heading)

        caption = _ui.bind(QLabel(message), message)
        caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        caption.setWordWrap(True)
        caption.setStyleSheet(
            "color: #b8b8c0; font-size: 15px;"
            "background: transparent;"
        )
        layout.addWidget(caption)

        if button_text and callback:
            button = _ui.bind(QPushButton(button_text), button_text)
            button.setMinimumHeight(42)
            button.setCursor(
                Qt.CursorShape.PointingHandCursor
            )
            button.setStyleSheet(
                "QPushButton {"
                "background: #ffdf00; color: #111114;"
                "border: none; border-radius: 21px;"
                "padding: 10px 24px;"
                "font-size: 14px; font-weight: 600;"
                "}"
                "QPushButton:hover {background: #ffe84a;}"
                "QPushButton:pressed {background: #e6c900;}"
            )
            button.clicked.connect(lambda: callback())

            layout.addWidget(
                button,
                alignment=Qt.AlignmentFlag.AlignHCenter
            )

        layout.addStretch(1)

    def set_motion(self, enabled):
        self.illustration.set_motion(enabled)


CAT_MESSAGES = {
    "favorites": (
        "Неужели ни одна песня не украла твоё сердечко?",
        "Нажми на сердечко рядом с любимой песней. "
        "Я буду беречь её здесь."
    ),
    "history": (
        "Здесь пока тихо...",
        "Давай оставим музыкальные следы на Луне!"
    ),
    "search_welcome": (
        "Интересно, что мы сегодня послушаем?",
        "Мои ушки уже готовы. "
        "Найдём что-нибудь интересное!"
    ),
    "search": (
        "Я обыскал всю Луну. Ничего не нашёл!",
        "Попробуй изменить запрос. "
        "Вдруг музыка спряталась за другим кратером?"
    ),
    "tracks": (
        "Даже на Луне бывает больше звуков...",
        "Добавь музыку в медиатеку. "
        "Мои наушники уже готовы."
    ),
    "albums": (
        "Моя коллекция пластинок пока пуста. А твоя?",
        "Добавь музыку, и здесь появятся твои альбомы."
    ),
    "artists": (
        "Кажется, сегодня никто не выступает.",
        "Я уже приготовил микрофон для твоих исполнителей."
    ),
    "genres": (
        "Пока что мой любимый жанр — мурчание.",
        "Добавь музыку, чтобы мы нашли что-нибудь ещё."
    ),
    "playlist_detail": (
        "Мяу! Этот плейлист пока молчит.",
        "Добавь сюда несколько любимых композиций."
    ),
}


def collection_cat(kind):
    title, message = CAT_MESSAGES.get(
        kind, CAT_MESSAGES["tracks"]
    )

    return LunarCat(
        title=title,
        message=message,
        variant=kind
    )


def install_cat(page, layout, kind):
    page.collection_cat = collection_cat(kind)
    layout.addWidget(page.collection_cat, 1)
    page.collection_cat.hide()


def show_collection_cat(page, visible, view):
    cat = getattr(page, "collection_cat", None)

    if cat is None:
        return

    cat.setVisible(bool(visible))
    view.setVisible(not visible)

    if visible:
        page.empty.hide()
