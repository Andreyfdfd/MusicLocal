import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from musiclocal.database import db_connect, ensure_database_schema
from musiclocal.identity import MEDIA_PREFIX
from musiclocal.playlists import add_track, create_playlist, move_track, playlist_tracks
from musiclocal.transfer import export_profile, import_profile


class ProfileTransferTests(unittest.TestCase):
    def test_roundtrip_merges_and_preserves_order_without_local_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, target = root / "source.db", root / "target.db"
            profile = root / "profile.json"
            ensure_database_schema(source)
            ensure_database_schema(target)
            first, second = MEDIA_PREFIX + "a" * 64, MEDIA_PREFIX + "b" * 64
            with closing(db_connect(source)) as conn:
                playlist_id = create_playlist(conn, "Вечер")
                add_track(conn, playlist_id, first, "A", "Артист")
                add_track(conn, playlist_id, second, "B", "Артист")
                move_track(conn, playlist_id, second, -1)
                conn.execute("INSERT INTO media_favorites VALUES (?)", (first,))
                conn.execute(
                    """INSERT INTO listening_sessions
                       (public_id, track_key, track_name, artist, album, file_path, started_at, listened_ms)
                       VALUES (?, ?, 'A', 'Артист', 'Альбом', 'C:/Personal/a.mp3', 1760000000, 123)""",
                    ("1" * 32, first),
                )
                conn.commit()
                self.assertEqual(export_profile(conn, profile), {"favorites": 1, "playlists": 1, "history": 1})
            self.assertNotIn("C:/Personal", profile.read_text(encoding="utf-8"))

            with closing(db_connect(target)) as conn:
                self.assertEqual(import_profile(conn, profile), {"favorites": 1, "playlists": 1, "history": 1})
                self.assertEqual(import_profile(conn, profile), {"favorites": 0, "playlists": 0, "history": 0})
                self.assertEqual(
                    playlist_tracks(conn, playlist_id),
                    [(second, "B", "Артист", None), (first, "A", "Артист", None)],
                )
                self.assertEqual(conn.execute("SELECT listened_ms FROM listening_sessions").fetchall(), [(123,)])

                profile.write_text('{"format":"music-local-profile","version":2}', encoding="utf-8")
                with self.assertRaises(ValueError):
                    import_profile(conn, profile)
                self.assertEqual(conn.execute("SELECT COUNT(*) FROM playlists").fetchone()[0], 1)
