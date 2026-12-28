"""Запросы к индексу медиатеки."""

from pathlib import Path
from typing import NotRequired, Optional

from .contracts import Album, Artist, Track

from .formatting import safe_text
from .identity import legacy_media_id, MEDIA_PREFIX


class IndexedTrack(Track):
    id: int
    file_path: str
    relative_path: str
    file_size: int
    mtime: float
    favorite: bool
    cover_path: str
    listened_ms: int


class IndexedAlbum(Album):
    id: int
    cover_path: str
    listened_ms: int
    track_count: NotRequired[int]
    sample_track_path: NotRequired[str]


def _track_from_row(row) -> IndexedTrack:
    (
        tid,
        title,
        genre,
        file_path,
        relative_path,
        duration,
        file_size,
        mtime,
        favorite,
        artist,
        track_artist,
        album,
        year,
        cover_path,
        listened_ms,
        media_id,
    ) = row
    return {
        "id": int(tid),
        "track_name": safe_text(title, Path(file_path).stem if file_path else "Неизвестный трек"),
        "genre": safe_text(genre, "Разное"),
        "file_path": file_path or "",
        "relative_path": relative_path or "",
        "duration_ms": int(duration or 0),
        "file_size": int(file_size or 0),
        "mtime": float(mtime or 0),
        "favorite": bool(favorite),
        "artist": safe_text(artist, "Неизвестный исполнитель"),
        "track_artist": safe_text(track_artist, safe_text(artist, "Неизвестный исполнитель")),
        "album": safe_text(album, "Без названия"),
        "year": year,
        "cover_path": cover_path or "",
        "listened_ms": int(listened_ms or 0),
        "media_id": media_id or "",
    }


def _base_track_sql(*, include_listened=True) -> str:
    listened = """COALESCE((
        SELECT SUM(ls.listened_ms) FROM listening_sessions ls
        WHERE ls.track_key IN (t.media_id, t.file_path)
    ), 0)""" if include_listened else "0"
    return f"""
        SELECT
            t.id,
            t.track_name,
            t.genre,
            t.file_path,
            t.relative_path,
            t.duration_ms,
            t.file_size,
            t.mtime,
            t.favorite,
            a.artist,
            COALESCE(t.track_artist, a.artist),
            a.album_name,
            a.year,
            a.cover_path,
            {listened} AS listened_ms,
            t.media_id
        FROM tracks t
        JOIN albums a ON a.id=t.album_id
    """


def startup_candidates(conn, relative_path, media_id):
    """Prefer the saved file using indexed lookups, then offer a default track."""
    base = _base_track_sql(include_listened=False)
    if relative_path:
        row = conn.execute(base + " WHERE t.relative_path=? LIMIT 1", (relative_path,)).fetchone()
        if row and (not media_id or row[-1] == media_id):
            yield _track_from_row(row)
    if media_id:
        row = conn.execute(base + " WHERE t.media_id=? ORDER BY t.id LIMIT 1", (media_id,)).fetchone()
        if row:
            yield _track_from_row(row)
    row = conn.execute(base + " ORDER BY t.track_name LIMIT 1").fetchone()
    if row:
        yield _track_from_row(row)


def fetch_mix_tracks(connect):
    conn = connect()
    try:
        rows = conn.execute(_base_track_sql(include_listened=False) + " ORDER BY t.track_name, t.id").fetchall()
    finally:
        conn.close()
    return [_track_from_row(row) for row in rows]


def fetch_all_tracks(
    connect,
    music_folder: Path,
    sort_mode: str = "Название",
    reverse: bool = False,
    genre: str = "Все жанры",
) -> list[IndexedTrack]:
    order_map = {
        "Название": "t.track_name COLLATE NOCASE, a.artist COLLATE NOCASE",
        "Исполнитель": "t.track_artist COLLATE NOCASE, t.track_name COLLATE NOCASE",
        "Альбом": "a.album_name COLLATE NOCASE, t.track_name COLLATE NOCASE",
        "Жанр": "t.genre COLLATE NOCASE, t.track_name COLLATE NOCASE",
        "Год": "a.year IS NULL, a.year, t.track_name COLLATE NOCASE",
        "Длительность": "t.duration_ms, t.track_name COLLATE NOCASE",
        "Размер файла": "t.file_size, t.track_name COLLATE NOCASE",
        "Изменение файла": "t.mtime, t.track_name COLLATE NOCASE",
        "Время прослушивания": "COALESCE((SELECT SUM(ls.listened_ms) FROM listening_sessions ls WHERE ls.track_key IN (t.media_id, t.file_path)), 0), t.track_name COLLATE NOCASE",
    }
    direction = "DESC" if reverse else "ASC"
    order = order_map.get(sort_mode, order_map["Название"])
    conn = connect()
    try:
        sql = _base_track_sql()
        args: list[object] = []
        if genre != "Все жанры":
            sql += " WHERE t.genre = ?"
            args.append(genre)
        if sort_mode == "Время прослушивания":
            primary_order = order.split(", t.track_name COLLATE NOCASE", 1)[0]
            sql += f" ORDER BY {primary_order} {direction}, t.track_name COLLATE NOCASE ASC"
        else:
            sql += f" ORDER BY {order} {direction}"
        rows = conn.execute(sql, args).fetchall()
    finally:
        conn.close()
    return [_track_from_row(row) for row in rows]


