"""Загрузка libVLC в рабочем потоке Qt."""

import os
import sys
import time
from pathlib import Path

from PyQt6.QtCore import QObject, QRunnable, pyqtSignal

from .contracts import PlaybackState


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


class VlcAudioEngine:
    """Реализует контракт плеера поверх libVLC в Windows."""

    def __init__(self, instance, record_timing):
        self._instance = instance
        self._record_timing = record_timing
        self._player = instance.media_player_new()
        if self._player is None:
            raise RuntimeError("libVLC не создал проигрыватель.")

    def load(self, source: str) -> None:
        started = time.perf_counter()
        media = self._instance.media_new(source)
        self._record_timing("media_new", (time.perf_counter() - started) * 1000)
        if media is None:
            raise RuntimeError("libVLC не открыл источник.")
        try:
            started = time.perf_counter()
            self._player.set_media(media)
            self._record_timing("set_media", (time.perf_counter() - started) * 1000)
        finally:
            media.release()

    def play(self) -> None:
        if self._player.play() == -1:
            raise RuntimeError("libVLC не запустил воспроизведение.")

    def pause(self) -> None:
        self._player.set_pause(True)

    def stop(self) -> None:
        self._player.stop()

    def unload(self) -> None:
        self._player.set_media(None)

    def seek(self, position_ms: int) -> None:
        self._player.set_time(max(0, position_ms))

    def set_volume(self, percent: int) -> None:
        self._player.audio_set_volume(max(0, min(100, percent)))

    def position_ms(self) -> int:
        return self._player.get_time()

    def duration_ms(self) -> int:
        return self._player.get_length()

    def state(self) -> PlaybackState:
        state = self._player.get_state()
        if state == vlc.State.Playing:
            return PlaybackState.PLAYING
        if state == vlc.State.Paused:
            return PlaybackState.PAUSED
        if state == vlc.State.Ended:
            return PlaybackState.ENDED
        if state == vlc.State.Error:
            return PlaybackState.ERROR
        return PlaybackState.IDLE

    def release(self) -> None:
        self._player.release()
