"""Recycle one indexed audio file. Never fall back to unlink or recursive deletion."""

import ctypes as ct
import os
import stat
from contextlib import closing
from pathlib import Path
from uuid import UUID

from .media_paths import AUDIO_EXTENSIONS


def inspect_file(folder, file_path):
    root, path = Path(folder), Path(file_path)
    if (not root.is_absolute() or not path.is_absolute() or ".." in path.parts
            or path.suffix.lower() not in AUDIO_EXTENSIONS or not path.is_relative_to(root)
            or any(":" in part or part.endswith((" ", ".")) for part in path.parts[1:])):
        raise ValueError("Разрешены только аудиофайлы внутри выбранной папки.")
    if os.name == "nt" and ct.windll.kernel32.GetDriveTypeW(path.anchor) != 3:
        raise ValueError("Корзина доступна только на локальном фиксированном диске.")
    current = Path(path.anchor)
    for part in path.parts[1:]:
        current /= part
        info = current.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError("Удаление через ссылки и точки подключения запрещено.")
    if not stat.S_ISREG(info.st_mode) or not path.resolve(strict=True).is_relative_to(root.resolve(strict=True)):
        raise ValueError("Недопустимый путь к файлу.")
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


def recycle_track(connect, folder, track, identity, release):
    path = Path(track["file_path"])

    def validate():
        if inspect_file(folder, path) != identity:
            raise ValueError("Файл изменился после подтверждения.")

    with closing(connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT album_id, file_size, mtime FROM tracks WHERE id=? AND file_path=?",
                         (track["id"], str(path))).fetchone()
        validate()
        if not row or row[1] != identity[2] or abs(row[2] - identity[3] / 1e9) >= .001:
            raise ValueError("Запись устарела. Обновите медиатеку.")
        release()
        _windows_recycle(path, validate)
        if os.path.lexists(path):
            raise OSError("Файл остался в папке.")
        db.execute("DELETE FROM tracks WHERE id=?", (track["id"],))
        db.execute("DELETE FROM albums WHERE id=? AND NOT EXISTS "
                   "(SELECT 1 FROM tracks WHERE album_id=?)", (row[0], row[0]))


def _windows_recycle(path, validate):
    """IFileOperation on the UI STA. Vtable order follows shobjidl_core.h (Windows x64)."""
    ptr, hr = ct.c_void_p, ct.c_long
    ole, shell = ct.OleDLL("ole32"), ct.OleDLL("shell32")

    def guid(value):
        return UUID(value).bytes_le

    def method(obj, slot, *args):
        table = ct.cast(obj, ct.POINTER(ct.POINTER(ptr))).contents
        return ct.WINFUNCTYPE(hr, ptr, *args)(table[slot])

    def check(code):
        if code < 0:
            raise OSError(f"Ошибка корзины Windows 0x{code & 0xffffffff:08X}")

    # IFileOperationProgressSink. Keep callbacks alive through Release.
    sink_id = guid("04b0f1a7-9490-44bc-96e1-4296a31252e2")
    unknown = guid("00000000-0000-0000-c000-000000000046")
    completed = False

    def query(this, iid, out):
        if ct.string_at(iid, 16) in (unknown, sink_id):
            out[0] = this
            return 0
        out[0] = None
        return -2147467262  # E_NOINTERFACE

    def before(this, flags, item):
        try:
            validate()
            if flags & 0x80:  # TSF_DELETE_RECYCLE_IF_POSSIBLE
                return 0
        except (OSError, ValueError):
            pass
        return -2147467260  # E_ABORT

    def after(this, flags, item, result, recycled):
        nonlocal completed
        completed = result >= 0 and bool(recycled)
        return 0

    noop = ct.WINFUNCTYPE(hr, ptr)(lambda this: 0)
    ref = ct.WINFUNCTYPE(hr, ptr)(lambda this: 1)
    callbacks = [
        ct.WINFUNCTYPE(hr, ptr, ptr, ct.POINTER(ptr))(query), ref, ref,
        *([noop] * 8),
        ct.WINFUNCTYPE(hr, ptr, ct.c_uint, ptr)(before),
        ct.WINFUNCTYPE(hr, ptr, ct.c_uint, ptr, hr, ptr)(after),
        *([noop] * 6),
    ]
    table = (ptr * len(callbacks))(*(ct.cast(fn, ptr) for fn in callbacks))
    sink = ct.cast(table, ptr)
    operation, item = ptr(), ptr()
    ole.CoInitializeEx(None, 2)
    try:
        ole.CoCreateInstance(guid("3ad05575-8857-4850-9277-11b85bdb8e09"), None, 1,
                             guid("947aab5f-0a5c-4c13-b4d6-4bf7836fc9f8"), ct.byref(operation))
        shell.SHCreateItemFromParsingName(str(path), None, guid("43826d1e-e718-42ee-bc55-a1e261c37bfe"),
                                          ct.byref(item))
        # RECYCLEONDELETE | EARLYFAILURE | NO_CONNECTED_ELEMENTS | NOERRORUI |
        # NOCONFIRMATION | SILENT. No shell dialogs or companion files.
        check(method(operation, 5, ct.c_uint)(operation, 0x80000 | 0x100000 | 0x2000 | 0x400 | 0x10 | 4))
        check(method(operation, 18, ptr, ptr)(operation, item, ct.byref(sink)))
        check(method(operation, 21)(operation))
        aborted = ct.c_int()
        check(method(operation, 22, ptr)(operation, ct.byref(aborted)))
        if aborted.value or not completed:
            raise OSError("Windows не подтвердила перемещение в корзину.")
    finally:
        for obj in (item, operation):
            if obj:
                method(obj, 2)(obj)
        ct.windll.ole32.CoUninitialize()
