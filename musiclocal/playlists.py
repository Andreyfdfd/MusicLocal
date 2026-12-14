"""Пользовательские плейлисты и их упорядоченные элементы."""

from uuid import uuid4

from .library import tracks_by_media


def list_playlists(conn):
    return conn.execute(
        """SELECT p.id, p.name, COUNT(t.position)
           FROM playlists p LEFT JOIN playlist_tracks t ON t.playlist_id = p.id
           GROUP BY p.id ORDER BY CASEFOLD(p.name), p.id"""
    ).fetchall()


def create_playlist(conn, name):
    name = name.strip()
    if not name or len(name) > 160:
        raise ValueError("Введите название длиной от 1 до 160 символов.")
    playlist_id = uuid4().hex
    with conn:
        conn.execute("INSERT INTO playlists VALUES (?, ?)", (playlist_id, name))
    return playlist_id


def rename_playlist(conn, playlist_id, name):
    name = name.strip()
    if not name or len(name) > 160:
        raise ValueError("Введите название длиной от 1 до 160 символов.")
    with conn:
        conn.execute("UPDATE playlists SET name=? WHERE id=?", (name, playlist_id))


def delete_playlist(conn, playlist_id):
    with conn:
        conn.execute("DELETE FROM playlists WHERE id=?", (playlist_id,))


def add_track(conn, playlist_id, media_id, title, artist):
    with conn:
        conn.execute(
            """INSERT INTO playlist_tracks(playlist_id, position, media_id, title, artist)
               SELECT ?, COALESCE(MAX(position) + 1, 0), ?, ?, ?
               FROM playlist_tracks WHERE playlist_id=?
               ON CONFLICT(playlist_id, media_id) DO NOTHING""",
            (playlist_id, media_id, title, artist, playlist_id),
        )


def remove_track(conn, playlist_id, media_id):
    with conn:
        conn.execute(
            "DELETE FROM playlist_tracks WHERE playlist_id=? AND media_id=?",
            (playlist_id, media_id),
        )


def move_track(conn, playlist_id, media_id, direction):
    with conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT position FROM playlist_tracks WHERE playlist_id=? AND media_id=?",
            (playlist_id, media_id),
        ).fetchone()
        if row is None:
            return
        position = row[0]
        if direction < 0:
            operator, order = "<", "DESC"
        else:
            operator, order = ">", "ASC"
        neighbor = conn.execute(
            f"""SELECT position FROM playlist_tracks WHERE playlist_id=? AND position {operator} ?
                ORDER BY position {order} LIMIT 1""",
            (playlist_id, position),
        ).fetchone()
        if neighbor is None:
            return
        other = neighbor[0]
        for old, new in ((position, -1), (other, position), (-1, other)):
            conn.execute(
                "UPDATE playlist_tracks SET position=? WHERE playlist_id=? AND position=?",
                (new, playlist_id, old),
            )


def playlist_tracks(conn, playlist_id):
    rows = conn.execute(
        "SELECT media_id, title, artist FROM playlist_tracks WHERE playlist_id=? ORDER BY position",
        (playlist_id,),
    ).fetchall()
    tracks = tracks_by_media(conn, [row[0] for row in rows])
    return [
        (media_id, title, artist, tracks.get(media_id))
        for media_id, title, artist in rows
    ]
