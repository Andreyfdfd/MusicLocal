"""Windows components for the Lunar Flow home prototype."""
from . import ui_language as _ui

import math
import time
from collections import deque
from functools import lru_cache
from pathlib import Path

from PyQt6.QtCore import QObject, QPointF, QRectF, QRunnable, QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QBrush, QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from . import lunar_mix, experience
from .motion import Channel
from .design import EXPERIENCE
from .design import ACCENT, ACCENT_HOVER, ACCENT_PRESSED, BG, BG_DEEP, BORDER, DIM, LUNAR, MUTED, SURFACE, SURFACE_ACTIVE, SURFACE_HOVER, TEXT
from .visuals import ClickableElidedLabel, ElidedLabel

SPACE = LUNAR["spacing"]
RADIUS = LUNAR["radius"]
TYPE = LUNAR["type"]
LAYOUT = LUNAR["layout"]
MOTION = LUNAR["motion"]
WAVE = LUNAR["wave"]
MOON_PATH = Path(__file__).resolve().parents[1] / "assets" / "local_music_moon.png"
WAVE_EPOCH = time.monotonic()


@lru_cache(maxsize=96)
def icon(key: str, color=MUTED) -> QIcon:
    """Draw the same 24-unit geometry for navigation and home actions."""
    paint = QPixmap(48, 48)
    paint.fill(Qt.GlobalColor.transparent)
    painter = QPainter(paint)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(2, 2)
    painter.setPen(QPen(QColor(color), 1.65, Qt.PenStyle.SolidLine,
                         Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    path = QPainterPath()

    def line(*points):
        path.moveTo(*points[0])
        for point in points[1:]:
            path.lineTo(*point)

    def ellipse(x, y, w, h):
        path.addEllipse(QRectF(x, y, w, h))

    if key == "home":
        line((3, 10), (12, 3.5), (21, 10))
        line((5.5, 9.5), (5.5, 19.5), (18.5, 19.5), (18.5, 9.5))
        path.moveTo(9, 19.5)
        path.lineTo(9, 15)
        path.quadTo(12, 11, 15, 15)
        path.lineTo(15, 19.5)
    elif key in ("tracks", "playlist"):
        line((3.5, 6), (19, 6))
        line((3.5, 11), (14, 11))
        line((3.5, 16), (10.5, 16))
        if key == "playlist":
            line((18.5, 18), (18.5, 11), (21, 12))
            ellipse(14, 16.5, 4.5, 4)
        else:
            line((14.5, 16), (20, 16))
    elif key == "artists":
        ellipse(8.5, 3.5, 7, 7)
        path.moveTo(4, 20)
        path.cubicTo(4, 10.5, 20, 10.5, 20, 20)
        path.closeSubpath()
    elif key == "albums":
        ellipse(3.5, 3.5, 17, 17)
        ellipse(10, 10, 4, 4)
        path.moveTo(6.6, 12)
        path.quadTo(6.6, 6.6, 12, 6.6)
    elif key == "genres":
        path.moveTo(3, 12)
        path.cubicTo(6, 12, 6, 5, 9, 5)
        path.cubicTo(12, 5, 12, 19, 15, 19)
        path.cubicTo(18, 19, 18, 12, 21, 12)
    elif key == "favorites":
        path.moveTo(12, 20)
        path.cubicTo(9, 17.5, 3.5, 14, 3.5, 9)
        path.cubicTo(3.5, 4, 9, 3, 12, 7)
        path.cubicTo(15, 3, 20.5, 4, 20.5, 9)
        path.cubicTo(20.5, 14, 15, 17.5, 12, 20)
        path.closeSubpath()
    elif key in ("history", "search"):
        if key == "history":
            ellipse(3.5, 3.5, 17, 17)
            line((12, 7.5), (12, 12), (16, 14))
        else:
            ellipse(3.5, 3.5, 12.5, 12.5)
            line((14.5, 14.5), (20.5, 20.5))
    elif key == "yearly":
        path.moveTo(12, 3)
        path.quadTo(13.5, 10, 21, 12)
        path.quadTo(13.5, 14, 12, 21)
        path.quadTo(10.5, 14, 3, 12)
        path.quadTo(10.5, 10, 12, 3)
        path.closeSubpath()
    elif key in ("folder", "profile"):
        path.addRoundedRect(QRectF(3.5, 6, 17, 13), 2, 2)
        if key == "folder":
            line((3.5, 9.5), (20.5, 9.5))
        else:
            line((8, 11), (16, 11))
            line((8, 15), (13, 15))
    elif key == "play":
        line((8, 5), (19, 12), (8, 19))
        path.closeSubpath()
        painter.setBrush(QColor(color))
    elif key == "pause":
        line((9, 5.5), (9, 18.5))
        line((15, 5.5), (15, 18.5))
    elif key == "next":
        line((9, 5.5), (15.5, 12), (9, 18.5))
    elif key == "volume":
        line((4, 9), (8, 9), (12, 5), (12, 19), (8, 15), (4, 15), (4, 9))
        path.moveTo(15, 8)
        path.quadTo(19, 12, 15, 16)
        path.moveTo(18, 5)
        path.quadTo(24, 12, 18, 19)
    elif key == "back":
        line((15, 5.5), (8.5, 12), (15, 18.5))
    elif key == "add":
        line((5, 12), (19, 12))
        line((12, 5), (12, 19))
    elif key == "atmosphere":
        path.moveTo(15.5, 3.8)
        path.cubicTo(5, 2, 1, 16, 11, 20)
        path.cubicTo(15, 21.5, 19, 19, 20.5, 15.5)
        path.cubicTo(11.5, 19, 7, 9.5, 15.5, 3.8)
    painter.drawPath(path)
    painter.end()
    return QIcon(paint)


class LunarHero(QFrame):
    """One bounded, interactive vector canvas. Only the hero is repainted."""

    def __init__(self, *, moon=True, ink_strength=1.0):
        super().__init__()
        self.setObjectName("LunarHero")
        if moon:
            self.setFixedHeight(LAYOUT["hero_height"])
        self._moon = QPixmap(str(MOON_PATH)) if moon else QPixmap()
        self._ink_strength = ink_strength
        self.feature = moon
        self._tone = self._from = self._to = experience.artwork_tone(None)
        self.tint = Channel(self, self._blend_light, 1)
        self._mix_gain = 0.
        self._mix_target = 0.
        self._pulses = deque(maxlen=MOTION["impulse_limit"])
        self._motion = "full"
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.setInterval(MOTION["frame_ms"])
        self._timer.timeout.connect(self._animate)

    def illuminate(self, image):
        target = experience.artwork_tone(image)
        if target != self._to:
            self._from, self._to = self._tone, target
            self.tint.to(1, "morph", restart=0)

    def _blend_light(self, amount):
        self._tone = QColor.fromRgbF(*(a+(b-a)*amount for a, b in
                                    zip(self._from.getRgbF(), self._to.getRgbF())))
        self.update()

    def set_motion(self, mode):
        self._motion = mode
        self._frame = None
        self._pulses.clear()
        self.sync_timer()
        self.update()

    def sync_timer(self):
        from .visual_preferences import enabled
        if not enabled(self, "lunar_waves"):
            self._timer.stop()
            self._pulses.clear()
            return
        active = self.isVisible() and not self.window().isMinimized() and (
            self._motion == "full" or bool(self._pulses)
        )
        if active and not self._timer.isActive():
            self._timer.start()
        elif not active:
            self._timer.stop()

    def _animate(self):
        now = time.monotonic()
        lifetime = MOTION["impulse_ms"] / 1000
        while self._pulses and now - self._pulses[0][2] >= lifetime:
            self._pulses.popleft()
        self.sync_timer()
        self._frame = None
        self.update()

    def set_mix_playing(self, playing):
        target = float(playing)
        if target != self._mix_target:
            self._mix_target = target
            self.pulse(QPointF(self.width() / 2, self.height() / 2))
            self.update()

    def showEvent(self, event):
        super().showEvent(event)
        self.sync_timer()

    def hideEvent(self, event):
        self._timer.stop()
        self._pulses.clear()
        self._stage_key = None
        self._stage = self._frame = None
        super().hideEvent(event)

    def pulse(self, position):
        from .visual_preferences import enabled
        if self._motion != "off" and enabled(self, "lunar_waves") and enabled(self, "lunar_touch_effects"):
            self._pulses.append((position.x(), position.y(), time.monotonic()))
            self.sync_timer()
            self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.pulse(event.position())
        super().mousePressEvent(event)

    def paintEvent(self, event):
        del event
        w, h = self.width(), self.height()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        shell = QPainterPath()
        bounds = QRectF(0.5, 0.5, w - 1., h - 1.)
        shell.addRoundedRect(bounds, RADIUS["hero"], RADIUS["hero"])

        painter.save()
        painter.setClipPath(shell)
        key = (w, h, self.devicePixelRatioF(), self._tone.rgb())
        if key != getattr(self, "_stage_key", None):
            self._stage_key = key
            ratio = self.devicePixelRatioF()
            self._stage = QPixmap(round(w*ratio), round(h*ratio))
            self._stage.setDevicePixelRatio(ratio)
            self._stage.fill(QColor(BG_DEEP))
            static = QPainter(self._stage)
            static.setRenderHint(QPainter.RenderHint.Antialiasing)
            experience.backdrop(static, bounds, self._tone)
            if self.feature:
                experience.orbit(static, w, h)
            static.end()
            self._frame = None
        # Stardust and child invalidations can request several paints per wave tick.
        if self._frame is None:
            self._frame = QPixmap(self._stage)
            frame = QPainter(self._frame)
            frame.setRenderHint(QPainter.RenderHint.Antialiasing)
            self.paint_ambient(frame, w, h)
            if not self._moon.isNull():
                size = h * (1.21 if self.feature else 1.04)
                frame.setCompositionMode(QPainter.CompositionMode.CompositionMode_Screen)
                frame.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
                frame.drawPixmap(QRectF(w*.793-size/2, h*.47-size/2, size, size),
                                 self._moon, QRectF(self._moon.rect()))
            frame.end()
        painter.drawPixmap(0, 0, self._frame)
        painter.restore()
        painter.strokePath(shell, QPen(QColor(255, 255, 255, 12), 1))
        painter.end()

    def paint_ambient(self, painter, w, h):
        from .visual_preferences import enabled
        if not enabled(self, "lunar_waves"):
            return
        now = time.monotonic()
        phase = (now - WAVE_EPOCH) * .32 if self._motion == "full" else 0
        spread = .45 if self._motion == "reduced" else 1
        if self._motion == "full":
            self._mix_gain += (self._mix_target - self._mix_gain) * .10
        else:
            self._mix_gain = self._mix_target
        lifetime = MOTION["impulse_ms"] / 1000
        pulses = [(x, y, (now - start) / lifetime) for x, y, start in self._pulses]
        paint_wave(painter, w, h, phase=phase, ink_strength=self._ink_strength,
                   mix_gain=self._mix_gain, pulses=pulses, spread=spread)


def paint_wave(painter, w, h, *, phase=0, ink_strength=1, mix_gain=0, pulses=(), spread=1):
    count = WAVE["lines"]
    # Catmull-Rom segments follow both harmonics without per-pixel Python loops.
    steps = max(22, math.ceil(w / (20 if pulses else 110)))
    for strand in range(count):
        layer = strand / (count - 1) - .5
        path = QPainterPath()
        points = []
        for step in range(steps + 1):
            u = step / steps
            x = u * w
            bend = .22 * math.sin(u * 7.4 + layer * 1.25 - phase * .15)
            drift = .11 * math.sin(u * 10.6 - layer * 1.7 + phase * .36)
            y = h * (.71 + bend + drift + layer * (.23 + .60 * u))
            force = 0
            for px, py, age in pulses:
                if abs(x - px) > age * 225 + 175:
                    continue
                distance = math.hypot(x - px, y - py)
                offset = (distance - age * 225) / 30
                force += 22 * max(0, 1 - age) ** 2 * math.exp(-offset * offset / 4) * math.cos(offset)
            y += spread * max(-30, min(30, force))
            points.append(y)
        dx = w / steps
        path.moveTo(0., points[0])
        for i in range(steps):
            y0, y1 = points[i], points[i+1]
            a = (y1 - points[i-1])/6 if i else (y1-y0)/3
            b = (points[i+2] - y0)/6 if i+2 <= steps else (y1-y0)/3
            path.cubicTo((i+1/3)*dx, y0+a, (i+2/3)*dx, y1-b, (i+1)*dx, y1)
        ink = QColor(WAVE["ink"])
        fade = QLinearGradient(0, 0, w, 0)
        for at, alpha in ((0, 0), (.24, 11), (.49, 37), (.74, 112), (1, 21)):
            ink.setAlpha(round(ink_strength * alpha * (1 + mix_gain * .38) * (1 - abs(layer) * .85)))
            fade.setColorAt(at, ink)
        pen = QPen()
        pen.setBrush(QBrush(fade))
        pen.setWidthF(WAVE["stroke"])
        painter.strokePath(path, pen)
    for x, y, age in pulses:
        ring = QColor(WAVE["ink"])
        ring.setAlpha(round(spread * 116 * max(0, 1 - age) ** 2))
        painter.setPen(QPen(ring, 1))
        painter.drawEllipse(QPointF(x, y), 4 + age * 68, 4 + age * 68)


def label(text, name):
    widget = _ui.bind(QLabel(text), text)
    widget.setObjectName(name)
    return widget


def track_count(count):
    if _ui._language == "en":
        return f"{count:,} {'track' if count == 1 else 'tracks'}"
    last = count % 10
    word = "треков"
    if not 11 <= count % 100 <= 14:
        word = "трек" if last == 1 else "трека" if 2 <= last <= 4 else word
    return f"{count:,} {word}".replace(",", " ")


class MixCatalogSignals(QObject):
    finished = pyqtSignal(int, object)


class MixCatalogTask(QRunnable):
    def __init__(self, generation, load_tracks):
        super().__init__()
        self.generation = generation
        self.load_tracks = load_tracks
        self.signals = MixCatalogSignals()

    def run(self):
        try:
            result = lunar_mix.catalog(self.load_tracks())
        except Exception as error:
            result = error
        self.signals.finished.emit(self.generation, result)


class LunarOverview(QWidget):
    continue_requested = pyqtSignal()
    library_requested = pyqtSignal()
    playlists_requested = pyqtSignal()
    recap_requested = pyqtSignal()
    history_requested = pyqtSignal()
    favorites_requested = pyqtSignal()
    track_requested = pyqtSignal(str)
    mix_requested = pyqtSignal(str)
    mix_toggle_requested = pyqtSignal()

    def __init__(self, shelf, cover):
        super().__init__()
        self.setObjectName("LunarOverview")
        self._has_track = False
        self._startup_pending = True
        self.hero = LunarHero()
        root = QVBoxLayout(self)
        root.setContentsMargins(SPACE["gutter"], 0, SPACE["gutter"], SPACE["large"])
        root.setSpacing(SPACE["large"])
        root.addWidget(self.hero)

        hero = QHBoxLayout(self.hero)
        inset = SPACE["hero_inset"]
        hero.setContentsMargins(inset, SPACE["medium"], inset, SPACE["medium"])
        self.cover = cover
        self.cover.setScaledContents(True)
        self.cover.artwork_ready.connect(self._art_ready)
        self._art_path = ""
        hero.addWidget(cover, alignment=Qt.AlignmentFlag.AlignVCenter)
        hero.setSpacing(SPACE["gutter"])
        copy = QVBoxLayout()
        copy.setSpacing(SPACE["small"])
        copy.addStretch()
        self.title = label("MUSIC LOCAL", "LunarEyebrow")
        copy.addWidget(self.title)
        self.current = ElidedLabel(color=TEXT)
        self.current.setObjectName("LunarTitle")
        copy.addWidget(self.current)
        self.artist = ClickableElidedLabel(color=MUTED, compact=True)
        artist_font = self.artist.font()
        artist_font.setPixelSize(19)
        self.artist.setFont(artist_font)
        self.artist.setObjectName("FeatureArtist")
        copy.addWidget(self.artist)
        copy.addSpacing(SPACE["small"])
        self.resume = QPushButton()
        self.resume.setObjectName("LunarPrimary")
        self.resume.setMinimumWidth(196)
        self.resume.setCursor(Qt.CursorShape.PointingHandCursor)
        self.resume.setIconSize(QSize(18, 18))
        self.resume.clicked.connect(self._resume_or_browse)
        copy.addWidget(self.resume, alignment=Qt.AlignmentFlag.AlignLeft)
        copy.addStretch()
        hero.addLayout(copy, 6)
        hero.addStretch(4)
        mix = QHBoxLayout()
        mix.setSpacing(SPACE["medium"])
        self.mix_play = QPushButton()
        self.mix_play.setObjectName("LunarMixPlay")
        self.mix_play.setFixedSize(46, 46)
        self.mix_play.setIconSize(QSize(21, 21))
        self.mix_play.setCursor(Qt.CursorShape.PointingHandCursor)
        self.mix_play.clicked.connect(self.mix_toggle_requested.emit)
        mix.addWidget(self.mix_play)
        meta = QVBoxLayout()
        meta.setSpacing(0)
        meta.addWidget(label("Lunar Mix", "LunarSection"))
        self.mix_count = label("Подбираем треки…", "LunarCaption")
        meta.addWidget(self.mix_count)
        mix.addLayout(meta)
        mix.addSpacing(SPACE["medium"])
        root.addLayout(mix)
        self._mix_buttons = {}
        self._mix_sizes = {}
        self._mix_loading = True
        self._mix_selected = "all"
        self._mix_active = None
        self._mix_strip = QWidget()
        self._mix_genres = QGridLayout(self._mix_strip)
        self._mix_genres.setContentsMargins(0, 0, 0, 0)
        self._mix_genres.setSpacing(SPACE["small"])
        mix.addWidget(self._mix_strip)
        from .settings_controls import LunarComboBox
        self.mix_choice = LunarComboBox()
        self.mix_choice.setAccessibleName("Lunar Mix")
        self.mix_choice.activated.connect(
            lambda index: self.mix_requested.emit(self.mix_choice.itemData(index)))
        mix.addWidget(self.mix_choice)
        self.mix_choice.hide()
        mix.addStretch()
        self._mix_strip.hide()
        self.set_mix_playing(self.resume.text() == _ui.tr("Пауза"))

        grid = QGridLayout()
        grid.setHorizontalSpacing(SPACE["large"])
        grid.setVerticalSpacing(SPACE["small"])
        grid.setColumnStretch(0, 7)
        grid.setColumnStretch(1, 3)
        root.addLayout(grid, 1)
        recent_heading = QHBoxLayout()
        recent_heading.addWidget(label("Недавно прослушано", "LunarSection"))
        recent_heading.addStretch()
        all_history = self._button("Вся история", "next", self.history_requested, "LunarLink")
        recent_heading.addWidget(all_history)
        grid.addLayout(recent_heading, 0, 0)
        grid.addWidget(label("Моя медиатека", "LunarSection"), 0, 1)
        recent_box = QFrame()
        recent_box.setObjectName("LunarPanel")
        recent_layout = QVBoxLayout(recent_box)
        recent_layout.setContentsMargins(SPACE["small"], SPACE["small"], SPACE["small"], SPACE["small"])
        from .collection_design import EntryView
        self.recent = EntryView(shelf)
        self.recent.setObjectName("LunarRecent")
        self.recent.setUniformItemSizes(True)
        self.recent.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.recent.setIconSize(QSize(24, 24))
        self.recent.opened.connect(lambda entry: self.track_requested.emit(entry.key))
        self.empty = label("", "LunarCaption")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty.setWordWrap(True)
        recent_layout.addWidget(self.empty, 1)
        recent_layout.addWidget(self.recent, 1)
        grid.addWidget(recent_box, 1, 0)

        actions = QVBoxLayout()
        actions.setSpacing(SPACE["small"])
        for title, key, signal in (
            ("Избранное", "favorites", self.favorites_requested),
            ("Плейлисты", "playlist", self.playlists_requested),
            ("Итоги года", "yearly", self.recap_requested),
        ):
            actions.addWidget(self._button(title, key, signal, "LunarShortcut"))
        # LUNAR_CAT_LIVE_10
        from .lunar_cat_live import LiveLunarCat

        self.live_cat = LiveLunarCat(self, recent_box)

        actions.addWidget(self.live_cat, 1)
        actions.addStretch(0)
        grid.addLayout(actions, 1, 1)
        self.set_track(None)
        self.set_recent([])

    @staticmethod
    def _button(title, key, signal, style):
        factory = experience.Shortcut if style == "LunarShortcut" else QPushButton
        button = _ui.bind(factory(icon(key), title), title)
        button.setObjectName(style)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setIconSize(QSize(22, 22))
        button.clicked.connect(signal.emit)
        return button

    def resizeEvent(self, event):
        super().resizeEvent(event)
        layout = EXPERIENCE["layout"]
        short = self.height() < layout["short"]
        wide = self.width() > layout["wide"] and self.height() > 990
        height = layout["compactScene"] if short else layout["wideScene"] if wide else min(
            layout["scene"], max(234, int(self.height()*.39)))
        self.layout().setSpacing(SPACE["small"] if short else SPACE["large"])
        self.hero.setFixedHeight(height)
        side = min(height - 54, int(self.width()*.21))
        self.cover.setFixedSize(side, side)
        size = min(60, max(30, round(self.width()*.029)))
        if self.current.property("featureSize") != size:
            self.current.setProperty("featureSize", size)
            self.current.setStyleSheet(f"font-size: {size}px; font-weight: 700; color: {TEXT}")
            self.current._refresh()
        self._layout_mix_genres()

    def set_mix_catalog(self, counts, selected):
        self._mix_loading = False
        self._mix_sizes = counts
        for key in list(self._mix_buttons):
            if key not in counts:
                self._mix_buttons.pop(key).deleteLater()
        for key, name in lunar_mix.labels().items():
            if key in counts and key not in self._mix_buttons:
                button = _ui.bind(QPushButton(name), name)
                button.setObjectName("LunarMixGenre")
                button.setMinimumWidth(80)
                button.setCheckable(True)
                button.clicked.connect(lambda _, genre=key: self.mix_requested.emit(genre))
                self._mix_buttons[key] = button
        self.mix_choice.clear()
        for key, name in lunar_mix.labels().items():
            if key in counts:
                self.mix_choice.addItem(_ui.tr(name), key)
        self._layout_mix_genres()
        self.select_mix(selected, self._mix_active)

    def set_mix_loading(self):
        self._mix_loading = True
        _ui.set_text(self.mix_count, 'setText', "Готовим подборку…")
        self.mix_play.setEnabled(True)

    def _layout_mix_genres(self):
        columns = max(3, (self.width()-340)//128)
        overflow = len(self._mix_buttons) > columns
        self.mix_choice.setVisible(overflow)
        self._mix_strip.setVisible(bool(self._mix_buttons) and not overflow)
        if overflow:
            return
        for index, key in enumerate(key for key in lunar_mix.labels() if key in self._mix_buttons):
            self._mix_genres.addWidget(self._mix_buttons[key], index // columns, index % columns)

    def select_mix(self, selected, active):
        self._mix_selected = selected
        self.mix_choice.setCurrentIndex(self.mix_choice.findData(selected))
        self._mix_active = active
        for key, button in self._mix_buttons.items():
            button.setChecked(key == selected)
            button.setToolTip(track_count(self._mix_sizes[key]))
        count = self._mix_sizes.get(selected, 0)
        self.mix_count.setText(track_count(count) if count else "Нет доступных треков")
        self.set_mix_playing(False)

    def set_mix_playing(self, playing):
        active = playing and self._mix_active is not None
        title = "Приостановить Lunar Mix" if active else "Воспроизвести Lunar Mix"
        if self.mix_play.accessibleName() != _ui.tr(title):
            _ui.set_text(self.mix_play, "setAccessibleName", title)
            _ui.set_text(self.mix_play, "setToolTip", title)
            self.mix_play.setIcon(icon("pause" if active else "play", BG_DEEP))
        self.mix_play.setEnabled(self._mix_loading or bool(self._mix_sizes) or self._mix_active is not None)
        self.hero.set_mix_playing(active)

    def _resume_or_browse(self):
        if self._has_track or self._startup_pending:
            self.continue_requested.emit()
        else:
            self.library_requested.emit()

    def set_startup_pending(self, pending):
        self._startup_pending = pending
        self.set_playing(False)

    def _art_ready(self):
        self.hero.illuminate(self.cover.pixmap())

    def set_track(self, track):
        path = (track or {}).get("file_path", "")
        self.cover.setVisible(bool(path))
        if self._art_path != path:
            self._art_path = path
            if path:
                self.cover.load_track(path, track.get("cover_path"))
            else:
                self.cover.reset()
                self.hero.illuminate(None)
        self._has_track = bool(track)
        if track:
            artist = track.get("track_artist") or track.get("artist")
            _ui.unbind_text(self.current, track["track_name"])
            _ui.unbind_text(self.artist, artist or "")
            self.artist.setVisible(bool(artist))
        else:
            self.artist.hide()
            _ui.set_text(self.current, 'setText', "Твоя музыка. Твоя орбита.")
        self.set_playing(False)

    def set_playing(self, playing):
        self.set_mix_playing(playing)
        title, glyph = ("Пауза", "pause") if playing else ("Продолжить", "play")
        if not self._has_track and self._startup_pending:
            title, glyph = "Воспроизвести", "play"
        elif not self._has_track:
            title, glyph = "Открыть медиатеку", "next"
        if self.resume.text() != _ui.tr(title):
            _ui.set_text(self.resume, "setText", title)
            self.resume.setIcon(icon(glyph, BG_DEEP))

    def set_recent(self, rows, error=False):
        from .collection_design import track_entry
        self.recent.entries(track_entry(track, key) for key, track in rows)
        _ui.set_text(self.empty, 'setText', "Не удалось загрузить историю." if error else "Здесь появятся треки после прослушивания.")
        self.empty.setVisible(not rows)
        self.recent.setVisible(bool(rows))


def stylesheet():
    return f"""
        #LunarSidebar {{ background: #0e0e12; border-right: 1px solid #222228; }}
        #LunarSidebar #SideButton {{
            border: 1px solid transparent; border-radius: {RADIUS["control"]}px;
            padding-left: 14px; color: #c3c2ca; font-weight: 500; font-size: 14px;
        }}
        #LunarSidebar #SideButton:hover {{ background: {SURFACE_HOVER}; color: {TEXT}; }}
        #LunarSidebar #SideButton:checked {{ background: #2a2519; color: {ACCENT}; font-weight: 650; }}
        #LunarSidebar #SideButton:pressed {{ background: {SURFACE_ACTIVE}; }}
        #LunarSidebar #SideButton:focus {{ border-color: {ACCENT}; }}
        #LunarSidebar #SidebarCaption, #LunarSidebar #SidebarStatus {{ color: {DIM}; }}
        #LunarMarker {{ background: {ACCENT}; border-radius: 2px; }}
        #LunarSearchHeader {{ background: {BG}; }}
        #SearchHint {{ color: {MUTED}; border-radius: 6px; background: #202025; padding: 4px 8px; font-size: 12px; }}
        #LunarSearchHeader #SearchField {{
            background: {SURFACE}; border: 1px solid {BORDER};
            border-radius: 20px; font-size: {TYPE["body"]}px; padding: 0 16px;
        }}
        #LunarSearchHeader #SearchField:hover {{ background: {SURFACE_HOVER}; }}
        #LunarSearchHeader #SearchField:focus {{ border-color: {ACCENT}; }}
        #LunarOverview {{ background: {BG}; }}
        #LunarEyebrow {{
            color: {ACCENT}; font-size: 11px; font-weight: 700; letter-spacing: 2px;
        }}
        #FeatureArtist {{ font-size: 19px; }}
        #LunarTitle {{ font-weight: 750; color: {TEXT}; }}
        #LunarCaption {{ color: {MUTED}; font-size: {TYPE["body"]}px; }}
        #LunarSection {{ color: {TEXT}; font-size: {TYPE["section"]}px; font-weight: 650; }}
        #LunarPanel {{ background: transparent; border: 0; border-radius: {RADIUS["card"]}px; }}
        #LunarPrimary, #LunarShortcut, #LunarLink {{
            border: 1px solid transparent; border-radius: {RADIUS["control"]}px;
            font-size: {TYPE["body"]}px; font-weight: 650;
        }}
        #LunarPrimary {{ background: {ACCENT}; color: {BG_DEEP}; padding: 10px 18px; border-radius: 20px; }}
        #LunarPrimary:hover {{ background: {ACCENT_HOVER}; }}
        #LunarPrimary:pressed {{ background: {ACCENT_PRESSED}; }}
        #LunarPrimary:focus {{ border-color: {TEXT}; }}
        #LunarMixPlay {{
            border: 2px solid transparent; border-radius: 23px; background: {ACCENT};
        }}
        #LunarMixPlay:hover {{ background: {ACCENT_HOVER}; }}
        #LunarMixPlay:pressed {{ background: {ACCENT_PRESSED}; border-color: {BG_DEEP}; }}
        #LunarMixPlay:focus {{ border-color: {TEXT}; }}
        #LunarMixPlay:disabled {{ background: {SURFACE_ACTIVE}; }}
        #LunarMixGenre {{
            color: {MUTED}; background: {SURFACE}; border: 1px solid {BORDER};
            border-radius: 16px; padding: 7px 12px;
        }}
        #LunarMixGenre:hover {{ background: {SURFACE_HOVER}; color: {TEXT}; }}
        #LunarMixGenre:checked {{ color: {ACCENT}; border-color: {ACCENT}; background: {SURFACE_ACTIVE}; }}
        #LunarMixGenre:focus {{ border-color: {TEXT}; }}
        #LunarShortcut {{
            background: #1c1c21; border-color: transparent; color: {TEXT}; text-align: left;
            padding: 0 16px; min-height: {LAYOUT["row_height"]}px;
        }}
        #LunarLink {{ color: {MUTED}; padding: 4px 8px; }}
        #LunarShortcut:hover, #LunarLink:hover {{ background: {SURFACE_HOVER}; color: {TEXT}; }}
        #LunarShortcut:pressed, #LunarLink:pressed {{ background: {SURFACE_ACTIVE}; }}
        #LunarShortcut:focus, #LunarLink:focus {{ border-color: {ACCENT}; }}
        /* LUNAR_INTERACTION_STANDARD_10 */
        #LunarMixGenre:pressed:enabled {{ background: {SURFACE_ACTIVE}; border-color: {ACCENT}; }}
        #LunarPrimary:disabled, #LunarShortcut:disabled, #LunarLink:disabled,
        #LunarMixGenre:disabled {{ background: #202024; color: #686871; border-color: #303036; }}
        #LunarMixGenre:checked:hover:enabled {{ color: {ACCENT}; border-color: {ACCENT}; background: {SURFACE_ACTIVE}; }}
        #LunarRecent {{
            background: transparent; outline: 0; border: 1px solid transparent;
            border-radius: {RADIUS["control"]}px; font-size: {TYPE["body"]}px;
        }}
        #LunarRecent:focus {{ border-color: {ACCENT}; }}
        #LunarRecent::item {{ min-height: {LAYOUT["row_height"] - 8}px; padding-left: 8px; border-radius: 6px; }}
        #LunarRecent::item:hover {{ background: {SURFACE_HOVER}; }}
        #LunarRecent::item:selected {{ background: {SURFACE_ACTIVE}; color: {TEXT}; }}
        #LunarPlayer {{
            background: #16161b; border: 0; border-top: 1px solid #28282f; border-radius: 0;
        }}
        #LunarPlayer #PlayerFavoriteButton:checked, #LunarPlayer #ShuffleButton:checked,
        #LunarPlayer #RepeatButton[repeatActive="true"] {{
            background: {SURFACE_ACTIVE}; border: 1px solid {BORDER}; border-radius: {RADIUS["control"]}px;
        }}
        #LunarPlayer #VolumeSlider {{ background: transparent; border: 1px solid transparent; border-radius: 6px; }}
        #LunarPlayer #VolumeSlider:focus {{ border-color: {ACCENT}; }}
        #LunarPlayer #VolumeSlider::sub-page:horizontal {{ background: {MUTED}; }}
        #LunarPlayer #VolumeSlider:hover::sub-page:horizontal {{ background: {ACCENT}; }}
        #LunarPlayer #VolumeSlider::handle:horizontal {{ border-color: #16161b; }}
        #LunarPlayer #QueueCombo {{ min-height: 22px; background: #24242b; border: 1px solid transparent; }}
        #LunarPlayer #QueueCombo:hover, #LunarPlayer #QueueCombo:focus {{ border-color: #82723c; }}
        #LunarStatus {{ background: #16161b; color: {MUTED}; padding: 1px 14px; font-size: {TYPE["caption"]}px; }}
    """
