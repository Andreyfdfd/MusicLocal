import math

from PyQt6.QtCore import Qt, QPointF, QRectF
from PyQt6.QtGui import (
    QColor, QFont, QFontMetricsF,
    QPainter, QPainterPath, QPen,
    QLinearGradient
)

BG = "#111114"
DEEP = "#0c0c0f"
SURFACE = "#19191d"
GOLD = "#d4b52c"
BRIGHT = "#e7ca5e"
TEXT = "#eeeeef"
MUTED = "#b8b8c0"
DIM = "#8c8c96"

WIDTH = 1200
HEIGHT = 680


def clamp(value):
    return max(0.0, min(1.0, value))


def number(value):
    return f"{int(value):,}".replace(",", " ")


def minutes(ms):
    return number(max(0, ms)//60000)


def font(size, bold=False):
    f = QFont("Segoe UI")
    f.setPixelSize(max(1, int(size)))
    f.setBold(bold)
    return f


def text(p, rect, value, size=24,
         color=TEXT, bold=False,
         align=Qt.AlignmentFlag.AlignLeft,
         wrap=False):

    p.save()

    try:
        p.setFont(font(size, bold))
        p.setPen(QColor(color))

        flags = align | Qt.AlignmentFlag.AlignVCenter

        value = str(value or "")

        if wrap:
            flags |= Qt.TextFlag.TextWordWrap
        else:
            metrics = QFontMetricsF(p.font())

            value = metrics.elidedText(
                value,
                Qt.TextElideMode.ElideRight,
                max(0, int(rect.width()))
            )

        p.drawText(rect, int(flags), value)

    finally:
        p.restore()


def heading(p, index, title):
    text(
        p, QRectF(64, 30, 1072, 28),
        f"LUNAR RECAP / {index+1:02d}",
        14, GOLD
    )

    text(
        p, QRectF(64, 68, 1072, 65),
        title, 40, TEXT, True
    )


def metric(p, x, y, w, value, label,
           progress=1.0, size=64):

    p.save()
    p.setOpacity(clamp(progress))

    text(
        p, QRectF(x, y, w, size+12),
        value, size, BRIGHT, True
    )

    text(
        p, QRectF(x, y+size+14, w, 36),
        label, 21, MUTED
    )

    p.restore()


def wave(p, rect, phase=0.0, strength=.25):
    """Subdued procedural background wave."""

    p.save()
    p.setClipRect(rect)

    for line in range(6):
        path = QPainterPath()

        for i in range(121):
            x = rect.left()+rect.width()*i/120

            y = (
                rect.center().y()
                + line*7
                + math.sin(i*.085+phase+line*.16)*22
                + math.sin(i*.17-phase*.4)*9
            )

            if i == 0:
                path.moveTo(x, y)
            else:
                path.lineTo(x, y)

        color = QColor(GOLD)

        color.setAlphaF(
            clamp(strength*(1-line*.12))
        )

        p.setPen(QPen(color, 1.15))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)

    p.restore()


def background(p, rect, phase=0.0):
    p.fillRect(rect, QColor(BG))

    gradient = QLinearGradient(
        rect.topLeft(), rect.bottomRight()
    )

    gradient.setColorAt(0, QColor(BG))
    gradient.setColorAt(1, QColor(DEEP))

    p.fillRect(rect, gradient)

    wave(
        p,
        QRectF(
            rect.left(),
            rect.bottom()-115,
            rect.width(),
            115
        ),
        phase,
        .14
    )


def image(p, rect, pixmap, progress=1.0):
    if pixmap is None or pixmap.isNull():
        return False

    progress = clamp(progress)

    scale = .88+.12*progress

    ratio = min(
        rect.width()/pixmap.width(),
        rect.height()/pixmap.height()
    )*scale

    w = pixmap.width()*ratio
    h = pixmap.height()*ratio

    target = QRectF(
        rect.center().x()-w/2,
        rect.center().y()-h/2,
        w, h
    )

    p.save()
    p.setOpacity(progress)

    p.drawPixmap(
        target, pixmap,
        QRectF(pixmap.rect())
    )

    p.restore()

    return True


def cover(p, rect, pixmap, progress=1.0):
    p.save()

    clip = QPainterPath()
    clip.addRoundedRect(rect, 7, 7)

    p.setClipPath(clip)
    p.fillRect(rect, QColor(SURFACE))

    if not image(p, rect, pixmap, progress):
        p.setPen(QPen(QColor(GOLD), 1.2))
        p.setBrush(Qt.BrushStyle.NoBrush)

        radius = min(
            rect.width(), rect.height()
        )*.27

        for factor in (1, .72, .18):
            p.drawEllipse(
                rect.center(),
                radius*factor,
                radius*factor
            )

    p.restore()


def begin_scene(p, viewport):
    """Fit the logical scene into the available window."""

    p.save()

    p.setRenderHint(
        QPainter.RenderHint.Antialiasing
    )

    p.setRenderHint(
        QPainter.RenderHint.SmoothPixmapTransform
    )

    p.fillRect(viewport, QColor(BG))

    scale = min(
        viewport.width()/WIDTH,
        viewport.height()/HEIGHT
    )

    p.translate(
        viewport.center().x()-WIDTH*scale/2,
        viewport.center().y()-HEIGHT*scale/2
    )

    p.scale(scale, scale)

    logical = QRectF(0, 0, WIDTH, HEIGHT)

    p.setClipRect(logical)

    return logical


def end_scene(p):
    p.restore()
