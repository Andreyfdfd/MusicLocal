"""Локальные пути к аудиофайлам."""

from pathlib import Path


AUDIO_EXTENSIONS = {
    ".mp3", ".m4a", ".flac", ".wav", ".ogg", ".opus",
    ".wma", ".aac", ".ape", ".aif", ".aiff", ".alac",
}


def resolve_track_path(track: dict, music_folder: Path) -> str:
    relative = track.get("relative_path")
    if relative:
        try:
            return str((music_folder / Path(relative)).resolve())
        except (OSError, ValueError):
            pass
    path = str(track.get("file_path") or "")
    return path


def relative_path_for(path: Path, music_folder: Path) -> str:
    try:
        return path.resolve().relative_to(music_folder.resolve()).as_posix()
    except (OSError, ValueError):
        return path.name
