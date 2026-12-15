from ... import ui_language as _ui
import math
import time

from PyQt6.QtCore import Qt, QRectF, QPointF
from PyQt6.QtGui import (
    QColor, QPen, QPainterPath,
    QLinearGradient, QPixmap
)

from ..graphics import (
    GOLD, BRIGHT, TEXT, MUTED, DIM,
    BG, text, heading, metric,
    number, minutes, cover, wave, clamp
)

from .first_half import (
    data_for, alpha, stagger,
    circle, line, CENTER
)

GENRES = {
    "rock": "Рок",
    "metal": "Метал",
    "punk": "Панк",
    "electronic": "Электроника",
    "pop": "Поп",
    "hiphop": "Хип-хоп",
    "hip_hop": "Хип-хоп",
    "classical": "Классика",
    "jazz": "Джаз",
    "folk": "Фолк",
    "soundtrack": "Саундтреки",
    "other": "Разное"
}


def genre_spectrum(p,rect,data,progress,assets):
    d = data_for(data)
    g = alpha(progress,"graphics")
    c = alpha(progress,"content")

    heading(p,8,_ui.tr('Твой музыкальный спектр'))

    items = (d.get("genres") or [])[:6]
    total = max(1,d.get("listened_ms",0))

    p.save()
    p.setOpacity(g)

    wave(
        p,QRectF(64,145,1072,120),
        time.monotonic()*.32,.48
    )

    p.restore()

    if not items:
        text(
            p,QRectF(64,300,1072,60),
            _ui.tr('Пока нет данных о жанрах'),
            26,MUTED,align=CENTER
        )
        return

    for i,item in enumerate(items):
        y = 270+i*52
        local = stagger(g,i,6)

        share = clamp(
            item.get("listened_ms",0)/total
        )

        name = GENRES.get(
            item.get("id"),
            item.get("id",_ui.tr('Разное'))
        )

        p.save()
        p.setOpacity(stagger(c,i,6))

        text(
            p,QRectF(64,y,260,36),
            _ui.tr(name),22,TEXT,i==0
        )

        text(
            p,QRectF(1020,y,116,36),
            f"{share*100:.1f}%".replace(".",","),
            22,BRIGHT,
            align=Qt.AlignmentFlag.AlignRight
        )

        p.restore()

        p.save()
        p.setOpacity(local)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#28251d"))

        p.drawRoundedRect(
            QRectF(340,y+12,660,12),6,6
        )

        p.setBrush(QColor(GOLD))

        p.drawRoundedRect(
            QRectF(
                340,y+12,660*share*local,12
            ),6,6
        )

        p.restore()


def activity_curve(p,rect,data,progress,assets):
    d = data_for(data)
    g = alpha(progress,"graphics")
    c = alpha(progress,"content")

    heading(p,9,_ui.tr('Ритм твоего года'))

    activity = d.get("activity") or {}
    months = activity.get("months") or []

    values = [
        max(0,item.get("listened_ms",0))
        for item in months[:12]
    ]

    values += [0]*(12-len(values))

    maximum = max([1]+values)
    chart = QRectF(76,165,1048,275)

    p.save()
    p.setOpacity(g)

    for i in range(5):
        y = chart.top()+chart.height()*i/4

        line(
            p,chart.left(),y,
            chart.right(),y,.10
        )

    points = [
        QPointF(
            chart.left()+chart.width()*i/11,
            chart.bottom()
            -chart.height()*.90*v/maximum
        )
        for i,v in enumerate(values)
    ]

    curve = QPainterPath(points[0])

    for point in points[1:]:
        curve.lineTo(point)

    area = QPainterPath(curve)

    area.lineTo(
        chart.right(),chart.bottom()
    )

    area.lineTo(
        chart.left(),chart.bottom()
    )

    area.closeSubpath()

    p.setClipRect(
        QRectF(
            chart.left(),chart.top()-5,
            chart.width()*g,chart.height()+10
        ),
        Qt.ClipOperation.IntersectClip
    )

    gradient = QLinearGradient(
        chart.topLeft(),chart.bottomLeft()
    )

    gradient.setColorAt(
        0,QColor(212,181,44,75)
    )

    gradient.setColorAt(
        1,QColor(212,181,44,0)
    )

    p.fillPath(area,gradient)

    p.setPen(QPen(QColor(GOLD),2.5))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(curve)

    p.restore()

    def label(value):
        if isinstance(value,dict):
            return value.get("label","—")
        return str(value or "—")

    entries = (
        (
            _ui.tr('Самый активный месяц'),
            activity.get("top_month")
            or d.get("top_month")
        ),
        (
            _ui.tr('Любимый день недели'),
            activity.get("top_weekday")
            or d.get("top_weekday")
        ),
        (
            _ui.tr('Время для музыки'),
            activity.get("top_day_period")
            or d.get("top_day_period")
        )
    )

    for i,(caption,value) in enumerate(entries):
        x = 76+i*355

        p.save()
        p.setOpacity(stagger(c,i,3))

        text(
            p,QRectF(x,490,330,32),
            caption,18,MUTED
        )

        text(
            p,QRectF(x,530,330,65),
            _ui.tr(label(value)),34,BRIGHT,True
        )

        p.restore()


