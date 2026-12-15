"""Lunar Genres: cached original vector illustrations."""

import math
from functools import lru_cache

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QColor, QPainter, QPainterPath, QPen,
    QPixmap, QLinearGradient, QPolygonF
)

from . import lunar_flow as flow


@lru_cache(maxsize=64)
def genre_art(name):
    w, h = 480, 240
    canvas = QPixmap(w, h)
    canvas.fill(QColor("#111114"))

    p = QPainter(canvas)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    gold = QColor("#d8b632")
    bright = QColor("#ffdf00")
    dark = QColor("#17160f")
    key = name.casefold()

    gradient = QLinearGradient(0, 0, w, h)
    gradient.setColorAt(0, QColor("#101012"))
    gradient.setColorAt(.55, QColor("#302715"))
    gradient.setColorAt(1, QColor("#121214"))
    p.fillRect(canvas.rect(), gradient)

    def line(points, color=gold, width=2):
        p.setPen(QPen(color, width))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPolyline(QPolygonF([
            QPointF(x, y) for x, y in points
        ]))

    def polygon(points, color):
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        p.drawPolygon(QPolygonF([
            QPointF(x, y) for x, y in points
        ]))

    def circle(x, y, radius, color, filled=True):
        p.setPen(Qt.PenStyle.NoPen if filled else QPen(color, 2))
        p.setBrush(color if filled else Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(x, y), radius, radius)

    # Quiet orbital atmosphere.
    for i in range(5):
        c = QColor(gold)
        c.setAlpha(25 + i * 7)
        points = [
            (x, 172 + i*10 +
             math.sin(x*.018+i*.42)*17)
            for x in range(0, 481, 4)
        ]
        line(points, c, 1)

    for i in range(17):
        x = (i*97+43) % w
        y = (i*37+19) % 115
        circle(x, y, 1.2, QColor("#71602b"))

    if "саундтрек" in key:
        circle(330, 83, 61, gold)
        polygon([(0,180),(85,126),(143,162),
                 (210,109),(290,175),(370,132),
                 (480,180),(480,240),(0,240)], dark)

        # Torii silhouette.
        polygon([(180,55),(300,55),(315,46),
                 (305,68),(175,68),(165,46)], dark)
        polygon([(178,88),(302,88),(302,98),
                 (178,98)], dark)
        for x in (194, 273):
            p.fillRect(QRectF(x,65,13,116), dark)

    elif "панк" in key:
        circle(240, 110, 75, gold, False)
        line([(185,179),(242,33),(300,179)], bright, 8)
        line([(171,130),(309,108)], bright, 7)
        line([(70,160),(123,104),(109,151),
              (151,119)], gold, 3)

    elif "металл" in key:
        polygon([(0,210),(125,99),(184,151),
                 (290,25),(480,210)], gold)
        polygon([(0,219),(125,110),(145,170),
                 (184,151),(290,25),(248,132),
                 (325,91),(480,219)], dark)
        line([(125,99),(184,151),(290,25),
              (380,134)], bright, 3)

    elif "хип" in key or "рэп" in key:
        circle(330, 79, 55, gold)
        for i in range(11):
            x = 25+i*41
            height = 50+(i*53)%103
            p.fillRect(QRectF(x,207-height,34,height), dark)
            for j in range(2):
                for k in range(int(height//17)):
                    if (i+j+k)%3:
                        p.fillRect(
                            QRectF(x+7+j*12,217-height+k*15,4,7),
                            QColor("#a78a2a")
                        )

    elif "классик" in key:
        circle(240, 82, 61, QColor("#5e4d22"))
        polygon([(126,65),(240,24),(354,65)], gold)
        for x in (145,205,265,325):
            p.fillRect(QRectF(x-7,75,14,112), gold)
            p.fillRect(QRectF(x-13,70,26,8), bright)
        for i in range(3):
            p.fillRect(QRectF(120-i*8,187+i*8,
                              240+i*16,6), gold)

    elif "джаз" in key or "блюз" in key:
        circle(316, 82, 62, gold)
        # Abstract saxophone.
        path = QPainterPath(QPointF(211,37))
        path.cubicTo(265,35,267,66,242,87)
        path.lineTo(211,146)
        path.cubicTo(185,202,280,222,295,150)
        p.setPen(QPen(bright,13))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)
        polygon([(273,139),(320,144),(302,173)], gold)
        for i in range(4):
            circle(237-i*6,91+i*13,4,dark)

    elif key == "рок" or "rock" in key:
        circle(310, 87, 67, QColor("#786022"))
        polygon([(0,220),(105,140),(171,187),
                 (280,130),(390,180),(480,135),
                 (480,240),(0,240)], dark)
        p.save()
        p.translate(240,130)
        p.rotate(38)
        circle(-20,37,34,gold)
        circle(20,37,29,gold)
        p.fillRect(QRectF(-8,-90,16,130),bright)
        p.fillRect(QRectF(-15,-109,30,25),gold)
        for x in (-4,0,4):
            line([(x,-95),(x,55)],dark,1)
        p.restore()

    elif "электрон" in key:
        for i in range(19):
            x = 31+i*23
            count = 2+int(10*abs(math.sin(i*.47)))
            for j in range(count):
                c = QColor(gold)
                c.setAlpha(100+j*12)
                p.fillRect(QRectF(x,197-j*13,16,8),c)

    elif key == "поп":
        p.save()
        p.translate(240,112)
        p.scale(1,.65)
        circle(0,0,105,dark)
        for r in (103,91,79,67,55):
            circle(0,0,r,gold,False)
        circle(0,0,34,gold)
        circle(0,0,6,dark)
        p.restore()

    elif "фолк" in key:
        circle(307, 90, 67, gold)
        line([(235,212),(232,151),(245,82)],dark,15)
        for i in range(9):
            angle = -.9+i*.23
            x = 240+math.sin(angle)*100
            y = 55+abs(math.sin(angle))*44
            line([(235,151),(240,110),(x,y)],dark,7)
            circle(x,y,22,dark)
        polygon([(0,215),(120,193),(240,208),
                 (350,187),(480,215),(480,240),
                 (0,240)],dark)

    else:
        points = [
            (240+125*math.sin(t),
             115+55*math.sin(2*t))
            for t in (i*math.tau/180 for i in range(181))
        ]
        line(points,bright,6)

    # Fade toward the card's lower edge.
    fade = QLinearGradient(0, 155, 0, 240)
    fade.setColorAt(0, QColor(17,17,20,0))
    fade.setColorAt(1, QColor(17,17,20,235))
    p.fillRect(canvas.rect(),fade)

    p.end()
    return canvas
