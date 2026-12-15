"""Хранение настроек профиля."""

import json
from pathlib import Path
from tempfile import NamedTemporaryFile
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


def write_json(path: Path, data: dict, *, indent: int | None = None) -> None:
    temporary = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as output:
            temporary = Path(output.name)
            json.dump(data, output, ensure_ascii=False, allow_nan=False, indent=indent)
            output.write("\n")
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def save_settings(path: Path, data: dict) -> None:
    write_json(path, data, indent=2)

# LUNAR_SETTINGS_CORE_10
# Keep the original JSON storage implementation.
from .preferences import (
    defaults as preference_defaults,
    normalize as normalize_preferences
)

DEFAULT_SETTINGS.update(preference_defaults())

_load_settings_legacy = load_settings


def load_settings(path):
    return normalize_preferences(
        _load_settings_legacy(path)
    )
