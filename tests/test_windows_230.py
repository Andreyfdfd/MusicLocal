import os
import tempfile
import unittest
import wave
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from PyQt6.QtCore import QThreadPool, Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QMessageBox, QPushButton

import main
from musiclocal import recycle


class WindowsLibraryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="MusicLocal-230-")
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.folder = root / "Тест [230]"
        self.folder.mkdir()
        for i in range(3):
            with wave.open(str(self.folder / f"Трек {i}.wav"), "wb") as file:
                file.setparams((1, 1, 8000, 0, "NONE", ""))
                file.writeframes(bytes([128]) * (80000 + i * 8000))
        self.enterContext(patch.multiple(
            main, DB_PATH=root / "library.db", SETTINGS_PATH=root / "settings.json",
            QUEUE_PATH=root / "queue.json", ICON_PATH=root / "icon.ico", COVER_CACHE_DIR=root,
        ))
        self.enterContext(patch.object(main.MainWindow, "_post_start"))
        main.save_settings({"music_folder": str(self.folder), "volume": 0})
        main.ScanTask(self.folder).run()
        with closing(main.db_connect()) as db, db:
            db.execute("UPDATE tracks SET track_artist='Исполнитель'")
        self.tracks = main.fetch_all_tracks(self.folder)
        self.track = self.tracks[0]
        self.path = Path(self.track["file_path"])
        main.update_listening_session(main.start_listening_session(self.track), 2800, finished=True)
        self.window = w = main.MainWindow()
        self.addCleanup(self.finish)
        w.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
        w.show()
        w._profile_ready = True
        w.queue = self.tracks.copy()
        w._apply_selected_track(0, False)
        w._refresh_recent()
        self.wait(lambda: w.overview.recent.count() == 1)

    def finish(self):
        self.window.close()
        QThreadPool.globalInstance().waitForDone(4000)
        self.window.deleteLater()
        QTest.qWait(50)

    def wait(self, condition):
        for _ in range(200):
            QTest.qWait(20)
            if condition():
                return
        self.fail("Background result timed out")

    def test_independent_actions_and_persistence(self):
        w = self.window
        view = w.overview.recent
        w.library.track_list.set_tracks([dict(self.track)])
        index = view.entry_model.index(0)
        rect = view.visualRect(index).adjusted(0, 1, -2, -2)
        entry = view.entry_model.entries[0]
        heart, menu = view.entry_delegate.action_rects(rect)
        artist, target = view.entry_delegate.artist_target(rect, entry)
        self.assertEqual(artist, "Исполнитель")
        self.assertFalse(target.intersects(heart))
        opened = []
        view.opened.connect(opened.append)
        state = w.queue, w.current_path, w.queue_index, w._resume_position_pending, w.player
        for expected in [True, False]:
            QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=heart.center())
            self.wait(lambda: entry.track["favorite"] == expected)
            self.assertEqual(w.library.track_list.tracks[0]["favorite"], expected)
            self.assertEqual(w.player_bar.favorite_btn.isChecked(), expected)
            self.assertEqual(w.now_playing_page.favorite.isChecked(), expected)
            self.assertEqual(main.fetch_all_tracks(self.folder)[0]["favorite"], expected)
        view.menu.disconnect()
        menus = []
        view.menu.connect(lambda item, pos: menus.append(item))
        QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=menu.center())
        self.assertEqual(menus, [entry])
        QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=target.center())
        self.assertIs(w.stack.currentWidget(), w.artist_detail)
        self.assertEqual(opened, [])
        self.assertEqual(state, (w.queue, w.current_path, w.queue_index, w._resume_position_pending, w.player))

    def test_library_artist_routes(self):
        w = self.window
        main.set_favorite(self.track["id"], True)
        with closing(main.db_connect()) as db:
            album = db.execute("SELECT album_id FROM tracks WHERE id=?", (self.track["id"],)).fetchone()[0]
            playlist = main.playlists.create_playlist(db, "Маршруты")
            main.playlists.add_track(db, playlist, self.track["media_id"], "test", "Исполнитель")
        genre = main.collection_queries.genres(main.db_connect, main.genre_display_name)[0].key
        routes = (
            (w.show_library, w.library.track_list),
            (w.show_favorites, w.favorites_page.track_list),
            (lambda: w.show_album(album), w.album_page.track_list),
            (lambda: w.show_genre_tracks(genre), w.genre_detail.track_list),
            (lambda: w.show_playlist_detail(playlist), w.playlists_page.items),
            (lambda: w.search_now("Трек"), w.search_page.items),
            (lambda: w.show_artist_tracks("Исполнитель"), w.artist_detail.track_list),
        )
        for navigate, view in routes:
            navigate()
            self.wait(lambda: any(e.track for e in view.entry_model.entries))
            row, entry = next((i, e) for i, e in enumerate(view.entry_model.entries) if e.track)
            view.doItemsLayout()
            rect = view.visualRect(view.entry_model.index(row)).adjusted(0, 1, -2, -2)
            artist, target = view.entry_delegate.artist_target(rect, entry)
            self.assertEqual(artist, "Исполнитель")
            QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=target.center())
            self.assertIs(w.stack.currentWidget(), w.artist_detail)
            self.assertEqual(w.current_path, str(self.path))
            self.assertIsNone(w.player)
        for label in (w.player_bar.artist, w.now_playing_page.artist):
            w.show_now_playing()
            label.click() if hasattr(label, "click") else label.clicked.emit()
            self.assertIs(w.stack.currentWidget(), w.artist_detail)
            self.assertIsNone(w.player)

    def test_queue_and_history_artist_links(self):
        w = self.window
        w.history_page.refresh()
        self.wait(lambda: w.history_page.items.count() > 1)
        combo = w.player_bar.queue
        combo.showPopup()
        for view, row in ((combo.popup_list, 1), (w.history_page.items, 1)):
            view.resize(550, 280)
            view.doItemsLayout()
            rect = view.visualRect(view.entry_model.index(row)).adjusted(0, 1, -2, -2)
            artist, target = view.entry_delegate.artist_target(rect, view.entry_model.entries[row])
            self.assertEqual(artist, "Исполнитель")
            QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=target.center())
            self.assertIs(w.stack.currentWidget(), w.artist_detail)
            self.assertEqual(w.queue_index, 0)
            self.assertIsNone(w.player)
            w.stack.setCurrentWidget(w.overview)

    def test_shortcut_spacing(self):
        for width, height in [(1200, 720), (1920, 1080), (2560, 1440)]:
            self.window.resize(width, height)
            QTest.qWait(60)
            buttons = self.window.overview.findChildren(QPushButton, "LunarShortcut")
            self.assertEqual([b.height() for b in buttons], [50] * 3)
            for a, b in zip(buttons, buttons[1:]):
                self.assertEqual(b.y() - a.y() - a.height(), 8)

    def test_reject_outside_missing_directory_and_sidecar(self):
        for path in (self.folder.parent / "other.wav", self.folder / "none.wav",
                     self.folder / ".." / "other.wav", self.folder, self.path.with_suffix(".lrc")):
            with self.assertRaises((ValueError, OSError)):
                recycle.inspect_file(self.folder, path)

    def test_cancel_and_shell_failure(self):
        with patch.object(QMessageBox, "exec", return_value=QMessageBox.StandardButton.Cancel), \
                patch.object(recycle, "_windows_recycle") as shell:
            self.window._delete_file(self.track)
            shell.assert_not_called()
        with patch.object(QMessageBox, "exec", return_value=QMessageBox.StandardButton.Yes), \
                patch.object(QMessageBox, "warning") as warn, \
                patch.object(recycle, "_windows_recycle", side_effect=PermissionError) as shell:
            self.window._delete_file(self.track)
            shell.assert_called_once()
            warn.assert_called_once()
        self.assertTrue(self.path.exists())
        self.assertEqual(len(main.fetch_all_tracks(self.folder)), 3)

    @unittest.skipUnless(os.name == "nt" and os.getenv("LOCALMUSIC_TEST_RECYCLE") == "1",
                         "Opt-in Windows Recycle Bin integration test")
    def test_real_vlc_pause_favorite_and_recycle(self):
        w = self.window
        w._start_current()
        self.wait(lambda: w.player and w.player.state() == main.PlaybackState.PLAYING)
        w.toggle_play_pause()
        self.wait(lambda: w.player.state() == main.PlaybackState.PAUSED)
        position = w.player.position_ms()
        entry = w.overview.recent.entry_model.entries[0]
        w.overview.recent.favorite.emit(entry)
        self.wait(lambda: w.current_track.get("favorite"))
        w.overview.artist.clicked.emit()
        self.assertEqual(w.player.position_ms(), position)
        self.assertEqual(w.player.state(), main.PlaybackState.PAUSED)
        w.toggle_play_pause()
        self.wait(lambda: w.player.state() == main.PlaybackState.PLAYING)
        with patch.object(QMessageBox, "exec", return_value=QMessageBox.StandardButton.Yes), \
                patch.object(QMessageBox, "warning") as warn:
            w._delete_file(self.track)
            warn.assert_not_called()
        self.wait(lambda: w.player.state() == main.PlaybackState.PLAYING)
        self.assertEqual(w.current_track, self.tracks[1])
        self.assertFalse(self.path.exists())

    @unittest.skipUnless(os.name == "nt" and os.getenv("LOCALMUSIC_TEST_RECYCLE") == "1",
                         "Opt-in Windows Recycle Bin integration test")
    def test_recycle_current_and_queued_tracks(self):
        w = self.window
        original = self.path.read_bytes()
        sidecar = self.path.with_suffix(".lrc")
        sidecar.write_text("test")
        with closing(main.db_connect()) as db:
            playlist = main.playlists.create_playlist(db, "Test")
            main.playlists.add_track(db, playlist, self.track["media_id"], "test", "artist")
        with patch.object(QMessageBox, "exec", return_value=QMessageBox.StandardButton.Yes), \
                patch.object(QMessageBox, "warning") as warning:
            w._delete_file(self.tracks[2])
            warning.assert_not_called()
            self.assertEqual(w.queue, self.tracks[:2])
            self.assertEqual(w.current_track, self.track)
            w._delete_file(self.track)
            warning.assert_not_called()
        self.assertEqual(w.current_track, self.tracks[1])
        self.assertEqual(w.queue_index, 0)
        self.assertFalse(self.path.exists())
        self.assertEqual(sidecar.read_text(), "test")
        self.assertEqual(len(main.fetch_all_tracks(self.folder)), 1)
        self.assertEqual(main.fetch_listening_view("История")[0]["listened_ms"], 2800)
        with closing(main.db_connect()) as db:
            self.assertEqual(len(main.playlists.playlist_tracks(db, playlist)), 1)
        self.path.write_bytes(original)
        main.ScanTask(self.folder).run()
        self.assertEqual(len(main.fetch_all_tracks(self.folder)), 2)
