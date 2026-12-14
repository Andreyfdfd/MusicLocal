"""Обмен пользовательскими данными между установками Music Local."""

import json
import math
import re
from collections import defaultdict
from pathlib import Path
from tempfile import NamedTemporaryFile

from .identity import LEGACY_PREFIX, MEDIA_PREFIX, legacy_media_id
from .library import restore_favorites

PROFILE_FORMAT = "music-local-profile"
PROFILE_VERSION = 1
HEX32 = re.compile(r"[0-9a-f]{32}")
HEX64 = re.compile(r"[0-9a-f]{64}")


def write_json(path: Path, data: dict) -> None:
    temporary = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as output:
            temporary = Path(output.name)
            json.dump(data, output, ensure_ascii=False, allow_nan=False)
            output.write("\n")
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def export_profile(conn, destination: Path) -> dict:
    conn.execute("BEGIN")
    try:
        favorites = [row[0] for row in conn.execute(
            """SELECT media_id FROM media_favorites
               UNION SELECT COALESCE(media_id, LEGACY_MEDIA_ID(file_path))
               FROM tracks WHERE favorite = 1 ORDER BY 1"""
        )]
        tracks = defaultdict(list)
        for playlist_id, media_id, title, artist in conn.execute(
            "SELECT playlist_id, media_id, title, artist FROM playlist_tracks ORDER BY position"
        ):
            tracks[playlist_id].append(
                {"media_id": media_id, "title": title, "artist": artist}
            )
        playlists = [
            {"id": playlist_id, "name": name, "tracks": tracks[playlist_id]}
            for playlist_id, name in conn.execute("SELECT id, name FROM playlists ORDER BY id")
        ]
        history = []
        for row in conn.execute(
            """SELECT public_id, track_key, track_name, artist, album_artist,
                      album, started_at, ended_at, listened_ms, completed
               FROM listening_sessions WHERE public_id IS NOT NULL
               ORDER BY started_at, id"""
        ):
            public_id, key, title, artist, album_artist, album, start, end, ms, completed = row
            media_id = key if _valid_media_id(key) else legacy_media_id(key)
            history.append({
                "id": public_id, "media_id": media_id, "title": title, "artist": artist,
                "album_artist": album_artist or artist, "album": album, "started_at": start,
                "ended_at": end, "listened_ms": ms, "completed": bool(completed),
            })
    finally:
        conn.rollback()

    write_json(destination, {
        "format": PROFILE_FORMAT, "version": PROFILE_VERSION,
        "favorites": favorites, "playlists": playlists, "history": history,
    })
    return {"favorites": len(favorites), "playlists": len(playlists), "history": len(history)}


def _valid_media_id(value):
    return isinstance(value, str) and any(
        value.startswith(prefix) and HEX64.fullmatch(value[len(prefix):])
        for prefix in (MEDIA_PREFIX, LEGACY_PREFIX)
    )


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _public_id(value):
    return isinstance(value, str) and HEX32.fullmatch(value) is not None


def _timestamp(value):
    return type(value) in (float, int) and 0 <= value < 253370764800 and math.isfinite(value)


def _records(value, valid_record):
    return isinstance(value, list) and all(
        isinstance(record, dict) and valid_record(record) for record in value
    )


def _valid_track(record):
    return _valid_media_id(record.get("media_id")) and all(
        _text(record.get(field)) for field in ("title", "artist")
    )


def _valid_playlist(record):
    name = record.get("name")
    return (
        _public_id(record.get("id")) and _text(name) and len(name) <= 160
        and _records(record.get("tracks"), _valid_track)
    )


def _valid_session(record):
    start, end = record.get("started_at"), record.get("ended_at")
    ms = record.get("listened_ms")
    return (
        _valid_track(record) and _public_id(record.get("id"))
        and all(_text(record.get(field)) for field in ("album", "album_artist"))
        and _timestamp(start) and (end is None or _timestamp(end))
        and type(ms) is int and 0 <= ms < 2**63
        and type(record.get("completed")) is bool
    )


def import_profile(conn, source: Path) -> dict:
    data = json.loads(source.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or data.get("format") != PROFILE_FORMAT:
        raise ValueError("Выбранный файл не является профилем Music Local.")
    if type(data.get("version")) is not int or data["version"] != PROFILE_VERSION:
        raise ValueError("Версия профиля Music Local не поддерживается.")
    favorites, playlists, history = (data.get(key) for key in ("favorites", "playlists", "history"))
    if not (
        isinstance(favorites, list) and all(_valid_media_id(item) for item in favorites)
        and _records(playlists, _valid_playlist)
        and _records(history, _valid_session)
    ):
        raise ValueError("Некоторые записи профиля имеют неверный формат.")

    with conn:
        conn.execute("BEGIN IMMEDIATE")
        before = conn.total_changes
        conn.executemany("INSERT OR IGNORE INTO media_favorites VALUES (?)", ((item,) for item in favorites))
        favorite_count = conn.total_changes - before
        restore_favorites(conn)

        playlist_count = 0
        for playlist in playlists:
            playlist_id = playlist["id"]
            added = conn.execute(
                "INSERT OR IGNORE INTO playlists VALUES (?, ?)", (playlist_id, playlist["name"])
            )
            playlist_count += added.rowcount
            next_position = conn.execute(
                "SELECT COALESCE(MAX(position) + 1, 0) FROM playlist_tracks WHERE playlist_id=?",
                (playlist_id,),
            ).fetchone()[0]
            conn.executemany(
                """INSERT INTO playlist_tracks VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT(playlist_id, media_id) DO NOTHING""",
                (
                    (playlist_id, next_position + position, track["media_id"], track["title"], track["artist"])
                    for position, track in enumerate(playlist["tracks"])
                ),
            )

        before = conn.total_changes
        conn.executemany(
            """INSERT INTO listening_sessions
               (public_id, track_key, track_name, artist, album_artist, album,
                started_at, ended_at, listened_ms, completed)
               VALUES (:id, :media_id, :title, :artist, :album_artist, :album,
                       :started_at, :ended_at, :listened_ms, :completed)
               ON CONFLICT(public_id) DO UPDATE SET
                   listened_ms=MAX(listening_sessions.listened_ms, excluded.listened_ms),
                   ended_at=COALESCE(listening_sessions.ended_at, excluded.ended_at),
                   completed=MAX(listening_sessions.completed, excluded.completed)
               WHERE excluded.listened_ms > listening_sessions.listened_ms
                  OR (listening_sessions.ended_at IS NULL AND excluded.ended_at IS NOT NULL)
                  OR excluded.completed > listening_sessions.completed""",
            history,
        )
        return {"favorites": favorite_count, "playlists": playlist_count, "history": conn.total_changes - before}
