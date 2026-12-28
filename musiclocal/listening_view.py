"""Lunar Flow listening view. The window remains the owner of playback."""

from bisect import bisect_right
from pathlib import Path

from PyQt6.QtCore import (
    QEasingCurve, QEvent, QObject, QPoint, QPointF, QPropertyAnimation, QRect, QRectF, QRunnable,
    QSize, Qt, QThreadPool, QTimer, pyqtSignal,
)
from PyQt6.QtGui import QColor, QCursor, QFontMetrics, QPalette
from PyQt6.QtWidgets import (
    QAbstractItemView, QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QListWidget,
    QListWidgetItem, QPlainTextEdit, QPushButton, QSizePolicy, QStyledItemDelegate, QVBoxLayout, QWidget,
)

from .motion import TIMES, mode
from .design import ACCENT, BG, BG_DEEP, BORDER, DIM, MUTED, SURFACE, SURFACE_ACTIVE, SURFACE_HOVER, TEXT
from .formatting import format_ms, safe_text
from .lunar_flow import LAYOUT, MOTION, RADIUS, SPACE, TYPE, LunarHero, icon, label
from .lyrics import TrackDetails, read_track_details
from .visuals import ElidedLabel, PlayerFavoriteButton, PlayerPlayButton, SeekSlider, TransportButton

ITEM_TIME = Qt.ItemDataRole.UserRole


class _DetailsSignals(QObject):
    ready = pyqtSignal(str, object)


class _DetailsTask(QRunnable):
    def __init__(self, path):
        super().__init__()
        self.path = path
        self.signals = _DetailsSignals()

    def run(self):
        try:
            details = read_track_details(self.path)
        except Exception:
            # A malformed tag must not keep the text worker slot occupied.
            details = TrackDetails(format=Path(self.path).suffix[1:].upper())
        self.signals.ready.emit(self.path, details)


def _animation(target, prop, parent):
    animation = QPropertyAnimation(target, prop, parent)
    animation.setEasingCurve(QEasingCurve.Type.OutCubic)
    return animation


