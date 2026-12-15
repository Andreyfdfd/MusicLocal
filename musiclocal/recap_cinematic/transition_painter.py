from PyQt6.QtCore import Qt, QRectF
from PyQt6.QtGui import (
    QColor, QPainter, QPainterPath
)

from .timeline import ease


class TransitionPainter:
    """Immutable-frame transition with no widget movement."""

    def __init__(self):
        self.before = None
        self.after = None
        self.direction = 1

    def prepare(self, before, after, direction=1):
        if direction not in (-1, 1):
            raise ValueError("Invalid direction")

        if before.isNull() or after.isNull():
            raise ValueError("Empty transition frame")

        self.before = before.copy()
        self.after = after.copy()
        self.direction = direction

    def clear(self):
        self.before = None
        self.after = None

    @staticmethod
    def draw_frame(p, rect, frame):
        p.drawPixmap(
            rect, frame, QRectF(frame.rect())
        )

    @staticmethod
    def crescent(p, x, y, radius, rotation):
        p.save()
        p.translate(x, y)
        p.rotate(rotation)

        outer = QPainterPath()

        outer.addEllipse(
            QRectF(
                -radius, -radius,
                radius*2, radius*2
            )
        )

        inner = QPainterPath()

        inner.addEllipse(
            QRectF(
                -radius*.37,
                -radius*1.12,
                radius*1.8,
                radius*1.8
            )
        )

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#d4b52c"))

        p.drawPath(outer.subtracted(inner))
        p.restore()

    def paint(self, p, rect, progress):
        if self.before is None or self.after is None:
            return

        p.save()
        p.setClipRect(rect)

        p.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        if progress <= 0:
            self.draw_frame(p, rect, self.before)
            p.restore()
            return

        if progress >= 1:
            self.draw_frame(p, rect, self.after)
            p.restore()
            return

        t = ease(progress)

        radius = rect.height()*.48

        x = (
            rect.right()+radius
            -(rect.width()+2*radius)*t
        )

        if self.direction == -1:
            x = rect.left()+rect.right()-x

        # The reveal boundary follows the moon.
        # Neither snapshot is resized or moved independently.
        self.draw_frame(p, rect, self.before)

        boundary = max(
            rect.left(),
            min(rect.right(), x)
        )

        if self.direction == 1:
            reveal = QRectF(
                boundary, rect.top(),
                rect.right()-boundary,
                rect.height()
            )
        else:
            reveal = QRectF(
                rect.left(), rect.top(),
                boundary-rect.left(),
                rect.height()
            )

        p.save()
        p.setClipRect(
            reveal,
            Qt.ClipOperation.IntersectClip
        )

        self.draw_frame(p, rect, self.after)
        p.restore()

        # Vector drawing: no rectangular PNG background.
        self.crescent(
            p, x, rect.center().y(),
            radius,
            -360*t*self.direction
        )

        p.restore()
