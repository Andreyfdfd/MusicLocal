"""Exercise the actual Qt windows with a synthetic profile and capture review PNGs."""

import argparse
import os
import sys
import tempfile
import time
import wave
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QPainter, QPen, QPixmap
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

REPOSITORY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY))

ALBUMS = (
    ("Ночной берег", "Северный свет", "Indie Rock", "#264441"),
    ("Письма из ночи", "Тихий берег", "Ambient", "#3f3b55"),
    ("Орбита", "Дальний сигнал", "Synthpop", "#684739"),
    ("За линией моря", "Северный свет", "Альтернативный рок", "#513c4b"),
    ("Огни города", "Полночный поезд", "House", "#335368"),
    ("Дальний горизонт", "Лунный ансамбль", "Jazz", "#444c3a"),
    ("Свет в тоннеле", "Открытое небо", "Power Metal", "#633a37"),
    ("Ночная орбита", "Ночная волна", "Soundtrack", "#394557"),
)
TITLES = ("Ночь в пути", "Последний свет", "Сумерки", "Ночной маршрут", "Первые огни", "Между станциями")


def cover(path, index, hue):
    pixmap = QPixmap(384, 384)
    pixmap.fill(QColor(hue))
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor("#c8b787"), 2))
    cx = 120 + 28 * (index % 5)
    for radius in (36, 57, 78, 99, 120, 141):
        diameter = radius * 2
        painter.drawArc(QRectF(cx - radius, 184 - radius, diameter, diameter), (18 + 14 * index) * 16, 290 * 16)
    painter.setBrush(QColor("#e9d8a6"))
    painter.drawEllipse(cx - 16, 168, 32, 32)
    painter.end()
    assert pixmap.save(str(path))


