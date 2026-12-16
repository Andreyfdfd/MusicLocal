"""Background reads for the first playable track and the restored queue."""

from contextlib import closing
from itertools import chain
from pathlib import Path

from PyQt6.QtCore import QObject, QRunnable, pyqtSignal

from . import database, library, playback_queue
from .media_paths import resolve_track_path
from playback_resume import find_saved_track_index


class ResultSignals(QObject):
    finished = pyqtSignal(object, object)


class ResultTask(QRunnable):
    def __init__(self, work):
        super().__init__()
        self.work = work
        self.signals = ResultSignals()

    def run(self):
        try:
            result = self.work()
        except Exception as error:
            self.signals.finished.emit(None, error)
        else:
            self.signals.finished.emit(result, None)


def open_library(db_path, root, saved_rel, saved_id):
    database.ensure_database_schema(db_path)
    if root is None or not root.is_dir():
        return False, None
    with closing(database.db_connect(db_path)) as db:
        row = db.execute("SELECT file_path FROM tracks ORDER BY id LIMIT 1").fetchone()
        if not row:
            return False, None
        try:
            Path(row[0]).resolve().relative_to(root.resolve())
        except (OSError, ValueError, RuntimeError):
            return False, None
        for track in library.startup_candidates(db, saved_rel, saved_id):
            if path := playable_path(track, root):
                return True, dict(track, file_path=path)
    return True, None


def playable_path(track, root):
    path = resolve_track_path(track, root)
    return path if path and Path(path).is_file() else ""


def restore_library_queue(connect, root, queue_path, saved_rel, saved_id, *, restore_queue=True, restore_position=True, manual=False):
    tracks = library.fetch_all_tracks(connect, root)
    restored, mix = playback_queue.restore_state(queue_path, root, tracks) if restore_queue and not manual else ([], None)
    queue = restored or tracks
    if not manual and not restore_queue:
        queue = [t for t in tracks if (t.get("media_id") == saved_id if saved_id else bool(saved_rel and t.get("relative_path") == saved_rel))] if restore_position else []
    saved = find_saved_track_index(queue, saved_rel)
    if saved_id and (saved < 0 or queue[saved].get("media_id") != saved_id):
        saved = next((i for i, track in enumerate(queue) if track.get("media_id") == saved_id), -1)
    tried = set()
    if manual:
        candidates = chain((saved,) if saved >= 0 else (), range(len(queue)))
    elif saved >= 0:
        candidates = (saved,)
    elif restored and not (saved_rel or saved_id):
        candidates = range(len(queue))
    else:
        candidates = ()
    for index in candidates:
        if index in tried:
            continue
        if path := playable_path(queue[index], root):
            queue[index]["file_path"] = path
            return queue, mix, index, saved, tried
        tried.add(index)
    return queue, mix, -1, saved, tried
