"""Open the Lunar Flow prototype with an independent sample profile."""

import argparse
import os
import sys
import tempfile
import time
import wave
from contextlib import closing
from pathlib import Path

from PyQt6.QtCore import QPoint, QTimer, Qt
from PyQt6.QtGui import QColor, QPainter, QPen, QPixmap
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QGridLayout, QLabel, QVBoxLayout, QWidget

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

DEMO = (
    ("Ночной маршрут", "Тихий берег"),
    ("За горизонтом", "Северный свет"),
    ("Между станциями", "Полночный поезд"),
    ("Невесомость", "Дальний сигнал"),
    ("Первые сумерки", "Тихий берег"),
)


def seed(main, root):
    music = root / "Музыка"
    music.mkdir()
    cover = QPixmap(192, 192)
    cover.fill(QColor("#19191d"))
    painter = QPainter(cover)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor("#ad831d"), 2))
    for radius in (20, 32, 44, 56, 68):
        painter.drawArc(96 - radius, 96 - radius, radius * 2, radius * 2, 22 * 16, 275 * 16)
    painter.setBrush(QColor("#ffdf00"))
    painter.drawEllipse(89, 89, 14, 14)
    painter.end()
    cover.save(str(music / "cover.png"))

    for index, (title, _) in enumerate(DEMO):
        with wave.open(str(music / f"{title}.wav"), "wb") as file:
            file.setparams((1, 1, 8000, 0, "NONE", "not compressed"))
            file.writeframes(bytes([128]) * 8000 * (186 + index))
    main.save_settings({
        "music_folder": str(music), "maximized": False, "volume": 0,
        "last_track_rel": f"{DEMO[0][0]}.wav", "last_position_ms": 72000,
        "geometry": {"x": 20, "y": 20, "w": 1440, "h": 860},
    })
    main.ScanTask(music).run()
    with closing(main.db_connect()) as conn, conn:
        conn.execute("UPDATE albums SET album_name = ?", ("Ночные записи",))
    tracks = {track["track_name"]: track for track in main.fetch_all_tracks(music)}
    now = time.time()
    for index, (title, artist) in enumerate(DEMO):
        track = {**tracks[title], "track_artist": artist, "artist": artist, "album_name": "Ночные записи"}
        session = main.start_listening_session(track)
        main.update_listening_session(session, 70000, finished=True)
        with closing(main.db_connect()) as conn, conn:
            conn.execute("UPDATE tracks SET track_artist = ? WHERE id = ?", (artist, track["id"]))
            conn.execute("UPDATE listening_sessions SET started_at = ?, ended_at = ? WHERE id = ?",
                         (now - (index + 1) * 86400, now - (index + 1) * 86400 + 70, session))
    main.set_favorite(tracks[DEMO[0][0]]["id"], True)


def icon_sheet():
    from musiclocal import lunar_flow

    sheet = QWidget()
    sheet.resize(880, 400)
    sheet.setWindowTitle("Lunar Flow · Фирменные иконки")
    sheet.setStyleSheet("""
        QWidget {background: #111114; color: white; font: 14px "Segoe UI";}
        QLabel[role="heading"] {font: 650 27px "Segoe UI";}
        QLabel[role="glyph"] {background: #19191d; border: 1px solid #303036; border-radius: 12px;}
    """)
    layout = QVBoxLayout(sheet)
    layout.setContentsMargins(32, 24, 32, 24)
    title = QLabel("Lunar Flow · Фирменные иконки")
    title.setProperty("role", "heading")
    layout.addWidget(title)
    grid = QGridLayout()
    grid.setSpacing(12)
    layout.addLayout(grid, 1)
    for index, (key, title) in enumerate((
        ("home", "Главная"), ("search", "Поиск"), ("tracks", "Композиции"),
        ("artists", "Исполнители"), ("albums", "Альбомы"), ("genres", "Жанры"),
        ("favorites", "Избранное"), ("playlist", "Плейлисты"), ("history", "История"),
        ("yearly", "Итоги года"), ("folder", "Папка"), ("profile", "Профиль"),
        ("play", "Пуск"), ("pause", "Пауза"), ("next", "Далее"), ("volume", "Громкость"),
    )):
        row, column = divmod(index, 8)
        cell = QVBoxLayout()
        cell.setSpacing(8)
        glyph = QLabel()
        glyph.setProperty("role", "glyph")
        glyph.setPixmap(lunar_flow.icon(key, "#ffdf00" if key in ("home", "play") else "#b8b8c0").pixmap(28, 28))
        glyph.setFixedSize(64, 64)
        glyph.setAlignment(Qt.AlignmentFlag.AlignCenter)
        cell.addWidget(glyph, alignment=Qt.AlignmentFlag.AlignCenter)
        cell.addWidget(QLabel(title, alignment=Qt.AlignmentFlag.AlignCenter))
        grid.addLayout(cell, row, column)
    return sheet