def discoveries(p,rect,data,progress,assets):
    d = data_for(data)
    g = alpha(progress,"graphics")
    c = alpha(progress,"content")

    heading(p,10,_ui.tr('Новые горизонты'))

    found = d.get("discoveries") or {}

    def count(value):
        if isinstance(value,(list,tuple,dict)):
            return len(value)
        return int(value or 0)

    metric(
        p,76,185,470,
        number(count(found.get("tracks"))*c),
        _ui.tr('Новых композиций'),c,76
    )

    metric(
        p,650,185,470,
        number(count(found.get("artists"))*c),
        _ui.tr('Новых исполнителей'),c,76
    )

    line(p,76,335,1124,335,g*.35)

    item = found.get("top_track") or {}

    if isinstance(item,dict) and item:
        cover(
            p,QRectF(76,380,180,180),
            assets.cover(item),g
        )

        p.save()
        p.setOpacity(c)

        text(
            p,QRectF(300,375,810,34),
            _ui.tr('Главное музыкальное открытие'),
            19,GOLD
        )

        text(
            p,QRectF(300,415,810,65),
            item.get("track_name",""),
            36,TEXT,True
        )

        text(
            p,QRectF(300,480,810,38),
            item.get("artist",""),
            24,MUTED
        )

        text(
            p,QRectF(300,520,810,32),
            item.get("album",""),
            20,DIM
        )

        p.restore()

    p.save()
    p.setOpacity(c)

    text(
        p,QRectF(76,605,1048,34),
        _ui.tr('По первым прослушиваниям, зафиксированным в истории приложения.'),
        17,DIM
    )

    p.restore()


def stars(p,opacity=1.0,falling=False):
    phase = time.monotonic()

    p.save()
    p.setOpacity(opacity)

    for i in range(32):
        x = (i*173+43)%1200
        y = (i*97+21)%680

        if falling:
            x = (x-phase*(5+i%4))%1200
            y = (y+phase*(9+i%7))%680

        color = QColor(GOLD)

        color.setAlphaF(
            .18+.20*(.5+.5*math.sin(phase+i))
        )

        p.setPen(QPen(color,1.2))

        p.drawLine(
            QPointF(x,y),
            QPointF(
                x+(4+i%7 if falling else 1),
                y-(7+i%9 if falling else 1)
            )
        )

    p.restore()


def portrait_effect(p,name,progress):
    p.save()
    p.setOpacity(progress)

    if name == "quiet_wave":
        wave(
            p,QRectF(0,320,1200,240),
            time.monotonic()*.15,.22
        )

    elif name == "golden_rays":
        for i in range(13):
            angle = math.pi+i*math.pi/12

            line(
                p,600,390,
                600+650*math.cos(angle),
                390+400*math.sin(angle),.13
            )

    elif name == "distant_stars":
        stars(p,.65)

    elif name == "thinking_cat":
        for i in range(3):
            circle(
                p,790+i*24,
                230-i*30,
                4+i*3,.40
            )

    elif name == "digital_orbit":
        for radius in (145,178,211):
            circle(p,600,300,radius,.16)

        angle = time.monotonic()*.24

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(GOLD))

        for i in range(3):
            a = angle+i*math.pi*2/3

            p.drawEllipse(
                QPointF(
                    600+178*math.cos(a),
                    300+178*math.sin(a)
                ),4,4
            )

    else:
        wave(
            p,QRectF(0,330,1200,220),
            time.monotonic()*.24,.15
        )

    p.restore()


