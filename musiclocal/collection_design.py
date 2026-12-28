"""Reusable virtual lists, artwork, cards and headings for the Lunar Flow library."""
from . import ui_language as _ui

import hashlib
import math
import re
from collections import OrderedDict, defaultdict
from dataclasses import dataclass
from functools import lru_cache

from PyQt6.QtCore import QAbstractListModel, QModelIndex, QObject, QPointF, QRect, QRectF, QSize, Qt, QThreadPool, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QCursor, QFontMetrics, QFont, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QListView, QPushButton, QStyle,
    QStyledItemDelegate, QVBoxLayout,
)

from . import lunar_flow as flow
from .motion import Channel, mode
from .genre_art import genre_art
from .formatting import format_ms
from .startup import ResultTask


@dataclass
class Entry:
    key: object
    title: str
    subtitle: str = ""
    detail: str = ""
    cover: str = ""
    kind: str = "tracks"
    track: dict | None = None
    heading: bool = False
    artwork_audio: str = ""
    album_count: int = 0
    artist: str = ""


def track_entry(track, index, subtitle="", detail=""):
    return Entry(index, track["track_name"], subtitle or track.get("track_artist") or track.get("artist", ""),
                 detail or track.get("album", ""), track.get("cover_path", ""), track=track)


def action(text, icon, callback, *, primary=False):
    button = _ui.bind(QPushButton(flow.icon(icon, flow.BG_DEEP if primary else flow.MUTED), text), text)
    button.setObjectName("LunarPrimary" if primary else "LunarLibraryAction")
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.clicked.connect(lambda: callback())
    return button


def font(size, weight=QFont.Weight.Normal):
    result = QFont(flow.TYPE["family"])
    result.setPixelSize(size)
    result.setWeight(weight)
    return result



# LUNAR_PLAYLISTS_REFINEMENT

@lru_cache(maxsize=128)
def playlist_art(key, size=240):
    digest = hashlib.blake2s(
        str(key).encode("utf-8"), digest_size=8
    ).digest()

    variant = digest[0] % 5

    canvas = QPixmap(size, size)
    canvas.fill(QColor("#101012"))

    painter = QPainter(canvas)
    painter.setRenderHint(
        QPainter.RenderHint.Antialiasing
    )
    painter.scale(size/240, size/240)

    gold = QColor("#c6a52e")
    bright = QColor("#ffdf00")
    dark = QColor("#302819")

    def circle(x, y, r, color):
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        painter.drawEllipse(QPointF(x, y), r, r)

    def polygon(points, color):
        path = QPainterPath()
        path.moveTo(*points[0])

        for point in points[1:]:
            path.lineTo(*point)

        path.closeSubpath()

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        painter.drawPath(path)

    # Stars vary with the stable playlist identifier.
    for i in range(13):
        x = (digest[i%8]*7+i*37) % 240
        y = (digest[(i+3)%8]*3+i*19) % 120
        circle(x, y, 1.2, QColor("#78652d"))

    if variant == 0:
        # Night journey.
        circle(160, 65, 39, gold)
        circle(176, 51, 35, QColor("#101012"))

        polygon([
            (0,190),(50,112),(99,180),
            (155,94),(240,190),(240,240),(0,240)
        ], dark)

        polygon([
            (90,240),(143,164),(155,164),(170,240)
        ], gold)

    elif variant == 1:
        # Energy.
        painter.setBrush(Qt.BrushStyle.NoBrush)

        for i in range(12):
            color = QColor(gold)
            color.setAlpha(45+i*16)
            painter.setPen(QPen(color, 2.2))

            path = QPainterPath()
            path.moveTo(i*24-100, 240)
            path.lineTo(i*24+40, 20)
            path.lineTo(i*24+5, 142)
            path.lineTo(i*24+105, 0)
            painter.drawPath(path)

    elif variant == 2:
        # Another world.
        circle(120, 115, 58, dark)

        painter.setPen(QPen(gold, 2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QPointF(120,115),58,58)

        painter.save()
        painter.translate(120,115)
        painter.rotate(-28)
        painter.setPen(QPen(bright, 2.5))
        painter.drawEllipse(QRectF(-107,-25,214,50))
        painter.restore()

        circle(198, 62, 6, bright)

    elif variant == 3:
        # Quiet horizon.
        circle(120, 87, 47, gold)

        painter.setBrush(Qt.BrushStyle.NoBrush)

        for i in range(12):
            color = QColor(gold)
            color.setAlpha(80+i*9)
            painter.setPen(QPen(color, 1.4))

            path = QPainterPath()

            for x in range(0,241,3):
                y = 130+i*9+math.sin(
                    x*.034+i*.32
                )*9

                if x == 0:
                    path.moveTo(x,y)
                else:
                    path.lineTo(x,y)

            painter.drawPath(path)

    else:
        # Road to the moon.
        circle(120, 71, 44, gold)

        polygon([
            (0,163),(54,93),(112,153),
            (178,102),(240,165),(240,240),(0,240)
        ], dark)

        polygon([
            (49,240),(111,150),(129,150),(191,240)
        ], QColor("#19191d"))

        painter.setPen(QPen(
            bright, 2, Qt.PenStyle.DashLine
        ))
        painter.drawLine(
            QPointF(120,153), QPointF(120,240)
        )

    painter.end()
    return canvas


@lru_cache(maxsize=144)
def motif(kind, name, size=120):
    """Draw a small, stable cover when the collection has no image."""
    if kind == "playlist":
        return playlist_art(name, size)

    digest = hashlib.blake2s(name.encode("utf-8"), digest_size=3).digest()
    phase = digest[0] / 31
    color = QColor(flow.ACCENT)
    color.setAlpha(100 + digest[1] % 70)
    canvas = QPixmap(size, size)
    canvas.fill(QColor("#211f19") if kind in ("genres", "playlist") else QColor("#1e1e23"))
    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(size / 120, size / 120)
    if kind == "artists":
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#151518"))
        painter.drawRect(QRectF(0, 0, 120, 120))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for radius in (36, 47, 57):
            orbit = QColor(flow.ACCENT)
            orbit.setAlpha(25 + digest[1] % 35)
            painter.setPen(QPen(orbit, 1.1))
            painter.drawArc(
                QRectF(60-radius, 60-radius, radius*2, radius*2),
                int(phase*256), 270*16
            )
        initials = "".join(
            word[0].upper() for word in name.split()[:2]
        ) or "?"
        painter.setFont(font(32, QFont.Weight.DemiBold))
        painter.setPen(QColor(flow.ACCENT))
        painter.drawText(
            QRectF(0, 0, 120, 120),
            int(Qt.AlignmentFlag.AlignCenter), initials
        )
    elif kind in ("playlist", "genres", "favorites", "history"):
        painter.setPen(QPen(color, 1.3))
        for strand in range(5):
            curve = QPainterPath()
            for x in range(0, 121, 3):
                y = 33 + strand * 12 + math.sin(x * 0.071 + phase + strand * 0.45) * (8 + digest[2] % 12)
                curve.moveTo(x, y) if x == 0 else curve.lineTo(x, y)
            painter.drawPath(curve)
        painter.setBrush(color)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(26 + digest[0] % 68, 34 + digest[1] % 50), 3.5, 3.5)
    else:
        painter.setPen(QPen(color, 1.6))
        for radius in (13, 27, 40):
            painter.drawArc(QRectF(60 - radius, 60 - radius, radius * 2, radius * 2), int(phase * 256), 268 * 16)
        painter.setBrush(color)
        painter.drawEllipse(QPointF(60, 60), 4, 4)
    painter.end()
    return canvas