def capture(window, output):
    output.mkdir(parents=True, exist_ok=True)

    def save(widget, name):
        if not widget.grab().save(str(output / f"{name}.png")):
            raise RuntimeError(f"Не удалось сохранить снимок {name}")

    QTest.qWait(360)
    assert window.stack.currentWidget() is window.overview
    assert window.overview.recent.count() == len(DEMO)
    assert window.current_track and not window.player
    window.setFocus(Qt.FocusReason.OtherFocusReason)
    save(window, "home-wide")

    hero = window.overview.hero
    point = QPoint(int(hero.width() * .49), int(hero.height() * .74))
    for _ in range(8):
        QTest.mouseClick(hero, Qt.MouseButton.LeftButton, pos=point)
    assert len(hero._pulses) == 3 and hero._pulses[-1][:2] == (point.x(), point.y())
    QTest.qWait(125)
    save(window, "home-impulse")

    QTest.mouseClick(window.sidebar.btn_favorites, Qt.MouseButton.LeftButton)
    assert window.stack.currentWidget() is window.favorites_page
    assert not hero._timer.isActive()
    QTest.mouseClick(window.sidebar.btn_home, Qt.MouseButton.LeftButton)
    QTest.qWait(240)
    window._set_lunar_motion("off")
    QTest.mouseClick(hero, Qt.MouseButton.LeftButton, pos=point)
    assert not hero._timer.isActive() and not hero._pulses
    window._set_lunar_motion("reduced")
    QTest.mouseClick(hero, Qt.MouseButton.LeftButton, pos=point)
    assert hero._timer.isActive() and len(hero._pulses) == 1
    QTest.qWait(940)
    assert not hero._timer.isActive() and not hero._pulses
    window._set_lunar_motion("full")
    window.showMinimized()
    QTest.qWait(100)
    assert not hero._timer.isActive()
    window.showNormal()
    window.resize(1200, 720)
    QTest.qWait(250)
    assert hero._timer.isActive()
    window.setFocus(Qt.FocusReason.OtherFocusReason)
    save(window, "home-compact")

    sheet = icon_sheet()
    sheet.show()
    QTest.qWait(100)
    save(sheet, "icon-samples")
    sheet.close()


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screenshots", type=Path, help="Сохранить PNG и закрыть окно после проверок")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="music-local-lunar-") as directory:
        root = Path(directory)
        os.environ["LOCALMUSIC_LUNAR_FLOW"] = "1"
        os.environ["LOCALMUSIC_PROFILE_DIR"] = str(root / "profile")
        import main

        app = QApplication([])
        app.setStyle("Fusion")
        seed(main, root)
        window = main.MainWindow()
        window.show()
        status = 0

        def finish_capture():
            nonlocal status
            try:
                capture(window, args.screenshots)
            except Exception:
                import traceback
                traceback.print_exc()
                status = 1
            finally:
                window.close()

        if args.screenshots:
            QTimer.singleShot(800, finish_capture)
        app.exec()
        main.QThreadPool.globalInstance().waitForDone()
        return status


if __name__ == "__main__":
    sys.exit(run())
