from ... import ui_language as _ui
import math

from PyQt6.QtCore import Qt, QRectF, QPointF
from PyQt6.QtGui import (
    QColor, QPen, QPainterPath,
    QLinearGradient
)

from ..graphics import (
    GOLD, BRIGHT, TEXT, MUTED, DIM,
    SURFACE, DEEP, WIDTH, HEIGHT,
    text, heading, metric, number,
    minutes, image, cover, clamp
)

from ..timeline import ease

CENTER = Qt.AlignmentFlag.AlignHCenter


def data_for(data):
    return data.get("extended") or data


def alpha(progress, key):
    return clamp(progress.get(key, 1.0))


def stagger(progress, index, count=5):
    return ease(
        progress*1.65-index*.65/max(1,count-1)
    )


def duration(ms):
    ms = max(0, int(ms or 0))

    if ms >= 3600000:
        return f"{ms/3600000:.1f}_ui.tr(' ч')".replace(".", ",")

    return minutes(ms)+_ui.tr(' мин')


def circle(p, x, y, radius, opacity=.2):
    color = QColor(GOLD)
    color.setAlphaF(clamp(opacity))

    p.setPen(QPen(color, 1.3))
    p.setBrush(Qt.BrushStyle.NoBrush)

    p.drawEllipse(
        QPointF(x,y), radius,radius
    )


def line(p, x1,y1,x2,y2, opacity=.2):
    color = QColor(GOLD)
    color.setAlphaF(clamp(opacity))

    p.setPen(QPen(color,1))

    p.drawLine(
        QPointF(x1,y1),
        QPointF(x2,y2)
    )


def vinyl(p,x,y,radius,progress):
    p.save()
    p.setOpacity(progress)

    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#19191d"))

    p.drawEllipse(
        QPointF(x,y),radius,radius
    )

    for i in range(1,12):
        circle(
            p,x,y,radius*i/12,.13
        )

    p.setBrush(QColor(GOLD))
    p.setPen(Qt.PenStyle.NoPen)

    p.drawEllipse(
        QPointF(x,y),
        radius*.17,radius*.17
    )

    p.setBrush(QColor(DEEP))

    p.drawEllipse(
        QPointF(x,y),4,4
    )

    p.restore()


def opening(p,rect,data,progress,assets):
    d = data_for(data)
    g = alpha(progress,"graphics")
    c = alpha(progress,"content")

    # LUNAR_CINEMATIC_LOGO_31
    # Match the original LunarHero blending mode.
    from PyQt6.QtGui import QPainter

    p.save()

    try:
        p.setCompositionMode(
            QPainter.CompositionMode.CompositionMode_Screen
        )

        logo = assets.original_logo()

        if not logo.isNull():
            bounds = QRectF(450,45,300,300)

            scale = min(
                bounds.width()/logo.width(),
                bounds.height()/logo.height()
            ) * (.88+.12*g)

            width = logo.width()*scale
            height = logo.height()*scale

            destination = QRectF(
                bounds.center().x()-width/2,
                bounds.center().y()-height/2,
                width,height
            )

            p.setOpacity(.82*g)

            p.drawPixmap(
                destination,
                logo,
                QRectF(logo.rect())
            )

    finally:
        p.restore()

    p.save()
    p.setOpacity(c)

    text(
        p,QRectF(100,345,1000,35),
        "LUNAR RECAP",18,GOLD,
        align=CENTER
    )

    text(
        p,QRectF(100,380,1000,120),
        d.get("year",data.get("year","")),
        96,BRIGHT,True,CENTER
    )

    text(
        p,QRectF(100,500,1000,55),
        _ui.tr('Твой музыкальный год'),
        34,TEXT,True,CENTER
    )

    text(
        p,QRectF(100,560,1000,40),
        _ui.tr('Твоя музыка. Твоя история.'),
        22,MUTED,align=CENTER
    )

    p.restore()


def listening_time(p,rect,data,progress,assets):
    d = data_for(data)
    g = alpha(progress,"graphics")
    c = alpha(progress,"content")
    total = d.get("listened_ms",0)

    heading(p,1,_ui.tr('Время с музыкой'))

    p.save()
    p.setOpacity(g)

    for r in (148,172,196):
        circle(p,600,350,r,.18)

    angle = -math.pi/3+g*math.pi*.3

    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(GOLD))

    p.drawEllipse(
        QPointF(
            600+172*math.cos(angle),
            350+172*math.sin(angle)
        ),5,5
    )

    p.restore()

    p.save()
    p.setOpacity(c)

    text(
        p,QRectF(395,280,410,110),
        number(total*c/60000),
        72,BRIGHT,True,CENTER
    )

    text(
        p,QRectF(395,385,410,40),
        _ui.tr('минут с музыкой'),
        24,MUTED,align=CENTER
    )

    p.restore()

    metric(
        p,64,200,290,
        f"{total/3600000*c:.1f}".replace(".",","),
        _ui.tr('часов'),c,48
    )

    metric(
        p,64,390,290,
        f"{total/86400000*c:.1f}".replace(".",","),
        _ui.tr('суток'),c,48
    )

    metric(
        p,875,200,265,
        number(d.get("sessions",0)*c),
        _ui.tr('сеансов'),c,48
    )

    metric(
        p,875,390,265,
        minutes(d.get("average_active_day_ms",0)*c),
        _ui.tr('минут в активный день'),c,48
    )