class CoverShelf(QObject):
    """Queue only artwork requested by visible delegates. One bounded cache serves all views."""

    changed = pyqtSignal()

    def __init__(self, decode, resolve, parent=None):
        super().__init__(parent)
        self.decode = decode
        self.resolve = resolve
        self.cache = OrderedDict()
        self.pending = {}
        self._refresh_timer = QTimer(self)
        self._refresh_timer.setSingleShot(True)
        self._refresh_timer.setInterval(33)
        self._refresh_timer.timeout.connect(self.changed.emit)

    def image(self, entry, size):
        audio = entry.artwork_audio or (
            entry.track.get("file_path", "") if entry.track else ""
        )
        key = (entry.cover, audio, size)
        if not (entry.cover or audio):
            return None
        if key in self.cache:
            self.cache.move_to_end(key)
            return self.cache[key]
        if key not in self.pending and len(self.pending) < 12:
            def read():
                path = self.resolve(audio, entry.cover) if audio else entry.cover
                return self.decode(path, size) if path else None

            task = ResultTask(read)
            self.pending[key] = task
            task.signals.art_key = key
            task.signals.finished.connect(self._receive_image)
            QThreadPool.globalInstance().start(task, -2)
        return None

    def _receive_image(self, image, error):
        source = self.sender()
        if source is not None:
            self._ready(source.art_key, image)

    def _ready(self, key, image):
        self.pending.pop(key, None)
        self.cache[key] = image
        while len(self.cache) > 160:
            self.cache.popitem(last=False)
        if not self._refresh_timer.isActive():
            self._refresh_timer.start()

    def invalidate(self):
        self.cache.clear()
        self._refresh_timer.stop()
        self.changed.emit()


class EntryModel(QAbstractListModel):
    def __init__(self, parent):
        super().__init__(parent)
        self.entries = []
        self.rows_by_path = defaultdict(list)
        self.rows_by_id = defaultdict(list)
        self.playing = ""

    def rowCount(self, parent=QModelIndex()):
        return len(self.entries) if not parent.isValid() else 0

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        entry = self.entries[index.row()]
        if role == Qt.ItemDataRole.UserRole:
            return entry
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.AccessibleTextRole):
            return entry.title
        if role in (Qt.ItemDataRole.ToolTipRole, Qt.ItemDataRole.AccessibleDescriptionRole):
            return " · ".join(filter(None, (entry.title, entry.subtitle, entry.detail)))
        return None

    def flags(self, index):
        if index.isValid() and self.entries[index.row()].heading:
            return Qt.ItemFlag.ItemIsEnabled
        return super().flags(index)

    def reset(self, entries):
        self.beginResetModel()
        self.entries = list(entries)
        self.rows_by_path.clear()
        self.rows_by_id.clear()
        for row, entry in enumerate(self.entries):
            if entry.track:
                self.rows_by_path[str(entry.track.get("file_path", "")).casefold()].append(row)
                self.rows_by_id[entry.track.get("id")].append(row)
        self.endResetModel()

    def set_playing(self, path):
        path = (path or "").casefold()
        if path == self.playing:
            return
        rows = self.rows_by_path.get(self.playing, []) + self.rows_by_path.get(path, [])
        self.playing = path
        self.repaint_rows(rows)

    def set_favorites(self, ids, value):
        rows = [row for track_id in ids for row in self.rows_by_id.get(track_id, ())]
        for row in rows:
            self.entries[row].track["favorite"] = value
        self.repaint_rows(rows)

    def repaint_rows(self, rows):
        for row in rows:
            index = self.index(row)
            self.dataChanged.emit(index, index)