class CoverTransition(QLabel):
    """Single non-interactive overlay shared by entry and return transitions."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setScaledContents(True)
        self._geometry = _animation(self, b"geometry", self)
        self._geometry.finished.connect(self.cancel)
        self._follow = QTimer(self)
        self._follow.setSingleShot(True)
        self._follow.timeout.connect(self._retarget)
        self._target = None
        self.hide()

    def cancel(self):
        self._geometry.stop()
        self._follow.stop()
        if self._target is not None:
            self._target.removeEventFilter(self)
            self._target.setGraphicsEffect(None)
            self._target = None
        self.hide()
        self.clear()

    def _bounds(self, widget):
        point = self.parentWidget().mapFromGlobal(widget.mapToGlobal(QPoint()))
        return QRect(point, widget.size())

    def fly(self, source, target):
        self.travel(source.pixmap(), self._bounds(source), self._bounds(target), target)

    def travel(self, image, start, end, target=None):
        if self.isVisible():
            start = self.geometry()
        self.cancel()
        if mode(self) != "full" or not image or image.isNull() or end.isEmpty():
            return
        if target is not None:
            if not target.isVisible():
                return
            self._target = target
            opacity = QGraphicsOpacityEffect(target)
            opacity.setOpacity(0)
            target.setGraphicsEffect(opacity)
            target.installEventFilter(self)
        self.setPixmap(image)
        self.setGeometry(start)
        self.show()
        self.raise_()
        self._geometry.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self._geometry.setDuration(TIMES["morph"])
        self._geometry.setStartValue(start)
        self._geometry.setEndValue(end)
        self._geometry.start()

    def album_origin(self, view, key):
        if mode(self) != "full" or not view.isVisible():
            return None
        index = view.currentIndex()
        entry = index.data(Qt.ItemDataRole.UserRole)
        if not entry or entry.key != key:
            return None
        rect = view.entry_delegate.album_art_rect(view.visualRect(index).adjusted(0, 1, -10, -10))
        if not view.viewport().rect().contains(rect):
            return None
        origin = self._bounds(view.viewport()).topLeft()
        return view.viewport().grab(rect), rect.translated(origin), view.viewport().size()

    def page_changed(self, window):
        old = getattr(self, "_last_page", None)
        current = window.stack.currentWidget()
        self._last_page = current
        if mode(window) != "full" or window._closing:
            self.cancel()
            return
        if old is window.now_playing_page and window.current_track:
            self.fly(old.cover, window.player_bar.cover)
        elif old is window.album_page and current is window.album_grid and self.album_snapshot:
            image, rect, size = self.album_snapshot
            view = current.items
            if view.viewport().size() != size:
                index = view.currentIndex()
                entry = index.data(Qt.ItemDataRole.UserRole)
                if entry is None or entry.key != old.album_id:
                    self.cancel()
                    return
                view.doItemsLayout()
                local = view.entry_delegate.album_art_rect(view.visualRect(index).adjusted(0, 1, -10, -10))
                if not view.viewport().rect().contains(local):
                    self.cancel()
                    return
                rect = local.translated(self._bounds(view.viewport()).topLeft())
            self.travel(image, self._bounds(old.cover), rect)
        elif current is not window.now_playing_page:
            self.cancel()

    album_snapshot = None

    def eventFilter(self, watched, event):
        if watched is self._target and event.type() in (QEvent.Type.Move, QEvent.Type.Resize):
            self._follow.start(0)
        return False

    def _retarget(self):
        if self._target is None:
            return
        end = self._bounds(self._target)
        if end == self._geometry.endValue():
            return
        remaining = self._geometry.duration() - self._geometry.currentTime()
        self._geometry.stop()
        self._geometry.setDuration(max(1, remaining))
        self._geometry.setStartValue(self.geometry())
        self._geometry.setEndValue(end)
        self._geometry.start()


class _LyricDelegate(QStyledItemDelegate):
    flags = int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextWordWrap)

    def sizeHint(self, option, index):
        width = self.parent().viewport().width()
        text = index.data() or ""
        bounds = QFontMetrics(option.font).boundingRect(0, 0, max(1, width - 72), 10_000, self.flags, text)
        return QSize(1, max(42, bounds.height() + 16))

    def paint(self, painter, option, index):
        view = self.parent()
        rect = option.rect
        active = index.row() == view.active_row
        painter.save()
        painter.setClipRect(rect)
        if active:
            painter.setBrush(QColor("#352f1b"))
        else:
            painter.setBrush(option.palette.brush(QPalette.ColorRole.Highlight)
                             if view.currentRow() == index.row() and view.hasFocus() else Qt.BrushStyle.NoBrush)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(QRectF(rect.adjusted(0, 1, -2, -1)), 8, 8)
        painter.setPen(QColor(ACCENT if active else DIM))
        time_rect = rect.adjusted(10, 0, 0, 0)
        time_rect.setWidth(44)
        painter.drawText(time_rect, int(Qt.AlignmentFlag.AlignVCenter), format_ms(index.data(ITEM_TIME)))
        painter.setPen(QColor(ACCENT if active else TEXT))
        painter.drawText(rect.adjusted(58, 0, -14, 0), self.flags, index.data() or "")
        painter.restore()


class _LyricList(QListWidget):
    keyboard_activated = pyqtSignal(QListWidgetItem)
    manual_scroll = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.active_row = -1

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.currentItem() is not None:
            self.keyboard_activated.emit(self.currentItem())
            event.accept()
        else:
            super().keyPressEvent(event)

    def wheelEvent(self, event):
        self.manual_scroll.emit()
        super().wheelEvent(event)


class LyricsPanel(QFrame):
    seek_ms = pyqtSignal(int)

    def __init__(self):
        super().__init__()
        self.setObjectName("LunarLyricsPanel")
        self._starts = ()
        root = QVBoxLayout(self)
        inset = SPACE["medium"]
        root.setContentsMargins(inset, inset, inset, inset)
        root.setSpacing(SPACE["small"])
        root.addWidget(label("Текст песни", "LunarSection"))
        self.mode = label("", "LunarListeningMeta")
        root.addWidget(self.mode)
        self.lines = _LyricList()
        self.lines.setObjectName("LunarLyricsLines")
        self.lines.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.lines.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.lines.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.lines.setItemDelegate(_LyricDelegate(self.lines))
        self.lines.itemClicked.connect(self._seek_item)
        self.lines.keyboard_activated.connect(self._seek_item)
        root.addWidget(self.lines, 1)
        self.plain = QPlainTextEdit()
        self.plain.setObjectName("LunarLyricsPlain")
        self.plain.setReadOnly(True)
        root.addWidget(self.plain, 1)
        self._scroll = _animation(self.lines.verticalScrollBar(), b"value", self)
        self.lines.manual_scroll.connect(self.stop_scroll)
        self.lines.verticalScrollBar().sliderPressed.connect(self.stop_scroll)
        self._motion = "full"

    def set_motion(self, mode):
        self._motion = mode
        self.stop_scroll()

    def stop_scroll(self):
        self._scroll.stop()

    def set_lyrics(self, lyrics):
        self._scroll.stop()
        self._starts = tuple(cue.ms for cue in lyrics.cues)
        self.lines.active_row = -1
        self.lines.clear()
        for cue in lyrics.cues:
            item = QListWidgetItem(cue.text)
            item.setData(ITEM_TIME, cue.ms)
            self.lines.addItem(item)
        self.plain.setPlainText(lyrics.text)
        self.mode.setText("Нажмите на строку для перемотки" if self._starts else "Без синхронизации")
        self.lines.setVisible(bool(self._starts))
        self.plain.setVisible(not self._starts)

    def _seek_item(self, item):
        self.seek_ms.emit(item.data(ITEM_TIME))

    def follow(self, ms, *, force=False):
        row = bisect_right(self._starts, ms) - 1
        if row == self.lines.active_row and not force:
            return
        self.lines.active_row = row
        self.lines.viewport().update()
        self._scroll.stop()
        if not self._starts or not self.isVisible():
            return
        scrollbar = self.lines.verticalScrollBar()
        start = scrollbar.value()
        if row < 0:
            end = 0
        else:
            rect = self.lines.visualItemRect(self.lines.item(row))
            goal = rect.center().y() - self.lines.viewport().height() * .42
            end = max(scrollbar.minimum(), min(scrollbar.maximum(), round(start + goal)))
        if self._motion == "full" and end != start:
            self._scroll.setDuration(MOTION["page_ms"])
            self._scroll.setStartValue(start)
            self._scroll.setEndValue(end)
            self._scroll.start()
        else:
            scrollbar.setValue(end)


class ListeningPage(QWidget):
    back_requested = pyqtSignal()
    artist_clicked = pyqtSignal(str)
    play_pause = pyqtSignal()
    previous = pyqtSignal()
    next = pyqtSignal()
    favorite_changed = pyqtSignal(bool)
    seek = pyqtSignal(int)
    seek_ms = pyqtSignal(int)
    open_album = pyqtSignal()
    playlist_requested = pyqtSignal()

    def __init__(self, cover):
        super().__init__()
        self.setObjectName("LunarListening")
        self._track = None
        self._track_path = ""
        self._cover_path = ""
        self._details_path = ""
        self._details_task = None
        self._has_lyrics = False
        self._position = 0
        self._duration = 0
        self._playing = False
        self._seeking = False
        self._motion = "full"
        self._cover_drawn = False

        root = QVBoxLayout(self)
        gutter = SPACE["gutter"]
        root.setContentsMargins(gutter, 0, gutter, SPACE["medium"])
        root.setSpacing(SPACE["medium"])
        header = QHBoxLayout()
        back = self._button("Назад", "back", self.back_requested.emit)
        header.addWidget(back)
        header.addStretch()
        self.atmosphere = self._button("Атмосфера", "atmosphere", self._arrange)
        self.atmosphere.setCheckable(True)
        self.atmosphere.setToolTip("Скрыть текст песни и дополнительные сведения")
        header.addWidget(self.atmosphere)
        root.addLayout(header)

        row = QHBoxLayout()
        row.setSpacing(SPACE["medium"])
        self.stage = LunarHero(moon=False, ink_strength=.60)
        self._stage_row = QHBoxLayout(self.stage)
        self._stage_row.setContentsMargins(gutter, SPACE["medium"], gutter, SPACE["medium"])
        self._stage_row.setSpacing(SPACE["large"])
        self.cover = cover
        self.cover.setScaledContents(True)
        self.cover.artwork_ready.connect(self._cover_ready)
        self._cover_wrap = QWidget()
        cover_layout = QVBoxLayout(self._cover_wrap)
        cover_layout.setContentsMargins(0, 0, 0, 0)
        cover_layout.addWidget(self.cover)
        self._old_cover = QLabel(self._cover_wrap)
        self._old_cover.setScaledContents(True)
        self._old_cover.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._old_cover.hide()
        self._cover_fade_effect = QGraphicsOpacityEffect(self._old_cover)
        self._old_cover.setGraphicsEffect(self._cover_fade_effect)
        self._cover_fade = _animation(self._cover_fade_effect, b"opacity", self)
        self._cover_fade.finished.connect(self._clear_old_cover)
        self._stage_row.addWidget(self._cover_wrap, alignment=Qt.AlignmentFlag.AlignVCenter)

        details = QVBoxLayout()
        details.setSpacing(SPACE["small"])
        details.addStretch()
        words = QWidget()
        words_layout = QVBoxLayout(words)
        words_layout.setContentsMargins(0, 0, 0, 0)
        words_layout.setSpacing(SPACE["small"])
        words_layout.addWidget(label("СЕЙЧАС ИГРАЕТ", "LunarEyebrow"))
        self.title = ElidedLabel()
        self.title.setObjectName("LunarListeningTitle")
        self.title.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        words_layout.addWidget(self.title)
        self.artist = self._button("", "artists", lambda: self.artist_clicked.emit(self._artist_name))
        self.artist.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.artist.setMaximumWidth(LAYOUT["lyrics_width"])
        words_layout.addWidget(self.artist)
        details.addWidget(words)
        self._words_fade_effect = QGraphicsOpacityEffect(words)
        self._words_fade_effect.setOpacity(1)
        words.setGraphicsEffect(self._words_fade_effect)
        self._words_fade = _animation(self._words_fade_effect, b"opacity", self)

        self.album = self._button("", "albums", self.open_album.emit)
        self.album.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.album.setMaximumWidth(LAYOUT["lyrics_width"])
        details.addWidget(self.album)
        self.meta = label("", "LunarListeningMeta")
        self.meta.setWordWrap(True)
        details.addWidget(self.meta)
        details.addSpacing(SPACE["small"])

        controls = QHBoxLayout()
        controls.setSpacing(6)
        prev = TransportButton("previous", "Предыдущий трек")
        prev.clicked.connect(self.previous.emit)
        self.play_button = PlayerPlayButton()
        self.play_button.clicked.connect(self.play_pause.emit)
        nxt = TransportButton("next", "Следующий трек")
        nxt.clicked.connect(self.next.emit)
        self.favorite = PlayerFavoriteButton()
        self.favorite.toggled.connect(self.favorite_changed.emit)
        self.add = self._button("В плейлист", "add", self.playlist_requested.emit)
        for button in (prev, self.play_button, nxt, self.favorite):
            controls.addWidget(button)
        controls.addStretch()
        details.addLayout(controls)

        progress = QHBoxLayout()
        progress.setSpacing(0)
        self.elapsed = label("00:00", "TinyText")
        self.elapsed.setFixedWidth(36)
        self.slider = SeekSlider()
        self.slider.setRange(0, 1000)
        self.slider.sliderPressed.connect(lambda: setattr(self, "_seeking", True))
        self.slider.sliderReleased.connect(self._seek_released)
        self.slider.keyboard_seek.connect(self.seek.emit)
        self.total = label("00:00", "TinyText")
        self.total.setFixedWidth(36)
        self.total.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        progress.addWidget(self.elapsed)
        progress.addWidget(self.slider, 1)
        progress.addWidget(self.total)
        details.addLayout(progress)
        details.addWidget(self.add, alignment=Qt.AlignmentFlag.AlignLeft)
        details.addStretch()
        self._stage_row.addLayout(details, 1)
        row.addWidget(self.stage, 1)

        self.lyrics = LyricsPanel()
        self.lyrics.seek_ms.connect(self.seek_ms.emit)
        self.lyrics.hide()
        row.addWidget(self.lyrics)
        root.addLayout(row, 1)
        for button in (prev, self.play_button, nxt, self.favorite, self.add, self.artist, self.album):
            button.pressed.connect(lambda b=button: self._pulse_button(b))
        self.set_track(None)

    @staticmethod
    def _button(title, key, callback):
        button = QPushButton(icon(key), title)
        button.setIconSize(QSize(18, 18))
        button.setObjectName("LunarListeningAction")
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.clicked.connect(callback)
        return button

    def _pulse_button(self, button):
        point = self.stage.mapFromGlobal(QCursor.pos()) if button.underMouse() else button.mapTo(self.stage, button.rect().center())
        self.stage.pulse(QPointF(point))

    def set_motion(self, mode):
        self._motion = mode
        self.stage.set_motion(mode)
        self.lyrics.set_motion(mode)
        if mode != "full":
            self._clear_old_cover()
            self._words_fade.stop()
            self._words_fade_effect.setOpacity(1)

    def _arrange(self):
        atmospheric = self.atmosphere.isChecked()
        show_lyrics = self._has_lyrics and not atmospheric
        self.lyrics.setVisible(show_lyrics)
        self.album.setVisible(bool(self._track) and not atmospheric)
        self.meta.setVisible(bool(self.meta.text()) and not atmospheric)
        self.add.setVisible(not atmospheric)
        self.favorite.setVisible(not atmospheric)
        panel = min(LAYOUT["lyrics_width"], max(LAYOUT["lyrics_width_min"], round(self.width() * .29)))
        if self.width() > 1370:
            panel = min(490, round(self.width()*.265))
        self.lyrics.setFixedWidth(panel)
        space = self.width() - 2 * SPACE["gutter"] - (panel + SPACE["medium"] if show_lyrics else 0)
        preferred = int(space * (.46 if show_lyrics else .47))
        limit = max(LAYOUT["listening_cover_size"], min(620, int(self.width()*.32)))
        size = min(limit, preferred, self.height() - 110)
        size = max(LAYOUT["listening_cover_min"], size)
        self.cover.setFixedSize(size, size)
        self._old_cover.resize(self.cover.size())
        title_size = min(58, max(26, int((space - size)*.087)))
        inset = max(24, min(112, (space-size)//8))
        self._stage_row.setContentsMargins(inset, 16, inset, 16)
        self._stage_row.setSpacing(max(20, inset//2))
        if self.title.property("titleSize") != title_size:
            self.title.setProperty("titleSize", title_size)
            self.title.setStyleSheet(f"font-size: {title_size}px")
        for button, text in ((self.artist, self._artist_name), (self.album, self._album_name)):
            available = min(button.maximumWidth(), space-size-2*inset-self._stage_row.spacing()) - 56
            button.setText(button.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, max(40, available)))
        if show_lyrics and self.isVisible():
            self.lyrics.follow(self._position, force=True)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._arrange()

    def showEvent(self, event):
        super().showEvent(event)
        self._arrange()
        self._request_cover(fade=False)
        self._request_details()
        self.set_progress(self._position, self._duration, self._playing)

    def hideEvent(self, event):
        self._clear_old_cover()
        self.lyrics.stop_scroll()
        super().hideEvent(event)

    def _request_cover(self, *, fade=True):
        if not self._track_path or self._cover_path == self._track_path:
            return
        self._cover_path = self._track_path
        previous = self.cover.pixmap()
        self._clear_old_cover()
        if fade and self._motion == "full" and self._cover_drawn and previous and not previous.isNull():
            self._old_cover.setPixmap(previous)
            self._old_cover.resize(self.cover.size())
            self._cover_fade_effect.setOpacity(1)
            self._old_cover.show()
            self._old_cover.raise_()
        self.cover.load_track(self._track_path, self._track.get("cover_path"))

    def _clear_old_cover(self):
        self._cover_fade.stop()
        self._old_cover.hide()
        self._old_cover.clear()

    def _cover_ready(self):
        self._cover_drawn = True
        self.stage.illuminate(self.cover.pixmap())
        if self._old_cover.isVisible():
            self._cover_fade.setDuration(MOTION["page_ms"])
            self._cover_fade.setStartValue(1.0)
            self._cover_fade.setEndValue(0.0)
            self._cover_fade.start()

    def _request_details(self):
        if (not self.isVisible() or self._details_task is not None
                or not self._track_path or self._track_path == self._details_path):
            return
        task = _DetailsTask(self._track_path)
        self._details_task = task
        task.signals.ready.connect(self._details_ready)
        QThreadPool.globalInstance().start(task)

    def _details_ready(self, path, details):
        self._details_task = None
        if path != self._track_path:
            self._request_details()
            return
        self._details_path = path
        self._has_lyrics = bool(details.lyrics.cues or details.lyrics.text)
        self.lyrics.set_lyrics(details.lyrics)
        self._show_format(details)
        self._arrange()

    def _show_format(self, details):
        fields = [str((self._track or {}).get("year") or ""), details.format]
        if details.bitrate:
            fields.append(f"{round(details.bitrate / 1000)} кбит/с")
        if details.sample_rate:
            rate = f"{details.sample_rate / 1000:g}".replace(".", ",")
            fields.append(f"{rate} кГц")
        self.meta.setText("  ·  ".join(filter(None, fields)))

    def _seek_released(self):
        self._seeking = False
        self.seek.emit(self.slider.value())

    def set_track(self, track, position=0, total=0, playing=False):
        self._track = track
        path = str((track or {}).get("file_path") or "")
        self.title.setText(safe_text((track or {}).get("track_name"), "Ничего не играет"))
        self._artist_name = safe_text((track or {}).get("track_artist") or (track or {}).get("artist"),
                                      "Неизвестный исполнитель") if track else ""
        self.artist.setText(self._artist_name)
        self.artist.setToolTip(self._artist_name)
        self.artist.setVisible(bool(track))
        album = safe_text((track or {}).get("album"), "Без названия")
        self._album_name = album
        self.album.setText(album)
        self.album.setToolTip(f"Открыть альбом «{album}»")
        self.add.setEnabled(bool(track and track.get("id")))
        self.set_favorite(bool(track and track.get("favorite")), bool(track and track.get("id")))
        if path != self._track_path:
            self._track_path = path
            self._details_path = ""
            self._has_lyrics = False
            self._show_format(TrackDetails(format=Path(path).suffix[1:].upper()))
            if not path:
                self._cover_path = ""
                self._cover_drawn = False
                self._clear_old_cover()
                self.cover.reset()
            if self.isVisible():
                self._request_cover()
                self._request_details()
                if self._motion == "full":
                    self._words_fade.stop()
                    self._words_fade.setDuration(MOTION["control_ms"])
                    self._words_fade.setStartValue(.45)
                    self._words_fade.setEndValue(1.0)
                    self._words_fade.start()
        self.set_progress(position, total, playing)
        self._arrange()

    def set_favorite(self, value, enabled=True):
        self.favorite.blockSignals(True)
        self.favorite.setChecked(value)
        self.favorite.setEnabled(enabled)
        self.favorite.setToolTip("Убрать из избранного" if value else "Добавить в избранное")
        self.favorite.blockSignals(False)

    def set_playing(self, playing):
        self._playing = playing
        self.play_button.set_playing(playing)

    def set_progress(self, current, total, playing):
        self._position = current
        self._duration = total
        self._playing = playing
        if not self.isVisible():
            return
        if not self._seeking:
            self.slider.setValue(min(1000, max(0, int(current * 1000 / total))) if total > 0 else 0)
        self.elapsed.setText(format_ms(current))
        self.total.setText(format_ms(total))
        self.set_playing(playing)
        if self._has_lyrics:
            self.lyrics.follow(current)


def stylesheet():
    return f"""
        #LunarListening {{ background: {BG}; }}
        #LunarListeningTitle {{ color: {TEXT}; font-weight: 720; }}
        #LunarListeningMeta {{ color: {DIM}; font-size: {TYPE["caption"]}px; }}
        #LunarListeningAction {{
            border: 1px solid transparent; background: #25252a; color: {TEXT};
            border-radius: {RADIUS["control"]}px; padding: 6px 10px;
            text-align: left; font-weight: 600; min-height: 22px;
        }}
        #LunarListeningAction:hover {{ background: {SURFACE_HOVER}; }}
        #LunarListeningAction:pressed, #LunarListeningAction:checked {{ background: {SURFACE_ACTIVE}; }}
        #LunarListeningAction:focus {{ border-color: {ACCENT}; }}
        #LunarListeningAction:disabled {{ color: {DIM}; }}
        #LunarListening #PlayerFavoriteButton:checked {{
            background: {SURFACE_ACTIVE}; border: 1px solid {BORDER}; border-radius: {RADIUS["control"]}px;
        }}
        #LunarLyricsPanel {{
            background: #16161b; border: 0; border-radius: {RADIUS["card"]}px;
        }}
        #LunarLyricsLines, #LunarLyricsPlain {{
            border: 0; background: transparent; color: {TEXT}; font-size: {TYPE["body"] + 2}px;
            selection-background-color: {SURFACE_HOVER}; outline: 0;
        }}
    """
