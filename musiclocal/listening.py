"""Запись сессий и запросы статистики."""

import queue
import sqlite3
import threading
import time
from uuid import uuid4
from typing import Optional

from PyQt6.QtCore import QObject, pyqtSignal

from .formatting import safe_text


def start_listening_session(connect, track: dict) -> Optional[int]:
    """Persist a playback session immediately, so history survives a crash."""
    file_path = str(track.get("file_path") or "")
    if not file_path:
        return None
    started_at = time.time()
    conn = connect()
    try:
        cursor = conn.execute(
            """INSERT INTO listening_sessions
               (track_key, track_name, artist, album_artist, album, file_path, started_at, listened_ms, completed, public_id)
               VALUES (?, ?, ?, ?, ?, ?, ?, 0, 0, ?)""",
            (
                track.get("media_id") or file_path,
                safe_text(track.get("track_name"), "Неизвестный трек"),
                safe_text(track.get("track_artist") or track.get("artist"), "Неизвестный исполнитель"),
                safe_text(track.get("artist"), "Неизвестный исполнитель"),
                safe_text(track.get("album"), "Без названия"),
                file_path,
                started_at,
                uuid4().hex,
            ),
        )
        conn.commit()
        return int(cursor.lastrowid)
    finally:
        conn.close()


def update_listening_session(
    connect,
    session_id: Optional[int],
    listened_ms: int,
    *,
    finished: bool = False,
    completed: bool = False,
) -> None:
    if not session_id:
        return
    conn = connect()
    try:
        if finished:
            conn.execute(
                """UPDATE listening_sessions
                   SET listened_ms=?, ended_at=?, completed=?
                   WHERE id=?""",
                (max(0, int(listened_ms)), time.time(), int(bool(completed)), session_id),
            )
        else:
            conn.execute(
                "UPDATE listening_sessions SET listened_ms=? WHERE id=?",
                (max(0, int(listened_ms)), session_id),
            )
        conn.commit()
    finally:
        conn.close()


def fetch_listening_summary(connect) -> dict:
    conn = connect()
    try:
        row = conn.execute(
            """SELECT COALESCE(SUM(listened_ms), 0),
                      COUNT(*),
                      COUNT(DISTINCT track_key),
                      MAX(started_at)
               FROM listening_sessions"""
        ).fetchone()
    finally:
        conn.close()
    row = row or (0, 0, 0, None)
    return {
        "listened_ms": int(row[0] or 0),
        "sessions": int(row[1] or 0),
        "tracks": int(row[2] or 0),
        "last_played": row[3],
    }


def fetch_listening_view(connect, mode: str, limit: int = 500) -> list[dict]:
    conn = connect()
    try:
        if mode == "История":
            # One row per track, not per listening session.
            rows = conn.execute(
                """WITH normalized AS (
                       SELECT s.*,
                              COALESCE(NULLIF((SELECT t.media_id FROM tracks t
                                  WHERE t.file_path = s.file_path COLLATE NOCASE
                                  AND t.media_id IS NOT NULL AND t.media_id <> ''
                                  AND (s.track_key = s.file_path COLLATE NOCASE
                                       OR s.track_key IS NULL OR s.track_key = '')
                                  LIMIT 1), ''),
                                  CASE WHEN s.track_key = s.file_path COLLATE NOCASE
                                       THEN lower(replace(s.file_path, char(92), '/'))
                                       ELSE NULLIF(s.track_key, '') END,
                                  NULLIF(lower(replace(s.file_path, char(92), '/')), ''),
                                  'session:' || s.id) AS canonical_key
                       FROM listening_sessions s
                   )
                   SELECT MAX(track_name), MAX(artist), MAX(album), canonical_key,
                          COUNT(*) AS sessions, SUM(listened_ms) AS total_ms,
                          MAX(started_at), MAX(completed)
                   FROM normalized
                   GROUP BY canonical_key
                   ORDER BY MAX(started_at) DESC, SUM(listened_ms) DESC LIMIT ?""",
                (int(limit),),
            ).fetchall()
            return [
                {"title": safe_text(r[0], "Неизвестный трек"),
                 "artist": safe_text(r[1], "Неизвестный исполнитель"),
                 "album": safe_text(r[2], "Без названия"),
                 "file_path": str(r[3] or ""),
                 "sessions": int(r[4] or 0), "listened_ms": int(r[5] or 0),
                 "last_played": r[6], "completed": bool(r[7])}
                for r in rows
            ]

        if mode == "Исполнители":
            # Recency determines artist order; lifetime totals remain visible.
            rows = conn.execute(
                """SELECT MAX(artist), COUNT(DISTINCT track_key),
                          SUM(listened_ms), MAX(started_at), COUNT(*)
                   FROM listening_sessions
                   GROUP BY artist COLLATE NOCASE
                   ORDER BY MAX(started_at) DESC, SUM(listened_ms) DESC,
                            MAX(artist) COLLATE NOCASE LIMIT ?""",
                (int(limit),),
            ).fetchall()
            return [
                {"title": safe_text(r[0], "Неизвестный исполнитель"),
                 "artist": "",
                 "album": f"{int(r[1] or 0)} треков · {int(r[4] or 0)} сессий",
                 "track_count": int(r[1] or 0), "sessions": int(r[4] or 0),
                 "listened_ms": int(r[2] or 0), "last_played": r[3],
                 "file_path": ""}
                for r in rows
            ]

        if mode == "Альбомы":
            rows = conn.execute(
                """SELECT album, COALESCE(album_artist, artist), COUNT(DISTINCT track_key),
                          SUM(listened_ms), MAX(started_at)
                   FROM listening_sessions
                   GROUP BY COALESCE(album_artist, artist) COLLATE NOCASE, album COLLATE NOCASE
                   ORDER BY SUM(listened_ms) DESC, album COLLATE NOCASE LIMIT ?""",
                (int(limit),),
            ).fetchall()
            return [
                {"title": safe_text(r[0], "Без названия"),
                 "artist": safe_text(r[1], "Неизвестный исполнитель"),
                 "album": f"{int(r[2] or 0)} треков",
                 "track_count": int(r[2] or 0),
                 "listened_ms": int(r[3] or 0), "last_played": r[4]}
                for r in rows
            ]

        rows = conn.execute(
            """SELECT MAX(track_name), MAX(artist), MAX(album), track_key,
                      COUNT(*) AS sessions, SUM(listened_ms) AS total_ms,
                      MAX(started_at)
               FROM listening_sessions
               GROUP BY track_key
               ORDER BY SUM(listened_ms) DESC, MAX(started_at) DESC LIMIT ?""",
            (int(limit),),
        ).fetchall()
        return [
            {"title": safe_text(r[0], "Неизвестный трек"),
             "artist": safe_text(r[1], "Неизвестный исполнитель"),
             "album": safe_text(r[2], "Без названия"),
             "file_path": str(r[3] or ""),
             "sessions": int(r[4] or 0), "listened_ms": int(r[5] or 0),
             "last_played": r[6]}
            for r in rows
        ]
    finally:
        conn.close()