def search_tracks(
    connect,
    query: str,
    genre: str | tuple[str, ...] | None,
    sort_mode: str,
    reverse: bool,
    music_folder: Path,
    *,
    artist: str = "",
) -> list[IndexedTrack]:
    order_map = {
        "Название": "t.track_name COLLATE NOCASE",
        "Исполнитель": "t.track_artist COLLATE NOCASE, t.track_name COLLATE NOCASE",
        "Альбом": "a.album_name COLLATE NOCASE, t.track_name COLLATE NOCASE",
        "Жанр": "t.genre COLLATE NOCASE, t.track_name COLLATE NOCASE",
        "Год": "a.year IS NULL, a.year, t.track_name COLLATE NOCASE",
        "Длительность": "t.duration_ms, t.track_name COLLATE NOCASE",
        "Размер файла": "t.file_size, t.track_name COLLATE NOCASE",
        "Изменение файла": "t.mtime, t.track_name COLLATE NOCASE",
        "Время прослушивания": "COALESCE((SELECT SUM(ls.listened_ms) FROM listening_sessions ls WHERE ls.track_key IN (t.media_id, t.file_path)), 0), t.track_name COLLATE NOCASE",
    }
    direction = "DESC" if reverse else "ASC"
    order = order_map.get(sort_mode, order_map["Название"])
    keyword = query.strip().casefold()
    keyword = keyword.replace("!", "!!").replace("%", "!%").replace("_", "!_")
    pattern = f"%{keyword}%"
    sql = _base_track_sql()
    conditions: list[str] = []
    args: list[object] = []

    if query.strip():
        conditions.append(
            "(CASEFOLD(t.track_name) LIKE ? ESCAPE '!' "
            "OR CASEFOLD(t.track_artist) LIKE ? ESCAPE '!' "
            "OR CASEFOLD(a.artist) LIKE ? ESCAPE '!' "
            "OR CASEFOLD(a.album_name) LIKE ? ESCAPE '!' "
            "OR CASEFOLD(t.genre) LIKE ? ESCAPE '!' "
            "OR CASEFOLD(t.file_path) LIKE ? ESCAPE '!')"
        )
        args.extend([pattern] * 6)
    if artist:
        conditions.append("CASEFOLD(COALESCE(t.track_artist, a.artist)) = CASEFOLD(?)")
        args.append(artist)
    if genre and genre != "Все жанры":
        selected_genres = (genre,) if isinstance(genre, str) else tuple(genre)
        tag_column = "COALESCE(t.genre, '')" if "" in selected_genres else "t.genre"
        if len(selected_genres) == 1:
            conditions.append(f"{tag_column}=?")
            args.append(selected_genres[0])
        elif selected_genres:
            placeholders = ",".join("?" for _ in selected_genres)
            conditions.append(f"{tag_column} IN ({placeholders})")
            args.extend(selected_genres)

    conn = connect()
    try:
        if conditions:
            sql += " WHERE " + " AND ".join(conditions)
        if sort_mode == "Время прослушивания":
            primary_order = order.split(", t.track_name COLLATE NOCASE", 1)[0]
            sql += f" ORDER BY {primary_order} {direction}, t.track_name COLLATE NOCASE ASC"
        else:
            sql += f" ORDER BY {order} {direction}"
        rows = conn.execute(sql, args).fetchall()
    finally:
        conn.close()
    return [_track_from_row(row) for row in rows]