_cat_pixmap = None


def original_cat(p,rect,progress):
    global _cat_pixmap

    if _cat_pixmap is None:
        from ...lunar_cat import CatIllustration

        widget = CatIllustration()

        widget.resize(520,260)

        widget.setAttribute(
            Qt.WidgetAttribute.WA_TranslucentBackground,
            True
        )

        widget.setAutoFillBackground(False)

        if hasattr(widget,"variant"):
            widget.variant = "recap"

        if hasattr(widget,"set_motion"):
            widget.set_motion(False)

        pixmap = QPixmap(widget.size())
        pixmap.fill(Qt.GlobalColor.transparent)

        from PyQt6.QtWidgets import QWidget

        widget.render(
            pixmap,
            flags=QWidget.RenderFlag.DrawChildren
        )

        _cat_pixmap = pixmap

        widget.deleteLater()

    pixmap = _cat_pixmap

    if pixmap.isNull():
        return

    p.save()
    p.setOpacity(progress)

    ratio = min(
        rect.width()/pixmap.width(),
        rect.height()/pixmap.height()
    )

    w = pixmap.width()*ratio
    h = pixmap.height()*ratio

    destination = QRectF(
        rect.center().x()-w/2,
        rect.center().y()-h/2,w,h
    )

    p.drawPixmap(
        destination,pixmap,
        QRectF(pixmap.rect())
    )

    p.restore()


def portrait(p,rect,data,progress,assets):
    d = data_for(data)
    g = alpha(progress,"graphics")
    c = alpha(progress,"content")

    item = d.get("portrait") or {}

    heading(p,11,_ui.tr('Твой музыкальный портрет'))

    portrait_effect(
        p,item.get("scene","quiet_wave"),g
    )

    original_cat(
        p,QRectF(340,135,520,270),g
    )

    p.save()
    p.setOpacity(c)

    text(
        p,QRectF(76,420,1048,90),
        _ui.tr(item.get("title","Только знакомимся")),
        42,BRIGHT,True,CENTER,True
    )

    text(
        p,QRectF(160,520,880,95),
        _ui.tr(item.get("message", "У нас впереди ещё много музыки!")),
        24,TEXT,False,CENTER,True
    )

    p.restore()


def closing(p,rect,data,progress,assets):
    d = data_for(data)
    g = alpha(progress,"graphics")
    c = alpha(progress,"content")

    stars(p,g*.65,True)

    original_cat(
        p,QRectF(300,45,600,300),g
    )

    p.save()
    p.setOpacity(c)

    text(
        p,QRectF(76,350,1048,85),
        _ui.tr('До встречи на Луне'),
        52,BRIGHT,True,CENTER
    )

    text(
        p,QRectF(120,440,960,55),
        _ui.tr('Спасибо, что провёл этот год с Lunar.'),
        27,TEXT,align=CENTER
    )

    text(
        p,QRectF(76,510,1048,42),
        minutes(d.get("listened_ms",0))
        +_ui.tr(' минут  ·  ')
        +number(d.get("unique_tracks",0))
        +_ui.tr(' композиций  ·  ')
        +number(d.get("unique_artists",0))
        +_ui.tr(' исполнителей'),
        23,MUTED,align=CENTER
    )

    text(
        p,QRectF(76,575,1048,38),
        _ui.tr('Мяу. До новых музыкальных открытий!'),
        21,GOLD,align=CENTER
    )

    p.restore()


def register(renderer):
    for name,callback in (
        ("genres",genre_spectrum),
        ("activity",activity_curve),
        ("discoveries",discoveries),
        ("portrait",portrait),
        ("closing",closing)
    ):
        renderer.register(name,callback)
