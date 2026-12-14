"""Модели медиатеки и контракт локального воспроизведения."""

from enum import Enum
from typing import Protocol, TypedDict


class Artist(TypedDict):
    name: str
    track_count: int


class Album(TypedDict):
    album: str
    artist: str
    year: int | None


class Track(TypedDict):
    media_id: str
    track_name: str
    artist: str
    track_artist: str
    album: str
    genre: str
    year: int | None
    duration_ms: int


class PlaybackState(Enum):
    IDLE = "idle"
    PLAYING = "playing"
    PAUSED = "paused"
    ENDED = "ended"
    ERROR = "error"


class AudioEngine(Protocol):
    def load(self, source: str) -> None: ...
    def play(self) -> None: ...
    def pause(self) -> None: ...
    def stop(self) -> None: ...
    def seek(self, position_ms: int) -> None: ...
    def set_volume(self, percent: int) -> None: ...
    def position_ms(self) -> int: ...
    def duration_ms(self) -> int: ...
    def state(self) -> PlaybackState: ...
    def release(self) -> None: ...