def universe(p,rect,data,progress,assets):
    d = data_for(data)
    g = alpha(progress,"graphics")
    c = alpha(progress,"content")

    heading(p,2,_ui.tr('Твоя музыкальная вселенная'))

    objects = (
        (230,365,110,"unique_artists",_ui.tr('Исполнители')),
        (600,330,145,"unique_tracks",_ui.tr('Композиции')),
        (970,365,110,"unique_albums",_ui.tr('Альбомы'))
    )

    for i,(x,y,r,key,label) in enumerate(objects):
        local = stagger(g,i,3)

        p.save()
        p.setOpacity(local)

        p.setPen(QPen(QColor("#504728"),1.2))
        p.setBrush(QColor("#1b1a17"))

        p.drawEllipse(
            QPointF(x,y),r,r
        )

        p.translate(x,y)
        p.rotate(-24)

        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("#63562d"),1.2))

        p.drawEllipse(
            QRectF(-r*1.4,-r*.55,r*2.8,r*1.1)
        )

        p.restore()

        local = stagger(c,i,3)

        p.save()
        p.setOpacity(local)

        text(
            p,QRectF(x-r,y-48,r*2,72),
            number(d.get(key,0)*local),
            52 if i==1 else 40,
            BRIGHT,True,CENTER
        )

        text(
            p,QRectF(x-r,y+25,r*2,36),
            label,21,MUTED,align=CENTER
        )

        p.restore()


def track_feature(p,rect,data,progress,assets):
    d = data_for(data)
    g = alpha(progress,"graphics")
    c = alpha(progress,"content")

    items = d.get("top_tracks") or []
    item = items[0] if items else {}

    heading(p,3,_ui.tr('Композиция года'))

    vinyl(p,400,350,195,g)

    cover(
        p,QRectF(76,174,350,350),
        assets.cover(item),g
    )

    p.save()
    p.setOpacity(c)

    text(
        p,QRectF(650,190,490,105),
        item.get("track_name",_ui.tr('Нет данных')),
        38,TEXT,True,wrap=True
    )

    text(
        p,QRectF(650,300,490,45),
        item.get("artist",""),
        27,MUTED
    )

    text(
        p,QRectF(650,350,490,38),
        item.get("album",""),
        21,DIM
    )

    p.restore()

    metric(
        p,650,415,230,
        number(item.get("sessions",0)*c),
        _ui.tr('сеансов'),c,44
    )

    metric(
        p,900,415,240,
        duration(item.get("listened_ms",0)*c),
        _ui.tr('прослушано'),c,44
    )


def top_tracks(p,rect,data,progress,assets):
    d = data_for(data)
    g = alpha(progress,"graphics")
    c = alpha(progress,"content")

    heading(p,4,_ui.tr('Топ-5 композиций'))

    items = (d.get("top_tracks") or [])[:5]

    if not items:
        text(
            p,QRectF(64,260,1072,60),
            _ui.tr('Пока нет данных'),30,MUTED,
            align=CENTER
        )
        return

    positions = (
        (470,165,260),
        (235,235,195),
        (770,235,195),
        (64,300,145),
        (991,300,145)
    )

    for i,item in enumerate(items):
        x,y,size = positions[i]
        local = stagger(g,i)

        p.save()
        p.setOpacity(local)

        text(
            p,QRectF(x,y-38,size,32),
            f"0{i+1}",22,GOLD,True,CENTER
        )

        cover(
            p,QRectF(x,y,size,size),
            assets.cover(item),local
        )

        p.restore()

        local = stagger(c,i)

        p.save()
        p.setOpacity(local)

        text(
            p,QRectF(x-10,y+size+8,size+20,35),
            item.get("track_name",""),
            21 if i==0 else 17,
            TEXT,True,CENTER
        )

        text(
            p,QRectF(x-10,y+size+43,size+20,28),
            item.get("artist",""),
            16,MUTED,align=CENTER
        )

        text(
            p,QRectF(x,y+size+72,size,28),
            duration(item.get("listened_ms",0)),
            16,GOLD,align=CENTER
        )

        p.restore()


