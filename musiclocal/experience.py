"""Visual composition shared by the library, home and listening stage."""
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient
from PyQt6.QtWidgets import QPushButton

from .design import ACCENT, EXPERIENCE, MUTED


def artwork_tone(pixmap):
    if not pixmap or pixmap.isNull():
        return QColor("#ae802f")
    image = pixmap.toImage().scaled(1, 1, Qt.AspectRatioMode.IgnoreAspectRatio,
                                    Qt.TransformationMode.SmoothTransformation)
    color = image.pixelColor(0, 0)
    hue = color.hsvHue() if color.hsvSaturation() > 36 else 40
    return QColor.fromHsv(hue, min(155, max(85, color.hsvSaturation())), 175)


def backdrop(painter, bounds, tone):
    fill = QLinearGradient(bounds.topLeft(), bounds.bottomRight())
    fill.setColorAt(0, QColor("#1d1b20"))
    fill.setColorAt(.62, QColor(EXPERIENCE["color"]["stage"]))
    fill.setColorAt(1, QColor("#131117"))
    painter.fillRect(bounds, fill)
    light = QRadialGradient(QPointF(bounds.width() * .12, bounds.height() * .46), bounds.height()*1.25)
    color = QColor(tone)
    color.setAlpha(63)
    light.setColorAt(0, color)
    color.setAlpha(0)
    light.setColorAt(1, color)
    painter.fillRect(bounds, light)


def orbit(painter, width, height):
    center = QPointF(width * .793, height * .47)
    painter.save()
    painter.translate(center)
    painter.rotate(-18)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    for k in (1, 1.24):
        rx, ry = height * .81 * k, height * .29 * k
        painter.setPen(QPen(QColor(241, 202, 119, 41 if k == 1 else 22), 1))
        painter.drawEllipse(QPointF(), rx, ry)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(255, 219, 135, 205))
    painter.drawEllipse(QPointF(-height*.81, 0), 3, 3)
    painter.restore()


class Shortcut(QPushButton):
    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor(ACCENT if self.underMouse() else MUTED), 1.6,
                      Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        x, y = self.width()-27, self.height()/2
        path = QPainterPath(QPointF(x-3, y-4))
        path.lineTo(x+1, y)
        path.lineTo(x-3, y+4)
        p.drawPath(path)
        p.end()
