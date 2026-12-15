"""Reusable virtual lists, artwork, cards and headings for the Lunar Flow library."""

import hashlib
import math
import re
from collections import OrderedDict, defaultdict
from dataclasses import dataclass
from functools import lru_cache

from PyQt6.QtCore import QAbstractListModel, QModelIndex, QObject, QPointF, QRect, QRectF, QSize, Qt, QThreadPool, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QListView, QPushButton, QStyle,
    QStyledItemDelegate, QVBoxLayout,
)

from . import lunar_flow as flow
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


def track_entry(track, index, subtitle="", detail=""):
    return Entry(index, track["track_name"], subtitle or track.get("track_artist") or track.get("artist", ""),
                 detail or track.get("album", ""), track.get("cover_path", ""), track=track)


def action(text, icon, callback, *, primary=False):
    button = QPushButton(flow.icon(icon, flow.BG_DEEP if primary else flow.MUTED), text)
    button.setObjectName("LunarPrimary" if primary else "LunarLibraryAction")
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.clicked.connect(lambda: callback())
    return button


def font(size, weight=QFont.Weight.Normal):
    result = QFont(flow.TYPE["family"])
    result.setPixelSize(size)
    result.setWeight(weight)
    return result


@lru_cache(maxsize=144)
def motif(kind, name, size=120):
    """Draw a small, stable cover when the collection has no image."""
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
        painter.setPen(QPen(QColor("#5f5540"), 1.1))
        painter.drawEllipse(QRectF(13, 12, 94, 94))
        painter.setPen(QPen(color, 2))
        painter.drawEllipse(QRectF(48, 30, 24, 26))
        painter.drawArc(QRectF(32, 57, 56, 65), 4 * 16, 172 * 16)
        painter.drawArc(QRectF(22, 21, 76, 76), int(phase * 300), 61 * 16)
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

    def image(self, entry, size):
        audio = entry.track.get("file_path", "") if entry.track else ""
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
            task.signals.finished.connect(lambda image, _error: self._ready(key, image))
            QThreadPool.globalInstance().start(task, -2)
        return None

    def _ready(self, key, image):
        self.pending.pop(key, None)
        self.cache[key] = image
        while len(self.cache) > 160:
            self.cache.popitem(last=False)
        self.changed.emit()

    def invalidate(self):
        self.cache.clear()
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
        return QSize(100, 34 if entry.heading or entry.kind == "more" else 62)

    def paint(self, painter, option, index):
        entry = index.data(Qt.ItemDataRole.UserRole)
        if entry is None:
            return
        rect = option.rect.adjusted(0, 1, -2, -2)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        if entry.heading:
            self._text(painter, rect.adjusted(10, 0, 0, 0), entry.title, 15, flow.ACCENT, True)
        elif entry.kind == "more":
            self._surface(painter, rect, option)
            self._text(painter, rect.adjusted(14, 0, 0, 0), entry.title, 13, flow.MUTED)
        elif self.view.cards:
            self._card(painter, rect.adjusted(0, 0, -8, -8), option, entry)
        else:
            self._row(painter, rect, option, entry)
        painter.restore()

    def _surface(self, painter, rect, option, playing=False, card=False):
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        hover = bool(option.state & QStyle.StateFlag.State_MouseOver)
        background = "#2d2717" if playing else flow.SURFACE_HOVER if selected or hover else flow.SURFACE if card else flow.BG
        border = "#75602b" if playing or selected else flow.BORDER if card else background
        painter.setBrush(QColor(background))
        painter.setPen(QColor(border))
        radius = flow.RADIUS["card"] if card else flow.RADIUS["control"]
        painter.drawRoundedRect(QRectF(rect).adjusted(.5, .5, -.5, -.5), radius, radius)

    def _art(self, painter, rect, entry, size):
        path = QPainterPath()
        path.addRoundedRect(QRectF(rect), 8, 8)
        painter.save()
        painter.setClipPath(path)
        image = self.shelf.image(entry, size)
        if image is not None:
            painter.drawImage(QRectF(rect), image, QRectF(image.rect()))
        else:
            seed = entry.title if entry.kind in ("artists", "genres", "playlist") else entry.detail
            art = motif(entry.kind, seed)
            painter.drawPixmap(rect, art, art.rect())
        painter.restore()

    def _card(self, painter, rect, option, entry):
        self._surface(painter, rect, option, card=True)
        inner = rect.adjusted(10, 10, -10, -10)
        art = QRect(inner.x(), inner.y(), inner.width(), inner.height() - 53)
        if entry.kind == "albums" and art.height() < art.width():
            art.setX(art.x() + (art.width() - art.height()) // 2)
            art.setWidth(art.height())
        self._art(painter, art, entry, 176)
        self._text(painter, QRect(inner.x(), art.bottom() + 6, inner.width(), 23), entry.title, 17, flow.TEXT, True)
        self._text(painter, QRect(inner.x(), art.bottom() + 29, inner.width(), 18), entry.subtitle, 13, flow.MUTED)

    def _row(self, painter, rect, option, entry):
        track = entry.track
        playing = track is not None and str(track.get("file_path", "")).casefold() == self.view.entry_model.playing
        self._surface(painter, rect, option, playing)
        cover = QRect(rect.x() + 9, rect.y() + 7, 45, 45)
        self._art(painter, cover, entry, 64)
        hover = bool(option.state & QStyle.StateFlag.State_MouseOver)
        if (hover or playing) and (track or entry.kind == "history"):
            painter.fillRect(cover.adjusted(4, 4, -4, -4), QColor(12, 12, 15, 208))
            flow.icon("play", flow.ACCENT if playing else flow.TEXT).paint(painter, cover.adjusted(10, 10, -10, -10))
        if playing:
            painter.fillRect(QRect(rect.x() + 1, rect.y() + 13, 3, 32), QColor(flow.ACCENT))

        x = cover.right() + 16
        tail = 150 if track else 156 if entry.detail else 12
        middle = max(60, rect.width() - 75 - tail)
        name_width = middle * 57 // 100 if track and middle > 305 else middle
        self._text(painter, QRect(x, rect.y() + 7, name_width, 23), entry.title, 16, flow.TEXT, True, highlight=True)
        subtitle = entry.subtitle
        if track and name_width == middle and entry.detail:
            subtitle = " · ".join(filter(None, (subtitle, entry.detail)))
        self._text(painter, QRect(x, rect.y() + 30, name_width, 19), subtitle, 13, flow.MUTED, highlight=True)
        if track and name_width != middle:
            self._text(painter, QRect(x + name_width + 12, rect.y() + 16, middle - name_width - 12, 26),
                       entry.detail, 13, flow.MUTED, highlight=True)
        if track:
            favorite, menu = self.action_rects(rect)
            duration = format_ms(track.get("duration_ms") or 0)
            self._text(painter, QRect(favorite.x() - 55, rect.y() + 17, 47, 22), duration, 13, flow.MUTED)
            glyph_color = flow.ACCENT if track.get("favorite") else flow.MUTED
            flow.icon("favorites", glyph_color).paint(painter, favorite.adjusted(7, 7, -7, -7))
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
    favorite = pyqtSignal(object)
    menu = pyqtSignal(object, object)

    def __init__(self, shelf, *, cards=False, tall=False, cell_width=190):
        super().__init__()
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

    def count(self):
        return self.entry_model.rowCount()

    def entries(self, entries, query=""):
        self.entry_delegate.query = re.compile(re.escape(query), re.IGNORECASE) if query else None
        self.entry_model.reset(entries)
        if not self.cards:
            self.setUniformItemSizes(not any(entry.heading or entry.kind == "more" for entry in self.entry_model.entries))

    def resizeEvent(self, event):
        super().resizeEvent(event)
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

    def mousePressEvent(self, event):
        index = self.indexAt(event.position().toPoint())
        entry = index.data(Qt.ItemDataRole.UserRole)
        if entry and not self.cards and (entry.track or entry.kind == "history") and event.button() == Qt.MouseButton.LeftButton:
            rect = self.visualRect(index).adjusted(0, 1, -2, -2)
            favorite, menu = self.entry_delegate.action_rects(rect)
            point = event.position().toPoint()
            if entry.track and (favorite.contains(point) or menu.contains(point)):
                self.setCurrentIndex(index)
                if favorite.contains(point):
                    self.favorite.emit(entry)
                else:
                    self.menu.emit(entry, event.globalPosition().toPoint())
                return
            if QRect(rect.x() + 9, rect.y() + 7, 45, 45).contains(point):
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


class SectionHeader(QFrame):
    def __init__(self, title, caption="", kind="tracks"):
        super().__init__()
        self.kind = kind
        self.setObjectName("LunarLibraryHeader")
        self.row = QHBoxLayout(self)
        self.row.setContentsMargins(23, 16, 22, 16)
        self.row.setSpacing(18)
        self.art = QLabel()
        self.art.hide()
        self.row.addWidget(self.art)
        copy = QVBoxLayout()
        copy.setSpacing(4)
        self.title = QLabel(title, objectName="LunarLibraryTitle")
        self.title.setWordWrap(True)
        self.caption = QLabel(caption, objectName="LunarLibraryCaption")
        self.caption.setWordWrap(True)
        copy.addWidget(self.title)
        copy.addWidget(self.caption)
        self.row.addLayout(copy, 1)
        self.actions = QHBoxLayout()
        self.actions.setSpacing(8)
        self.row.addLayout(self.actions)

    def set_art(self, pixmap):
        self.art.setPixmap(pixmap)
        self.art.setVisible(not pixmap.isNull())

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), flow.RADIUS["card"], flow.RADIUS["card"])
        painter.setClipPath(clip)
        flow.paint_wave(painter, self.width(), self.height(), ink_strength=0.25)
        if self.kind in ("favorites", "playlist", "history", "genres"):
            painter.setOpacity(0.20)
            pattern = motif(self.kind, self.kind)
            painter.drawPixmap(QRect(self.width() * 2 // 3, -6, self.width() // 3, self.height() + 12),
                               pattern, pattern.rect())
        painter.end()


def section_layout(widget):
    root = QVBoxLayout(widget)
    gutter = flow.SPACE["gutter"]
    root.setContentsMargins(gutter, 3, gutter, 18)
    root.setSpacing(12)
    return root


def stylesheet():
    return f"""
        QFrame#LunarLibraryHeader {{background: {flow.BG_DEEP}; border: 1px solid {flow.BORDER}; border-radius: 16px;}}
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
