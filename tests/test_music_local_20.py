import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from PyQt6.QtWidgets import QApplication

import main


class MusicLocalWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_closing_saves_the_first_queue_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.multiple(
                main, DB_PATH=root / "library.db", SETTINGS_PATH=root / "settings.json",
                QUEUE_PATH=root / "queue.json", ICON_PATH=root / "icon.ico", COVER_CACHE_DIR=root,
            ), patch.object(main.MainWindow, "_post_start"):
                window = main.MainWindow()
                window.music_folder = root
                window.queue = [
                    {"relative_path": "second.wav", "media_id": "b"},
                    {"relative_path": "first.wav", "media_id": "a"},
                ]
                window.close()
                self.assertEqual(main.playback_queue.restore_queue(main.QUEUE_PATH, root, window.queue), window.queue)

    def test_opens_library_views_and_restores_playlist_paused(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            music = root / "music"
            music.mkdir()
            for name in ("alpha", "beta"):
                (music / f"{name}.wav").write_bytes(name.encode())
            with patch.multiple(
                main, DB_PATH=root / "library.db", SETTINGS_PATH=root / "settings.json",
                QUEUE_PATH=root / "queue.json", ICON_PATH=root / "icon.ico", COVER_CACHE_DIR=root,
            ), patch.object(main.MainWindow, "_post_start"):
                main.save_settings({"music_folder": str(music), "last_position_ms": 1500, "last_track_rel": "alpha.wav"})
                main.ScanTask(music).run()
                tracks = main.fetch_all_tracks(music)
                self.assertEqual(len(tracks), 2)
                session = main.start_listening_session(tracks[0])
                main.update_listening_session(session, 1500, finished=True)
                with closing(main.db_connect()) as conn:
                    playlist = main.playlists.create_playlist(conn, "Проверка")
                    for track in reversed(tracks):
                        main.playlists.add_track(
                            conn, playlist, track["media_id"], track["track_name"], track["track_artist"]
                        )
                main.playback_queue.save_queue(main.QUEUE_PATH, music, list(reversed(tracks)))
                window = main.MainWindow()
                try:
                    self.assertIs(window.stack.currentWidget(), window.overview)
                    self.assertEqual(window.overview.recent.count(), 1)
                    window.sidebar.btn_tracks.click()
                    self.assertEqual(len(window.library.results), 2)
                    window.sidebar.btn_artists.click()
                    self.assertEqual(window.artists_page.items.count(), 1)
                    window.sidebar.btn_genres.click()
                    self.assertEqual(window.genres_page.items.count(), 1)
                    window.sidebar.btn_playlists.click()
                    self.assertEqual(window.playlists_page.items.count(), 2)
                    self.assertTrue(window._select_first_track())
                    self.assertEqual(window.queue_index, 1)
                    self.assertEqual(window._resume_position_pending, 1500)
                    self.assertIsNone(window.player)
                finally:
                    window.close()
                    self.app.processEvents()
                    main.QThreadPool.globalInstance().waitForDone(3000)
                    self.app.processEvents()
