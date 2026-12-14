"""Загрузка libVLC в рабочем потоке Qt."""

import os
import sys
from pathlib import Path

from PyQt6.QtCore import QObject, QRunnable, pyqtSignal


def _candidate_vlc_dirs() -> list[Path]:
    candidates: list[Path] = []
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        candidates.extend([exe_dir / "vlc", exe_dir])
    else:
        here = Path(__file__).resolve().parent
        candidates.append(here.parent / "vlc")

    candidates.extend(
        [
            Path(r"C:\Program Files\VideoLAN\VLC"),
            Path(r"C:\Program Files (x86)\VideoLAN\VLC"),
        ]
    )
    return candidates


VLC_DIR = None
for _dir in _candidate_vlc_dirs():
    if (_dir / "libvlc.dll").exists():
        VLC_DIR = _dir
        try:
            _dll_directory = os.add_dll_directory(str(_dir))
        except (AttributeError, OSError):
            pass
        os.environ["PATH"] = str(_dir) + os.pathsep + os.environ.get("PATH", "")
        plugins = _dir / "plugins"
        if plugins.exists():
            os.environ["VLC_PLUGIN_PATH"] = str(plugins)
        break

try:
    import vlc
except Exception as exc:  # pragma: no cover - зависит от машины
    vlc = None
    VLC_IMPORT_ERROR = exc
else:
    VLC_IMPORT_ERROR = None

class VLCInitSignals(QObject):
    finished = pyqtSignal(object, object)


class VLCInitTask(QRunnable):
    """Create the native VLC instance off the UI thread to avoid first-play freezes."""

    def __init__(self):
        super().__init__()
        self.signals = VLCInitSignals()
        self.setAutoDelete(False)

    def run(self) -> None:
        instance = None
        error = None
        try:
            if vlc is None:
                raise RuntimeError(str(VLC_IMPORT_ERROR or "python-vlc unavailable"))
            instance = vlc.Instance("--no-video", "--quiet")
            if instance is None:
                raise RuntimeError("libVLC could not create an instance")
        except Exception as exc:
            error = exc
        self.signals.finished.emit(instance, error)
