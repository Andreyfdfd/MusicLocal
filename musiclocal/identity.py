"""Идентификаторы файлов для переноса пользовательских данных."""

import hashlib
from pathlib import Path

SAMPLE_BYTES = 32768
MEDIA_PREFIX = "sha256-sample-v1:"
LEGACY_PREFIX = "legacy-path-v1:"


def file_media_id(path: Path, size: int) -> str:
    """Return the same ID for byte-identical copies, independent of OS and path."""
    digest = hashlib.sha256()
    digest.update(size.to_bytes(8, "big"))
    last_offset = max(0, size - SAMPLE_BYTES)
    with path.open("rb") as audio:
        if size <= 3 * SAMPLE_BYTES:
            digest.update(audio.read(size))
        else:
            for offset in (0, last_offset // 2, last_offset):
                audio.seek(offset)
                digest.update(audio.read(SAMPLE_BYTES))
    return MEDIA_PREFIX + digest.hexdigest()


def legacy_media_id(path: str) -> str:
    """Keep an unresolved item addressable when its original file is unavailable."""
    key = path.replace("\\", "/").casefold()
    return LEGACY_PREFIX + hashlib.sha256(key.encode("utf-8")).hexdigest()