def fetch_artists(connect) -> list[Artist]:
    conn = connect()
    try:
        rows = conn.execute(
            """SELECT MIN(COALESCE(t.track_artist, a.artist)), COUNT(*)
               FROM tracks t JOIN albums a ON a.id=t.album_id
               GROUP BY CASEFOLD(COALESCE(t.track_artist, a.artist))
               ORDER BY CASEFOLD(MIN(COALESCE(t.track_artist, a.artist)))"""
        ).fetchall()
    finally:
        conn.close()
    return [{"name": name, "track_count": count} for name, count in rows]


def fetch_genres(connect) -> list[str]:
    conn = connect()
    try:
        rows = conn.execute(
            "SELECT DISTINCT genre FROM tracks "
            "WHERE genre IS NOT NULL AND TRIM(genre)<>'' "
            "ORDER BY genre COLLATE NOCASE"
        ).fetchall()
    finally:
        conn.close()
    return [safe_text(row[0], "Разное") for row in rows]


def fetch_albums(connect, sort_mode: str = "Количество треков", reverse: bool = True, *,
                 include_listened=True) -> list[IndexedAlbum]:
    order_map = {
        "Исполнитель": "a.artist COLLATE NOCASE, a.album_name COLLATE NOCASE",
        "Название": "a.album_name COLLATE NOCASE, a.artist COLLATE NOCASE",
        "Год": "a.year IS NULL, a.year, a.album_name COLLATE NOCASE",
        "Количество треков": "COUNT(t.id), a.album_name COLLATE NOCASE",
    }
    direction = "DESC" if reverse else "ASC"
    order = order_map.get(sort_mode, order_map["Исполнитель"])
    listened = """(
        SELECT COALESCE(SUM(ls.listened_ms), 0) FROM listening_sessions ls
        WHERE COALESCE(NULLIF(ls.album_artist, ''), ls.artist)=a.artist AND ls.album=a.album_name
    )""" if include_listened else "0"
    conn = connect()
    try:
        rows = conn.execute(
            f"""
            SELECT
                a.id,
                a.artist,
                a.album_name,
                a.year,
                a.cover_path,
                COUNT(t.id) AS track_count,
                {listened} AS listened_ms,
                (
                    SELECT t2.file_path FROM tracks t2
                    WHERE t2.album_id=a.id ORDER BY t2.id LIMIT 1
                ) AS sample_track_path
            FROM albums a
            LEFT JOIN tracks t ON t.album_id=a.id
            GROUP BY a.id
            ORDER BY {order} {direction}
            """
        ).fetchall()
    finally:
        conn.close()
    if sort_mode == "Количество треков":
        # Python-side tie-break makes the desired default deterministic across
        # SQLite versions and avoids alias-resolution differences in ORDER BY.
        rows.sort(
            key=lambda row: (
                -int(row[5] or 0) if reverse else int(row[5] or 0),
                safe_text(row[2], "Без названия").casefold(),
            )
        )
    return [
        {
            "id": int(row[0]),
            "artist": safe_text(row[1], "Неизвестный исполнитель"),
            "album": safe_text(row[2], "Без названия"),
            "year": row[3],
            "cover_path": row[4] or "",
            "track_count": int(row[5] or 0),
            "listened_ms": int(row[6] or 0),
            "sample_track_path": row[7] or "",
        }
        for row in rows
    ]


def fetch_album_info(connect, album_id: int) -> Optional[IndexedAlbum]:
    conn = connect()
    try:
        row = conn.execute(
            """SELECT id, artist, album_name, year, cover_path,
                      (SELECT COALESCE(SUM(ls.listened_ms), 0)
                       FROM listening_sessions ls
                       WHERE COALESCE(NULLIF(ls.album_artist, ''), ls.artist)=albums.artist AND ls.album=albums.album_name)
               FROM albums WHERE id=?""",
            (album_id,),
        ).fetchone()
    finally:
        conn.close()
    if not row:
        return None
    return {
        "id": int(row[0]),
        "artist": safe_text(row[1], "Неизвестный исполнитель"),
        "album": safe_text(row[2], "Без названия"),
        "year": row[3],
        "cover_path": row[4] or "",
        "listened_ms": int(row[5] or 0),
    }


def fetch_album_tracks(connect, album_id: int) -> list[IndexedTrack]:
    conn = connect()
    try:
        rows = conn.execute(
            _base_track_sql() + " WHERE a.id=? ORDER BY t.id ASC",
            (album_id,),
        ).fetchall()
    finally:
        conn.close()
    return [_track_from_row(row) for row in rows]


