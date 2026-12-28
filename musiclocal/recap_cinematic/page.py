from .. import ui_language as _ui
import time
from datetime import datetime

from PyQt6.QtCore import (
    Qt, QTimer, QRectF, pyqtSignal
)

from PyQt6.QtGui import (
    QPainter, QPixmap, QColor
)

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QComboBox,
    QFileDialog, QGraphicsOpacityEffect
)

from .graphics import (
    BG, begin_scene, end_scene,
    background, text
)

from .timeline import RecapTimeline, Phase
from .renderer import RecapSceneRenderer
from .assets import RecapAssets
from .transition_painter import TransitionPainter
from .scenes import SCENES

from .scenes.first_half import register
from .scenes.second_half import register as register_second


class CinematicCanvas(QWidget):

    def __init__(self,parent):
        super().__init__(parent)

        self.page = parent

        self.setMinimumSize(320,180)

        self.assets = RecapAssets()

        self.renderer = RecapSceneRenderer(
            self.assets
        )

        register(self.renderer)
        register_second(self.renderer)

        self.transition = TransitionPainter()

    def draw_scene(self,p,viewport,index,progress):
        logical = begin_scene(p,viewport)

        try:
            phase = (
                time.monotonic()*.32
                if self.page.motion == "full"
                else 0
            )

            background(p,logical,phase)

            self.renderer.render(
                SCENES[index].id,
                p,logical,self.page._data,
                progress
            )

        finally:
            end_scene(p)

    def snapshot(self,index,progress=None,size=None):
        if progress is None:
            progress = {
                "graphics":1.0,
                "content":1.0,
                "controls":1.0
            }

        size = size or self.size()

        frame = QPixmap(
            max(1,size.width()),
            max(1,size.height())
        )

        frame.fill(QColor(BG))

        p = QPainter(frame)

        try:
            self.draw_scene(
                p,QRectF(frame.rect()),
                index,progress
            )

        finally:
            p.end()

        return frame

    def paintEvent(self,event):
        p = QPainter(self)

        try:
            viewport = QRectF(self.rect())
            page = self.page

            if page.state != "data":
                logical = begin_scene(
                    p,viewport
                )

                try:
                    background(p,logical,0)

                    text(
                        p,QRectF(100,220,1000,100),
                        _ui.tr(page.message),
                        32,"#eeeeef",True,
                        Qt.AlignmentFlag.AlignHCenter,
                        True
                    )

                    text(
                        p,QRectF(100,340,1000,100),
                        _ui.tr(page.detail),
                        20,"#b8b8c0",False,
                        Qt.AlignmentFlag.AlignHCenter,
                        True
                    )

                finally:
                    end_scene(p)

                return

            if page.timeline.phase == Phase.TRANSITION:
                duration = max(
                    1,page.timeline.timing.transition
                )

                self.transition.paint(
                    p,viewport,
                    min(1,page.elapsed()/duration)
                )

            else:
                self.draw_scene(
                    p,viewport,
                    page.timeline.index,
                    page.timeline.progress(
                        page.elapsed()
                    )
                )

        finally:
            p.end()


