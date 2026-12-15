"""Снимок очереди и выбор следующей доступной записи."""

import json
import random

from .settings import write_json


def _relative_key(value):
    return str(value or "").replace("\\\\", "/").casefold()


def save_queue(path, root, tracks, *, mix=None):
    snapshot = {
        "version": 1,
        "root": str(root),
        "tracks": [[track.get("media_id") or "", track.get("relative_path") or ""] for track in tracks],
    }
    if mix is not None:
        snapshot["lunar_mix"] = mix
    write_json(path, snapshot)


def restore_queue(path, root, tracks):
    return restore_state(path, root, tracks)[0]


def restore_state(path, root, tracks):
    try:
        snapshot = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return [], None
    if not isinstance(snapshot, dict) or snapshot.get("version") != 1:
        return [], None
    entries = snapshot.get("tracks")
    if not isinstance(entries, list):
        return [], None

    same_root = _relative_key(snapshot.get("root")) == _relative_key(root)
    by_media = {}
    by_path = {}
    for track in tracks:
        if track.get("media_id"):
            by_media.setdefault(track["media_id"], track)
        if track.get("relative_path"):
            by_path[_relative_key(track["relative_path"])] = track

    restored = []
    for entry in entries:
        if not isinstance(entry, list) or len(entry) != 2 or not all(isinstance(v, str) for v in entry):
            continue
        media_id, relative_path = entry
        track = by_path.get(_relative_key(relative_path)) if same_root else None
        if track and media_id and track.get("media_id") and track["media_id"] != media_id:
            track = None
        if track is None and media_id:
            track = by_media.get(media_id)
        if track is not None:
            restored.append(track)
    mix = snapshot.get("lunar_mix")
    return restored, mix if restored and isinstance(mix, str) else None


def next_index(size, current, *, shuffle, wrap, unavailable):
    if shuffle:
        options = [index for index in range(size) if index != current and index not in unavailable]
        if options:
            return random.choice(options)
        if wrap and 0 <= current < size and current not in unavailable:
            return current
        return None

    for index in range(current + 1, size):
        if index not in unavailable:
            return index
    if wrap:
        for index in range(current + 1):
            if index not in unavailable:
                return index
    return None