def artist_feature(p,rect,data,progress,assets):
    d = data_for(data)
    g = alpha(progress,"graphics")
    c = alpha(progress,"content")

    items = d.get("top_artists") or []
    item = items[0] if items else {}

    heading(p,5,_ui.tr('Исполнитель года'))

    name = item.get("artist",_ui.tr('Нет данных'))

    covers = []
    seen = set()

    for track in (
        (d.get("top_albums") or [])
        +(d.get("top_tracks") or [])
    ):
        if track.get("artist") != name:
            continue

        path = track.get("cover_path")

        if path and path not in seen:
            seen.add(path)
            covers.append(track)

    covers = covers[:5]

    p.save()
    p.setOpacity(g*.55)

    for i in range(9):
        angle = math.pi+i*math.pi/8

        line(
            p,600,420,
            600+math.cos(angle)*570,
            420+math.sin(angle)*290,
            .18
        )

    p.restore()

    if covers:
        size = min(170,850/len(covers))
        start = 600-len(covers)*size/2

        for i,album in enumerate(covers):
            cover(
                p,QRectF(
                    start+i*size+5,155,
                    size-10,size-10
                ),
                assets.cover(album),
                stagger(g,i)
            )
    else:
        vinyl(p,600,245,88,g)

    p.save()
    p.setOpacity(c)

    text(
        p,QRectF(100,345,1000,100),
        name,54,BRIGHT,True,CENTER,
        wrap=True
    )

    text(
        p,QRectF(100,455,1000,50),
        duration(item.get("listened_ms",0))
        +"  ·  "
        +number(item.get("tracks",0))
        +_ui.tr(' композиций'),
        25,MUTED,align=CENTER
    )

    top = item.get("top_track")

    if isinstance(top,dict):
        top = top.get("track_name")

    if top:
        text(
            p,QRectF(100,515,1000,40),
            _ui.tr('Любимая композиция: ')+str(top),
            21,GOLD,align=CENTER
        )

    p.restore()


def top_artists(p,rect,data,progress,assets):
    d = data_for(data)
    g = alpha(progress,"graphics")
    c = alpha(progress,"content")

    heading(p,6,_ui.tr('Топ-5 исполнителей'))

    items = (d.get("top_artists") or [])[:5]

    maximum = max(
        [1]+[
            a.get("listened_ms",0)
            for a in items
        ]
    )

    for i,item in enumerate(items):
        y = 165+i*88
        local = stagger(g,i)

        ratio = clamp(
            item.get("listened_ms",0)/maximum
        )

        p.save()
        p.setOpacity(local)

        circle(p,94,y+28,21,.38)

        text(
            p,QRectF(73,y+7,42,42),
            str(i+1),19,GOLD,True,CENTER
        )

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#28251b"))

        p.drawRoundedRect(
            QRectF(150,y+54,970,3),1.5,1.5
        )

        p.setBrush(QColor(GOLD))

        p.drawRoundedRect(
            QRectF(150,y+54,970*ratio*local,3),
            1.5,1.5
        )

        p.restore()

        p.save()
        p.setOpacity(stagger(c,i))

        text(
            p,QRectF(150,y,730,45),
            item.get("artist",""),
            30 if i==0 else 25,
            BRIGHT if i==0 else TEXT,
            i==0
        )

        text(
            p,QRectF(900,y,220,45),
            duration(item.get("listened_ms",0)),
            22,MUTED,
            align=Qt.AlignmentFlag.AlignRight
        )

        p.restore()


def album_feature(p,rect,data,progress,assets):
    d = data_for(data)
    g = alpha(progress,"graphics")
    c = alpha(progress,"content")

    heading(p,7,_ui.tr('Альбом года'))

    items = (d.get("top_albums") or [])[:5]
    winner = items[0] if items else {}

    cover(
        p,QRectF(76,155,350,350),
        assets.cover(winner),g
    )

    p.save()
    p.setOpacity(c)

    text(
        p,QRectF(480,165,650,85),
        winner.get("album",_ui.tr('Нет данных')),
        38,BRIGHT,True,wrap=True
    )

    text(
        p,QRectF(480,255,650,42),
        winner.get("artist",""),
        26,MUTED
    )

    text(
        p,QRectF(480,310,650,40),
        duration(winner.get("listened_ms",0))
        +"  ·  "
        +number(winner.get("tracks",0))
        +_ui.tr(' композиций'),
        22,GOLD
    )

    p.restore()

    for i,item in enumerate(items[1:]):
        x = 480+i*165
        local = stagger(g,i+1)

        cover(
            p,QRectF(x,380,130,130),
            assets.cover(item),local
        )

        p.save()
        p.setOpacity(stagger(c,i+1))

        text(
            p,QRectF(x,520,150,30),
            item.get("album",""),
            17,TEXT,True
        )

        text(
            p,QRectF(x,550,150,28),
            duration(item.get("listened_ms",0)),
            15,MUTED
        )

        p.restore()


def register(renderer):
    for name,callback in (
        ("opening",opening),
        ("time",listening_time),
        ("universe",universe),
        ("track",track_feature),
        ("tracks",top_tracks),
        ("artist",artist_feature),
        ("artists",top_artists),
        ("album",album_feature)
    ):
        renderer.register(name,callback)
