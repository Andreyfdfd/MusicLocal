
import sqlite3
import unittest
from datetime import datetime

from musiclocal.recap_statistics import (
    fetch_extended_recap
)


class RecapStatisticsTests(unittest.TestCase):

    def setUp(self):
        self.db = sqlite3.connect(":memory:")

        self.db.executescript("""
            CREATE TABLE albums (
                id INTEGER PRIMARY KEY,
                cover_path TEXT
            );

            CREATE TABLE tracks (
                id INTEGER PRIMARY KEY,
                media_id TEXT,
                file_path TEXT,
                genre TEXT,
                album_id INTEGER
            );

            CREATE TABLE listening_sessions (
                id INTEGER PRIMARY KEY,
                track_key TEXT,
                track_name TEXT,
                artist TEXT,
                album_artist TEXT,
                album TEXT,
                file_path TEXT,
                started_at REAL,
                listened_ms INTEGER,
                completed INTEGER
            );

            INSERT INTO albums VALUES (1, 'cover.jpg');

            INSERT INTO tracks VALUES
                (1, 'track-a', 'a.mp3', 'punk', 1),
                (2, 'track-a', 'copy.mp3', 'punk', 1),
                (3, 'track-b', 'b.mp3', 'rock', 1);
        """)

    def tearDown(self):
        self.db.close()

    def add(
        self, key, artist, ms,
        year=2026, month=1, hour=12
    ):
        stamp = datetime(
            year, month, 5, hour
        ).timestamp()

        self.db.execute(
            """
            INSERT INTO listening_sessions (
                track_key, track_name,
                artist, album_artist,
                album, file_path,
                started_at, listened_ms,
                completed
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)
            """,
            (
                key, key, artist, artist,
                "Album", "a.mp3" if key == "track-a"
                else "b.mp3",
                stamp, ms
            )
        )

    def recap(self):
        return fetch_extended_recap(
            self.db,
            2026,
            classifier=lambda genre: genre or "other"
        )

    def test_empty(self):
        result = self.recap()
        self.assertFalse(result["has_data"])
        self.assertEqual(result["listened_ms"], 0)

    def test_duplicate_files_do_not_inflate_time(self):
        self.add("track-a", "Егор Летов", 2000000)
        result = self.recap()
        self.assertEqual(
            result["listened_ms"], 2000000
        )
        self.assertEqual(result["sessions"], 1)

    def test_zero_duration_excluded(self):
        self.add("track-a", "Егор Летов", 0)
        self.assertFalse(self.recap()["has_data"])

    def test_year_boundaries(self):
        self.add("track-a", "Artist", 1000, 2025)
        self.add("track-a", "Artist", 2000, 2026)
        self.add("track-a", "Artist", 3000, 2027)

        self.assertEqual(
            self.recap()["listened_ms"], 2000
        )

    def test_month_distribution(self):
        self.add("track-a", "Artist", 1000, month=1)
        self.add("track-b", "Artist", 3000, month=7)

        result = self.recap()

        self.assertEqual(
            result["activity"]["top_month"]["index"],
            7
        )

        self.assertEqual(
            sum(
                row["listened_ms"]
                for row in result["activity"]["months"]
            ),
            4000
        )

    def test_day_period(self):
        self.add("track-a", "Artist", 2000, hour=2)

        self.assertEqual(
            self.recap()["activity"][
                "top_day_period"
            ]["label"],
            "Ночь"
        )

    def test_discoveries(self):
        self.add("track-a", "Old Artist", 1000, 2025)
        self.add("track-a", "Old Artist", 2000)
        self.add("track-b", "New Artist", 3000)

        result = self.recap()["discoveries"]

        self.assertEqual(result["tracks"], 1)
        self.assertEqual(result["artists"], 1)
        self.assertTrue(result["has_previous_history"])

    def test_special_portrait(self):
        self.add("track-a", "Егор Летов", 1200000)
        self.add(
            "track-b", "Гражданская Оборона", 1200000
        )

        self.assertEqual(
            self.recap()["portrait"]["id"], "letov"
        )

    def test_genre_total(self):
        self.add("track-a", "Artist", 1000)
        self.add("track-b", "Artist", 3000)

        result = self.recap()

        self.assertEqual(
            sum(
                row["listened_ms"]
                for row in result["genres"]
            ),
            result["listened_ms"]
        )

    def test_album_ranking(self):
        self.add("track-a", "Artist A", 1000)
        self.add("track-b", "Artist B", 3000)

        self.assertEqual(
            self.recap()["top_albums"][0]["artist"],
            "Artist B"
        )

    def test_json_serializable(self):
        import json

        self.add("track-a", "Artist", 1000)
        json.dumps(self.recap(), ensure_ascii=False)


if __name__ == "__main__":
    unittest.main(verbosity=2)