def fetch_artist_track_history(connect, artist: str, limit: int = 500) -> list[dict]:
    """Return unique tracks for an artist, ranked by cumulative listening time."""
    conn = connect()
    try:
        rows = conn.execute(
            """SELECT MAX(track_name), MAX(artist), MAX(album), track_key,
                      COUNT(*) AS sessions, SUM(listened_ms) AS total_ms,
                      MAX(started_at)
               FROM listening_sessions
               WHERE artist = ? COLLATE NOCASE
               GROUP BY track_key
               ORDER BY COUNT(*) DESC, SUM(listened_ms) DESC, MAX(started_at) DESC,
                        MAX(track_name) COLLATE NOCASE LIMIT ?""",
            (str(artist), int(limit)),
        ).fetchall()
    finally:
        conn.close()
    return [
        {"title": safe_text(r[0], "Неизвестный трек"),
         "artist": safe_text(r[1], "Неизвестный исполнитель"),
         "album": safe_text(r[2], "Без названия"),
         "file_path": str(r[3] or ""),
         "sessions": int(r[4] or 0), "listened_ms": int(r[5] or 0),
         "last_played": r[6]}
        for r in rows
    ]


class ListeningSessionWriterSignals(QObject):
    started = pyqtSignal(int, object, str)
    error = pyqtSignal(int, str)


class ListeningSessionWriter:
    """Serialize listening-history writes outside the GUI thread.

    The background scanner may hold SQLite's single writer lock while indexing
    changed media. Playback must not wait for that lock on the Qt event thread.
    Commands are ordered so start/update/finish operations for a session cannot
    race each other.
    """

    def __init__(self, connect):
        self._connect = connect
        self.signals = ListeningSessionWriterSignals()
        self._commands = queue.Queue()
        self._pending = 0
        self._pending_condition = threading.Condition()
        self._thread = threading.Thread(
            target=self._run,
            name="ListeningSessionWriter",
            daemon=True,
        )
        self._thread.start()

    def _enqueue(self, command) -> None:
        with self._pending_condition:
            self._pending += 1
        self._commands.put(command)

    def start_session(self, generation: int, track: dict) -> None:
        self._enqueue(("start", int(generation), dict(track)))

    def update_session(self, generation: int, listened_ms: int) -> None:
        self._enqueue(("update", int(generation), max(0, int(listened_ms))))

    def finish_session(
        self, generation: int, listened_ms: int, *, completed: bool = False
    ) -> None:
        self._enqueue(
            ("finish", int(generation), max(0, int(listened_ms)), bool(completed))
        )

    def wait_for_idle(self, timeout: float = 0.5) -> bool:
        deadline = time.monotonic() + max(0.0, float(timeout))
        with self._pending_condition:
            while self._pending:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return False
                self._pending_condition.wait(remaining)
            return True

    def shutdown(self) -> None:
        self._commands.put(None)

    @staticmethod
    def _with_locked_retry(operation):
        for attempt in range(3):
            try:
                return operation()
            except sqlite3.OperationalError as exc:
                if "locked" not in str(exc).casefold() or attempt == 2:
                    raise
                time.sleep(0.25 * (attempt + 1))

    def _run(self) -> None:
        sessions: dict[int, Optional[int]] = {}
        while True:
            command = self._commands.get()
            if command is None:
                self._commands.task_done()
                return

            kind, generation, *args = command
            try:
                if kind == "start":
                    session_id = self._with_locked_retry(
                        lambda: start_listening_session(self._connect, args[0])
                    )
                    sessions[generation] = session_id
                    self.signals.started.emit(generation, session_id, "")
                elif kind == "update":
                    session_id = sessions.get(generation)
                    if session_id:
                        self._with_locked_retry(
                            lambda: update_listening_session(self._connect, session_id, args[0])
                        )
                elif kind == "finish":
                    session_id = sessions.get(generation)
                    if session_id:
                        self._with_locked_retry(
                            lambda: update_listening_session(
                                self._connect,
                                session_id,
                                args[0],
                                finished=True,
                                completed=args[1],
                            )
                        )
                    sessions.pop(generation, None)
            except Exception as exc:
                if kind == "start":
                    sessions[generation] = None
                    self.signals.started.emit(generation, None, str(exc))
                else:
                    self.signals.error.emit(generation, f"{kind}: {exc}")
            finally:
                with self._pending_condition:
                    self._pending -= 1
                    self._pending_condition.notify_all()
                self._commands.task_done()