class EntryDelegate(QStyledItemDelegate):
    def __init__(self, view, shelf):
        super().__init__(view)
        self.view = view
        self.shelf = shelf
        self.query = None

    def sizeHint(self, option, index):
        if self.view.cards:
            return self.view.gridSize()
        entry = index.data(Qt.ItemDataRole.UserRole)
        if entry.kind == "history":
            return QSize(100, 72)
        return QSize(100, 34 if entry.heading or entry.kind == "more" else 62)

    def paint(self, painter, option, index):
        entry = index.data(Qt.ItemDataRole.UserRole)
        if entry is None:
            return
        rect = option.rect.adjusted(0, 1, -2, -2)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.setOpacity(.72 + .28*self.view.reveal.value)
        if entry.heading:
            self._text(painter, rect.adjusted(10, 0, 0, 0), entry.title, 15, flow.ACCENT, True)
        elif entry.kind == "more":
            self._surface(painter, rect, option)
            self._text(painter, rect.adjusted(14, 0, 0, 0), entry.title, 13, flow.MUTED)
        elif self.view.cards:
            self._card(painter, rect.adjusted(0, 0, -8, -8), option, entry)
        else:
            self._row(painter, rect, option, entry)
        if not entry.heading and option.state & QStyle.StateFlag.State_HasFocus:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(flow.ACCENT), 1))
            painter.drawRoundedRect(QRectF(rect).adjusted(2, 2, -2, -2), 8, 8)
        painter.restore()

    def _surface(self, painter, rect, option, playing=False, card=False):
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        hover = bool(option.state & QStyle.StateFlag.State_MouseOver)
        # LUNAR_INTERACTION_STANDARD_10B
        focused = bool(option.state & QStyle.StateFlag.State_HasFocus)
        background = flow.SURFACE if card else flow.BG
        if playing or selected:
            from PyQt6.QtGui import QLinearGradient
            brush = QLinearGradient(QPointF(rect.topLeft()), QPointF(rect.topRight()))
            brush.setColorAt(0, QColor(flow.EXPERIENCE["color"]["warm"] if playing else "#29282d"))
            brush.setColorAt(1, QColor("#1b1a1e"))
            painter.setBrush(brush)
        else:
            painter.setBrush(QColor(background))
        painter.setPen(QPen(QColor(flow.ACCENT), 1) if focused else Qt.PenStyle.NoPen)
        radius = flow.RADIUS["card"] if card else flow.EXPERIENCE["radius"]["row"]
        surface = QRectF(rect).adjusted(.5, .5, -.5, -.5)
        painter.drawRoundedRect(surface, radius, radius)
        if hover:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(246, 239, 222, round(7+14*self.view.hover.value)))
            painter.drawRoundedRect(surface, radius, radius)

    def _art(self, painter, rect, entry, size):
        path = QPainterPath()
        radius = rect.width()/2 if entry.kind == "artists" else 14 if size >= 200 else 9
        path.addRoundedRect(QRectF(rect), radius, radius)
        painter.save()
        painter.setClipPath(path)
        image = self.shelf.image(entry, size)
        if image is not None:
            source = QRectF(image.rect())
            ratio = rect.width() / max(1, rect.height())
            if source.width() / max(1, source.height()) > ratio:
                width = source.height() * ratio
                source = QRectF(
                    (source.width()-width)/2, 0,
                    width, source.height()
                )
            else:
                height = source.width() / ratio
                source = QRectF(
                    0, (source.height()-height)/2,
                    source.width(), height
                )
            painter.drawImage(QRectF(rect), image, source)
        else:
            seed = entry.title if entry.kind in ("artists", "genres", "playlist") else entry.detail
            art = motif(entry.kind, seed)
            painter.drawPixmap(rect, art, art.rect())
        painter.restore()

    # LUNAR_ARTISTS_REFINEMENT
    @staticmethod
    def album_art_rect(rect):
        inner = rect.adjusted(10, 10, -10, -10)
        side = max(1, min(inner.width(), inner.height()-62))
        return QRect(inner.x()+(inner.width()-side)//2, inner.y(), side, side)

    @classmethod
    def album_play_rect(cls, rect):
        art = cls.album_art_rect(rect)
        return QRect(art.right()-42, art.bottom()-42, 36, 36)

    def _card(self, painter, rect, option, entry):
        if entry.kind == "albums":
            self._surface(painter, rect, option, card=True)
            art = self.album_art_rect(rect)
            amount = self.view.hover.value if option.state & QStyle.StateFlag.State_MouseOver else 0
            lift = round(amount*4)
            self._art(painter, art.translated(0, -lift), entry, 320)
            self._text(painter, QRect(rect.x()+10, art.bottom()+7, rect.width()-20, 25), entry.title, 17, flow.TEXT, True)
            self._text(painter, QRect(rect.x()+10, art.bottom()+33, rect.width()-20, 20), entry.subtitle, 13, flow.MUTED)
            if entry.album_count:
                button = self.album_play_rect(rect)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(flow.ACCENT))
                painter.drawEllipse(button)
                flow.icon("play", flow.BG_DEEP).paint(painter, button.adjusted(9,9,-9,-9))
            return


        if entry.kind == "playlist":
            self._surface(painter, rect, option, card=True)

            inner = rect.adjusted(10,8,-10,-8)
            side = max(1,min(
                inner.width(), inner.height()-56
            ))

            art = QRect(
                inner.x()+(inner.width()-side)//2,
                inner.y(), side, side
            )

            image = playlist_art(entry.key, 256)

            clip = QPainterPath()
            clip.addRoundedRect(QRectF(art),10,10)

            painter.save()
            painter.setClipPath(clip)
            painter.drawPixmap(art,image,image.rect())
            painter.restore()

            self._text(
                painter,
                QRect(inner.x(),art.bottom()+7,
                      inner.width(),25),
                entry.title,19,flow.TEXT,True
            )

            self._text(
                painter,
                QRect(inner.x(),art.bottom()+33,
                      inner.width(),19),
                entry.subtitle,13,flow.MUTED
            )

            return

        # LUNAR_GENRES_REFINEMENT
        if entry.kind == "genres":
            self._surface(painter, rect, option, card=True)

            art = QRect(
                rect.x()+3, rect.y()+3,
                rect.width()-6, rect.height()-66
            )
            image = genre_art(entry.title)
            clip = QPainterPath()
            clip.addRoundedRect(QRectF(art), 10, 10)
            painter.save()
            painter.setClipPath(clip)
            painter.drawPixmap(art, image, image.rect())
            painter.restore()

            self._text(
                painter,
                QRect(rect.x()+15, rect.bottom()-57,
                      rect.width()-30, 29),
                _ui.tr(entry.title), 22, flow.TEXT, True
            )
            self._text(
                painter,
                QRect(rect.x()+15, rect.bottom()-29,
                      rect.width()-30, 21),
                entry.subtitle, 14, flow.MUTED
            )
            return
        if entry.kind == "artists":
            hover = bool(option.state & QStyle.StateFlag.State_MouseOver)
            selected = bool(option.state & QStyle.StateFlag.State_Selected)
            if hover or selected:
                self._surface(painter, rect, option, card=True)

            inner = rect.adjusted(12, 8, -12, -8)
            side = max(1, min(inner.width(), inner.height()-60))
            art = QRect(
                inner.x() + (inner.width()-side)//2,
                inner.y(), side, side
            )
            self._art(painter, art, entry, 256)

            if hover:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(flow.ACCENT))
                painter.drawEllipse(
                    QPointF(art.right()-25, art.bottom()-25), 19, 19
                )
                flow.icon("next", flow.BG_DEEP).paint(
                    painter,
                    QRect(art.right()-36, art.bottom()-36, 22, 22)
                )

            self._text(
                painter,
                QRect(inner.x(), art.bottom()+10, inner.width(), 25),
                entry.title, 19, flow.TEXT, True
            )
            self._text(
                painter,
                QRect(inner.x(), art.bottom()+36, inner.width(), 20),
                entry.subtitle, 13, flow.MUTED
            )
            return
        self._surface(painter, rect, option, card=True)
        inner = rect.adjusted(10, 10, -10, -10)
        art = QRect(inner.x(), inner.y(), inner.width(), inner.height() - 53)
        if entry.kind == "albums" and art.height() < art.width():
            art.setX(art.x() + (art.width() - art.height()) // 2)
            art.setWidth(art.height())
        self._art(painter, art, entry, 176)
        self._text(painter, QRect(inner.x(), art.bottom() + 6, inner.width(), 23), entry.title, 17, flow.TEXT, True)
        self._text(painter, QRect(inner.x(), art.bottom() + 29, inner.width(), 18), entry.subtitle, 13, flow.MUTED)

    # LUNAR_HISTORY_REFINEMENT
    @staticmethod
    def artist_target(rect, entry):
        history = entry.kind == "history"
        if not history and not entry.track:
            return "", QRect()
        artist = entry.artist if history else entry.subtitle
        if not artist:
            return "", QRect()
        x = rect.x() + (92 if history else 69)
        middle = max(60, rect.width() - 225)
        width = rect.right() - x - 170 if history else (middle * 57 // 100 if middle > 305 else middle)
        metrics = QFontMetrics(font(14 if history else 13))
        return artist, QRect(x, rect.y() + (34 if history else 29),
                             min(width, metrics.horizontalAdvance(artist) + 2), 25)

    def _row(self, painter, rect, option, entry):
        artist, target = self.artist_target(rect, entry)
        linked = artist and bool(option.state & QStyle.StateFlag.State_MouseOver) and target.contains(self.view.viewport().mapFromGlobal(QCursor.pos()))
        ink = flow.ACCENT if linked else flow.MUTED
        if entry.kind == "history":
            hover = bool(
                option.state & QStyle.StateFlag.State_MouseOver
            )
            selected = bool(
                option.state & QStyle.StateFlag.State_Selected
            )

            if hover or selected:
                self._surface(painter, rect, option)

            # Thin chronological guide.
            painter.setPen(QPen(QColor("#51472a"), 1))
            painter.drawLine(
                rect.x()+9, rect.top(),
                rect.x()+9, rect.bottom()
            )

            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#b79b39"))
            painter.drawEllipse(
                QPointF(rect.x()+9, rect.center().y()), 2.5, 2.5
            )

            cover = QRect(
                rect.x()+22, rect.y()+7, 54, 54
            )

            self._art(painter, cover, entry, 96)

            if hover:
                painter.fillRect(
                    cover.adjusted(3,3,-3,-3),
                    QColor(12,12,15,175)
                )
                flow.icon("play", flow.ACCENT).paint(
                    painter, cover.adjusted(15,15,-15,-15)
                )

            x = cover.right()+17
            text_width = max(20, rect.right()-x-170)

            self._text(
                painter,
                QRect(x, rect.y()+8, text_width, 27),
                entry.title, 18, flow.TEXT, True
            )

            self._text(
                painter,
                QRect(x, rect.y()+35, text_width, 22),
                entry.subtitle, 14, ink
            )

            self._text(
                painter,
                QRect(rect.right()-153, rect.y()+20, 145, 28),
                entry.detail, 14, flow.MUTED
            )

            painter.setPen(QPen(QColor("#25252a"), 1))
            painter.drawLine(
                x, rect.bottom(),
                rect.right()-12, rect.bottom()
            )
            return
        track = entry.track
        playing = track is not None and str(track.get("file_path", "")).casefold() == self.view.entry_model.playing
        self._surface(painter, rect, option, playing)
        if not playing and not option.state & QStyle.StateFlag.State_MouseOver:
            painter.setPen(QPen(QColor(255,255,255,10), 1))
            painter.drawLine(rect.left()+69, rect.bottom(), rect.right()-10, rect.bottom())
        cover = QRect(rect.x() + 9, rect.y() + 7, 45, 45)
        self._art(painter, cover, entry, 64)
        hover = bool(option.state & QStyle.StateFlag.State_MouseOver)
        if (hover or playing) and (track or entry.kind == "history"):
            painter.fillRect(cover.adjusted(4, 4, -4, -4), QColor(12, 12, 15, 208))
            flow.icon("play", flow.ACCENT if playing else flow.TEXT).paint(painter, cover.adjusted(10, 10, -10, -10))
        if playing:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(flow.ACCENT))
            painter.drawRoundedRect(QRectF(rect.x()+1, rect.y()+15, 3, 28), 1.5, 1.5)

        x = cover.right() + 16
        tail = 150 if track else 156 if entry.detail else 12
        middle = max(60, rect.width() - 75 - tail)
        name_width = middle * 57 // 100 if track and middle > 305 else middle
        self._text(
            painter,
            QRect(x, rect.y() + 7, name_width, 23),
            entry.title,
            16,
            flow.ACCENT if playing else flow.TEXT,
            True,
            highlight=True
        )
        subtitle = entry.subtitle
        if track and name_width == middle and entry.detail:
            subtitle = " · ".join(filter(None, (subtitle, entry.detail)))
        self._text(painter, QRect(x, rect.y() + 30, name_width, 19), subtitle, 13, ink, highlight=True)
        if track and name_width != middle:
            self._text(painter, QRect(x + name_width + 12, rect.y() + 16, middle - name_width - 12, 26),
                       entry.detail, 13, flow.MUTED, highlight=True)
        if track:
            favorite, menu = self.action_rects(rect)
            duration = format_ms(track.get("duration_ms") or 0)
            self._text(painter, QRect(favorite.x() - 55, rect.y() + 17, 47, 22), duration, 13, flow.MUTED)
            amount = self.view.hover.value if hover else 0
            if hover:
                point = self.view.viewport().mapFromGlobal(QCursor.pos())
                for action in (favorite, menu):
                    if action.contains(point):
                        painter.setPen(Qt.PenStyle.NoPen)
                        painter.setBrush(QColor(255,255,255,round(25*amount)))
                        painter.drawEllipse(action.adjusted(1,1,-1,-1))
            if self.view.beat.value < 1 and self.view.beat_row == self.view.indexAt(rect.center()).row():
                strength = self.view.beat.value
                painter.setPen(QPen(QColor(255,223,0,round(180*(1-strength))),1.4))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawEllipse(QPointF(favorite.center()), 9+8*strength, 9+8*strength)
            glyph_color = flow.ACCENT if track.get("favorite") else flow.MUTED
            if track.get("favorite"):
                lunar_heart(
                    painter,
                    favorite.center().x()-10,
                    favorite.center().y()-10,
                    20,
                    flow.ACCENT
                )
            else:
                flow.icon("favorites", glyph_color).paint(
                    painter,
                    favorite.adjusted(7, 7, -7, -7)
                )
            painter.setOpacity(.56 + .44*amount)
            painter.setBrush(QColor(flow.MUTED))
            painter.setPen(Qt.PenStyle.NoPen)
            for offset in (-5, 0, 5):
                painter.drawEllipse(QPointF(menu.center().x() + offset, menu.center().y()), 1.5, 1.5)
        elif entry.detail:
            self._text(painter, QRect(rect.right() - 156, rect.y() + 17, 145, 22), entry.detail, 13, flow.DIM)

    @staticmethod
    def action_rects(rect):
        return (QRect(rect.right() - 75, rect.y() + 13, 34, 34),
                QRect(rect.right() - 38, rect.y() + 13, 34, 34))

    def _text(self, painter, rect, text, size, color, bold=False, highlight=False):
        painter.setFont(font(size, QFont.Weight.DemiBold if bold else QFont.Weight.Normal))
        painter.setPen(QColor(color))
        alignment = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        metrics = painter.fontMetrics()
        text = metrics.elidedText(text, Qt.TextElideMode.ElideRight, max(0, rect.width()))
        if not (highlight and self.query):
            painter.drawText(rect, int(alignment), text)
            return
        offset = rect.x()
        y = rect.center().y() + (metrics.ascent() - metrics.descent()) // 2
        previous = 0
        for match in self.query.finditer(text):
            prefix = text[previous:match.start()]
            painter.setPen(QColor(color))
            painter.drawText(offset, y, prefix)
            offset += metrics.horizontalAdvance(prefix)
            painter.setPen(QColor(flow.ACCENT))
            painter.drawText(offset, y, match[0])
            offset += metrics.horizontalAdvance(match[0])
            previous = match.end()
        painter.setPen(QColor(color))
        painter.drawText(offset, y, text[previous:])


class EntryView(QListView):
    opened = pyqtSignal(object)
    album_play = pyqtSignal(object)
    artist_clicked = pyqtSignal(str)
    favorite = pyqtSignal(object)
    menu = pyqtSignal(object, object)

    def __init__(self, shelf, *, cards=False, tall=False, cell_width=190):
        super().__init__()
        self._consumed = False
        self.hot_row = self.beat_row = -1
        self.hover = Channel(self, self._update_hot)
        self.beat = Channel(self, self._update_beat, 1)
        self.reveal = Channel(self, self._update_list, 1)
        self.cards = cards
        self.tall = tall
        self.cell_width = cell_width
        self.entry_model = EntryModel(self)
        self.entry_delegate = EntryDelegate(self, shelf)
        self.setModel(self.entry_model)
        self.setItemDelegate(self.entry_delegate)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setMouseTracking(True)
        self.setEditTriggers(self.EditTrigger.NoEditTriggers)
        self.setVerticalScrollMode(self.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setStyleSheet(f"QListView {{background: {flow.BG}; border: 0; outline: 0;}}")
        self.activated.connect(self._activate)
        self.setLayoutMode(QListView.LayoutMode.Batched)
        self.setBatchSize(96)
        if cards:
            self.setViewMode(QListView.ViewMode.IconMode)
            self.setMovement(QListView.Movement.Static)
            self.setResizeMode(QListView.ResizeMode.Adjust)
            self.setUniformItemSizes(True)
            self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
            self.clicked.connect(self._activate)
        else:
            self.clicked.connect(lambda index: self._activate(index)
                                 if index.data(Qt.ItemDataRole.UserRole).kind == "more" else None)
        shelf.changed.connect(self._update_visible)

    def _update_list(self, _):
        self.viewport().update()

    def _update_hot(self, _):
        if self.hot_row >= 0:
            self.viewport().update(self.visualRect(self.entry_model.index(self.hot_row)))

    def _update_beat(self, _):
        if self.beat_row >= 0:
            self.viewport().update(self.visualRect(self.entry_model.index(self.beat_row)))

    def leaveEvent(self, event):
        self.hot_row = -1
        self.hover.stop()
        self.viewport().unsetCursor()
        super().leaveEvent(event)

    def count(self):
        return self.entry_model.rowCount()

    def entries(self, entries, query=""):
        self.entry_delegate.query = re.compile(re.escape(query), re.IGNORECASE) if query else None
        scroll = self.verticalScrollBar()
        offset = scroll.value()
        top = self.indexAt(self.viewport().rect().topLeft())
        anchor = top.data(Qt.ItemDataRole.UserRole)
        delta = self.visualRect(top).top() if top.isValid() else 0
        self.hot_row = self.beat_row = -1
        self.entry_model.reset(entries)
        if offset and anchor and anchor.track and not self.cards:
            positions = self.entry_model.rows_by_id.get(anchor.track.get("id"))
            if positions:
                self.doItemsLayout()
                rect = self.visualRect(self.entry_model.index(positions[0]))
                scroll.setValue(scroll.value() + rect.top()-delta)
        if self.isVisible() and self.count():
            self.reveal.to(1, "reveal", restart=0)
        if not self.cards:
            self.setUniformItemSizes(not any(entry.heading or entry.kind == "more" for entry in self.entry_model.entries))

    def resizeEvent(self, event):
        super().resizeEvent(event)

        if self.cards and getattr(self, "lunar_albums_grid", False):
            width = max(160, self.viewport().width()-1)
            cell = width // max(1, min(6, width//230))
            self.setGridSize(QSize(cell, min(min(cell, 300)+82, max(220, self.viewport().height()-4))))
            return

        if self.cards and getattr(self, "lunar_genres_grid", False):
            width = max(160, self.viewport().width()-1)
            columns = max(1, min(4, width//260))
            cell = width//columns
            self.setGridSize(QSize(cell, int(cell*.53)+72))
            return

        if self.cards and getattr(
            self, "lunar_playlists_grid", False
        ):
            width = max(160,self.viewport().width()-1)
            columns = max(1,min(4,width//245))
            cell = width//columns
            self.setGridSize(QSize(
                cell,min(290,cell)+66
            ))
            return
        if self.cards:
            width = max(160, self.viewport().width() - 1)
            columns = max(1, min(6, width // self.cell_width))
            cell_width = width // columns
            self.setGridSize(QSize(cell_width, min(210, cell_width) + 52 if self.tall else 178))

    def _update_visible(self):
        if self.isVisible():
            self.viewport().update()

    def _activate(self, index):
        entry = index.data(Qt.ItemDataRole.UserRole)
        if entry and not entry.heading:
            self.opened.emit(entry)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape and self.windowType() == Qt.WindowType.Popup:
            self.hide()
            return
        super().keyPressEvent(event)

    def mouseMoveEvent(self, event):
        point = event.position().toPoint()
        index = self.indexAt(point)
        entry = index.data(Qt.ItemDataRole.UserRole)
        if index.row() != self.hot_row:
            self.hot_row = index.row()
            if entry:
                self.hover.to(1, restart=0)
        if entry and not self.cards:
            rect = self.visualRect(index).adjusted(0, 1, -2, -2)
            _, target = self.entry_delegate.artist_target(rect, entry)
            active = target.contains(point) or (entry.track and any(
                box.contains(point) for box in self.entry_delegate.action_rects(rect)))
            self.viewport().setCursor(Qt.CursorShape.PointingHandCursor if active else Qt.CursorShape.ArrowCursor)
            self.viewport().update(rect)
        else:
            self.viewport().unsetCursor()
        super().mouseMoveEvent(event)

    def mouseDoubleClickEvent(self, event):
        if not self._consumed:
            super().mouseDoubleClickEvent(event)
        else:
            event.accept()

    def mouseReleaseEvent(self, event):
        if self._consumed and event.button() == Qt.MouseButton.LeftButton:
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def mousePressEvent(self, event):
        self._consumed = False
        index = self.indexAt(event.position().toPoint())
        entry = index.data(Qt.ItemDataRole.UserRole)
        if entry and self.cards and entry.kind == "albums" and entry.album_count and event.button() == Qt.MouseButton.LeftButton:
            rect = self.visualRect(index).adjusted(0, 1, -2, -2)
            if self.entry_delegate.album_play_rect(rect).contains(event.position().toPoint()):
                self.album_play.emit(entry.key)
                event.accept()
                return
        if entry and not self.cards and (entry.track or entry.kind == "history") and event.button() == Qt.MouseButton.LeftButton:
            rect = self.visualRect(index).adjusted(0, 1, -2, -2)
            favorite, menu = self.entry_delegate.action_rects(rect)
            point = event.position().toPoint()
            artist, target = self.entry_delegate.artist_target(rect, entry)
            if target.contains(point):
                self._consumed = True
                self.artist_clicked.emit(artist)
                return
            if entry.track and (favorite.contains(point) or menu.contains(point)):
                self.setCurrentIndex(index)
                self._consumed = True
                if favorite.contains(point):
                    if mode(self) == "full":
                        self.beat_row = index.row()
                        self.beat.to(1, "reveal", restart=0)
                    self.favorite.emit(entry)
                else:
                    self.menu.emit(entry, event.globalPosition().toPoint())
                return
            cover_hitbox = (
                QRect(rect.x()+22, rect.y()+7, 54, 54)
                if entry.kind == "history"
                else QRect(rect.x()+9, rect.y()+7, 45, 45)
            )
            if cover_hitbox.contains(point) or self.windowType() == Qt.WindowType.Popup:
                self._consumed = True
                self.setCurrentIndex(index)
                self.opened.emit(entry)
                return
        super().mousePressEvent(event)

    def contextMenuEvent(self, event):
        index = self.indexAt(event.pos()) if event.reason() == event.Reason.Mouse else self.currentIndex()
        entry = index.data(Qt.ItemDataRole.UserRole)
        if entry and not entry.heading:
            self.setCurrentIndex(index)
            self.menu.emit(entry, event.globalPos())



# LUNAR_FAVORITES_REFINEMENT

def lunar_heart(painter, x, y, size, color):
    painter.save()
    painter.translate(x, y)
    painter.scale(size / 100, size / 100)

    heart = QPainterPath()
    heart.moveTo(50, 88)
    heart.cubicTo(36, 77, 5, 53, 5, 30)
    heart.cubicTo(5, 2, 36, 0, 50, 22)
    heart.cubicTo(64, 0, 95, 2, 95, 30)
    heart.cubicTo(95, 53, 64, 77, 50, 88)
    heart.closeSubpath()

    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(color))
    painter.drawPath(heart)
    painter.restore()


def paint_favorite_orbit(painter, width, height):
    size = min(height * .69, 154)
    cx = width * .77
    cy = height * .50

    painter.save()
    painter.setRenderHint(
        QPainter.RenderHint.Antialiasing
    )

    painter.setBrush(Qt.BrushStyle.NoBrush)

    for radius, alpha in (
        (size*.53, 55),
        (size*.65, 34),
        (size*.78, 20),
    ):
        color = QColor(flow.ACCENT)
        color.setAlpha(alpha)

        painter.setPen(QPen(color, 1.2))
        painter.drawEllipse(
            QPointF(cx, cy), radius, radius
        )

    lunar_heart(
        painter,
        cx-size*.34,
        cy-size*.32,
        size*.68,
        flow.ACCENT
    )

    for dx, dy, radius in (
        (.46, -.39, 3.0),
        (-.58, .30, 2.0),
        (.22, .61, 1.5),
    ):
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#c6a52e"))
        painter.drawEllipse(
            QPointF(cx+size*dx, cy+size*dy),
            radius, radius
        )

    painter.restore()


class SectionHeader(flow.LunarHero):
    def __init__(self, title, caption="", kind="tracks"):
        super().__init__(moon=False, ink_strength=0.30)
        self.kind = kind
        self._banner_moon = QPixmap(str(flow.MOON_PATH)) if kind == "albums" else QPixmap()
        self.setObjectName("LunarLibraryHeader")
        if kind == "favorites":
            self.setMinimumHeight(218)

        self._ink_strength = 0.30
        self._moon = QPixmap(str(flow.MOON_PATH)) if kind in ("artists", "genres", "history") else QPixmap()
        if kind in ("artists", "genres", "history"):
            self.setMinimumHeight(148)
        self.row = QHBoxLayout(self)
        self.row.setContentsMargins(23, 16, 22, 16)
        self.row.setSpacing(18)
        self.art = QLabel()
        self.art.hide()
        self.row.addWidget(self.art)
        copy = QVBoxLayout()
        copy.setSpacing(4)
        from .visuals import ElidedLabel
        self.title = ElidedLabel(title)
        self.title.setObjectName("LunarLibraryTitle")
        _ui.bind(self.title, title)
        self.title.setTextFormat(Qt.TextFormat.PlainText)
        self.caption = ElidedLabel(caption, flow.MUTED)
        self.caption.setObjectName("LunarLibraryCaption")
        _ui.bind(self.caption, caption)
        self.caption.setTextFormat(Qt.TextFormat.PlainText)
        copy.addWidget(self.title)
        copy.addWidget(self.caption)
        self.row.addLayout(copy, 1)
        self.actions = QHBoxLayout()
        self.actions.setSpacing(8)
        self.row.addLayout(self.actions)
        if kind in ("artists", "genres", "history"):
            self.title.setStyleSheet("font-size: 37px; font-weight: 700; background: transparent")
            self.row.removeItem(self.actions)
            copy.addLayout(self.actions)
            self.actions.setAlignment(Qt.AlignmentFlag.AlignLeft)
            self.row.addSpacing(128)

        # LUNAR_TRACKS_REFINEMENT
        if kind == "tracks":
            self.setMinimumHeight(180)
            self._ink_strength = 0.38
            self._track_moon = QPixmap(str(flow.MOON_PATH))
            self.row.addSpacing(166)

            self.title.setStyleSheet(
                "font-size: 36px;"
                "font-weight: 650;"
                "background: transparent;"
            )

            eyebrow = QLabel("LUNAR LIBRARY")
            eyebrow.setStyleSheet(
                "color: #c6a52e;"
                "font-size: 12px;"
                "background: transparent;"
            )

            copy.insertWidget(0, eyebrow)
            copy.setSpacing(7)

            self.row.removeItem(self.actions)
            copy.addLayout(self.actions)
            self.actions.setAlignment(Qt.AlignmentFlag.AlignLeft)

        if kind == "albums":
            self.setMinimumHeight(178)
            self.title.setStyleSheet("font-size: 36px; font-weight: 650; background: transparent;")
            eyebrow = QLabel("LUNAR COLLECTION")
            eyebrow.setStyleSheet("color: #c6a52e; font-size: 12px; background: transparent;")
            copy.insertWidget(0, eyebrow)
            self.row.removeItem(self.actions)
            copy.addLayout(self.actions)
            self.actions.setAlignment(Qt.AlignmentFlag.AlignLeft)

        if kind == "favorites":
            self.setMinimumHeight(218)

            self.title.setStyleSheet(
                "font-size: 38px; font-weight: 650;"
                "background: transparent;"
            )

            self.caption.setStyleSheet(
                "font-size: 16px; color: #b8b8c0;"
                "background: transparent;"
            )

            eyebrow = QLabel("LUNAR COLLECTION")
            eyebrow.setStyleSheet(
                "color: #c6a52e; font-size: 12px;"
                "font-weight: 600; background: transparent;"
            )

            copy.insertWidget(0, eyebrow)
            copy.setSpacing(9)

            self.row.removeItem(self.actions)
            copy.addLayout(self.actions)
            self.actions.setAlignment(Qt.AlignmentFlag.AlignLeft)

            self.row.addSpacing(185)

            self._moon = QPixmap()
            self._ink_strength = 0.42


    def set_art(self, pixmap):
        self.art.setPixmap(pixmap)
        self._moon = QPixmap() if self.kind == "artists" else self._moon
        self.art.setVisible(not pixmap.isNull())

    def paintEvent(self, event):
        super().paintEvent(event)

        if self.kind == "tracks" and self.width() >= 700:
            painter = QPainter(self)

            painter.setRenderHint(
                QPainter.RenderHint.Antialiasing
            )

            painter.translate(
                self.width() - 110,
                self.height() / 2
            )

            painter.setPen(
                QPen(QColor("#51472a"), 1)
            )

            painter.setBrush(QColor("#151518"))
            painter.drawEllipse(QPointF(0, 0), 62, 62)

            if not self._track_moon.isNull():
                painter.save()
                painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Screen)
                painter.setOpacity(.38)
                painter.drawPixmap(
                    QRect(-48, -48, 96, 96),
                    self._track_moon
                )
                painter.restore()

            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(flow.ACCENT))

            heights = (18, 36, 55, 40, 68, 48, 28, 40, 18)

            for i, height in enumerate(heights):
                painter.drawRoundedRect(
                    QRectF(
                        -36 + i * 9,
                        -height / 2,
                        4,
                        height
                    ),
                    2,
                    2
                )

            painter.end()

        if getattr(self, "album_banner", False) and self.width() >= 720:
            painter = QPainter(self)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.translate(self.width()-110, self.height()/2)
            painter.setPen(QPen(QColor("#c6a52e"), 1))
            painter.setBrush(QColor("#19191d"))
            painter.drawEllipse(QPointF(15,0), 57,57)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            for radius in (48,39,30,21):
                painter.setPen(QPen(QColor("#51472a"),1))
                painter.drawEllipse(QPointF(15,0),radius,radius)
            painter.setBrush(QColor(flow.ACCENT))
            painter.drawEllipse(QPointF(15,0),12,12)
            painter.rotate(-12)
            painter.setBrush(QColor("#151518"))
            painter.drawRoundedRect(QRectF(-85,-51,91,102),5,5)
            moon = self._banner_moon
            if not moon.isNull():
                painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Screen)
                painter.drawPixmap(QRect(-73,-39,67,67), moon)
            painter.end()

        if self.kind == "playlist" and self.width() >= 700:
            painter = QPainter(self)
            painter.setRenderHint(
                QPainter.RenderHint.Antialiasing
            )

            cx = self.width()*.72
            cy = self.height()*.5
            radius = min(54,self.height()*.34)

            painter.setPen(QPen(QColor("#c6a52e"),1))
            painter.setBrush(QColor("#19191d"))
            painter.drawEllipse(
                QPointF(cx,cy),radius,radius
            )

            painter.setBrush(Qt.BrushStyle.NoBrush)

            for ratio in (.8,.65,.5,.35):
                painter.setPen(QPen(QColor("#51472a"),1))
                painter.drawEllipse(
                    QPointF(cx,cy),
                    radius*ratio,radius*ratio
                )

            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(flow.ACCENT))
            painter.drawEllipse(
                QPointF(cx,cy),radius*.24,radius*.24
            )

            painter.setBrush(QColor("#111114"))
            painter.drawEllipse(
                QPointF(cx,cy),3,3
            )

            painter.end()


        if self.kind == "favorites" and self.width() >= 650:
            painter = QPainter(self)
            paint_favorite_orbit(
                painter, self.width(), self.height()
            )
            painter.end()


def section_layout(widget):
    root = QVBoxLayout(widget)
    gutter = flow.SPACE["gutter"]
    root.setContentsMargins(gutter, 3, gutter, 18)
    root.setSpacing(12)
    return root


def stylesheet():
    return f"""
        QFrame#LunarLibraryHeader {{background: transparent; border: 0;}}
        QLabel#LunarLibraryTitle {{color: {flow.TEXT}; font-family: '{flow.TYPE["family"]}';
            font-size: 30px; font-weight: 650; background: transparent;}}
        QLabel#LunarLibraryCaption {{color: {flow.MUTED}; font-size: 14px; background: transparent;}}
        QPushButton#LunarLibraryAction {{color: {flow.TEXT}; background: {flow.SURFACE}; border: 1px solid {flow.BORDER};
            border-radius: 10px; padding: 8px 12px; min-height: 20px;}}
        QPushButton#LunarLibraryAction:hover, QPushButton#LunarLibraryAction:focus {{border-color: {flow.ACCENT};}}
        QPushButton#LunarLibraryAction:checked {{color: {flow.ACCENT}; background: #302718; border-color: #79632b;}}
        QPushButton#LunarLibraryAction:disabled {{color: {flow.DIM};}}
        QLineEdit#LunarLibraryFilter, QComboBox#LunarLibrarySelect {{background: {flow.SURFACE};
            color: {flow.TEXT}; border: 1px solid {flow.BORDER}; border-radius: 9px;
            padding: 6px 10px; min-height: 20px; font-size: 14px;}}
        QLineEdit#LunarLibraryFilter:focus, QComboBox#LunarLibrarySelect:focus {{border-color: {flow.ACCENT};}}
    """