class YearlyRecapPage(QWidget):

    year_selected = pyqtSignal(int)
    playback_requested = pyqtSignal(object)

    def __init__(self,parent=None):
        super().__init__(parent)

        self.setFocusPolicy(
            Qt.FocusPolicy.StrongFocus
        )

        self._data = {}
        self.motion = "full"

        self.timeline = RecapTimeline(13)

        self.state = "loading"
        self.message = ""
        self.detail = ""

        self.started = time.monotonic()
        self.token = 0

        self.auto = False
        self.ready_since = None

        root = QVBoxLayout(self)

        root.setContentsMargins(32,12,32,14)
        root.setSpacing(8)

        header = QHBoxLayout()

        title = QLabel("LUNAR RECAP")
        title.setStyleSheet(
            "color:#d4b52c;"
            "font-size:16px;letter-spacing:2px;"
            "font-weight:700;"
        )

        header.addWidget(title)
        header.addStretch()

        self.year_combo = QComboBox()

        self.year_combo.setObjectName("Combo")
        self.year_combo.setMinimumWidth(112)

        self.year_combo.currentTextChanged.connect(
            self._year_changed
        )

        header.addWidget(self.year_combo)

        root.addLayout(header)

        self.canvas = CinematicCanvas(self)
        root.addWidget(self.canvas,1)

        self.controls = QWidget()
        self.controls.setObjectName("RecapControls")
        self.controls.setStyleSheet("""
            #RecapControls { background: #19191e; border-radius: 18px; }
            #RecapControls #MutedText { color: #ffdf00; font-size: 15px; font-weight: 650; }
            #RecapControls QPushButton { border-radius: 16px; padding: 7px 12px; }
        """)

        controls = QHBoxLayout(self.controls)
        controls.setContentsMargins(10,8,10,8)

        self.previous_button = _ui.bind(QPushButton("← Назад"), "← Назад")
        self.previous_button.setObjectName("GhostButton")

        self.previous_button.clicked.connect(
            self.previous_slide
        )

        controls.addWidget(self.previous_button)

        self.auto_button = _ui.bind(QPushButton("Авто: выкл."), "Авто: выкл.")
        self.auto_button.setObjectName("GhostButton")

        self.auto_button.clicked.connect(
            self.toggle_auto
        )

        controls.addWidget(self.auto_button)

        controls.addStretch()

        self.progress_label = QLabel("01 / 13")
        self.progress_label.setObjectName("MutedText")

        controls.addWidget(self.progress_label)
        controls.addStretch()

        self.play_button = _ui.bind(QPushButton("Подборка года"), "Подборка года")
        self.play_button.setObjectName("GhostButton")

        self.play_button.clicked.connect(
            self.play_selection
        )

        controls.addWidget(self.play_button)

        self.save_button = _ui.bind(QPushButton("Сохранить PNG"), "Сохранить PNG")
        self.save_button.setObjectName("GhostButton")

        self.save_button.clicked.connect(
            self.save_png
        )

        controls.addWidget(self.save_button)

        self.next_button = _ui.bind(QPushButton("Дальше →"), "Дальше →")
        self.next_button.setObjectName("AccentButton")

        self.next_button.clicked.connect(
            self.next_slide
        )

        controls.addWidget(self.next_button)

        self.controls_effect = QGraphicsOpacityEffect(
            self.controls
        )

        self.controls.setGraphicsEffect(
            self.controls_effect
        )

        root.addWidget(self.controls)

        self.playback_note = QLabel("")

        self.playback_note.setObjectName("DimText")

        self.playback_note.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        self.playback_note.setWordWrap(True)

        root.addWidget(self.playback_note)

        self.timer = QTimer(self)
        self.timer.setInterval(33)
        self.timer.timeout.connect(self.tick)

        self.set_loading()

    def elapsed(self):
        return max(
            0,(time.monotonic()-self.started)*1000
        )

    def _year_changed(self,value):
        try:
            year = int(value)
        except (ValueError,TypeError):
            return

        self.year_selected.emit(year)

    def selected_year(self):
        try:
            return int(self.year_combo.currentText())
        except (ValueError,TypeError):
            return None

    def set_years(self,years,selected_year):
        selected_year = int(
            selected_year or datetime.now().year
        )

        values = sorted(
            {int(y) for y in years}
            | {selected_year},
            reverse=True
        )

        old = self.year_combo.blockSignals(True)

        try:
            self.year_combo.clear()

            for year in values:
                self.year_combo.addItem(
                    str(year),year
                )

            self.year_combo.setCurrentIndex(
                self.year_combo.findData(
                    selected_year
                )
            )

        finally:
            self.year_combo.blockSignals(old)

    def stop_auto(self):
        self.auto = False
        self.ready_since = None
        _ui.set_text(self.auto_button, "setText", "Авто: выкл.")

    def cancel(self):
        self.timer.stop()
        self.timeline.cancel()
        self.canvas.transition.clear()
        self.stop_auto()

    def set_loading(self):
        self.cancel()

        self.state = "loading"
        self._data = {}

        self.message = (
            "Собираем твои музыкальные итоги…"
        )

        self.detail = (
            "Изучаем историю прослушиваний."
        )

        self.controls.hide()
        self.year_combo.setEnabled(False)
        self.playback_note.clear()

        self.canvas.update()

    def set_error(self,message):
        self.cancel()

        self.state = "error"

        self.message = (
            "Не удалось загрузить итоги года"
        )

        self.detail = str(message or "")

        self.controls.hide()
        self.year_combo.setEnabled(True)

        self.canvas.update()

    def set_data(self,data):
        self.cancel()

        self._data = data or {}

        extended = self._data.get("extended") or {}

        if not extended.get("has_data"):
            self.state = "empty"

            self.message = (
                "Этот музыкальный год ещё впереди"
            )

            self.detail = (
                "Пока нет сохранённого времени "
                "прослушивания за выбранный год."
            )

            self.controls.hide()
            self.year_combo.setEnabled(True)
            self.canvas.update()

            return

        self.state = "data"

        _ui.set_text(self.playback_note, "setText", "Фоновая музыка включается по желанию.")

        self.sync_motion()

        self.begin(0)
        self.auto = bool(getattr(self.window(), "settings", {}).get("recap_auto_advance", False))
        _ui.set_text(self.auto_button, "setText", "Авто: вкл." if self.auto else "Авто: выкл.")

    def sync_motion(self):
        mode = getattr(
            self.window(),"_lunar_motion","full"
        )

        if mode not in ("full","reduced","off"):
            mode = "full"

        self.motion = mode
        self.timeline.set_motion(mode)

    def begin(self,index):
        self.canvas.transition.clear()

        self.token = self.timeline.begin(index)

        self.started = time.monotonic()
        self.ready_since = None

        self.controls.show()

        self.controls_effect.setOpacity(0)
        self.controls.setEnabled(False)

        self.year_combo.setEnabled(False)

        self.progress_label.setText(
            f"{index+1:02d} / 13"
        )

        _ui.set_text(self.next_button, "setText", "Повторить ↻"
            if index == 12 else "Дальше →")

        if self.isVisible():
            self.timer.start()

        self.canvas.update()

        if self.timeline.timing.intro == 0:
            self.finish_intro()

    def finish_intro(self):
        if not self.timeline.finish_intro(
            self.token
        ):
            return

        self.controls_effect.setOpacity(1)
        self.controls.setEnabled(True)

        self.previous_button.setEnabled(
            self.timeline.index > 0
        )

        self.year_combo.setEnabled(True)

        self.ready_since = time.monotonic()

        if self.timeline.index == 12:
            self.stop_auto()

        self.canvas.update()

    def tick(self):
        if (
            not self.isVisible()
            or self.window().isMinimized()
        ):
            return

        mode = getattr(
            self.window(),"_lunar_motion","full"
        )

        if mode != self.motion:
            index = self.timeline.index

            self.sync_motion()
            self.begin(index)

            return

        if self.state != "data":
            return

        elapsed = self.elapsed()

        if self.timeline.phase == Phase.TRANSITION:
            if elapsed >= self.timeline.timing.transition:
                if self.timeline.finish_transition(
                    self.token
                ):
                    self.begin(
                        self.timeline.index
                    )

        elif self.timeline.phase == Phase.INTRO:
            progress = self.timeline.progress(
                elapsed
            )

            self.controls_effect.setOpacity(
                progress["controls"]
            )

            if elapsed >= self.timeline.timing.intro:
                self.finish_intro()

        elif self.timeline.ready:
            if (
                self.auto
                and self.ready_since is not None
                and time.monotonic()
                    - self.ready_since >= 4
                and self.timeline.index < 12
            ):
                self.next_slide()

        if (
            self.motion == "full"
            or not self.timeline.ready
        ):
            self.canvas.update()

    def navigate(self,direction):
        if (
            self.state != "data"
            or not self.timeline.ready
        ):
            return

        old_index = self.timeline.index

        token = self.timeline.navigate(direction)

        if token is None:
            return

        self.token = token

        self.controls_effect.setOpacity(0)
        self.controls.setEnabled(False)
        self.year_combo.setEnabled(False)

        self.ready_since = None

        if self.timeline.timing.transition == 0:
            if self.timeline.finish_transition(
                self.token
            ):
                self.begin(self.timeline.index)

            return

        # The source and destination are independent
        # snapshots. No live widget is moved or clipped.
        before = self.canvas.snapshot(old_index)

        after = self.canvas.snapshot(
            self.timeline.pending,
            {
                "graphics":0,
                "content":0,
                "controls":0
            }
        )

        self.canvas.transition.prepare(
            before,after,direction
        )

        self.started = time.monotonic()
        self.canvas.update()

    def next_slide(self):
        if not self.timeline.ready:
            return

        if self.timeline.index == 12:
            self.stop_auto()
            self.begin(0)
        else:
            self.navigate(1)

    def previous_slide(self):
        self.navigate(-1)

    def toggle_auto(self):
        if not self.timeline.ready:
            return

        if self.timeline.index == 12:
            return

        self.auto = not self.auto

        _ui.set_text(self.auto_button, "setText", "Авто: вкл."
            if self.auto else "Авто: выкл.")

        self.ready_since = time.monotonic()

    def play_selection(self):
        if not self.timeline.ready:
            return

        self.playback_requested.emit(
            self._data
        )

    def save_png(self):
        if not self.timeline.ready:
            return

        self.stop_auto()

        from PyQt6.QtCore import QSize

        year = self.selected_year() or "year"

        path,_ = QFileDialog.getSaveFileName(
            self,
            _ui.tr('Сохранить музыкальные итоги'),
            f"LunarRecap-{year}-"
            f"{self.timeline.index+1:02d}.png",
            "PNG (*.png)"
        )

        if not path:
            return

        if not path.lower().endswith(".png"):
            path += ".png"

        frame = self.canvas.snapshot(
            self.timeline.index,
            size=QSize(1920,1080)
        )

        success = frame.save(path,"PNG")

        self.playback_note.setText(
            "Изображение сохранено."
            if success else
            "Не удалось сохранить изображение."
        )

    def keyPressEvent(self,event):
        if event.key() in (
            Qt.Key.Key_Left,
            Qt.Key.Key_Right
        ):
            if self.timeline.ready:
                if event.key() == Qt.Key.Key_Left:
                    self.previous_slide()
                else:
                    self.next_slide()

            event.accept()
            return

        super().keyPressEvent(event)

    def showEvent(self,event):
        super().showEvent(event)

        self.sync_motion()

        if self.state == "data":
            if self.timeline.phase == Phase.IDLE:
                self.begin(
                    self.timeline.index
                )

            self.timer.start()

    def hideEvent(self,event):
        self.cancel()

        super().hideEvent(event)