def seed(main, root):
    music = root / "audio"
    music.mkdir()
    images = root / "art"
    images.mkdir()
    main.ensure_database_schema()
    with closing(main.db_connect()) as db, db:
        for i, (album, artist, genre, hue) in enumerate(ALBUMS):
            image = images / f"{i}.png"
            cover(image, i, hue)
            db.execute("INSERT INTO albums(id, artist, album_name, year, cover_path) VALUES(?,?,?,?,?)",
                       (i + 1, artist, album, 2017 + i, str(image)))
            for j, title in enumerate(TITLES):
                number = i * len(TITLES) + j + 1
                path = music / f"demo-{number:03}.wav"
                duration = 155 + j * 12 + i
                with wave.open(str(path), "wb") as file:
                    file.setparams((1, 1, 4000, 0, "NONE", "not compressed"))
                    file.writeframes(bytes([128]) * 4000 * duration)
                stat = path.stat()
                db.execute(
                    """INSERT INTO tracks(id, album_id, track_name, genre, file_path, relative_path,
                    duration_ms, file_size, mtime, track_artist, media_id) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                    (number, i + 1, title, genre, str(path), path.name, duration * 1000, stat.st_size,
                     stat.st_mtime, artist, f"{main.MEDIA_PREFIX}{number:064x}"),
                )
    tracks = main.fetch_all_tracks(music)
    for track in tracks[::5]:
        main.set_favorite(track["id"], True)
    today = datetime.now().replace(hour=18, minute=0)
    for index, track in enumerate(tracks[:13]):
        session = main.start_listening_session(track)
        main.update_listening_session(session, 56_000 + 8200 * index, finished=True)
        date = today - timedelta(days=index // 4, minutes=index * 11)
        with closing(main.db_connect()) as db, db:
            db.execute("UPDATE listening_sessions SET started_at = ?, ended_at = ? WHERE id = ?",
                       (date.timestamp(), date.timestamp() + 70, session))
    with closing(main.db_connect()) as db:
        ids = [main.playlists.create_playlist(db, name) for name in (
            "После полуночи", "Музыка для дороги", "Спокойное утро", "Тяжёлая орбита", "Живая музыка",
        )]
        for i, playlist_id in enumerate(ids):
            for track in tracks[i::7]:
                main.playlists.add_track(db, playlist_id, track["media_id"], track["track_name"], track["track_artist"])
    main.save_settings(dict(music_folder=str(music), last_track_rel=tracks[0]["relative_path"],
                            last_position_ms=8400, volume=0, lunar_motion="full", maximized=False))
    main.playback_queue.save_queue(main.QUEUE_PATH, music, tracks)
    return ids[0]


def wait(condition, message, seconds=8):
    deadline = time.monotonic() + seconds
    while not condition():
        if time.monotonic() >= deadline:
            raise AssertionError(message)
        QTest.qWait(20)


def capture(window, output, name):
    QTest.qWait(300)
    assert window.grab().save(str(output / f"{name}.png")), name


def review(main, app, output, playlist):
    splash = main.startup_view.StartupWindow("full")
    splash.show()
    window = main.MainWindow()
    window.resize(1460, 900)
    window.startup_stage.connect(splash.set_stage)

    def show_first_stage(stage):
        if stage == "Открываем локальную медиатеку":
            assert splash.grab().save(str(output / "startup.png"))

    window.startup_stage.connect(show_first_stage)
    window.startup_finished.connect(lambda error: splash.show_error(error) if error else splash.open_main_window(window))

    def profile_rows():
        with closing(main.db_connect()) as db:
            return {table: set(db.execute(f"SELECT * FROM {table}").fetchall()) for table in (
                "media_favorites", "playlists", "playlist_tracks", "listening_sessions",
            )}

    try:
        wait(lambda: window.isVisible() and window._mix_groups and not window.scan_running,
             "startup could not load fixture")
        window.resize(1460, 900)
        saved_rows = profile_rows()
        assert window.player is None
        capture(window, output, "home")
        assert not splash.isVisible()
        window.show_library()
        wait(lambda: len(window.library.results) == 48, "track index")
        capture(window, output, "tracks")
        favorite = window.library.results[0]
        initial_favorite = favorite["favorite"]
        window._track_favorite_changed(favorite["id"], not initial_favorite)
        wait(lambda: favorite["favorite"] != initial_favorite, "favorite change")
        window._track_favorite_changed(favorite["id"], initial_favorite)
        wait(lambda: favorite["favorite"] == initial_favorite, "restore favorite")
        window.library.sort.setCurrentText("Длительность")
        wait(lambda: window.library.results[0]["duration_ms"] <= window.library.results[-1]["duration_ms"]
             and window.library.request.active is None, "duration sort")
        window.library.local_search.setText("Сумерки")
        wait(lambda: len(window.library.results) == 8, "query within tracks")

        window.show_artists()
        wait(lambda: window.artists_page.items.count() == 7, "artist cards")
        capture(window, output, "artists")
        window.artists_page.items._activate(window.artists_page.items.entry_model.index(0))
        wait(lambda: bool(window.artist_detail.results), "artist detail")
        capture(window, output, "artist-detail")

        window.show_albums()
        wait(lambda: window.album_grid.items.count() == 8, "album cards")
        capture(window, output, "albums")
        window.show_album(2)
        wait(lambda: len(window.album_page.tracks) == 6, "album detail")
        capture(window, output, "album-detail")

        window.show_genres()
        wait(lambda: window.genres_page.items.count() == 6, "genre cards")
        capture(window, output, "genres")
        rock = next(entry for entry in window.genres_page.data if entry.key[0] == "rock")
        window.show_genre_tracks(rock.key)
        wait(lambda: len(window.genre_detail.results) == 12, "major genre includes both tags")
        window.genre_detail.genre_combo.setCurrentIndex(1)
        wait(lambda: len(window.genre_detail.results) == 6, "original genre filter")
        capture(window, output, "genre-detail")

        window.show_favorites()
        wait(lambda: len(window.favorites_page.results) == 10, "favorites")
        capture(window, output, "favorites")
        window.show_playlists()
        wait(lambda: window.playlists_page.grid.items.count() == 5, "playlist cards")
        capture(window, output, "playlists")
        window.playlists_page.refresh(playlist)
        wait(lambda: window.playlists_page.selected_playlist()[1] == "После полуночи", "playlist detail")
        capture(window, output, "playlist-detail")
        rows_before = [row[0] for row in window.playlists_page.tracks]
        window.playlists_page.items.setCurrentIndex(window.playlists_page.items.entry_model.index(0))
        window.move_playlist_track(1)
        wait(lambda: window.playlists_page.tracks[0][0] == rows_before[1], "reorder playlist")
        window.move_playlist_track(-1)
        wait(lambda: [row[0] for row in window.playlists_page.tracks] == rows_before, "restore playlist order")

        window.show_history()
        wait(lambda: window.history_page.items.count() == 17, "history groups")
        capture(window, output, "history")
        window.search_now("ноч")
        wait(lambda: bool(window.search_page.groups.get("artists")) and
             bool(window.search_page.groups.get("albums")), "grouped search")
        capture(window, output, "search")
        window.search_now("fixture-absent")
        wait(lambda: window.search_page.request.active is None and not window.search_page.items.count(), "empty search")
        capture(window, output, "search-empty")

        for navigate in (window.show_library, window.show_albums, window.show_artists, window.show_genres,
                         window.show_favorites, window.show_playlists, window.show_history, window.show_search):
            navigate()
            window.stack.setFocus()
            app.processEvents()
            with patch.object(window, "toggle_play_pause") as toggle:
                QTest.keyClick(window.stack, Qt.Key.Key_Space)
                toggle.assert_called_once()

        window.show_home()
        window.stack.setFocus()
        QTest.keyClick(window.stack, Qt.Key.Key_Space)
        wait(lambda: window.player and window.player.state() == main.PlaybackState.PLAYING, "VLC first play")
        initial = window.player.position_ms()
        QTest.keyClick(window.stack, Qt.Key.Key_Right)
        wait(lambda: window.player.position_ms() >= initial + 3500, "seek with right arrow")
        QTest.keyClick(window.stack, Qt.Key.Key_MediaPause)
        wait(lambda: window.player.state() == main.PlaybackState.PAUSED, "media Pause")
        QTest.keyClick(window.stack, Qt.Key.Key_MediaPlay)
        wait(lambda: window.player.state() == main.PlaybackState.PLAYING, "media Play")
        QTest.keyClick(window.stack, Qt.Key.Key_MediaPause)
        wait(lambda: window.player.state() == main.PlaybackState.PAUSED, "media Pause again")
        window.showMinimized()
        QTest.qWait(100)
        assert not window.overview.hero._timer.isActive()
        window.showNormal()
        window.resize(1200, 720)
        window._set_lunar_motion("reduced")
        assert not window.overview.hero._timer.isActive()
        window.show_library()
        wait(lambda: len(window.library.results) == 48, "compact tracks")
        capture(window, output, "tracks-compact")
        window.show_albums()
        wait(lambda: window.album_grid.items.count() == 8, "compact albums")
        capture(window, output, "albums-compact")
        remaining = profile_rows()
        for table, rows in saved_rows.items():
            if table == "listening_sessions":
                assert rows <= remaining[table], table
            else:
                assert rows == remaining[table], table
        print("PASS: eight pages and details, favorites, playlist reorder, search, VLC, keys, motion, compact layout")
    finally:
        window.close()
        window._startup_pool.waitForDone()
        window._write_pool.waitForDone()
        main.QThreadPool.globalInstance().waitForDone()
        app.processEvents()


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="lunar-review-", dir=output) as temp:
        root = Path(temp)
        os.environ["LOCALMUSIC_PROFILE_DIR"] = str(root / "profile")
        os.environ["LOCALMUSIC_LUNAR_FLOW"] = "1"
        import main
        app = QApplication([])
        app.setStyle("Fusion")
        playlist = seed(main, root)
        review(main, app, output, playlist)
        error_view = main.startup_view.StartupWindow("reduced")
        error_view.show()
        error_view.show_error("Не удалось открыть тестовую базу.")
        assert error_view.retry.isVisible() and not error_view.canvas._timer.isActive()
        capture(error_view, output, "startup-error")
        error_view.close()


if __name__ == "__main__":
    run()
