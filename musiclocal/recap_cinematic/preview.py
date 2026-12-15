"""Lunar Recap Cinematic development preview."""

import sys
import time

from PyQt6.QtCore import QTimer, QRectF
from PyQt6.QtGui import QPainter
from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout,
    QHBoxLayout, QPushButton, QLabel
)

from .graphics import (
    begin_scene, end_scene, background
)

from .scenes.first_half import register
from .scenes.second_half import register as register_second

from .timeline import RecapTimeline
from .renderer import RecapSceneRenderer
from .assets import RecapAssets
from .scenes import SCENES


def sample_data():
    tracks = [
        {
            "track_name": f"Композиция {i+1}",
            "artist": f"Исполнитель {i+1}",
            "album": f"Альбом {i+1}",
            "sessions": 128-i*17,
            "listened_ms": (120-i*15)*60000
        }
        for i in range(5)
    ]

    artists = [
        {
            "artist": t["artist"],
            "tracks": 86-i*12,
            "listened_ms": (42-i*7)*3600000,
            "top_track": t["track_name"]
        }
        for i,t in enumerate(tracks)
    ]

    albums = [
        {
            "album": t["album"],
            "artist": t["artist"],
            "tracks": 12-i,
            "listened_ms": (12-i*2)*3600000
        }
        for i,t in enumerate(tracks)
    ]

    d = {
        "year": 2026,
        "listened_ms": 12480*60000,
        "sessions": 1428,
        "unique_tracks": 1284,
        "unique_artists": 186,
        "unique_albums": 320,
        "average_active_day_ms": 86*60000,
        "top_tracks": tracks,
        "top_artists": artists,
        "top_albums": albums
    }

    d["genres"] = [
        {
            "id":name,
            "listened_ms":d["listened_ms"]*share
        }
        for name,share in (
            ("rock",.32),("punk",.25),
            ("metal",.19),("electronic",.12),
            ("soundtrack",.08),("other",.04)
        )
    ]

    d["activity"] = {
        "months": [
            {"listened_ms":v*60000}
            for v in (
                240,460,380,790,680,1100,
                920,560,1300,1450,1700,1240
            )
        ],
        "top_month":{"label":"Ноябрь"},
        "top_weekday":{"label":"Суббота"},
        "top_day_period":{"label":"Вечер"}
    }

    d["discoveries"] = {
        "tracks":324,
        "artists":57,
        "top_track":tracks[0]
    }

    d["portrait"] = {
        "title":"Невыносимая лёгкость бытия",
        "message":
            "Мяу. Кажется, мы с тобой немного "
            "поняли этот мир. А может, и наоборот.",
        "scene":"quiet_wave"
    }

    return {"extended":d}


class Canvas(QWidget):

    def __init__(self):
        super().__init__()

        self.assets = RecapAssets()

        self.renderer = RecapSceneRenderer(
            self.assets
        )

        register(self.renderer)
        register_second(self.renderer)

        self.timeline = RecapTimeline(13)
        self.data = sample_data()

        self.started = time.monotonic()
        self.token = self.timeline.begin()

        self.timer = QTimer(self)
        self.timer.setInterval(33)
        self.timer.timeout.connect(self.tick)

    def showEvent(self,event):
        super().showEvent(event)
        self.timer.start()

    def hideEvent(self,event):
        self.timer.stop()
        super().hideEvent(event)

    def select(self,index):
        if not 0 <= index < 13:
            return

        self.token = self.timeline.begin(index)
        self.started = time.monotonic()

        self.update()

    def tick(self):
        if self.window().isMinimized():
            return

        elapsed = (
            time.monotonic()-self.started
        )*1000

        if elapsed >= self.timeline.timing.intro:
            self.timeline.finish_intro(self.token)

        self.update()

    def paintEvent(self,event):
        p = QPainter(self)

        logical = begin_scene(
            p,QRectF(self.rect())
        )

        try:
            elapsed = (
                time.monotonic()-self.started
            )*1000

            background(
                p,logical,time.monotonic()*.32
            )

            self.renderer.render(
                SCENES[self.timeline.index].id,
                p,logical,self.data,
                self.timeline.progress(elapsed)
            )

        finally:
            end_scene(p)
            p.end()


def main():
    app = QApplication(sys.argv)

    window = QWidget()

    window.setWindowTitle(
        "Lunar Recap Cinematic - Preview 1-13"
    )

    window.resize(1280,800)

    window.setStyleSheet("""
        QWidget {
            background: #111114;
            color: #eeeeef;
        }
        QPushButton {
            background: #25252a;
            border: 1px solid #303036;
            border-radius: 9px;
            padding: 10px 12px;
        }
        QPushButton:hover {
            color: #ffdf00;
            background: #353024;
        }
    """)

    layout = QVBoxLayout(window)
    canvas = Canvas()

    layout.addWidget(canvas,1)

    note = QLabel(
        "Предпросмотр 1–13 · Демонстрационные данные"
    )

    layout.addWidget(note)

    controls = QHBoxLayout()

    for i in range(13):
        button = QPushButton(str(i+1))

        button.clicked.connect(
            lambda checked=False,index=i:
                canvas.select(index)
        )

        controls.addWidget(button)

    layout.addLayout(controls)

    window.show()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
