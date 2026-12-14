"""Подключение SQLite и добавочные миграции."""

import sqlite3
from pathlib import Path

from .identity import legacy_media_id


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS albums (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    artist TEXT NOT NULL,
    album_name TEXT NOT NULL,
    year INTEGER DEFAULT NULL,
    cover_path TEXT DEFAULT NULL,
    UNIQUE(artist, album_name)
);

CREATE TABLE IF NOT EXISTS tracks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    album_id INTEGER,
    track_name TEXT NOT NULL,
    genre TEXT DEFAULT 'Разное',
    file_path TEXT NOT NULL UNIQUE,
    relative_path TEXT DEFAULT NULL,
    duration_ms INTEGER DEFAULT 0,
    file_size INTEGER DEFAULT 0,
    mtime REAL DEFAULT 0,
    favorite INTEGER DEFAULT 0,
    FOREIGN KEY(album_id) REFERENCES albums(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS listening_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    track_key TEXT NOT NULL,
    track_name TEXT NOT NULL,
    artist TEXT NOT NULL,
    album_artist TEXT DEFAULT NULL,
    album TEXT NOT NULL,
    file_path TEXT NOT NULL DEFAULT '',
    started_at REAL NOT NULL,
    ended_at REAL DEFAULT NULL,
    listened_ms INTEGER NOT NULL DEFAULT 0,
    completed INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_listening_started ON listening_sessions(started_at);
CREATE INDEX IF NOT EXISTS idx_listening_track ON listening_sessions(track_key);
CREATE INDEX IF NOT EXISTS idx_listening_artist ON listening_sessions(artist);
CREATE INDEX IF NOT EXISTS idx_listening_album ON listening_sessions(artist, album);

CREATE TABLE IF NOT EXISTS media_favorites (
    media_id TEXT PRIMARY KEY NOT NULL
);

CREATE TABLE IF NOT EXISTS playlists (
    id TEXT PRIMARY KEY NOT NULL,
    name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS playlist_tracks (
    playlist_id TEXT NOT NULL REFERENCES playlists(id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    media_id TEXT NOT NULL,
    title TEXT NOT NULL,
    artist TEXT NOT NULL,
    PRIMARY KEY (playlist_id, position),
    UNIQUE (playlist_id, media_id)
);

CREATE TABLE IF NOT EXISTS cover_lookup_cache (
    album_id INTEGER PRIMARY KEY,
    checked_at REAL NOT NULL,
    status TEXT NOT NULL DEFAULT 'miss',
    provider TEXT DEFAULT NULL,
    FOREIGN KEY(album_id) REFERENCES albums(id) ON DELETE CASCADE
);

"""


def db_connect(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(path, timeout=20)
    conn.execute("PRAGMA foreign_keys = ON")
    # Journal mode is persistent for the database and is set during schema
    # initialization. Reissuing PRAGMA journal_mode=WAL on every read connection
    # can contend with a concurrent scanner transaction.
    conn.execute("PRAGMA synchronous = NORMAL")
    conn.create_function("LEGACY_MEDIA_ID", 1, legacy_media_id)
    conn.create_function(
        "CASEFOLD",
        1,
        lambda value: value.casefold() if isinstance(value, str) else value,
    )
    return conn


def ensure_database_schema(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=20)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        current_journal = conn.execute("PRAGMA journal_mode").fetchone()
        if not current_journal or str(current_journal[0]).lower() != "wal":
            conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA synchronous = NORMAL")
        conn.executescript("BEGIN IMMEDIATE;\n" + SCHEMA_SQL)
        track_cols = {row[1] for row in conn.execute("PRAGMA table_info(tracks)")}
        album_cols = {row[1] for row in conn.execute("PRAGMA table_info(albums)")}
        session_cols = {row[1] for row in conn.execute("PRAGMA table_info(listening_sessions)")}

        additions_tracks = {
            "relative_path": "TEXT DEFAULT NULL",
            "duration_ms": "INTEGER DEFAULT 0",
            "file_size": "INTEGER DEFAULT 0",
            "mtime": "REAL DEFAULT 0",
            "favorite": "INTEGER DEFAULT 0",
            "track_artist": "TEXT DEFAULT NULL",
            "media_id": "TEXT DEFAULT NULL",
        }
        additions_albums = {"cover_path": "TEXT DEFAULT NULL"}
        additions_sessions = {
            "album_artist": "TEXT DEFAULT NULL",
            "public_id": "TEXT DEFAULT NULL",
        }

        for column, definition in additions_tracks.items():
            if column not in track_cols:
                conn.execute(f"ALTER TABLE tracks ADD COLUMN {column} {definition}")
        for column, definition in additions_albums.items():
            if column not in album_cols:
                conn.execute(f"ALTER TABLE albums ADD COLUMN {column} {definition}")
        for column, definition in additions_sessions.items():
            if column not in session_cols:
                conn.execute(f"ALTER TABLE listening_sessions ADD COLUMN {column} {definition}")

        # Indexes must be created only after ALTER TABLE has added newer columns.
        # The previous ordering failed on databases created by older player builds.
        conn.execute("CREATE INDEX IF NOT EXISTS idx_tracks_name ON tracks(track_name)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_tracks_genre ON tracks(genre)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_tracks_album ON tracks(album_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_tracks_duration ON tracks(duration_ms)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_tracks_relative_path ON tracks(relative_path)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_albums_artist ON albums(artist)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_albums_name ON albums(album_name)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_tracks_media ON tracks(media_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_sessions_path ON listening_sessions(file_path)")
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_sessions_public ON listening_sessions(public_id)")
        if "public_id" not in session_cols:
            conn.execute("UPDATE listening_sessions SET public_id = lower(hex(randomblob(16)))")
        conn.commit()
    finally:
        conn.close()


def migrate_relative_paths(path: Path, music_folder: Path) -> None:
    """Однократно переводит старые абсолютные пути в относительные."""
    if not music_folder or not music_folder.exists():
        return
    conn = db_connect(path)
    try:
        rows = conn.execute(
            "SELECT id, file_path FROM tracks WHERE relative_path IS NULL OR relative_path = ''"
        ).fetchall()
        changed = 0
        root = music_folder.resolve()
        for track_id, file_path in rows:
            if not file_path:
                continue
            try:
                rel = Path(str(file_path)).resolve().relative_to(root).as_posix()
            except (OSError, ValueError):
                continue
            conn.execute("UPDATE tracks SET relative_path=? WHERE id=?", (rel, track_id))
            changed += 1
            if changed % 500 == 0:
                conn.commit()
        conn.commit()
    finally:
        conn.close()


def clear_database(conn: sqlite3.Connection) -> None:
    conn.execute("DELETE FROM tracks")
    conn.execute("DELETE FROM albums")
    conn.commit()