def fetch_favorite_tracks(connect, music_folder: Path) -> list[IndexedTrack]:
    conn = connect()
    try:
        rows = conn.execute(
            _base_track_sql() + " WHERE t.favorite=1 ORDER BY t.track_name COLLATE NOCASE, "
            "COALESCE(t.track_artist, a.artist) COLLATE NOCASE"
        ).fetchall()
    finally:
        conn.close()
    return [_track_from_row(row) for row in rows]


def archive_favorites(conn) -> None:
    conn.execute(
        """INSERT OR IGNORE INTO media_favorites(media_id)
           SELECT COALESCE(media_id, LEGACY_MEDIA_ID(file_path))
           FROM tracks WHERE favorite = 1"""
    )


def restore_favorites(conn) -> None:
    # Promote legacy references when their file can be identified.
    conn.execute(
        """INSERT OR IGNORE INTO media_favorites(media_id)
           SELECT media_id FROM tracks WHERE media_id IS NOT NULL
           AND LEGACY_MEDIA_ID(file_path) IN (SELECT media_id FROM media_favorites)"""
    )
    conn.execute(
        """DELETE FROM media_favorites WHERE media_id IN (
               SELECT LEGACY_MEDIA_ID(file_path) FROM tracks WHERE media_id IS NOT NULL
           ) AND media_id LIKE 'legacy-path-v1:%'"""
    )
    conn.execute(
        """UPDATE tracks SET favorite=1 WHERE favorite IS NOT 1 AND
           COALESCE(media_id, LEGACY_MEDIA_ID(file_path)) IN (SELECT media_id FROM media_favorites)"""
    )


def link_listening_history(conn) -> None:
    conn.execute(
        """UPDATE listening_sessions AS s SET track_key = (
               SELECT t.media_id FROM tracks t WHERE t.file_path = s.file_path
           ) WHERE s.track_key = s.file_path AND EXISTS (
               SELECT 1 FROM tracks t WHERE t.file_path = s.file_path AND t.media_id IS NOT NULL
           )"""
    )


def set_favorite(connect, track_id: int, value: bool) -> set[int]:
    conn = connect()
    try:
        with conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT media_id, file_path FROM tracks WHERE id=?", (track_id,)).fetchone()
            if row is None:
                return set()
            media_id = row[0] or legacy_media_id(row[1])
            if value:
                conn.execute("INSERT OR IGNORE INTO media_favorites VALUES (?)", (media_id,))
            else:
                conn.execute("DELETE FROM media_favorites WHERE media_id IN (?, ?)",
                             (media_id, legacy_media_id(row[1])))
            if row[0]:
                updated = conn.execute(
                    "UPDATE tracks SET favorite=? WHERE media_id=? RETURNING id", (int(value), media_id)
                )
                return {item[0] for item in updated}
            conn.execute("UPDATE tracks SET favorite=? WHERE id=?", (int(value), track_id))
            return {track_id}
    finally:
        conn.close()


def tracks_by_media(conn, media_ids: list[str]) -> dict[str, IndexedTrack]:
    """Resolve references in batches. The first indexed copy is used for duplicates."""
    tracks = {}
    for offset in range(0, len(media_ids), 500):
        batch = media_ids[offset:offset + 500]
        placeholders = ",".join("?" for _ in batch)
        rows = conn.execute(
            _base_track_sql() + f" WHERE t.media_id IN ({placeholders}) ORDER BY t.id", batch
        )
        for row in rows:
            track = _track_from_row(row)
            tracks.setdefault(track["media_id"], track)
    return tracks


def recent_tracks(connect, rows):
    """Resolve the bounded home history in one query, preserving listening order."""
    keys = [row["file_path"] for row in rows]
    if not keys:
        return []
    conn = connect()
    try:
        marks = ",".join("?" for _ in keys)
        records = conn.execute(_base_track_sql(include_listened=False) +
            f" WHERE t.media_id IN ({marks}) OR t.file_path COLLATE NOCASE IN ({marks}) ORDER BY t.id",
            keys + keys)
        lookup = {}
        for record in records:
            track = _track_from_row(record)
            for key in (track["media_id"], track["file_path"]):
                if key:
                    lookup.setdefault(key.casefold(), track)
        return [(key, lookup[key.casefold()]) for key in keys if key.casefold() in lookup]
    finally:
        conn.close()


def find_history_track(connect, key: str) -> Optional[IndexedTrack]:
    conn = connect()
    try:
        if key.startswith(MEDIA_PREFIX):
            return tracks_by_media(conn, [key]).get(key)
        row = conn.execute(_base_track_sql() + " WHERE t.file_path = ?", (key,)).fetchone()
        return _track_from_row(row) if row else None
    finally:
        conn.close()
