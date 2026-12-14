"""Фоновый обход медиатеки и обновление локального индекса."""

import os
from pathlib import Path
from threading import Event

from mutagen import File as MutagenFile
from mutagen.mp3 import MP3
from mutagen.mp4 import MP4
from PyQt6.QtCore import QObject, QRunnable, pyqtSignal

from . import database, library
from .formatting import safe_text
from .identity import file_media_id
from .media_paths import AUDIO_EXTENSIONS, relative_path_for


class ScanSignals(QObject):
    progress = pyqtSignal(int, int, str)
    finished = pyqtSignal(int, int)
    error = pyqtSignal(str)


class ScanTask(QRunnable):
    """Фоновая инкрементальная индексация: неизменившиеся треки не читаются повторно."""

    def __init__(
        self, folder: Path, db_path: Path, *,
        is_valid_cover_file, find_folder_cover_bytes, extract_embedded_cover, save_cover_bytes,
    ):
        super().__init__()
        self.folder = folder.resolve()
        self.db_path = db_path
        self._is_valid_cover_file = is_valid_cover_file
        self._find_folder_cover_bytes = find_folder_cover_bytes
        self._extract_embedded_cover = extract_embedded_cover
        self._save_cover_bytes = save_cover_bytes
        self._cancelled = Event()
        self.signals = ScanSignals()
        self.setAutoDelete(True)

    def cancel(self) -> None:
        self._cancelled.set()

    @staticmethod
    def _path_key(path) -> str:
        return os.path.normcase(os.path.abspath(os.fspath(path)))

    @staticmethod
    def _is_inside_root(file_path: str, root: Path) -> bool:
        try:
            Path(file_path).resolve().relative_to(root.resolve())
            return True
        except (OSError, ValueError, RuntimeError):
            return False

    @staticmethod
    def parse_media(path: Path) -> dict:
        result = {
            # Album artist determines album grouping; track artist remains per-track.
            "artist": "Разные исполнители",
            "track_artist": "Неизвестный исполнитель",
            "album": path.parent.name or "Синглы",
            "title": path.stem,
            "genre": "Разное",
            "year": None,
            "duration_ms": 0,
            "file_size": 0,
            "mtime": 0.0,
            "_audio": None,
        }

        try:
            stat = path.stat()
            result["file_size"] = int(stat.st_size)
            result["mtime"] = float(stat.st_mtime)
        except OSError:
            pass

        try:
            ext = path.suffix.lower()
            audio = None

            if ext == ".mp3":
                audio = MP3(str(path))
                result["duration_ms"] = max(
                    0,
                    int(float(getattr(audio.info, "length", 0) or 0) * 1000),
                )
                tags = audio.tags
                if tags:
                    if tags.get("TPE1") and tags["TPE1"].text:
                        result["track_artist"] = str(tags["TPE1"].text[0]).strip()
                    if tags.get("TPE2") and tags["TPE2"].text:
                        result["artist"] = str(tags["TPE2"].text[0]).strip()
                    if tags.get("TALB") and tags["TALB"].text:
                        result["album"] = str(tags["TALB"].text[0]).strip()
                    if tags.get("TIT2") and tags["TIT2"].text:
                        result["title"] = str(tags["TIT2"].text[0]).strip()
                    if tags.get("TCON") and tags["TCON"].text:
                        result["genre"] = str(tags["TCON"].text[0]).strip()
                    if tags.get("TDRC") and tags["TDRC"].text:
                        raw = str(tags["TDRC"].text[0]).strip()
                        if raw[:4].isdigit():
                            result["year"] = int(raw[:4])

            elif ext == ".m4a":
                audio = MP4(str(path))
                result["duration_ms"] = max(
                    0,
                    int(float(getattr(audio.info, "length", 0) or 0) * 1000),
                )
                tags = audio.tags
                if tags:
                    if tags.get("\xa9ART"):
                        result["track_artist"] = str(tags["\xa9ART"][0]).strip()
                    if tags.get("aART"):
                        result["artist"] = str(tags["aART"][0]).strip()
                    if tags.get("\xa9alb"):
                        result["album"] = str(tags["\xa9alb"][0]).strip()
                    if tags.get("\xa9nam"):
                        result["title"] = str(tags["\xa9nam"][0]).strip()
                    if tags.get("\xa9gen"):
                        result["genre"] = str(tags["\xa9gen"][0]).strip()
                    if tags.get("\xa9day"):
                        raw = str(tags["\xa9day"][0]).strip()
                        if raw[:4].isdigit():
                            result["year"] = int(raw[:4])

            else:
                # Mutagen's easy tags cover FLAC, WAV, Ogg/Vorbis, Opus, WMA,
                # APE and other supported formats without format-specific code.
                audio = MutagenFile(str(path), easy=True)
                if audio is not None:
                    result["duration_ms"] = max(
                        0,
                        int(float(getattr(audio.info, "length", 0) or 0) * 1000),
                    )
                    tags = getattr(audio, "tags", None) or {}
                    for tag_name, result_name in (
                        ("artist", "track_artist"),
                        ("albumartist", "artist"),
                        ("album_artist", "artist"),
                        ("album artist", "artist"),
                        ("album", "album"),
                        ("title", "title"),
                        ("genre", "genre"),
                    ):
                        values = tags.get(tag_name) if hasattr(tags, "get") else None
                        if values:
                            value = values[0] if isinstance(values, (list, tuple)) else values
                            text_value = str(value).strip()
                            if text_value:
                                if result_name == "artist" and result["artist"] != "Разные исполнители":
                                    continue
                                result[result_name] = text_value
                    dates = tags.get("date") if hasattr(tags, "get") else None
                    if dates:
                        raw = dates[0] if isinstance(dates, (list, tuple)) else dates
                        raw = str(raw).strip()
                        if raw[:4].isdigit():
                            result["year"] = int(raw[:4])

            # If no Album Artist tag exists, use the track artist.
            if result["track_artist"] == "Неизвестный исполнитель":
                result["track_artist"] = result["artist"]
            if result["artist"] == "Разные исполнители" and result["track_artist"] != "Неизвестный исполнитель":
                result["artist"] = result["track_artist"]
            result["_audio"] = audio
        except Exception:
            # Битые/неподдерживаемые теги не должны ронять всё сканирование.
            result["_audio"] = None

        result["artist"] = safe_text(result["artist"], "Разные исполнители")
        result["album"] = safe_text(result["album"], "Синглы")
        result["title"] = safe_text(result["title"], path.stem)
        result["genre"] = safe_text(result["genre"], "Разное")
        return result

    def run(self) -> None:
        conn = None
        try:
            if not self.folder.is_dir():
                raise FileNotFoundError(f"Музыкальная папка недоступна: {self.folder}")

            database.ensure_database_schema(self.db_path)
            # Legacy relative-path migration is done on this worker, never in
            # the UI thread where a large SQLite index could delay first paint.
            database.migrate_relative_paths(self.db_path, self.folder)

            # Сначала перечисляем лёгкие пути файлов. Ошибка обхода отменяет
            # сканирование до любых изменений БД, чтобы не потерять индекс.
            walk_errors = []
            files = []
            for root, _dirs, names in os.walk(self.folder, onerror=walk_errors.append):
                if self._cancelled.is_set():
                    return
                for name in names:
                    path = Path(root) / name
                    if path.suffix.lower() in AUDIO_EXTENSIONS:
                        files.append(path)

            if walk_errors:
                first_error = walk_errors[0]
                raise OSError(
                    f"Не удалось полностью прочитать музыкальную папку: {first_error}"
                )

            files.sort(key=lambda item: str(item).casefold())
            total = len(files)

            conn = database.db_connect(self.db_path)
            existing_rows = conn.execute(
                "SELECT file_path, file_size, mtime, track_artist, media_id FROM tracks"
            ).fetchall()

            # Если в БД уже есть треки из другой папки, это смена библиотеки:
            # перестраиваем её в транзакции, сохраняя старый индекс до commit.
            same_library = (
                not existing_rows
                or all(
                    self._is_inside_root(str(row[0] or ""), self.folder)
                    for row in existing_rows
                )
            )

            existing_by_path = {}
            if same_library:
                for file_path, file_size, mtime, track_artist, media_id in existing_rows:
                    if not file_path:
                        continue
                    existing_by_path[self._path_key(file_path)] = {
                        "file_path": str(file_path),
                        "file_size": int(file_size or 0),
                        "mtime": float(mtime or 0),
                        "track_artist": track_artist,
                        "media_id": media_id,
                    }

            conn.execute("BEGIN")
            # Archive favorites before the scanner removes or reassigns index rows.
            library.archive_favorites(conn)
            if not same_library:
                conn.execute("DELETE FROM tracks")
                conn.execute("DELETE FROM albums")
                existing_by_path = {}

            current_path_keys = set()
            album_cache = {}
            album_cover_cache = {}
            folder_cover_cache = {}
            successes = 0
            failed = 0

            for index, path in enumerate(files, start=1):
                if self._cancelled.is_set():
                    return
                try:
                    resolved_path = path.resolve()
                except (OSError, RuntimeError):
                    failed += 1
                    continue

                path_key = self._path_key(resolved_path)
                current_path_keys.add(path_key)

                try:
                    stat = path.stat()
                except OSError:
                    # Оставляем старую запись нетронутой, если файл временно
                    # недоступен: её нельзя считать удалённой.
                    failed += 1
                    continue

                previous = existing_by_path.get(path_key)
                unchanged = (
                    previous is not None
                    and previous["file_size"] == int(stat.st_size)
                    and abs(previous["mtime"] - float(stat.st_mtime)) < 0.001
                    # NULL marks an old index that needs regrouping by Album Artist.
                    and previous.get("track_artist") is not None
                )

                media_id = previous["media_id"] if unchanged else None
                if not media_id:
                    try:
                        media_id = file_media_id(path, stat.st_size)
                    except OSError:
                        failed += 1
                        continue

                if unchanged:
                    if not previous["media_id"]:
                        conn.execute(
                            "UPDATE tracks SET media_id=? WHERE file_path=?",
                            (media_id, previous["file_path"]),
                        )
                    successes += 1
                    if index == 1 or index % 40 == 0 or index == total:
                        self.signals.progress.emit(index, total, path.stem)
                    continue

                meta = self.parse_media(path)
                album_key = (meta["artist"], meta["album"])

                if album_key not in album_cache:
                    row = conn.execute(
                        "SELECT id, year, cover_path FROM albums "
                        "WHERE artist=? AND album_name=?",
                        album_key,
                    ).fetchone()

                    if row:
                        album_id = int(row[0])
                        old_year = row[1]
                        old_cover_path = str(row[2]) if row[2] else None
                        if old_cover_path and not self._is_valid_cover_file(old_cover_path):
                            conn.execute(
                                "UPDATE albums SET cover_path=NULL WHERE id=?",
                                (album_id,),
                            )
                            old_cover_path = None
                        if old_year is None and meta["year"]:
                            conn.execute(
                                "UPDATE albums SET year=? WHERE id=?",
                                (meta["year"], album_id),
                            )
                    else:
                        conn.execute(
                            "INSERT OR IGNORE INTO albums "
                            "(artist, album_name, year, cover_path) VALUES (?, ?, ?, NULL)",
                            (meta["artist"], meta["album"], meta["year"]),
                        )
                        row = conn.execute(
                            "SELECT id, year, cover_path FROM albums "
                            "WHERE artist=? AND album_name=?",
                            album_key,
                        ).fetchone()
                        if not row:
                            failed += 1
                            continue
                        album_id = int(row[0])
                        old_cover_path = str(row[2]) if row[2] else None

                    album_cache[album_key] = album_id
                    album_cover_cache[album_key] = old_cover_path

                album_id = album_cache[album_key]

                # Читаем обложку только если у альбома ещё нет действующего файла.
                # При наличии готовой обложки не копируем APIC/COVR с каждого трека.
                if not album_cover_cache.get(album_key):
                    folder_key = self._path_key(path.parent)
                    if folder_key not in folder_cover_cache:
                        folder_bytes = self._find_folder_cover_bytes(path.parent)
                        folder_cover_cache[folder_key] = (
                            self._save_cover_bytes(folder_bytes) if folder_bytes else None
                        )

                    cover_path = folder_cover_cache.get(folder_key)
                    if not cover_path:
                        # The generic easy-tag view may hide format-specific picture
                        # structures; reopen only when a cover is actually needed.
                        audio_for_cover = (
                            meta.get("_audio")
                            if path.suffix.lower() in {".mp3", ".m4a"}
                            else None
                        )
                        cover_bytes = self._extract_embedded_cover(
                            str(path), audio_for_cover
                        )
                        if cover_bytes:
                            cover_path = self._save_cover_bytes(cover_bytes)

                    if cover_path:
                        album_cover_cache[album_key] = cover_path
                        conn.execute(
                            "UPDATE albums SET cover_path=? WHERE id=?",
                            (cover_path, album_id),
                        )

                conn.execute(
                    """
                    INSERT INTO tracks
                    (album_id, track_name, genre, file_path, relative_path,
                     duration_ms, file_size, mtime, favorite, track_artist, media_id)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
                    ON CONFLICT(file_path) DO UPDATE SET
                        album_id=excluded.album_id,
                        track_name=excluded.track_name,
                        genre=excluded.genre,
                        relative_path=excluded.relative_path,
                        duration_ms=excluded.duration_ms,
                        file_size=excluded.file_size,
                        mtime=excluded.mtime,
                        track_artist=excluded.track_artist,
                        media_id=excluded.media_id
                    """,
                    (
                        album_id,
                        meta["title"],
                        meta["genre"],
                        str(resolved_path),
                        relative_path_for(path, self.folder),
                        meta["duration_ms"],
                        int(stat.st_size),
                        float(stat.st_mtime),
                        meta.get("track_artist") or meta.get("artist") or "Неизвестный исполнитель",
                        media_id,
                    ),
                )

                successes += 1
                if index == 1 or index % 40 == 0 or index == total:
                    self.signals.progress.emit(index, total, meta["title"])

            # Удаляем только действительно исчезнувшие записи текущей папки.
            # При другой папке это уже была транзакционная полная перестройка.
            if same_library:
                for key, old_row in existing_by_path.items():
                    if key not in current_path_keys:
                        conn.execute(
                            "DELETE FROM tracks WHERE file_path=?",
                            (old_row["file_path"],),
                        )

            conn.execute(
                "DELETE FROM albums WHERE NOT EXISTS "
                "(SELECT 1 FROM tracks WHERE tracks.album_id=albums.id)"
            )
            if self._cancelled.is_set():
                return
            library.restore_favorites(conn)
            library.link_listening_history(conn)
            conn.commit()
            self.signals.finished.emit(successes, failed)

        except Exception as exc:
            try:
                if conn:
                    conn.rollback()
            except Exception:
                pass
            self.signals.error.emit(str(exc))
        finally:
            if conn:
                conn.close()
