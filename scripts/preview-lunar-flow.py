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
from PyQt6.QtWidgets import QApplication, QGridLayout, QLabel, QMenu, QVBoxLayout, QWidget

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
    cover = QPixmap(384, 384)
    cover.fill(QColor("#19191d"))
    painter = QPainter(cover)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(2, 2)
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
    (music / f"{DEMO[0][0]}.lrc").write_text("\n".join(
        f"[{seconds // 60:02d}:{seconds % 60:02d}.00]Контрольная строка {index:02d}"
        for index, seconds in enumerate(range(8, 177, 14), 1)
    ), encoding="utf-8")
    (music / f"{DEMO[2][0]}.txt").write_text(
        "Образец обычного текста.\n\nУ этого файла нет временных меток.\n"
        "Строки остаются на месте во время воспроизведения.", encoding="utf-8"
    )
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


def capture_listening(window, output, *, check_playback=False):
    output.mkdir(parents=True, exist_ok=True)

    def save(name):
        assert window.grab().save(str(output / f"{name}.png"))

    def wait_for(check, timeout=3000):
        end = time.monotonic() + timeout / 1000
        while not check() and time.monotonic() < end:
            QTest.qWait(20)
        assert check()

    def player_geometry():
        player = window.player_bar
        play = player.play_btn
        slider = player.progress
        play_bottom = play.mapTo(player, QPoint(0, play.height())).y()
        slider_center = slider.mapTo(player, QPoint(0, slider.height() // 2)).y()
        track_gap = slider_center - slider.track_height / 2 - play_bottom
        handle_gap = slider_center - slider.handle_radius - play_bottom
        assert 12 <= track_gap <= 16 and 12 <= handle_gap <= 16, (track_gap, handle_gap)
        center = play.mapTo(player, play.rect().center()).x()
        assert abs(center - player.width() / 2) < 3, center
        print(f"{window.width()} × {window.height()}: до дорожки {track_gap:g} px, до ползунка {handle_gap:g} px",
              flush=True)

    def select(index):
        track = next(track for track in window.queue if track["track_name"] == DEMO[index][0])
        window.settings["last_track_rel"] = track["relative_path"]
        window.settings["last_track_media_id"] = track["media_id"]
        window.settings["last_position_ms"] = 0
        assert window._select_first_track()
        wait_for(lambda: page._details_path == track["file_path"])

    wait_for(lambda: window.current_track is not None and not window.scan_running)
    player_geometry()
    save("player-wide")
    page = window.now_playing_page
    cover = window.player_bar.cover
    QTest.mouseClick(cover.parentWidget(), Qt.MouseButton.LeftButton, pos=cover.geometry().center())
    assert window.stack.currentWidget() is page
    assert window._cover_transition.isVisible()
    QTest.qWait(70)
    assert cover.width() < window._cover_transition.width() < page.cover.width()
    wait_for(lambda: page.lyrics.isVisible() and page._cover_drawn and not window._cover_transition.isVisible())
    assert page.lyrics.lines.active_row == 4
    assert "кбит/с" in page.meta.text() and "кГц" in page.meta.text()
    QTest.qWait(260)
    save("listening-synced")

    item = page.lyrics.lines.item(6)
    page.lyrics.lines.scrollToItem(item)
    QTest.mouseClick(page.lyrics.lines.viewport(), Qt.MouseButton.LeftButton,
                     pos=page.lyrics.lines.visualItemRect(item).center())
    assert page.lyrics.lines.active_row == 6 and window._resume_position_pending == 92000
    assert window.player is None

    window.resize(1200, 720)
    QTest.qWait(260)
    player_geometry()
    assert page.lyrics.isVisible() and page.stage.geometry().right() < page.lyrics.geometry().left()
    assert page.cover.geometry().bottom() <= page.stage.height()
    save("listening-compact")
    assert window.player_bar.grab().save(str(output / "player-compact.png"))

    QTest.mouseClick(page.atmosphere, Qt.MouseButton.LeftButton)
    assert not page.lyrics.isVisible() and not page.album.isVisible()
    QTest.mouseClick(page.atmosphere, Qt.MouseButton.LeftButton)
    assert page.lyrics.isVisible()
    window._set_lunar_motion("off")
    QTest.mouseClick(page.stage, Qt.MouseButton.LeftButton, pos=QPoint(10, 10))
    assert not page.stage._pulses and not page.stage._timer.isActive()
    window._set_lunar_motion("reduced")
    QTest.mouseClick(page.stage, Qt.MouseButton.LeftButton, pos=QPoint(10, 10))
    assert len(page.stage._pulses) == 1
    window._set_lunar_motion("full")

    select(2)
    assert page.lyrics.plain.isVisible() and not page.lyrics.lines.isVisible()
    assert "Без синхронизации" == page.lyrics.mode.text()
    QTest.qWait(240)
    save("listening-plain")
    select(1)
    assert not page.lyrics.isVisible()
    window.resize(1440, 860)
    QTest.qWait(280)
    window.setFocus(Qt.FocusReason.OtherFocusReason)
    save("listening-no-lyrics")
    window.back_from_now_playing()
    assert window.stack.currentWidget() is window.overview
    assert window._cover_transition.isVisible() and not page.stage._timer.isActive()
    if check_playback:
        import main

        window.show_now_playing()
        select(0)
        favorite = page.favorite.isChecked()
        QTest.mouseClick(page.favorite, Qt.MouseButton.LeftButton)
        assert window.current_track["favorite"] != favorite
        assert window.player_bar.favorite_btn.isChecked() != favorite
        QTest.mouseClick(page.favorite, Qt.MouseButton.LeftButton)
        assert window.current_track["favorite"] == favorite

        with closing(main.db_connect()) as conn:
            playlist = main.playlists.create_playlist(conn, "Проверка экрана прослушивания")

        def choose_playlist():
            menu = QApplication.activePopupWidget()
            if not isinstance(menu, QMenu):
                return
            action = next((action for action in menu.actions() if action.text() == "Проверка экрана прослушивания"), None)
            if action is None:
                menu.close()
            else:
                QTest.mouseClick(menu, Qt.MouseButton.LeftButton, pos=menu.actionGeometry(action).center())

        QTimer.singleShot(100, choose_playlist)
        QTest.mouseClick(page.add, Qt.MouseButton.LeftButton)
        with closing(main.db_connect()) as conn:
            assert [item[0] for item in main.playlists.playlist_tracks(conn, playlist)] == [window.current_track["media_id"]]

        QTest.mouseClick(page.play_button, Qt.MouseButton.LeftButton)
        wait_for(lambda: window.player and window.player_bar.play_btn._playing)
        page.lyrics.lines.setCurrentRow(3)
        QTest.keyClick(page.lyrics.lines, Qt.Key.Key_Return)
        wait_for(lambda: window.player.position_ms() >= 50000)
        assert page.lyrics.lines.active_row == 3
        QTest.mouseClick(page.play_button, Qt.MouseButton.LeftButton)
        wait_for(lambda: not window.player_bar.play_btn._playing)
        page.lyrics.lines.setCurrentRow(5)
        QTest.keyClick(page.lyrics.lines, Qt.Key.Key_Return)
        wait_for(lambda: abs(window.player.position_ms() - 78000) < 300)
        assert page.lyrics.lines.active_row == 5 and not window.player_bar.play_btn._playing
        before = window.current_path
        page.next.emit()
        wait_for(lambda: window.current_path != before and page._details_path == window.current_path)
        assert window.player_bar.play_btn._playing and not page.lyrics.isVisible()
        def session_written():
            with closing(main.db_connect()) as conn:
                return conn.execute("SELECT COUNT(*) FROM listening_sessions").fetchone()[0] > len(DEMO)

        wait_for(session_written)
        print("VLC: воспроизведение, перемотка по тексту на ходу и на паузе, переход к следующему треку", flush=True)


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screenshots", type=Path, help="Сохранить PNG и закрыть окно после проверок")
    parser.add_argument("--listening", action="store_true", help="Снять плеер и экран текущей композиции")
    parser.add_argument("--check-playback", action="store_true", help="Дополнительно проверить сценарий с VLC")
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
                if args.listening:
                    capture_listening(window, args.screenshots, check_playback=args.check_playback)
                else:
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
