"""Хранение настроек профиля."""

import json
from pathlib import Path
from typing import Optional


DEFAULT_SETTINGS = {
    "music_folder": "",
    "volume": 70,
    "repeat_mode": 0,
    "shuffle": False,
    "last_track_rel": "",
    "last_position_ms": 0,
    "geometry": None,
    "maximized": True,
}


def configured_music_folder(settings: dict) -> Optional[Path]:
    """Return None for an unset folder; Path('') would incorrectly mean the current directory."""
    raw_path = str(settings.get("music_folder") or "").strip()
    if not raw_path:
        return None
    try:
        return Path(raw_path).expanduser()
    except (OSError, ValueError):
        return None


def load_settings(path: Path) -> dict:
    result = dict(DEFAULT_SETTINGS)
    if not path.exists():
        return result
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            result.update(data)
    except (OSError, ValueError, TypeError):
        pass
    return result


def save_settings(path: Path, data: dict) -> None:
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(path)
