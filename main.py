# -*- coding: utf-8 -*-

"""

Music Local — локальный музыкальный клиент для Windows.



Цель этой версии:

    - аккуратная десктопная компоновка в духе Яндекс Музыки;

    - универсальный первый запуск: выбор папки с музыкой;

    - переносимая библиотека: в БД хранится относительный путь к файлу;

    - SQLite индексирует метаданные и технические параметры;

    - обложки извлекаются во время сканирования в отдельный локальный кэш;

    - GUI никогда не читает MP3/M4A напрямую для показа обложек;

    - изображения декодируются Pillow, а не Qt image plugins;

    - фоновые задачи через QThreadPool;

    - поиск, сортировка, фильтр жанра, направление сортировки;

    - альбомы, библиотека, страница альбома, текущий трек;

    - очередь, shuffle, repeat, перемотка, громкость;

    - горячие клавиши и контекстное меню треков;

    - изменение папки и фоновая пересборка библиотеки;

    - автоматический ярлык на рабочем столе;

    - воспроизведение локальных аудиоформатов через VLC; метаданные через Mutagen.



Зависимости:

    pip install -r requirements.txt



Для разработки нужен установленный VLC Media Player.

Для EXE BAT-скрипт пытается скопировать libVLC и plugins из установленного VLC

рядом с программой, поэтому конечному пользователю VLC ставить не обязательно,

если сборка выполнена на машине, где VLC уже установлен.

"""



from __future__ import annotations



from musiclocal.ui_language import tr as _lunar_ui_tr, bind as _lunar_ui_widget, set_text as _lunar_ui_set
import base64

import hashlib

import json

import os

import queue

import random

import shutil

import sqlite3

import subprocess

import sys

import threading

import time

from datetime import datetime

from collections import OrderedDict

from contextlib import closing

from pathlib import Path

from typing import Optional



from functools import partial



from musiclocal import recycle
from musiclocal import database, library, listening, lunar_mix, playback_queue, playlists, scanning, transfer

from musiclocal import listening_view, lunar_flow

from musiclocal import settings as profile_settings

from musiclocal.audio import VLCInitTask, VlcAudioEngine

from musiclocal.contracts import AudioEngine, PlaybackState

from musiclocal.collection_views import BrowsePage, OverviewPage, PlaylistsPage, ProfileTask

from musiclocal.design import (

    ACCENT, ACCENT_HOVER, ACCENT_PRESSED, ALBUM_CARD_HEIGHT,

    ALBUM_CARD_WIDTH, ALBUM_COVER_SIZE, BG, BG_DEEP, BORDER, BOTTOM_PLAYER_HEIGHT,

    DANGER, DIM, MUTED, SIDEBAR_WIDTH, SUCCESS, SURFACE, SURFACE_ACTIVE,

    SURFACE_HOVER, SURFACE_SOFT, TEXT, TRACK_ROW_HEIGHT,

)

from musiclocal.identity import MEDIA_PREFIX

from musiclocal.media_paths import AUDIO_EXTENSIONS, resolve_track_path

from musiclocal.formatting import format_bytes, format_listening_ms, format_ms, safe_text

from musiclocal.settings import configured_music_folder

from musiclocal.stylesheet import apply_stylesheet

from musiclocal.visuals import (

    AnimatedStackedWidget, ClickableElidedLabel, ElidedLabel, IconButton,

    PlayerBarTrackArea, PlayerFavoriteButton, PlayerModeButton, PlayerPlayButton,

    QueueComboBox, SeekSlider, TransportButton, WaveBackground, YearlyRecapPage,

)



from mutagen import File as MutagenFile

from artwork_fetcher import find_cover_bytes

from playback_resume import saved_resume_position_ms

from yearly_recap import fetch_available_years, fetch_yearly_recap



# ============================================================================

# ПУТИ И НАСТРОЙКИ ПРИЛОЖЕНИЯ

# ============================================================================



APP_NAME = "Music Local"

LUNAR_FLOW_ENABLED = os.environ.get("LOCALMUSIC_LUNAR_FLOW", "1") != "0"

LUNAR_FLOW_PREVIEW = os.environ.get("LOCALMUSIC_LUNAR_FLOW") == "1" and not getattr(sys, "frozen", False)

APP_DIR = Path(os.environ["LOCALMUSIC_PROFILE_DIR"]).expanduser() if os.environ.get("LOCALMUSIC_PROFILE_DIR") else (

    Path(os.environ.get("LOCALAPPDATA", Path.home())) / ("LocalMusicLunarFlow" if LUNAR_FLOW_PREVIEW else "LocalMusic")

)

APP_DIR.mkdir(parents=True, exist_ok=True)

SETTINGS_PATH = APP_DIR / "settings.json"

QUEUE_PATH = APP_DIR / "playback-queue.json"

DB_PATH = APP_DIR / "music_collection.db"

COVER_CACHE_DIR = APP_DIR / "covers"

COVER_CACHE_DIR.mkdir(parents=True, exist_ok=True)

ICON_PATH = APP_DIR / "local_music.ico"



TRACK_BATCH = 90

ALBUM_BATCH = 30



COVER_FILENAMES = (

    "cover.jpg", "cover.jpeg", "cover.png", "cover.webp",

    "folder.jpg", "folder.jpeg", "folder.png", "folder.webp",

    "front.jpg", "front.jpeg", "front.png", "front.webp",

    "album.jpg", "album.jpeg", "album.png", "album.webp",

)



# Визуальные размеры намеренно умеренные: никаких гигантских плиток на 27-дюймовом

# мониторе, но при этом элементы управления остаются удобными на ноутбуке.



# Палитра — близкая к современной тёмной схеме музыкальных клиентов.



# Genre labels are translated for display only. Original tag values remain

# unchanged in SQLite and are used for filtering, so custom genres are preserved.

GENRE_TRANSLATIONS = {

    "acoustic": "Акустика",

    "alternative": "Альтернатива",

    "alternative & punk": "Альтернатива и панк",

    "alternative rock": "Альтернативный рок",

    "ambient": "Эмбиент",

    "ambient techno": "Эмбиент-техно",

    "anime": "Аниме",

    "blues": "Блюз",

    "bluegrass": "Блюграсс",

    "bossa nova": "Босса-нова",

    "breakbeat": "Брейкбит",

    "children": "Детская музыка",

    "children's music": "Детская музыка",

    "chillout": "Чилаут",

    "classical": "Классическая музыка",

    "club": "Клубная музыка",

    "comedy": "Юмор",

    "country": "Кантри",

    "country rock": "Кантри-рок",

    "dance": "Танцевальная музыка",

    "dance pop": "Танцевальный поп",

    "darkwave": "Дарквейв",

    "death metal": "Дэт-метал",

    "disco": "Диско",

    "downtempo": "Даунтемпо",

    "drill": "Дрилл",

    "drum & bass": "Драм-н-бейс",

    "drum and bass": "Драм-н-бейс",

    "dubstep": "Дабстеп",

    "easy listening": "Лёгкая музыка",

    "electro": "Электро",

    "electro house": "Электро-хаус",

    "electronic": "Электронная музыка",

    "electronic music": "Электронная музыка",

    "electronica": "Электроника",

    "emo": "Эмо",

    "experimental": "Экспериментальная музыка",

    "film score": "Музыка к кино",

    "folk": "Фолк",

    "funk": "Фанк",

    "garage rock": "Гаражный рок",

    "glitch": "Глитч",

    "gospel": "Госпел",

    "gothic": "Готика",

    "gothic rock": "Готик-рок",

    "grindcore": "Грайндкор",

    "grunge": "Гранж",

    "hard rock": "Хард-рок",

    "hardcore": "Хардкор",

    "hardstyle": "Хардстайл",

    "heavy metal": "Хеви-метал",

    "hip hop": "Хип-хоп",

    "hip-hop": "Хип-хоп",

    "hiphop": "Хип-хоп",

    "house": "Хаус",

    "indie": "Инди",

    "indie pop": "Инди-поп",

    "indie rock": "Инди-рок",

    "industrial": "Индастриал",

    "instrumental": "Инструментальная музыка",

    "j-pop": "Джей-поп",

    "jazz": "Джаз",

    "k-pop": "К-поп",

    "latin": "Латиноамериканская музыка",

    "lo-fi": "Лоу-фай",

    "lounge": "Лаунж",

    "metal": "Метал",

    "minimal": "Минимал",

    "minimal techno": "Минимал-техно",

    "musical": "Мюзикл",

    "new age": "Нью-эйдж",

    "new wave": "Новая волна",

    "noise": "Нойз",

    "opera": "Опера",

    "other": "Другое",

    "phonk": "Фонк",

    "pop": "Поп",

    "pop rock": "Поп-рок",

    "post-hardcore": "Пост-хардкор",

    "post-punk": "Постпанк",

    "post punk": "Постпанк",

    "post-rock": "Пост-рок",

    "post rock": "Пост-рок",

    "progressive": "Прогрессивная музыка",

    "progressive metal": "Прогрессивный метал",

    "progressive rock": "Прогрессивный рок",

    "psychedelic": "Психоделическая музыка",

    "psychedelic rock": "Психоделический рок",

    "psytrance": "Псайтранс",

    "punk": "Панк",

    "punk rock": "Панк-рок",

    "r&b": "Ритм-н-блюз",

    "rap": "Рэп",

    "reggae": "Регги",

    "reggaeton": "Реггетон",

    "rock": "Рок",

    "rock & roll": "Рок-н-ролл",

    "rock and roll": "Рок-н-ролл",

    "ska": "Ска",

    "shoegaze": "Шугейз",

    "singer-songwriter": "Авторская песня",

    "soul": "Соул",

    "soundtrack": "Саундтрек",

    "spoken word": "Разговорный жанр",

    "surf": "Сёрф-рок",

    "swing": "Свинг",

    "synth-pop": "Синти-поп",

    "synthpop": "Синти-поп",

    "tech house": "Тек-хаус",

    "techno": "Техно",

    "trance": "Транс",

    "trap": "Трэп",

    "trip-hop": "Трип-хоп",

    "vocal": "Вокальная музыка",

    "world": "Музыка народов мира",

}





def genre_display_name(value: str) -> str:

    """Return a Russian label for known genres; preserve unknown/custom tag values."""

    raw = str(value or "").strip()

    if not raw:

        return "Разное"

    normalized = " ".join(raw.casefold().replace("_", " ").split())

    return GENRE_TRANSLATIONS.get(normalized, raw)





def genre_display_options(genres: list[str]) -> list[tuple[str, tuple[str, ...]]]:

    """Group original genre tags by displayed label for an unambiguous UI filter."""

    groups: dict[str, list[str]] = {}

    for value in genres:

        raw = str(value or "").strip()

        if not raw:

            continue

        label = genre_display_name(raw)

        groups.setdefault(label, []).append(raw)

    return [

        (label, tuple(sorted(set(values), key=str.casefold)))

        for label, values in sorted(groups.items(), key=lambda item: item[0].casefold())

    ]





# LUNAR_TRACKS_GROUPED_GENRES

def lunar_tracks_genre_options():

    from contextlib import closing



    labels = lunar_mix.labels()

    groups = {category: [] for category in labels}



    with closing(db_connect()) as conn:

        rows = conn.execute(

            "SELECT COALESCE(genre, ''), COUNT(*) "

            "FROM tracks GROUP BY COALESCE(genre, '')"

        ).fetchall()



    counts = {category: 0 for category in labels}



    for tag, count in rows:

        category = lunar_mix.classify(tag)



        if category not in groups:

            continue



        groups[category].append(tag)

        counts[category] += count



    return [

        (label, tuple(groups[category]), counts[category])

        for category, label in labels.items()

        if groups[category]

    ]





def db_connect() -> sqlite3.Connection:

    return database.db_connect(DB_PATH)





def ensure_database_schema() -> None:

    database.ensure_database_schema(DB_PATH)





def load_settings() -> dict:

    return profile_settings.load_settings(SETTINGS_PATH)





def save_settings(data: dict) -> None:

    profile_settings.save_settings(SETTINGS_PATH, data)





fetch_all_tracks = partial(library.fetch_all_tracks, db_connect)

search_tracks = partial(library.search_tracks, db_connect)

fetch_genres = partial(library.fetch_genres, db_connect)

fetch_albums = partial(library.fetch_albums, db_connect)

fetch_album_info = partial(library.fetch_album_info, db_connect)

fetch_album_tracks = partial(library.fetch_album_tracks, db_connect)

fetch_favorite_tracks = partial(library.fetch_favorite_tracks, db_connect)

set_favorite = partial(library.set_favorite, db_connect)

ListeningSessionWriter = partial(listening.ListeningSessionWriter, db_connect)

start_listening_session = partial(listening.start_listening_session, db_connect)

update_listening_session = partial(listening.update_listening_session, db_connect)

fetch_listening_summary = partial(listening.fetch_listening_summary, db_connect)

fetch_listening_view = partial(listening.fetch_listening_view, db_connect)

fetch_artist_track_history = partial(listening.fetch_artist_track_history, db_connect)





def _desktop_path() -> Path:

    # Ask Windows for the real desktop known-folder path first. The Desktop

    # directory may be redirected to OneDrive or another location, so building

    # a shortcut under USERPROFILE\\Desktop can create a duplicate elsewhere.

    if os.name == "nt":

        try:

            import ctypes



            buffer = ctypes.create_unicode_buffer(32768)

            result = ctypes.windll.shell32.SHGetFolderPathW(

                None, 0x0010, None, 0, buffer

            )

            if result == 0 and buffer.value:

                return Path(buffer.value)

        except (AttributeError, OSError, TypeError, ValueError):

            pass



    candidates = [

        Path.home() / "Desktop",

        Path(os.environ.get("USERPROFILE", "")) / "Desktop",

    ]

    for path in candidates:

        try:

            if path.exists():

                return path

        except OSError:

            continue

    return candidates[0]





def _create_runtime_icon() -> Path:

    """Install the current bundled brand icon, replacing stale cached copies."""

    candidates = []

    if getattr(sys, "frozen", False):

        candidates.append(Path(sys.executable).resolve().parent / "local_music.ico")

    candidates.append(Path(__file__).resolve().parent / "local_music.ico")

    for source in candidates:

        try:

            if source.is_file() and source.stat().st_size > 100:

                shutil.copy2(source, ICON_PATH)

                return ICON_PATH

        except OSError:

            continue

    # Fall back to an existing cached icon only when the package/source icon

    # cannot be found, e.g. a legacy installation missing its icon resource.

    try:

        if ICON_PATH.is_file() and ICON_PATH.stat().st_size > 100:

            return ICON_PATH

    except OSError:

        pass

    return Path("")





def create_desktop_shortcut_async() -> None:

    """Refresh the matching shortcut for a packaged build, never for source runs.



    Development builds use a separate preview shortcut so running main.py or

    testing a preview EXE cannot replace the user's stable desktop launcher.

    The build script is the only component that creates a shortcut for a source

    checkout.

    """

    if os.name != "nt" or not getattr(sys, "frozen", False):

        return

    if os.environ.get("LOCALMUSIC_PROFILE_DIR") or Path(sys.executable).with_name("INSTALL_INFO.json").is_file():

        return



    def worker() -> None:

        try:

            executable = Path(sys.executable).resolve()

            is_preview = (

                "preview" in executable.stem.casefold()

                or "preview" in executable.parent.name.casefold()

            )

            shortcut_name = "Music Local Preview.lnk" if is_preview else "Music Local.lnk"

            desktop = _desktop_path()

            desktop.mkdir(parents=True, exist_ok=True)

            shortcut = desktop / shortcut_name

            icon = _create_runtime_icon()



            target = str(executable)

            working_dir = str(executable.parent)

            icon_location = str(icon) if icon else target

            description = (

                f"Локальный музыкальный плеер {APP_NAME} — тестовая сборка"

                if is_preview

                else f"Локальный музыкальный плеер {APP_NAME}"

            )



            ps = f"""

$ErrorActionPreference = 'Stop'

try {{

    $ws = New-Object -ComObject WScript.Shell

    $sc = $ws.CreateShortcut({json.dumps(str(shortcut))})

    $sc.TargetPath = {json.dumps(target)}

    $sc.Arguments = ''

    $sc.WorkingDirectory = {json.dumps(working_dir)}

    $sc.IconLocation = {json.dumps(icon_location)}

    $sc.Description = {json.dumps(description)}

    $sc.Save()

}} catch {{

    exit 1

}}

"""

            subprocess.run(

                [

                    "powershell.exe",

                    "-NoProfile",

                    "-ExecutionPolicy",

                    "Bypass",

                    "-Command",

                    ps,

                ],

                check=False,

                creationflags=subprocess.CREATE_NO_WINDOW,

                stdout=subprocess.DEVNULL,

                stderr=subprocess.DEVNULL,

            )

        except Exception:

            pass



    threading.Thread(target=worker, daemon=True).start()





# ============================================================================

# VLC: ищем локальную копию libVLC и обычную установку

# ============================================================================





from mutagen.mp3 import MP3

from mutagen.mp4 import MP4



from PyQt6.QtCore import (

    QCoreApplication,

    QEvent,

    Qt,

    QObject,

    QRunnable,

    QThreadPool,

    QTimer,

    QRectF,

    QSize,

    QPoint,

    QPropertyAnimation,

    QEasingCurve,

    pyqtSignal,

    QUrl,

)

from PyQt6.QtGui import (

    QFont,

    QFontMetrics,

    QCursor,

    QIcon,

    QPixmap,

    QImage,

    QPainter,

    QPainterPath,

    QColor,

    QLinearGradient,

    QBrush,

    QPen,

)

from PyQt6.QtWidgets import (

    QApplication,

    QMainWindow,

    QWidget,

    QLabel,

    QPushButton,

    QToolButton,

    QSlider,

    QVBoxLayout,

    QHBoxLayout,

    QGridLayout,

    QScrollArea,

    QListWidget,

    QListWidgetItem,

    QFrame,

    QSizePolicy,

    QMessageBox,

    QLineEdit,

    QTextEdit,

    QPlainTextEdit,

    QAbstractButton,

    QAbstractSpinBox,

    QInputDialog,

    QComboBox,

    QStackedWidget,

    QAbstractItemView,

    QGraphicsOpacityEffect,

    QFileDialog,

    QProgressBar,

    QMenu,

    QSpacerItem,

    QStyle,

    QStyleOptionSlider,

    QStyleOptionComboBox,

    QStylePainter,

    QTableWidget,

    QTableWidgetItem,

    QHeaderView,

)

from musiclocal import collection_design, collection_pages, collection_queries, startup, startup_view



from PIL import Image, ImageOps





# ============================================================================

# БАЗА ДАННЫХ

# ============================================================================





# ============================================================================

# ОБЛОЖКИ

# ============================================================================





def _cover_hash(data: bytes) -> str:

    return hashlib.sha1(data).hexdigest()  # noqa: S324 - локальный кэш, не безопасность





def save_cover_bytes(data: Optional[bytes]) -> Optional[str]:

    if not data:

        return None

    digest = _cover_hash(data)

    output = COVER_CACHE_DIR / f"{digest}.jpg"

    if output.exists() and output.stat().st_size > 100:

        try:

            with Image.open(output) as cached:

                cached.verify()

            return str(output)

        except Exception:

            # Rebuild damaged cache entries from the original embedded bytes.

            pass

    temp = output.with_name(f"{output.stem}.{threading.get_ident()}.tmp")

    try:

        from io import BytesIO



        with Image.open(BytesIO(data)) as image:

            image = ImageOps.exif_transpose(image)

            if image.mode not in ("RGB", "L"):

                image = image.convert("RGB")

            else:

                image = image.convert("RGB")

            image.thumbnail((1400, 1400), Image.Resampling.LANCZOS)

            image.save(temp, format="JPEG", quality=92, optimize=True)

        temp.replace(output)

        return str(output)

    except Exception as exc:

        _artwork_log(f"save image failed | {digest} | {type(exc).__name__}: {exc}")

        try:

            if temp.exists():

                temp.unlink()

        except OSError:

            pass

        return None





def is_valid_cover_file(path: Optional[str]) -> bool:

    """Check that a cached/album artwork path contains a decodable image."""

    if not path:

        return False

    try:

        with Image.open(path) as image:

            image.verify()

        return True

    except Exception as exc:

        _artwork_log(f"invalid cover file | {path} | {type(exc).__name__}: {exc}")

        return False





def find_folder_cover_path(folder: Path) -> Optional[Path]:

    """Find local artwork using conventional names first, then any image in the album folder."""

    for filename in COVER_FILENAMES:

        candidate = folder / filename

        try:

            if candidate.is_file() and candidate.stat().st_size > 100:

                return candidate

        except OSError:

            continue



    image_extensions = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}

    preferred_stems = {

        "cover", "folder", "front", "album", "albumart", "coverart",

        "artwork", "art", "poster", "folderart",

    }

    try:

        candidates = [

            path for path in folder.iterdir()

            if path.is_file()

            and path.suffix.casefold() in image_extensions

            and path.stat().st_size > 100

        ]

    except (OSError, RuntimeError):

        return None



    def priority(path: Path) -> tuple[int, str]:

        stem = path.stem.casefold().strip()

        if stem in preferred_stems:

            rank = 0

        elif any(stem.startswith(prefix) for prefix in ("cover", "front", "album", "artwork")):

            rank = 1

        elif stem == folder.name.casefold().strip():

            rank = 2

        else:

            rank = 3

        return rank, path.name.casefold()



    return min(candidates, key=priority) if candidates else None





def find_folder_cover_bytes(folder: Path) -> Optional[bytes]:

    candidate = find_folder_cover_path(folder)

    if candidate is None:

        return None

    try:

        return candidate.read_bytes()

    except OSError:

        return None





def _artwork_log(message: str) -> None:

    """Best-effort local diagnostics for artwork extraction/display failures."""

    try:

        log_path = APP_DIR / "artwork.log"

        with open(log_path, "a", encoding="utf-8") as log:

            log.write(f"{datetime.now().isoformat(timespec='seconds')} | {message}\n")

    except OSError:

        pass





def _picture_payload(value) -> Optional[bytes]:

    """Accept Mutagen picture objects, APIC frames, and raw bytes."""

    if value is None:

        return None

    data = getattr(value, "data", None)

    if data is not None:

        try:

            payload = bytes(data)

            return payload if payload else None

        except (TypeError, ValueError):

            return None

    try:

        payload = bytes(value)

        return payload if payload else None

    except (TypeError, ValueError):

        return None





def _valid_picture_payload(payload: Optional[bytes]) -> bool:

    if not payload:

        return False

    try:

        from io import BytesIO

        with Image.open(BytesIO(payload)) as image:

            image.verify()

        return True

    except Exception:

        return False





def _front_cover_first(pictures) -> Optional[bytes]:

    if not pictures:

        return None

    items = list(pictures)

    front = [item for item in items if getattr(item, "type", None) == 3]

    # Avoid duplicate validation but keep front-cover priority.

    ordered = front + [item for item in items if item not in front]

    for item in ordered:

        payload = _picture_payload(item)

        if _valid_picture_payload(payload):

            return payload

    return None





def _decode_tag_picture(value) -> Optional[bytes]:

    if value is None:

        return None

    try:

        raw = value.encode("ascii") if isinstance(value, str) else bytes(value)

        if _valid_picture_payload(raw):

            return raw

        decoded = base64.b64decode(raw, validate=False)

        return decoded if _valid_picture_payload(decoded) else None

    except Exception:

        return None





def extract_embedded_cover(path: str, audio_obj=None) -> Optional[bytes]:

    """Read embedded cover art from common Mutagen tag formats.



    Front-cover images are preferred where the format marks picture type.

    Failures are recorded in the app-local artwork diagnostic log.

    """

    try:

        extension = Path(path).suffix.lower()

        audio = audio_obj

        if audio is None:

            if extension == ".mp3":

                audio = MP3(path)

            elif extension in {".m4a", ".mp4"}:

                audio = MP4(path)

            else:

                audio = MutagenFile(path, easy=False)



        if audio is None:

            return None



        tags = getattr(audio, "tags", None)



        # MP4/M4A stores images as MP4Cover objects in the covr tag.

        if extension in {".m4a", ".mp4"} and tags:

            covers = tags.get("covr") or []

            for cover in covers:

                payload = _picture_payload(cover)

                if _valid_picture_payload(payload):

                    return payload



        # ID3: prefer front-cover APIC (type 3), not arbitrary attached pictures.

        if tags is not None and hasattr(tags, "getall"):

            apic_frames = tags.getall("APIC")

            payload = _front_cover_first(apic_frames)

            if payload:

                return payload



        # FLAC, Ogg FLAC, WavPack, and other Mutagen formats expose pictures.

        payload = _front_cover_first(getattr(audio, "pictures", None))

        if payload:

            return payload



        if tags:

            # Vorbis/Opus/FLAC picture blocks, including key-case variants.

            for key in ("metadata_block_picture", "METADATA_BLOCK_PICTURE"):

                picture_values = tags.get(key) if hasattr(tags, "get") else None

                if picture_values:

                    values = picture_values if isinstance(picture_values, (list, tuple)) else [picture_values]

                    from mutagen.flac import Picture



                    for value in values:

                        encoded_picture = _decode_tag_picture(value)

                        if not encoded_picture:

                            continue

                        try:

                            picture = Picture(encoded_picture)

                            payload = _picture_payload(picture)

                            if _valid_picture_payload(payload):

                                return payload

                        except Exception:

                            # Some libraries expose the raw image bytes instead of a FLAC

                            # Picture block; accept those when they are valid image bytes.

                            if _valid_picture_payload(encoded_picture):

                                return encoded_picture



            # Vorbis-style raw base64 COVERART.

            for key in ("coverart", "COVERART", "cover_art", "COVER_ART"):

                cover_values = tags.get(key) if hasattr(tags, "get") else None

                if cover_values:

                    values = cover_values if isinstance(cover_values, (list, tuple)) else [cover_values]

                    for value in values:

                        payload = _decode_tag_picture(value)

                        if _valid_picture_payload(payload):

                            return payload

    except Exception as exc:

        _artwork_log(f"extract failed | {path} | {type(exc).__name__}: {exc}")

    return None



def resolve_track_cover_path(

    audio_path: str,

    fallback_cover_path: Optional[str] = None,

) -> Optional[str]:

    """Resolve per-track embedded artwork without blocking the GUI thread.



    Artwork is cached by the audio file and nearby-cover fingerprints. Files

    without embedded art fall back to a nearby image, then the album cover.

    This function is called only from a background cover task.

    """

    fallback = str(fallback_cover_path or "")

    fallback = fallback if is_valid_cover_file(fallback) else ""

    if not audio_path:

        return fallback or None



    try:

        source = Path(audio_path).resolve()

        if not source.is_file():

            return fallback or None

        source_stat = source.stat()

    except (OSError, RuntimeError, ValueError):

        return fallback or None



    sidecar = find_folder_cover_path(source.parent)

    sidecar_fingerprint = ""

    if sidecar is not None:

        try:

            sidecar_stat = sidecar.stat()

            sidecar_fingerprint = (

                f"{os.path.normcase(str(sidecar.resolve()))}|"

                f"{sidecar_stat.st_size}|{sidecar_stat.st_mtime_ns}"

            )

        except (OSError, RuntimeError, ValueError):

            sidecar = None



    identity = (

        f"cover-resolver-v3|{os.path.normcase(str(source))}|"

        f"{source_stat.st_size}|{source_stat.st_mtime_ns}|{sidecar_fingerprint}"

    )

    cache_key = hashlib.sha1(identity.encode("utf-8", "surrogatepass")).hexdigest()

    track_cache = COVER_CACHE_DIR / "track-art"

    try:

        track_cache.mkdir(parents=True, exist_ok=True)

    except OSError:

        return str(sidecar) if sidecar else fallback or None



    cached_cover_ref = track_cache / f"{cache_key}.ref"

    no_art_marker = track_cache / f"{cache_key}.none"

    try:

        if cached_cover_ref.is_file():

            cached_path = Path(cached_cover_ref.read_text(encoding="utf-8").strip())

            if cached_path.is_file() and cached_path.stat().st_size > 100:

                return str(cached_path)

        if no_art_marker.is_file():

            return str(sidecar) if sidecar else fallback or None

    except (OSError, ValueError):

        pass



    artwork = extract_embedded_cover(str(source))

    if artwork:

        artwork_path = save_cover_bytes(artwork)

        if artwork_path and Path(artwork_path).is_file():

            try:

                cached_cover_ref.write_text(artwork_path, encoding="utf-8")

            except OSError:

                pass

            return artwork_path



    # Negative cache avoids repeatedly parsing audio tags for tracks that use a

    # folder image or don't have their own artwork. The sidecar fingerprint is

    # part of the key, so replacing/adding a folder image invalidates this entry.

    try:

        no_art_marker.write_text("no embedded track art", encoding="ascii")

    except OSError:

        pass

    if sidecar is not None:

        return str(sidecar)

    return fallback or None





class CoverMemoryCache:

    """Thread-safe LRU for decoded images with a strict memory budget."""



    def __init__(self, max_bytes: int = 64 * 1024 * 1024):

        self.max_bytes = max(1024, int(max_bytes))

        self._lock = threading.RLock()

        self._images: OrderedDict[tuple[str, int], QImage] = OrderedDict()

        self._image_bytes: dict[tuple[str, int], int] = {}

        self._total_bytes = 0



    @staticmethod

    def _byte_size(image: QImage) -> int:

        try:

            return max(0, int(image.sizeInBytes()))

        except (AttributeError, RuntimeError):

            return max(0, int(image.bytesPerLine() * image.height()))



    def get(self, path: str, size: int) -> Optional[QImage]:

        key = (path, int(size))

        with self._lock:

            image = self._images.get(key)

            if image is not None:

                self._images.move_to_end(key)

            return image



    def put(self, path: str, size: int, image: Optional[QImage]) -> None:

        if image is None or image.isNull():

            return

        key = (path, int(size))

        image_bytes = self._byte_size(image)

        # Do not let one unusually large image evict the entire useful cache.

        if image_bytes > self.max_bytes:

            return



        with self._lock:

            previous_size = self._image_bytes.pop(key, 0)

            if key in self._images:

                self._images.pop(key, None)

                self._total_bytes -= previous_size



            self._images[key] = image

            self._image_bytes[key] = image_bytes

            self._total_bytes += image_bytes



            while self._total_bytes > self.max_bytes and self._images:

                old_key, _old_image = self._images.popitem(last=False)

                old_size = self._image_bytes.pop(old_key, 0)

                self._total_bytes -= old_size



    def clear(self) -> None:

        with self._lock:

            self._images.clear()

            self._image_bytes.clear()

            self._total_bytes = 0





COVER_CACHE = CoverMemoryCache()





def make_placeholder(size: int, radius: int = 14) -> QPixmap:

    pm = QPixmap(size, size)

    pm.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pm)

    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    path = QPainterPath()

    path.addRoundedRect(QRectF(0, 0, size, size), radius, radius)

    gradient = QLinearGradient(0, 0, size, size)

    gradient.setColorAt(0, QColor("#303033"))

    gradient.setColorAt(1, QColor("#151516"))

    painter.fillPath(path, QBrush(gradient))

    painter.setPen(QColor(255, 221, 0, 90))

    painter.setFont(QFont("Segoe UI Symbol", max(18, int(size * 0.26))))

    painter.drawText(QRectF(0, 0, size, size), int(Qt.AlignmentFlag.AlignCenter), "♪")

    painter.end()

    return pm





def load_qimage_from_cover(path: str, size: int) -> Optional[QImage]:

    cached = COVER_CACHE.get(path, size)

    if cached is not None:

        return cached

    if not path:

        return None

    try:

        from io import BytesIO



        with Image.open(path) as source:

            source = ImageOps.exif_transpose(source).convert("RGBA")

            fitted = ImageOps.fit(

                source,

                (int(size), int(size)),

                method=Image.Resampling.LANCZOS,

                centering=(0.5, 0.5),

            )

            # Passing a temporary Python byte buffer to a QImage constructor can

            # be fragile across Windows/PyQt builds. Decode a real PNG payload

            # through Qt's own image plugin instead, then keep a detached copy.

            png_buffer = BytesIO()

            fitted.save(png_buffer, format="PNG")

            image = QImage.fromData(png_buffer.getvalue(), "PNG")

            if image.isNull():

                raise ValueError("Qt failed to decode normalized PNG artwork")

            image = image.copy()

        COVER_CACHE.put(path, size, image)

        return image

    except Exception as exc:

        _artwork_log(f"decode image failed | {path} | {type(exc).__name__}: {exc}")

        return None





def rounded_pixmap(image: Optional[QImage], size: int, radius: int = 14) -> QPixmap:

    if image is None or image.isNull():

        return make_placeholder(size, radius)

    pm = QPixmap.fromImage(image)

    out = QPixmap(size, size)

    out.fill(Qt.GlobalColor.transparent)

    painter = QPainter(out)

    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

    path = QPainterPath()

    path.addRoundedRect(QRectF(0, 0, size, size), radius, radius)

    painter.setClipPath(path)

    painter.drawPixmap(0, 0, pm)

    painter.end()

    return out





# ============================================================================

# ФОНОВЫЕ ЗАДАЧИ

# ============================================================================





class WorkerSignals(QObject):

    ready = pyqtSignal(object)

    finished = pyqtSignal(object)





class CoverTaskRegistry(QObject):

    """Retain QRunnable instances and their signals until Qt delivers results."""



    def __init__(self, parent):

        super().__init__(parent)

        self._tasks: dict[int, QRunnable] = {}



    def start(self, task: QRunnable) -> None:

        task.setAutoDelete(False)

        task_id = id(task)

        self._tasks[task_id] = task

        task.signals.finished.connect(self._release)

        QThreadPool.globalInstance().start(task, -1)



    def _release(self, task_id: object) -> None:

        self._tasks.pop(int(task_id), None)





def cover_task_registry() -> CoverTaskRegistry:

    app = QApplication.instance()

    registry = getattr(app, "_local_music_cover_tasks", None)

    if registry is None:

        registry = CoverTaskRegistry(app)

        app._local_music_cover_tasks = registry

    return registry





class CoverTask(QRunnable):

    def __init__(self, path: str, size: int, token: int):

        super().__init__()

        self.path = path

        self.size = size

        self.token = token

        self.signals = WorkerSignals()

        self.setAutoDelete(True)



    def run(self):

        try:

            image = load_qimage_from_cover(self.path, self.size)

            self.signals.ready.emit((self.token, image))

        except Exception:

            try:

                self.signals.ready.emit((self.token, None))

            except RuntimeError:

                pass

        finally:

            self.signals.finished.emit(id(self))





class TrackCoverTask(QRunnable):

    """Extract embedded art for a visible track without blocking Qt's UI thread."""



    def __init__(

        self,

        audio_path: str,

        fallback_path: Optional[str],

        size: int,

        token: int,

    ):

        super().__init__()

        self.audio_path = audio_path

        self.fallback_path = fallback_path

        self.size = int(size)

        self.token = int(token)

        self.signals = WorkerSignals()

        self.setAutoDelete(True)



    def run(self) -> None:

        try:

            cover_path = resolve_track_cover_path(self.audio_path, self.fallback_path)

            image = load_qimage_from_cover(cover_path, self.size) if cover_path else None

            if image is None or image.isNull():

                _artwork_log(

                    f"display resolve miss | {self.audio_path} | "

                    f"fallback={self.fallback_path or ''} | resolved={cover_path or ''}"

                )

            self.signals.ready.emit((self.token, image))

        except Exception as exc:

            _artwork_log(

                f"display task failed | {self.audio_path} | {type(exc).__name__}: {exc}"

            )

            try:

                self.signals.ready.emit((self.token, None))

            except RuntimeError:

                pass

        finally:

            self.signals.finished.emit(id(self))





class AsyncCover(QLabel):

    artwork_ready = pyqtSignal()



    def __init__(self, size: int, radius: int = 14, parent=None):

        super().__init__(parent)

        self.size_px = int(size)

        self.radius = int(radius)

        self.token = 0

        self.pool = QThreadPool.globalInstance()

        self.setFixedSize(self.size_px, self.size_px)

        self.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.setPixmap(make_placeholder(self.size_px, self.radius))

        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)



    def load(self, path: Optional[str]) -> None:

        self.token += 1

        self.setPixmap(make_placeholder(self.size_px, self.radius))

        if not path:

            return

        task = CoverTask(path, self.size_px, self.token)

        task.signals.ready.connect(self._on_ready)

        cover_task_registry().start(task)



    def load_track(self, audio_path: str, fallback_path: Optional[str] = None) -> None:

        """Load embedded per-track artwork asynchronously, with local fallbacks."""

        self.token += 1

        self.setPixmap(make_placeholder(self.size_px, self.radius))

        task = TrackCoverTask(audio_path, fallback_path, self.size_px, self.token)

        task.signals.ready.connect(self._on_ready)

        cover_task_registry().start(task)



    def reset(self) -> None:

        self.token += 1

        self.setPixmap(make_placeholder(self.size_px, self.radius))



    def _on_ready(self, payload) -> None:

        try:

            token, image = payload

            if token != self.token:

                return

            if image is not None and not image.isNull():

                self.setPixmap(rounded_pixmap(image, self.size_px, self.radius))

            self.artwork_ready.emit()

        except RuntimeError:

            pass





# ============================================================================

# СКАНЕР

# ============================================================================





class ScanTask(scanning.ScanTask):

    def __init__(self, folder: Path):

        super().__init__(

            folder, DB_PATH, is_valid_cover_file=is_valid_cover_file,

            find_folder_cover_bytes=find_folder_cover_bytes,

            extract_embedded_cover=extract_embedded_cover, save_cover_bytes=save_cover_bytes,

        )





class CoverRepairSignals(QObject):

    progress = pyqtSignal(int, int)

    finished = pyqtSignal(int)

    error = pyqtSignal(str)





class CoverRepairTask(QRunnable):

    """Восстанавливает отсутствующие обложки старых БД без полного пересканирования."""



    def __init__(self, folder: Path):

        super().__init__()

        self.folder = folder.resolve()

        self.signals = CoverRepairSignals()

        self._cancelled = threading.Event()

        self.setAutoDelete(True)



    def cancel(self) -> None:

        self._cancelled.set()



    def run(self) -> None:

        conn = None

        try:

            conn = db_connect()

            albums = conn.execute("SELECT id, artist, album_name, cover_path FROM albums ORDER BY id").fetchall()

            repaired = 0

            total = len(albums)



            for index, (album_id, album_artist, album_name, cover_path) in enumerate(albums, start=1):

                if self._cancelled.is_set():

                    return

                if cover_path and is_valid_cover_file(str(cover_path)):

                    if index == 1 or index % 30 == 0 or index == total:

                        self.signals.progress.emit(index, total)

                    continue

                if cover_path:

                    # Clear stale/corrupt paths first so the repaired image can

                    # replace them, rather than being blocked by the null-only update.

                    conn.execute(

                        "UPDATE albums SET cover_path=NULL WHERE id=? AND cover_path=?",

                        (album_id, cover_path),

                    )



                # Try every track in the album until artwork is found: it is

                # common for only some files in an album to carry embedded art.

                track_rows = conn.execute(

                    "SELECT file_path, relative_path FROM tracks WHERE album_id=? ORDER BY id",

                    (album_id,),

                ).fetchall()



                found = None

                checked_paths = []

                for old_path, relative in track_rows:

                    if self._cancelled.is_set():

                        return

                    if relative:

                        candidate = self.folder / Path(relative)

                    else:

                        candidate = Path(old_path)

                    if not candidate.is_file():

                        continue

                    checked_paths.append(candidate)



                    # Обложка рядом с папкой альбома имеет приоритет.

                    found = find_folder_cover_bytes(candidate.parent)

                    if found is not None:

                        break



                    # Обложка может быть только в одном из треков сборника.

                    # Поэтому проверяем файлы последовательно до первого валидного изображения.

                    found = extract_embedded_cover(str(candidate))

                    if found is not None:

                        break



                saved = save_cover_bytes(found) if found is not None else None

                if saved:

                    conn.execute(

                        "UPDATE albums SET cover_path=? WHERE id=? "

                        "AND (cover_path IS NULL OR cover_path='')",

                        (saved, album_id),

                    )

                    repaired += 1

                else:

                    extensions = sorted({path.suffix.lower() for path in checked_paths})

                    _artwork_log(

                        "album repair miss | "

                        f"id={album_id} | artist={safe_text(str(album_artist), '')} | "

                        f"album={safe_text(str(album_name), '')} | "

                        f"album_tracks={len(track_rows)} | checked_files={len(checked_paths)} | "

                        f"formats={','.join(extensions)}"

                    )



                if index == 1 or index % 30 == 0 or index == total:

                    self.signals.progress.emit(index, total)



            conn.commit()

            self.signals.finished.emit(repaired)

        except Exception as exc:

            self.signals.error.emit(str(exc))

        finally:

            if conn:

                conn.close()





class OnlineCoverRepairSignals(QObject):

    progress = pyqtSignal(int, int, str)

    finished = pyqtSignal(int, int, int, bool)

    error = pyqtSignal(str)





class OnlineCoverRepairTask(QRunnable):

    """User-triggered, conservative online search for albums with no local artwork."""



    RETRY_AFTER_SECONDS = 30 * 24 * 60 * 60



    def __init__(self):

        super().__init__()

        self.signals = OnlineCoverRepairSignals()

        self.cancel_event = threading.Event()

        self.setAutoDelete(True)



    def cancel(self) -> None:

        self.cancel_event.set()



    def run(self) -> None:

        conn = None

        found = 0

        misses = 0

        total = 0

        processed = 0

        try:

            conn = db_connect()

            now = time.time()

            rows = conn.execute(

                """

                SELECT a.id, a.artist, a.album_name, a.cover_path, c.checked_at, c.status

                FROM albums a

                LEFT JOIN cover_lookup_cache c ON c.album_id=a.id

                WHERE a.cover_path IS NULL OR a.cover_path=''

                ORDER BY a.artist COLLATE NOCASE, a.album_name COLLATE NOCASE

                """

            ).fetchall()

            todo = [

                row for row in rows

                if not (row[4] and now - float(row[4]) < self.RETRY_AFTER_SECONDS)

            ]

            total = len(todo)

            for index, (album_id, artist, album, _cover, _checked, _status) in enumerate(todo, 1):

                if self.cancel_event.is_set():

                    break

                artwork = find_cover_bytes(str(artist or ""), str(album or ""))

                saved_path = save_cover_bytes(artwork) if artwork else None

                if saved_path and Path(saved_path).is_file():

                    cursor = conn.execute(

                        "UPDATE albums SET cover_path=? WHERE id=? "

                        "AND (cover_path IS NULL OR cover_path='')",

                        (saved_path, album_id),

                    )

                    if cursor.rowcount:

                        status = "found"

                        found += 1

                    else:

                        # Local cover repair may finish concurrently; never replace it.

                        status = "skipped"

                else:

                    status = "miss"

                    misses += 1

                conn.execute(

                    "INSERT INTO cover_lookup_cache(album_id, checked_at, status, provider) "

                    "VALUES (?, ?, ?, 'MusicBrainz/Cover Art Archive') "

                    "ON CONFLICT(album_id) DO UPDATE SET checked_at=excluded.checked_at, "

                    "status=excluded.status, provider=excluded.provider",

                    (album_id, time.time(), status),

                )

                conn.commit()

                processed += 1

                self.signals.progress.emit(processed, total, f"{artist} — {album}")

            self.signals.finished.emit(found, misses, processed, self.cancel_event.is_set())

        except Exception as exc:

            self.signals.error.emit(str(exc))

        finally:

            if conn:

                conn.close()





# ============================================================================

# DB-ВЫБОРКИ

# ============================================================================





# ============================================================================

# ВСПОМОГАТЕЛЬНЫЕ ВИДЖЕТЫ

# ============================================================================





# ============================================================================

# САЙДБАР

# ============================================================================





class Sidebar(QFrame):

    home_clicked = pyqtSignal()

    tracks_clicked = pyqtSignal()

    artists_clicked = pyqtSignal()

    genres_clicked = pyqtSignal()

    playlists_clicked = pyqtSignal()

    collection_clicked = pyqtSignal()

    history_clicked = pyqtSignal()

    search_clicked = pyqtSignal()

    favorites_clicked = pyqtSignal()

    yearly_recap_clicked = pyqtSignal()

    folder_clicked = pyqtSignal()



    def __init__(self, parent=None, *, lunar=False):

        super().__init__(parent)

        self._lunar = lunar

        self.setObjectName("LunarSidebar" if lunar else "Sidebar")

        self.setFixedWidth(lunar_flow.LAYOUT["sidebar_width"] if lunar else SIDEBAR_WIDTH)



        root = QVBoxLayout(self)

        root.setContentsMargins(*(12, 16, 12, 14) if lunar else (18, 20, 18, 18))

        root.setSpacing(3)



        logo_row = QHBoxLayout()

        logo_row.setContentsMargins(5, 0, 0, 0)

        logo = QLabel()

        logo.setObjectName("LogoMark")

        logo.setFixedSize(34, 34)

        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)

        logo_candidates = [

            Path(__file__).resolve().parent / "assets" / "local_music_moon.png",

            Path(sys.executable).resolve().parent / "assets" / "local_music_moon.png",

        ]

        logo_source = next((p for p in logo_candidates if p.is_file()), None)

        if logo_source is not None:

            logo_pixmap = QPixmap(str(logo_source))

            if not logo_pixmap.isNull():

                logo.setPixmap(logo_pixmap.scaled(

                    30, 30,

                    Qt.AspectRatioMode.KeepAspectRatio,

                    Qt.TransformationMode.SmoothTransformation,

                ))

        else:

            logo.setText("☾")

        logo_row.addWidget(logo)

        logo_text = QLabel("Music Local" if lunar else "LOCAL MUSIC")

        logo_text.setObjectName("LogoText")

        logo_row.addWidget(logo_text)

        logo_row.addStretch()

        root.addLayout(logo_row)



        sub = _lunar_ui_widget(QLabel("Локальная библиотека"), "Локальная библиотека")

        sub.setObjectName("SidebarSub")

        sub.setContentsMargins(40, 0, 0, 0)

        if not lunar:

            root.addWidget(sub)

        else:

            sub.hide()

        root.addSpacing(12)



        home = self._make_button("home", "Главная")

        tracks = self._make_button("tracks", "Композиции")

        artists = self._make_button("artists", "Исполнители")

        genres = self._make_button("genres", "Жанры")

        playlist_button = self._make_button("playlist", "Плейлисты")

        collection = self._make_button("albums", "Альбомы")

        history = self._make_button("history", "История")

        yearly_recap = self._make_button("yearly", "Итоги года")

        search = self._make_button("search", "Поиск")

        favorites = self._make_button("favorites", "Избранное" if lunar else "Любимые треки")

        self.btn_home = home

        self.btn_tracks = tracks

        self.btn_artists = artists

        self.btn_genres = genres

        self.btn_playlists = playlist_button

        self.btn_collection = collection

        self.btn_history = history

        self.btn_yearly = yearly_recap

        self.btn_search = search

        self.btn_favorites = favorites

        root.addWidget(home)

        if lunar:

            root.addWidget(search)

            for title, buttons in (

                ("МЕДИАТЕКА", (tracks, artists, collection, genres, favorites, playlist_button)),

                ("ПРОСЛУШИВАНИЕ", (history, yearly_recap)),

            ):

                root.addSpacing(8)

                caption = QLabel(title)

                caption.setObjectName("SidebarCaption")

                root.addWidget(caption)

                for button in buttons:

                    root.addWidget(button)

            root.addStretch()

            self._marker = QFrame(self)

            self._marker.setObjectName("LunarMarker")

            self._marker.setFixedSize(3, 18)

            self._marker.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

            self._marker.hide()

            self._active_button = None

            self._marker_animation = QPropertyAnimation(self._marker, b"pos", self)

            self._marker_animation.setEasingCurve(QEasingCurve.Type.OutCubic)

            self.set_motion("full")

        else:

            for button in (tracks, artists, collection, genres, favorites, playlist_button, history, yearly_recap, search):

                root.addWidget(button)



        root.addSpacing(10)

        sep_label = QLabel("ПРИЛОЖЕНИЕ" if lunar else "БИБЛИОТЕКА")

        sep_label.setObjectName("SidebarCaption")

        root.addWidget(sep_label)



        folder = self._make_button("folder", "Папка музыки")

        folder.setCheckable(False)

        folder.setAutoExclusive(False)

        self.btn_folder = folder
        _lunar_ui_set(folder, "setText", "Папка музыки")
        _lunar_ui_set(folder, "setToolTip", "Папка музыки")

        root.addWidget(folder)

        self.btn_profile = self._make_button("profile", "Профиль" if lunar else "Данные профиля")

        _lunar_ui_set(self.btn_profile, "setText", "Профиль" if lunar else "Данные профиля")
        _lunar_ui_set(self.btn_profile, "setToolTip", "Профиль" if lunar else "Данные профиля")
        self.btn_profile.setCheckable(False)

        self.btn_profile.setAutoExclusive(False)

        root.addWidget(self.btn_profile)



        self.path_label = _lunar_ui_widget(QLabel("Папка не выбрана"), "Папка не выбрана")

        self.path_label.setObjectName("SidebarPath")

        self.path_label.setWordWrap(True)

        self.path_label.setToolTip("")

        root.addWidget(self.path_label)



        if not lunar:

            root.addStretch(1)



        status = QLabel("Локальный режим" if lunar else "●  offline · локальный режим")

        _lunar_ui_set(status, "setText", "Локальный режим" if lunar else "●  offline · локальный режим")
        status.setObjectName("SidebarStatus")

        root.addWidget(status)



        self.btn_home.clicked.connect(self.home_clicked.emit)

        self.btn_tracks.clicked.connect(self.tracks_clicked.emit)

        self.btn_artists.clicked.connect(self.artists_clicked.emit)

        self.btn_genres.clicked.connect(self.genres_clicked.emit)

        self.btn_playlists.clicked.connect(self.playlists_clicked.emit)

        self.btn_collection.clicked.connect(self.collection_clicked.emit)

        self.btn_history.clicked.connect(self.history_clicked.emit)

        self.btn_yearly.clicked.connect(self.yearly_recap_clicked.emit)

        self.btn_search.clicked.connect(self.search_clicked.emit)

        self.btn_favorites.clicked.connect(self.favorites_clicked.emit)

        self.btn_folder.clicked.connect(self.folder_clicked.emit)



    def _icon_for(self, icon_key: str, active: bool = False) -> QIcon:

        if self._lunar:

            return lunar_flow.icon(icon_key, ACCENT if active else MUTED)

        # Draw icons with Qt primitives rather than SVG so packaged builds do not

        # depend on the optional Qt SVG image plugin.

        pixmap = QPixmap(24, 24)

        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)

        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        color = QColor("#ffdf00" if active else "#a9a9b2")

        painter.setPen(QPen(color, 1.8, Qt.PenStyle.SolidLine,

                            Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))

        painter.setBrush(Qt.BrushStyle.NoBrush)



        if icon_key == "home":

            path = QPainterPath()

            path.moveTo(3, 10.5)

            path.lineTo(12, 3.2)

            path.lineTo(21, 10.5)

            path.moveTo(5.5, 9.5)

            path.lineTo(5.5, 20)

            path.lineTo(18.5, 20)

            path.lineTo(18.5, 9.5)

            path.moveTo(9.5, 20)

            path.lineTo(9.5, 14)

            path.lineTo(14.5, 14)

            path.lineTo(14.5, 20)

            painter.drawPath(path)

        elif icon_key in {"tracks", "playlist"}:

            for y in (5, 11, 17):

                painter.drawLine(4, y, 15, y)

            if icon_key == "playlist":

                painter.drawLine(19, 10, 19, 19)

                painter.drawEllipse(QRectF(15, 17, 4, 4))

        elif icon_key == "artists":

            painter.drawEllipse(QRectF(8, 3, 8, 8))

            painter.drawRoundedRect(QRectF(4, 13, 16, 8), 3, 3)

        elif icon_key == "genres":

            for x, height in ((5, 8), (10, 15), (15, 12), (20, 6)):

                painter.drawLine(x, 20, x, 20 - height)

        elif icon_key == "profile":

            painter.drawRoundedRect(QRectF(4, 5, 16, 15), 2, 2)

            painter.drawLine(8, 10, 16, 10)

            painter.drawLine(10, 15, 14, 15)

        elif icon_key == "albums":

            painter.drawRoundedRect(QRectF(4, 4, 13, 13), 2.2, 2.2)

            painter.drawRoundedRect(QRectF(8, 8, 13, 13), 2.2, 2.2)

        elif icon_key == "history":

            painter.drawEllipse(QRectF(3, 3, 18, 18))

            painter.drawLine(12, 7, 12, 12)

            painter.drawLine(12, 12, 16, 14)

        elif icon_key == "yearly":

            star = QPainterPath()

            star.moveTo(12, 2.5)

            star.lineTo(14.4, 8.7)

            star.lineTo(21, 9.1)

            star.lineTo(16, 13.4)

            star.lineTo(17.6, 20.5)

            star.lineTo(12, 16.7)

            star.lineTo(6.4, 20.5)

            star.lineTo(8, 13.4)

            star.lineTo(3, 9.1)

            star.lineTo(9.6, 8.7)

            star.closeSubpath()

            painter.drawPath(star)

        elif icon_key == "favorites":

            heart = QPainterPath()

            heart.moveTo(12, 20)

            heart.cubicTo(8, 17, 3, 13, 3, 8)

            heart.cubicTo(3, 3, 9, 2, 12, 7)

            heart.cubicTo(15, 2, 21, 3, 21, 8)

            heart.cubicTo(21, 13, 16, 17, 12, 20)

            painter.drawPath(heart)

        elif icon_key == "search":

            painter.drawEllipse(QRectF(4, 4, 13.5, 13.5))

            painter.drawLine(16, 16, 21, 21)

        elif icon_key == "folder":

            path = QPainterPath()

            path.moveTo(3, 7.5)

            path.lineTo(3, 18)

            path.quadTo(3, 20, 5, 20)

            path.lineTo(19, 20)

            path.quadTo(21, 20, 21, 18)

            path.lineTo(21, 9.5)

            path.quadTo(21, 7.5, 19, 7.5)

            path.lineTo(12, 7.5)

            path.lineTo(10, 5.5)

            path.lineTo(5, 5.5)

            path.quadTo(3, 5.5, 3, 7.5)

            painter.drawPath(path)

            painter.drawLine(3, 10, 21, 10)

        painter.end()

        return QIcon(pixmap)



    def _make_button(self, icon_key: str, title: str) -> QToolButton:

        button = QToolButton()

        button.setObjectName("SideButton")

        button.setText(title)

        button.setIcon(self._icon_for(icon_key))

        button.setProperty("iconKey", icon_key)

        button.setCheckable(True)

        button.setAutoExclusive(True)

        button.setFocusPolicy(Qt.FocusPolicy.TabFocus)

        button.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

        button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)

        button.setIconSize(QSize(20, 20))

        button.setMinimumHeight(32 if self._lunar else 36)

        button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        button.setFont(QFont("Segoe UI", 12))

        button.setToolTip(title)

        button.toggled.connect(lambda checked, b=button, key=icon_key: b.setIcon(self._icon_for(key, checked)))

        return button



    def set_active(self, button: Optional[QToolButton]) -> None:

        for candidate in (

            self.btn_home,

            self.btn_tracks,

            self.btn_artists,

            self.btn_genres,

            self.btn_playlists,

            self.btn_collection,

            self.btn_history,

            self.btn_yearly,

            self.btn_search,

            self.btn_favorites,

        ):

            candidate.blockSignals(True)

            if self._lunar:

                # Qt's auto-exclusive button cannot clear itself when it is the only selected button.

                candidate.setAutoExclusive(False)

            candidate.setChecked(candidate is button)

            if self._lunar:

                candidate.setAutoExclusive(True)

            candidate.blockSignals(False)

            if self._lunar:

                candidate.setIcon(self._icon_for(candidate.property("iconKey"), candidate is button))

                if candidate is not button and candidate.hasFocus():

                    candidate.clearFocus()

        if self._lunar:

            self._active_button = button

            self._position_marker(animate=True)



    def set_motion(self, mode) -> None:

        self._marker_animation.stop()

        self._marker_animation.setDuration(lunar_flow.MOTION["navigation_ms"] if mode == "full" else 0)

        self._position_marker()



    def _position_marker(self, animate=False) -> None:

        button = self._active_button

        if button is None or not self.isVisible():

            self._marker.hide()

            return

        target = QPoint(button.x(), button.y() + (button.height() - self._marker.height()) // 2)

        self._marker_animation.stop()

        if animate and self._marker.isVisible() and self._marker_animation.duration():

            self._marker_animation.setStartValue(self._marker.pos())

            self._marker_animation.setEndValue(target)

            self._marker_animation.start()

        else:

            self._marker.move(target)

        self._marker.show()

        self._marker.raise_()



    def resizeEvent(self, event) -> None:

        super().resizeEvent(event)

        if self._lunar:

            self._position_marker()



    def showEvent(self, event) -> None:

        super().showEvent(event)

        if self._lunar:

            self._position_marker()



    def set_music_path(self, path: Optional[Path]) -> None:

        text = str(path) if path else "Папка не выбрана"

        self.path_label.setText((path.name or text) if path else text)

        self.path_label.setToolTip(text)





# ============================================================================

# ПОИСК В ВЕРХНЕЙ ПАНЕЛИ

# ============================================================================





class SearchHeader(QWidget):

    submitted = pyqtSignal(str)

    text_changed = pyqtSignal(str)



    def __init__(self, parent=None):

        super().__init__(parent)

        root = QHBoxLayout(self)

        root.setContentsMargins(28, 16, 28, 8)

        root.setSpacing(12)



        self.icon = QLabel("⌕")

        self.icon.setObjectName("SearchIcon")

        self.icon.setFixedWidth(30)

        self.icon.setAlignment(Qt.AlignmentFlag.AlignCenter)

        root.addWidget(self.icon)



        self.edit = QLineEdit()

        self.edit.setObjectName("SearchField")

        _lunar_ui_set(self.edit, 'setPlaceholderText', "Поиск по трекам, исполнителям, альбомам и жанрам")

        self.edit.setClearButtonEnabled(True)

        self.edit.setFixedHeight(52)

        root.addWidget(self.edit, 1)



        self.status = QLabel("")

        self.status.setObjectName("HeaderStatus")

        root.addWidget(self.status)



        self._timer = QTimer(self)

        self._timer.setSingleShot(True)

        self._timer.setInterval(220)

        self._timer.timeout.connect(lambda: self.submitted.emit(self.edit.text().strip()))

        self.edit.textChanged.connect(self._on_changed)

        self.edit.returnPressed.connect(lambda: self.submitted.emit(self.edit.text().strip()))



    def _on_changed(self, text: str) -> None:

        self.text_changed.emit(text)

        self._timer.start()



    def clear(self) -> None:

        self.edit.clear()





# ============================================================================

# СОРТИРОВКА

# ============================================================================





class SortBar(QWidget):

    changed = pyqtSignal(str, bool)



    def __init__(self, items: list[str], parent=None):

        super().__init__(parent)

        root = QHBoxLayout(self)

        root.setContentsMargins(0, 0, 0, 0)

        root.setSpacing(8)



        self.combo = QComboBox()

        self.combo.setObjectName("Combo")

        self.combo.addItems(items)

        self.combo.setMinimumWidth(162)

        root.addWidget(self.combo)



        self.direction = IconButton("↑", 48, "По возрастанию / по убыванию", True)

        root.addWidget(self.direction)



        self.combo.currentTextChanged.connect(self._emit)

        self.direction.toggled.connect(self._emit)



    def _emit(self) -> None:

        self.direction.setText("↓" if self.direction.isChecked() else "↑")

        self.changed.emit(self.combo.currentText(), self.direction.isChecked())



    def current(self) -> tuple[str, bool]:

        return self.combo.currentText(), self.direction.isChecked()





# ============================================================================

# СТРОКА ТРЕКА

# ============================================================================





class TrackRow(QWidget):

    clicked = pyqtSignal(int)

    favorite_changed = pyqtSignal(int, bool)

    playlist_requested = pyqtSignal(object)

    artist_clicked = pyqtSignal(str)

    album_clicked = pyqtSignal(int, str)



    def __init__(self, index: int, track: dict, music_folder: Path, parent=None):

        super().__init__(parent)

        self.index = index

        self.track = track

        self.music_folder = music_folder

        self.playing = False

        self.cover_requested = False

        self.setObjectName("TrackRow")

        self.setProperty("playing", False)

        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        self.setFixedHeight(TRACK_ROW_HEIGHT)



        root = QHBoxLayout(self)

        root.setContentsMargins(10, 6, 16, 6)

        root.setSpacing(12)



        self.num = QLabel(str(index + 1))

        self.num.setObjectName("RowNum")

        self.num.setFixedWidth(28)

        self.num.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        root.addWidget(self.num)



        self.cover = AsyncCover(46, 8)

        root.addWidget(self.cover)



        text_col = QVBoxLayout()

        text_col.setContentsMargins(0, 2, 0, 2)

        text_col.setSpacing(2)

        title = ElidedLabel(safe_text(track.get("track_name"), "Неизвестный трек"))

        title_font = QFont("Segoe UI", 10)

        title_font.setWeight(QFont.Weight.DemiBold)

        title.setFont(title_font)

        self.title = title

        text_col.addWidget(title)



        artist = ClickableElidedLabel(safe_text(track.get("track_artist") or track.get("artist"), "Неизвестный исполнитель"), MUTED)

        artist.setFont(QFont("Segoe UI", 9))

        self.artist = artist

        artist.clicked.connect(lambda: self.artist_clicked.emit(self.artist.full_text()))

        text_col.addWidget(artist)

        root.addLayout(text_col, 6)



        self.album = ClickableElidedLabel(safe_text(track.get("album"), "—"), DIM)

        self.album.setFont(QFont("Segoe UI", 9))

        self.album.setMinimumWidth(150)

        self.album.clicked.connect(lambda: self.album_clicked.emit(int(self.track.get("album_id") or 0), self.album.full_text()))

        root.addWidget(self.album, 4)



        self.favorite_button = IconButton(

            "♥" if track.get("favorite") else "♡",

            56,

            "Убрать из избранного" if track.get("favorite") else "Добавить в избранное",

            checkable=True,

        )

        self.favorite_button.setObjectName("TrackFavoriteButton")

        self.favorite_button.setChecked(bool(track.get("favorite")))

        self.favorite_button.setFont(QFont("Segoe UI Symbol", 32))

        self.favorite_button.clicked.connect(self._toggle_favorite)

        root.addWidget(self.favorite_button)



        self.duration = QLabel(format_ms(track.get("duration_ms")))

        self.duration.setObjectName("RowDuration")

        self.duration.setFixedWidth(64)

        self.duration.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        root.addWidget(self.duration)



        # Compact metadata: title, artist, album and duration only.

        for child in (

            self.num,

            self.cover,

            self.title,

            self.duration,

        ):

            child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)



    def _toggle_favorite(self) -> None:

        value = self.favorite_button.isChecked()

        self.favorite_button.setText("♥" if value else "♡")

        _lunar_ui_set(self.favorite_button, 'setToolTip', "Убрать из избранного" if value else "Добавить в избранное")

        self.favorite_changed.emit(int(self.track.get("id") or 0), value)



    def set_favorite(self, value: bool) -> None:

        value = bool(value)

        self.track["favorite"] = value

        self.favorite_button.blockSignals(True)

        self.favorite_button.setChecked(value)

        self.favorite_button.setText("♥" if value else "♡")

        _lunar_ui_set(self.favorite_button, 'setToolTip', "Убрать из избранного" if value else "Добавить в избранное")

        self.favorite_button.blockSignals(False)



    def _resolved_cover(self) -> str:

        cover = self.track.get("cover_path") or ""

        return cover if is_valid_cover_file(cover) else ""



    def ensure_cover(self) -> None:

        if self.cover_requested:

            return

        self.cover_requested = True

        audio_path = resolve_track_path(self.track, self.music_folder)

        self.cover.load_track(audio_path, self._resolved_cover())



    def set_playing(self, state: bool) -> None:

        state = bool(state)

        if self.playing == state:

            return

        self.playing = state

        self.setProperty("playing", state)

        self.num.setText("▶" if state else str(self.index + 1))

        self.title.set_color(ACCENT if state else TEXT)

        self.style().unpolish(self)

        self.style().polish(self)

        self.update()



    def contextMenuEvent(self, event) -> None:

        path = resolve_track_path(self.track, self.music_folder)

        menu = QMenu(self)

        play = menu.addAction(_lunar_ui_tr("▶  Играть"))

        add_playlist = menu.addAction(_lunar_ui_tr("Добавить в плейлист…"))

        menu.addSeparator()

        copy_path = menu.addAction(_lunar_ui_tr("Копировать путь"))

        open_folder = menu.addAction(_lunar_ui_tr("Открыть папку"))

        menu.addSeparator()

        chosen = menu.exec(event.globalPos())

        if chosen == play:

            self.clicked.emit(self.index)

        elif chosen == add_playlist:

            self.playlist_requested.emit(self.track)

        elif chosen == copy_path:

            QApplication.clipboard().setText(path)

        elif chosen == open_folder:

            from PyQt6.QtGui import QDesktopServices

            folder = str(Path(path).parent) if path else ""

            if folder:

                QDesktopServices.openUrl(QUrl.fromLocalFile(folder))

        super().contextMenuEvent(event)



    def mousePressEvent(self, event) -> None:

        if event.button() == Qt.MouseButton.LeftButton:

            self.clicked.emit(self.index)

        super().mousePressEvent(event)



    def mouseDoubleClickEvent(self, event) -> None:

        if event.button() == Qt.MouseButton.LeftButton:

            self.clicked.emit(self.index)

        super().mouseDoubleClickEvent(event)



    def keyPressEvent(self, event) -> None:

        if event.key() in (

            Qt.Key.Key_Return,

            Qt.Key.Key_Enter,

            Qt.Key.Key_Space,

        ):

            self.clicked.emit(self.index)

            event.accept()

            return

        super().keyPressEvent(event)





class TrackList(QWidget):

    track_clicked = pyqtSignal(int)

    favorite_changed = pyqtSignal(int, bool)

    playlist_requested = pyqtSignal(object)

    artist_clicked = pyqtSignal(str)

    album_clicked = pyqtSignal(int, str)



    def __init__(self, music_folder: Path, parent=None):

        super().__init__(parent)

        self.music_folder = music_folder

        self.tracks: list[dict] = []

        self.rows: list[TrackRow] = []

        self.loaded = 0

        self.playing_path = ""

        self.batch = TRACK_BATCH



        root = QVBoxLayout(self)

        root.setContentsMargins(0, 0, 0, 0)

        root.setSpacing(2)

        self.container = root

        self.container.addStretch(1)



    def set_tracks(self, tracks: list[dict]) -> None:

        self.tracks = list(tracks or [])

        self._clear_rows()

        self.loaded = 0

        self._append_batch()



    def _clear_rows(self) -> None:

        for row in self.rows:

            row.setParent(None)

            row.deleteLater()

        self.rows.clear()



    def _append_batch(self) -> None:

        if self.loaded >= len(self.tracks):

            return

        end = min(len(self.tracks), self.loaded + self.batch)

        for index in range(self.loaded, end):

            row = TrackRow(index, self.tracks[index], self.music_folder, self)

            row.clicked.connect(self.track_clicked.emit)

            row.favorite_changed.connect(self.favorite_changed.emit)

            row.artist_clicked.connect(self.artist_clicked.emit)

            row.playlist_requested.connect(self.playlist_requested.emit)

            row.album_clicked.connect(self.album_clicked.emit)

            if self.playing_path:

                row.set_playing(self.tracks[index].get("file_path") == self.playing_path)

            self.container.insertWidget(self.container.count() - 1, row)

            self.rows.append(row)

        self.loaded = end



    def maybe_load_more(self, scroll_value: int, maximum: int) -> None:

        if self.loaded >= len(self.tracks):

            return

        if maximum <= 0 or maximum - scroll_value < 900:

            self._append_batch()



    def load_visible_covers(self, scroll_value: int, viewport_height: int) -> None:

        if not self.rows:

            return

        first = max(0, scroll_value // max(1, TRACK_ROW_HEIGHT) - 4)

        count = viewport_height // TRACK_ROW_HEIGHT + 10

        last = min(len(self.rows), first + count)

        for row in self.rows[first:last]:

            row.ensure_cover()



    def set_playing_path(self, path: Optional[str]) -> None:

        self.playing_path = path or ""

        for row in self.rows:

            row.set_playing(bool(self.playing_path and row.track.get("file_path") == self.playing_path))



    def resizeEvent(self, event) -> None:

        super().resizeEvent(event)

        QTimer.singleShot(0, lambda: self.load_visible_covers(0, self.height()))





# ============================================================================

# КАРТОЧКА АЛЬБОМА

# ============================================================================





class AlbumCard(QFrame):

    clicked = pyqtSignal(int)

    artist_clicked = pyqtSignal(str)

    play_requested = pyqtSignal(int)



    def __init__(self, album: dict, parent=None):

        super().__init__(parent)

        self.album_id = int(album["id"])

        self.setObjectName("AlbumCard")

        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        self.setFixedSize(ALBUM_CARD_WIDTH, ALBUM_CARD_HEIGHT)



        root = QVBoxLayout(self)

        root.setContentsMargins(10, 10, 10, 12)

        root.setSpacing(8)



        cover_wrap = QWidget()

        cover_wrap.setFixedSize(ALBUM_COVER_SIZE, ALBUM_COVER_SIZE)

        cover_wrap.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        cover_layout = QVBoxLayout(cover_wrap)

        cover_layout.setContentsMargins(0, 0, 0, 0)

        self.cover = AsyncCover(ALBUM_COVER_SIZE, 14, cover_wrap)

        cover_layout.addWidget(self.cover)



        self.play_button = IconButton("▶", 52, "Играть альбом", parent=cover_wrap)

        self.play_button.setObjectName("AlbumPlayButton")

        self.play_button.setVisible(False)

        self._play_target_visible = False

        self._play_opacity = QGraphicsOpacityEffect(self.play_button)

        self._play_opacity.setOpacity(0.0)

        self.play_button.setGraphicsEffect(self._play_opacity)

        self._play_animation = QPropertyAnimation(self._play_opacity, b"opacity", self)

        self._play_animation.setDuration(140)

        self._play_animation.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._play_animation.finished.connect(self._finish_play_visibility)

        self.play_button.move(ALBUM_COVER_SIZE - 60, ALBUM_COVER_SIZE - 60)

        self.play_button.clicked.connect(lambda: self.play_requested.emit(self.album_id))

        root.addWidget(cover_wrap, alignment=Qt.AlignmentFlag.AlignHCenter)

        self.cover_wrap = cover_wrap



        self.title = ElidedLabel(safe_text(album.get("album"), "Без названия"))

        title_font = QFont("Segoe UI", 10)

        title_font.setWeight(QFont.Weight.DemiBold)

        self.title.setFont(title_font)

        self.title.setFixedHeight(20)

        self.title.setAlignment(

            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter

        )

        self.title.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        root.addWidget(self.title)



        artist = safe_text(album.get("artist"), "Неизвестный исполнитель")

        year = album.get("year")

        count = int(album.get("track_count") or 0)

        suffix = []

        if year:

            suffix.append(str(year))

        suffix.append(f"{count} тр." if count else "нет треков")

        listened_ms = int(album.get("listened_ms") or 0)

        if listened_ms > 0:

            suffix.append(f"слушали {format_listening_ms(listened_ms)}")

        self.subtitle = ClickableElidedLabel(

            f"{artist}  •  " + "  •  ".join(suffix),

            MUTED,

            compact=True,

        )

        self.subtitle.setFont(QFont("Segoe UI", 9))

        self.subtitle.setFixedHeight(20)

        self.subtitle.setAlignment(

            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter

        )

        self.subtitle.clicked.connect(lambda: self.artist_clicked.emit(artist))

        root.addWidget(self.subtitle)



        self.cover_path = album.get("cover_path") or ""

        self.sample_track_path = str(album.get("sample_track_path") or "")

        self.cover_requested = False



    def ensure_cover(self) -> None:

        if self.cover_requested:

            return

        self.cover_requested = True

        path = self.cover_path if is_valid_cover_file(self.cover_path) else ""

        if self.sample_track_path and Path(self.sample_track_path).is_file():

            self.cover.load_track(self.sample_track_path, path)

        else:

            self.cover.load(path)



    def set_play_visible(self, visible: bool) -> None:

        visible = bool(visible)

        self._play_target_visible = visible

        current_opacity = self._play_opacity.opacity()

        self._play_animation.stop()



        if visible:

            if not self.play_button.isVisible():

                self.play_button.setVisible(True)

            if current_opacity >= 0.999:

                return

            self._play_animation.setStartValue(current_opacity)

            self._play_animation.setEndValue(1.0)

        else:

            if not self.play_button.isVisible():

                return

            if current_opacity <= 0.001:

                self.play_button.setVisible(False)

                return

            self._play_animation.setStartValue(current_opacity)

            self._play_animation.setEndValue(0.0)



        self._play_animation.start()



    def _finish_play_visibility(self) -> None:

        if not self._play_target_visible and self._play_opacity.opacity() <= 0.01:

            self.play_button.setVisible(False)



    def mousePressEvent(self, event) -> None:

        if event.button() == Qt.MouseButton.LeftButton:

            self.clicked.emit(self.album_id)

        super().mousePressEvent(event)



    def keyPressEvent(self, event) -> None:

        if event.key() in (

            Qt.Key.Key_Return,

            Qt.Key.Key_Enter,

            Qt.Key.Key_Space,

        ):

            self.clicked.emit(self.album_id)

            event.accept()

            return

        super().keyPressEvent(event)



    def enterEvent(self, event) -> None:

        self.play_button.setVisible(True)

        super().enterEvent(event)



    def leaveEvent(self, event) -> None:

        # Child widgets can briefly receive the pointer while the user moves

        # over the artwork. Defer hiding until the pointer is confirmed outside

        # the whole card; this prevents enter/leave churn and visible flicker.

        QTimer.singleShot(45, self._sync_hover_controls)

        super().leaveEvent(event)



    def _sync_hover_controls(self) -> None:

        pointer = self.mapFromGlobal(QCursor.pos())

        self.set_play_visible(self.isVisible() and self.rect().contains(pointer))





# ============================================================================

# БЛОК «СЕЙЧАС ИГРАЕТ»

# ============================================================================





class NowPlayingHero(QFrame):

    open_album_requested = pyqtSignal()

    artist_clicked = pyqtSignal(str)

    open_folder_requested = pyqtSignal()



    def __init__(self, parent=None):

        super().__init__(parent)

        self.setObjectName("NowPlayingHero")

        self.setMinimumHeight(222)

        self.setMaximumHeight(222)



        root = QHBoxLayout(self)

        root.setContentsMargins(24, 18, 26, 18)

        root.setSpacing(24)



        self.cover = AsyncCover(186, 16)

        root.addWidget(self.cover, alignment=Qt.AlignmentFlag.AlignVCenter)



        info = QVBoxLayout()

        info.setContentsMargins(0, 6, 0, 6)

        info.setSpacing(5)



        self.caption = _lunar_ui_widget(QLabel("ВЫБРАННЫЙ ТРЕК"), "ВЫБРАННЫЙ ТРЕК")

        self.caption.setObjectName("AccentCaption")

        self._is_playing = False

        info.addWidget(self.caption)



        self.title = _lunar_ui_widget(QLabel("Ничего не играет"), "Ничего не играет")

        self.title.setObjectName("HeroTitle")

        self.title.setWordWrap(True)

        info.addWidget(self.title)



        self.artist = ClickableElidedLabel("—", "#f0f0f3")

        self.artist.setObjectName("HeroArtist")

        self.artist.clicked.connect(lambda: self.artist_clicked.emit(self.artist.full_text()))

        info.addWidget(self.artist)



        self.album = _lunar_ui_widget(ClickableElidedLabel("Альбом: —", "#b1b1b5"), "Альбом: —")

        self.album.setObjectName("HeroMeta")

        self.album.clicked.connect(self.open_album_requested.emit)

        info.addWidget(self.album)



        self.meta = _lunar_ui_widget(QLabel("Жанр: —  •  Год: —  •  Длительность: —"), "Жанр: —  •  Год: —  •  Длительность: —")

        self.meta.setObjectName("HeroMetaSecondary")

        info.addWidget(self.meta)



        path_row = QHBoxLayout()

        path_row.setSpacing(8)

        self.open_album = _lunar_ui_widget(QPushButton("Открыть альбом"), "Открыть альбом")

        self.open_album.setObjectName("GhostButton")

        self.open_album.clicked.connect(self.open_album_requested.emit)

        path_row.addWidget(self.open_album)

        self.open_folder = _lunar_ui_widget(QPushButton("Открыть папку"), "Открыть папку")

        self.open_folder.setObjectName("GhostButton")

        self.open_folder.clicked.connect(self.open_folder_requested.emit)

        path_row.addWidget(self.open_folder)

        path_row.addStretch()

        info.addLayout(path_row)

        info.addStretch()



        root.addLayout(info, 1)



    def set_playing(self, playing: bool) -> None:

        playing = bool(playing)

        if self._is_playing == playing:

            return

        self._is_playing = playing

        _lunar_ui_set(self.caption, 'setText', "СЕЙЧАС ИГРАЕТ" if playing else "ВЫБРАННЫЙ ТРЕК")



    def set_track(self, track: Optional[dict]) -> None:

        if not track:

            self.set_playing(False)

            _lunar_ui_set(self.title, 'setText', "Ничего не играет")

            self.artist.setText("—")

            _lunar_ui_set(self.album, 'setText', "Альбом: —")

            _lunar_ui_set(self.meta, 'setText', "Жанр: —  •  Год: —  •  Длительность: —")

            self.cover.reset()

            return

        self.title.setText(safe_text(track.get("track_name"), "Неизвестный трек"))

        self.artist.setText(safe_text(track.get("track_artist") or track.get("artist"), "Неизвестный исполнитель"))

        self.album.setText(f"Альбом: {safe_text(track.get('album'), '—')}")

        self.meta.setText(

            f"Жанр: {safe_text(track.get('genre'), 'Разное')}  •  "

            f"Год: {track.get('year') or '—'}  •  "

            f"Длительность: {format_ms(track.get('duration_ms'))}"

        )

        cover = track.get("cover_path") or ""

        fallback = cover if is_valid_cover_file(cover) else ""

        audio_path = str(track.get("file_path") or "")

        if audio_path and Path(audio_path).is_file():

            self.cover.load_track(audio_path, fallback)

        else:

            self.cover.load(fallback)





# ============================================================================

# ДОМАШНЯЯ СТРАНИЦА

# ============================================================================





class AlbumQuerySignals(QObject):

    finished = pyqtSignal(int, object, str)





class AlbumQueryTask(QRunnable):

    """Loads album summaries from SQLite without blocking the Qt UI thread."""



    def __init__(self, generation: int, sort_mode: str, reverse: bool):

        super().__init__()

        self.generation = generation

        self.sort_mode = sort_mode

        self.reverse = reverse

        self.signals = AlbumQuerySignals()

        self.setAutoDelete(True)



    def run(self) -> None:

        try:

            albums = fetch_albums(self.sort_mode, self.reverse)

            self.signals.finished.emit(self.generation, albums, "")

        except Exception as exc:

            self.signals.finished.emit(self.generation, [], str(exc))





class HomePage(QWidget):

    album_selected = pyqtSignal(int)

    artist_selected = pyqtSignal(str)

    album_play_requested = pyqtSignal(int)

    play_all = pyqtSignal()

    shuffle_all = pyqtSignal()

    sort_changed = pyqtSignal(str, bool)

    online_cover_search_requested = pyqtSignal()



    def __init__(self, parent=None):

        super().__init__(parent)

        self._albums: list[dict] = []

        self.cards: list[AlbumCard] = []

        self._loaded_once = False

        self._created = 0

        self._columns = 1

        self._query_generation = 0

        self._query_in_progress = False

        self._query_task = None

        self._sort_mode = "Количество треков"

        self._reverse = True

        self._cover_update_timer = QTimer(self)

        self._cover_update_timer.setSingleShot(True)

        self._cover_update_timer.setInterval(24)

        self._cover_update_timer.timeout.connect(self._update_visible_covers)



        root = QVBoxLayout(self)

        root.setContentsMargins(28, 8, 28, 22)

        root.setSpacing(15)



        heading = QHBoxLayout()

        title_box = QVBoxLayout()

        title_box.setSpacing(2)

        title = _lunar_ui_widget(QLabel("Альбомы"), "Альбомы")

        title.setObjectName("PageTitle")

        title_box.addWidget(title)

        self.count = _lunar_ui_widget(QLabel("Загрузка альбомов…"), "Загрузка альбомов…")

        self.count.setObjectName("MutedText")

        title_box.addWidget(self.count)

        heading.addLayout(title_box)

        heading.addStretch()



        self.sort = SortBar(["Исполнитель", "Название", "Год", "Количество треков"])

        self.sort.combo.blockSignals(True)

        self.sort.direction.blockSignals(True)

        self.sort.combo.setCurrentText("Количество треков")

        self.sort.direction.setChecked(True)

        self.sort.direction.setText("↓")

        self.sort.direction.blockSignals(False)

        self.sort.combo.blockSignals(False)

        self.sort.changed.connect(self.sort_changed.emit)

        heading.addWidget(self.sort)



        self.online_covers_button = _lunar_ui_widget(QPushButton("Обложки онлайн"), "Обложки онлайн")

        self.online_covers_button.setObjectName("GhostButton")

        self.online_covers_button.setToolTip(

            "Найти изображения для альбомов без локальных обложек. Поиск выполняется только по нажатию."

        )

        self.online_covers_button.clicked.connect(self.online_cover_search_requested.emit)

        heading.addWidget(self.online_covers_button)



        shuffle = PlayerModeButton("shuffle")

        shuffle.setCheckable(False)

        _lunar_ui_set(shuffle, 'setToolTip', "Перемешать всю библиотеку")

        shuffle.clicked.connect(self.shuffle_all.emit)

        heading.addWidget(shuffle)



        listen = _lunar_ui_widget(QPushButton("▶  Слушать всё"), "▶  Слушать всё")

        listen.setObjectName("AccentButton")

        listen.clicked.connect(self.play_all.emit)

        heading.addWidget(listen)

        root.addLayout(heading)



        self.now = NowPlayingHero()

        self.now.setVisible(False)

        root.addWidget(self.now)



        section = _lunar_ui_widget(QLabel("Альбомы"), "Альбомы")

        section.setObjectName("SectionTitle")

        root.addWidget(section)



        self.empty = QLabel("")

        self.empty.setObjectName("EmptyState")

        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.empty.setWordWrap(True)

        self.empty.setVisible(False)

        root.addWidget(self.empty, 1)



        self.scroll = QScrollArea()

        self.scroll.setObjectName("ScrollArea")

        self.scroll.setWidgetResizable(True)

        self.scroll.setFrameShape(QFrame.Shape.NoFrame)

        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self.grid_widget = QWidget()

        self.grid = QGridLayout(self.grid_widget)

        self.grid.setContentsMargins(4, 4, 4, 20)

        self.grid.setHorizontalSpacing(20)

        self.grid.setVerticalSpacing(20)

        self.grid.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter)

        self.scroll.setWidget(self.grid_widget)

        root.addWidget(self.scroll, 1)



        self.scroll.verticalScrollBar().valueChanged.connect(

            lambda _v: self._cover_update_timer.start()

        )

        self._relayout_timer = QTimer(self)

        self._relayout_timer.setSingleShot(True)

        self._relayout_timer.setInterval(160)

        self._relayout_timer.timeout.connect(self._relayout)



    def load_albums(self, mode="Количество треков", reverse=True) -> None:

        self._loaded_once = True

        self._sort_mode = mode

        self._reverse = bool(reverse)

        self._query_generation += 1

        generation = self._query_generation

        self._query_in_progress = True

        _lunar_ui_set(self.count, 'setText', "Загружаем альбомы…")

        if self._albums:

            self.empty.hide()

            self.scroll.show()

        else:

            _lunar_ui_set(self.empty, 'setText', "Загружаем альбомы…")

            self.empty.show()

            self.scroll.hide()



        # SQLite aggregation is now off the UI thread. Stale query results are

        # discarded when the user changes sorting or a newer refresh is requested.

        task = AlbumQueryTask(generation, mode, self._reverse)

        self._query_task = task

        task.signals.finished.connect(self._albums_loaded)

        QThreadPool.globalInstance().start(task)



    def _albums_loaded(self, generation: int, albums: list, error: str) -> None:

        if generation != self._query_generation:

            return



        self._query_in_progress = False

        self._query_task = None

        if error:

            self.count.setToolTip(error)

            if self._albums:

                self.count.setText(

                    "Не удалось обновить · показана предыдущая версия"

                )

                self.empty.hide()

                self.scroll.show()

            else:

                _lunar_ui_set(self.count, 'setText', "Не удалось загрузить библиотеку")

                self.empty.setText(

                    "Не удалось загрузить альбомы.\n"

                    "Проверь доступность папки с музыкой и запусти сканирование ещё раз."

                )

                self.empty.show()

                self.scroll.hide()

            return



        self.count.setToolTip("")

        self._render_albums(albums)



    def _render_albums(self, albums: list[dict]) -> None:

        self._albums = list(albums)

        self.count.setText(f"{len(self._albums)} альбомов")



        for card in self.cards:

            card.setParent(None)

            card.deleteLater()

        self.cards.clear()

        while self.grid.count():

            item = self.grid.takeAt(0)

            if item.widget():

                item.widget().deleteLater()



        width = max(750, self.scroll.viewport().width())

        self._columns = max(2, min(8, (width - 24) // (ALBUM_CARD_WIDTH + 20)))

        self._created = 0



        if not self._albums:

            self.grid_widget.setMinimumHeight(1)

            self.scroll.verticalScrollBar().setValue(0)

            self.empty.setText(

                "Альбомов пока нет.\n"

                "Добавь музыку в выбранную папку, чтобы они появились здесь."

            )

            self.empty.show()

            self.scroll.hide()

            return



        self.empty.hide()

        self.scroll.show()



        # Reserve the full scroll height without creating a QWidget for every

        # album. Cards are materialized only near the viewport as the user scrolls.

        row_step = ALBUM_CARD_HEIGHT + self.grid.verticalSpacing()

        row_count = (len(self._albums) + self._columns - 1) // self._columns

        margins = self.grid.contentsMargins()

        self.grid_widget.setMinimumHeight(

            max(1, row_count * row_step + margins.top() + margins.bottom())

        )

        self._append_album_batch()

        QTimer.singleShot(0, self._update_visible_covers)



    def _append_album_batch(self) -> None:

        if self._created >= len(self._albums):

            return



        end = min(len(self._albums), self._created + ALBUM_BATCH)

        for pos in range(self._created, end):

            card = AlbumCard(self._albums[pos])

            card.clicked.connect(self.album_selected.emit)

            card.artist_clicked.connect(self.artist_selected.emit)

            card.play_requested.connect(self.album_play_requested.emit)

            self.grid.addWidget(card, pos // self._columns, pos % self._columns)

            self.cards.append(card)

        self._created = end



    def _update_visible_covers(self) -> None:

        if not self._albums:

            return



        bar = self.scroll.verticalScrollBar()

        value = max(0, bar.value())

        viewport_height = max(1, self.scroll.viewport().height())

        row_step = max(1, ALBUM_CARD_HEIGHT + self.grid.verticalSpacing())



        first_row = max(0, value // row_step - 2)

        last_row = (value + viewport_height) // row_step + 3

        # Include a few rows ahead so scrolling does not reveal blank cards.

        needed_end = min(len(self._albums), (last_row + 1) * self._columns)



        if self._created < needed_end:

            # Add one batch per event-loop turn. Dragging the scrollbar far down

            # should not synchronously instantiate thousands of widgets at once.

            before = self._created

            self._append_album_batch()

            if self._created < needed_end and self._created > before:

                self._cover_update_timer.start(0)

                return

            if self._created == before:

                return



        first_index = first_row * self._columns

        last_index = min(self._created, needed_end)

        for card in self.cards[first_index:last_index]:

            card.ensure_cover()



    def set_now_playing(

        self,

        track: Optional[dict],

        playing: Optional[bool] = None,

    ) -> None:

        self.now.set_track(track)

        if playing is not None:

            self.now.set_playing(playing)

        self.now.setVisible(track is not None)



    def _relayout(self) -> None:

        if not self._loaded_once:

            return

        width = max(750, self.scroll.viewport().width())

        columns = max(2, min(8, (width - 24) // (ALBUM_CARD_WIDTH + 20)))

        if columns != self._columns:

            if self._query_in_progress:

                # The upcoming query result will be rendered using the new width.

                return

            # Resizing changes layout, not the album data; avoid another SQLite query.

            self._render_albums(self._albums)



    def resizeEvent(self, event) -> None:

        super().resizeEvent(event)

        self._relayout_timer.start()



    def showEvent(self, event) -> None:

        super().showEvent(event)

        if not self._loaded_once:

            mode, reverse = self.sort.current()

            QTimer.singleShot(0, lambda: self.load_albums(mode, reverse))

        else:

            QTimer.singleShot(0, self._update_visible_covers)





# ============================================================================

# СТРАНИЦА АЛЬБОМА

# ============================================================================





class AlbumPage(QWidget):

    back = pyqtSignal()

    artist_clicked = pyqtSignal(str)

    play_from = pyqtSignal(int)



    def __init__(self, music_folder: Path, parent=None):

        super().__init__(parent)

        self.music_folder = music_folder

        self.album_id: Optional[int] = None

        self.tracks: list[dict] = []



        root = QVBoxLayout(self)

        root.setContentsMargins(28, 8, 28, 22)

        root.setSpacing(15)



        top = QHBoxLayout()

        back = IconButton("←", 40, "Назад")

        back.clicked.connect(self.back.emit)

        top.addWidget(back)

        crumb = _lunar_ui_widget(QLabel("Коллекция  /  Альбом"), "Коллекция  /  Альбом")

        crumb.setObjectName("MutedText")

        top.addWidget(crumb)

        top.addStretch()

        root.addLayout(top)



        self.hero = QFrame()

        self.hero.setObjectName("AlbumHero")

        hero_root = QHBoxLayout(self.hero)

        hero_root.setContentsMargins(24, 20, 26, 20)

        hero_root.setSpacing(22)



        self.cover = AsyncCover(184, 16)

        hero_root.addWidget(self.cover)



        info = QVBoxLayout()

        info.setContentsMargins(0, 4, 0, 4)

        info.setSpacing(5)

        cap = _lunar_ui_widget(QLabel("АЛЬБОМ"), "АЛЬБОМ")

        cap.setObjectName("AccentCaption")

        info.addWidget(cap)

        self.title = _lunar_ui_widget(QLabel("Альбом"), "Альбом")

        self.title.setObjectName("PageTitleLarge")

        self.title.setWordWrap(True)

        info.addWidget(self.title)

        self.artist = ClickableElidedLabel("—", "#f0f0f3")

        self.artist.setObjectName("HeroArtist")

        self.artist.clicked.connect(lambda: self.artist_clicked.emit(self.artist.full_text()))

        info.addWidget(self.artist)

        self.details = QLabel("—")

        self.details.setObjectName("MutedText")

        info.addWidget(self.details)

        info.addStretch()



        actions = QHBoxLayout()

        play = _lunar_ui_widget(QPushButton("▶  Слушать"), "▶  Слушать")

        play.setObjectName("AccentButton")

        play.clicked.connect(lambda: self.play_from.emit(0))

        actions.addWidget(play)

        self.open_folder = _lunar_ui_widget(QPushButton("Открыть папку"), "Открыть папку")

        self.open_folder.setObjectName("GhostButton")

        actions.addWidget(self.open_folder)

        actions.addStretch()

        info.addLayout(actions)

        hero_root.addLayout(info, 1)

        root.addWidget(self.hero)



        header = QHBoxLayout()

        title_tracks = _lunar_ui_widget(QLabel("Треки"), "Треки")

        title_tracks.setObjectName("SectionTitle")

        header.addWidget(title_tracks)

        header.addStretch()

        root.addLayout(header)



        self.scroll = QScrollArea()

        self.scroll.setObjectName("ScrollArea")

        self.scroll.setWidgetResizable(True)

        self.scroll.setFrameShape(QFrame.Shape.NoFrame)

        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self.track_list = TrackList(self.music_folder)

        self.track_list.track_clicked.connect(self.play_from.emit)

        self.scroll.setWidget(self.track_list)

        self.scroll.verticalScrollBar().valueChanged.connect(self._on_scroll)

        root.addWidget(self.scroll, 1)



    def load(self, album_id: int) -> None:

        self.album_id = album_id

        info = fetch_album_info(album_id)

        self.tracks = fetch_album_tracks(album_id)

        if not info:

            _lunar_ui_set(self.title, 'setText', "Альбом не найден")

            self.artist.setText("—")

            self.details.setText("")

            self.cover.reset()

            self.track_list.set_tracks([])

            return



        self.title.setText(info["album"])

        self.artist.setText(info["artist"])

        listened_ms = int(info.get("listened_ms") or 0)

        played_hint = f"  •  прослушано {format_listening_ms(listened_ms)}" if listened_ms else ""

        self.details.setText(

            f"{info.get('year') or 'Год не указан'}  •  {len(self.tracks)} треков{played_hint}"

        )

        cover = info.get("cover_path") or (self.tracks[0].get("cover_path") if self.tracks else "")

        fallback = cover if is_valid_cover_file(cover) else ""

        if self.tracks:

            audio_path = resolve_track_path(self.tracks[0], self.music_folder)

            self.cover.load_track(audio_path, fallback)

        else:

            self.cover.load(fallback)

        self.track_list.set_tracks(self.tracks)

        QTimer.singleShot(0, lambda: self.track_list.load_visible_covers(0, self.scroll.viewport().height()))



        def open_folder() -> None:

            if not self.tracks:

                return

            path = resolve_track_path(self.tracks[0], self.music_folder)

            from PyQt6.QtGui import QDesktopServices

            if path:

                QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(path).parent)))



        try:

            self.open_folder.clicked.disconnect()

        except TypeError:

            pass

        self.open_folder.clicked.connect(open_folder)



    def _on_scroll(self, value: int) -> None:

        bar = self.scroll.verticalScrollBar()

        self.track_list.maybe_load_more(value, bar.maximum())

        self.track_list.load_visible_covers(value, self.scroll.viewport().height())





# ============================================================================

# БИБЛИОТЕКА / ПОИСК

# ============================================================================





class LibraryPage(QWidget):

    track_clicked = pyqtSignal(int)

    play_all = pyqtSignal()

    shuffle_all = pyqtSignal()



    def __init__(self, music_folder: Path, parent=None):

        super().__init__(parent)

        self.setObjectName("LibraryPage")

        self.music_folder = music_folder

        self.results: list[dict] = []

        self.sort_mode = "Название"

        self.reverse = False

        self.genre = None

        self.query = ""

        self.artist = ""

        self._genre_filter_values: dict[str, tuple[str, ...] | None] = {"Все жанры": None}



        root = QVBoxLayout(self)

        root.setContentsMargins(28, 8, 28, 22)

        root.setSpacing(14)



        head = QHBoxLayout()

        title_box = QVBoxLayout()

        title_box.setSpacing(2)

        title = _lunar_ui_widget(QLabel("Треки"), "Треки")

        title.setObjectName("PageTitle")

        self.title_label = title

        title_box.addWidget(title)

        self.count = _lunar_ui_widget(QLabel("Загрузка…"), "Загрузка…")

        self.count.setObjectName("MutedText")

        title_box.addWidget(self.count)

        head.addLayout(title_box)

        head.addStretch()



        self.genre_combo = QComboBox()

        self.genre_combo.setObjectName("Combo")

        self.genre_combo.setMinimumWidth(164)

        self.genre_combo.addItem("Все жанры")

        self.genre_combo.currentTextChanged.connect(self._genre_changed)

        head.addWidget(self.genre_combo)



        self.sort = SortBar(

            [

                "Время прослушивания",

                "Название",

                "Исполнитель",

                "Альбом",

                "Жанр",

                "Год",

                "Длительность",

                "Размер файла",

                "Изменение файла",

            ]

        )

        self.sort.combo.blockSignals(True)

        self.sort.direction.blockSignals(True)

        self.sort.combo.setCurrentText("Название")

        self.sort.direction.setChecked(False)

        self.sort.direction.setText("↑")

        self.sort.direction.blockSignals(False)

        self.sort.combo.blockSignals(False)

        self.sort.changed.connect(self._sort_changed)

        head.addWidget(self.sort)



        shuffle = PlayerModeButton("shuffle")

        shuffle.setCheckable(False)

        _lunar_ui_set(shuffle, 'setToolTip', "Перемешать результат")

        shuffle.clicked.connect(self.shuffle_all.emit)

        head.addWidget(shuffle)



        play = _lunar_ui_widget(QPushButton("▶  Слушать"), "▶  Слушать")

        play.setObjectName("AccentButton")

        play.clicked.connect(self.play_all.emit)

        head.addWidget(play)

        root.addLayout(head)



        columns = QHBoxLayout()

        columns.setContentsMargins(10, 0, 16, 0)

        columns.setSpacing(12)

        for text, width in (

            ("", 28),

            ("", 46),

            ("Название / исполнитель", 0),

            ("Альбом", 0),

            ("", 56),

            ("Длительность", 64),

        ):

            label = QLabel(text)

            label.setObjectName("TableHeader")

            if width:

                label.setFixedWidth(width)

            elif text == "Альбом":

                label.setMinimumWidth(150)

                columns.addWidget(label, 4)

                continue

            columns.addWidget(label, 6 if text == "Название / исполнитель" else 0)

        root.addLayout(columns)



        self.empty = QLabel("")

        self.empty.setObjectName("EmptyState")

        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.empty.setWordWrap(True)

        self.empty.setVisible(False)

        root.addWidget(self.empty, 1)



        self.scroll = QScrollArea()

        self.scroll.setObjectName("ScrollArea")

        self.scroll.setWidgetResizable(True)

        self.scroll.setFrameShape(QFrame.Shape.NoFrame)

        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self.track_list = TrackList(self.music_folder)

        self.track_list.track_clicked.connect(self._clicked)

        self.scroll.setWidget(self.track_list)

        self.scroll.verticalScrollBar().valueChanged.connect(self._on_scroll)

        root.addWidget(self.scroll, 1)



    def _clicked(self, index: int) -> None:

        self.track_clicked.emit(index)



    def reload_genres(self) -> None:

        try:

            genres = genre_display_options(fetch_genres())

        except sqlite3.Error:

            return

        selected = self.genre_combo.currentText()

        self.genre_combo.blockSignals(True)

        self.genre_combo.clear()

        self.genre_combo.addItem("Все жанры")

        self._genre_filter_values = {"Все жанры": None}

        for label, raw_values in genres:

            label = "Все жанры (исходный тег)" if label == "Все жанры" else label

            self.genre_combo.addItem(label)

            self._genre_filter_values[label] = raw_values

        self.genre_combo.setCurrentText(selected)

        self.genre_combo.blockSignals(False)



    def set_filter(self, title: str, *, artist: str = "", genres=None) -> None:

        self.title_label.setText(title)

        self.artist = artist

        self.genre_combo.blockSignals(True)

        label = next((name for name, value in self._genre_filter_values.items() if value == genres), "Все жанры")

        self.genre_combo.setCurrentText(label)

        self.genre_combo.blockSignals(False)



    def refresh(self, query: str | None = None) -> None:

        self._refresh_on_show = False

        if query is not None:

            self.query = query

        self.genre = self._genre_filter_values.get(self.genre_combo.currentText())

        try:

            results = search_tracks(

                self.query,

                self.genre,

                self.sort_mode,

                self.reverse,

                self.music_folder,

                **({"artist": self.artist} if self.artist else {}),

            )

        except Exception as exc:

            self.count.setText("Не удалось загрузить треки")

            self.count.setToolTip(str(exc))

            if self.results:

                self.empty.hide()

                self.scroll.show()

            else:

                self.empty.setText(

                    "Не удалось прочитать музыкальную библиотеку.\n"

                    "Проверь доступность папки с музыкой и запусти сканирование ещё раз."

                )

                self.empty.show()

                self.scroll.hide()

            return



        self.results = list(results or [])

        self.count.setToolTip("")

        self.count.setText(f"{len(self.results)} треков")

        self.track_list.set_tracks(self.results)

        if self.results:

            self.empty.hide()

            self.scroll.show()

        else:

            self.empty.setText(

                "Треки не найдены.\n"

                "Измени поиск или фильтр либо проверь выбранную папку с музыкой."

            )

            self.empty.show()

            self.scroll.hide()

        QTimer.singleShot(0, lambda: self.track_list.load_visible_covers(0, self.scroll.viewport().height()))



    def showEvent(self, event) -> None:

        super().showEvent(event)

        if getattr(self, "_refresh_on_show", False):

            self.refresh()



    def invalidate_results(self) -> None:

        if self.isVisible():

            self.refresh()

        else:

            self._refresh_on_show = True



    def _genre_changed(self, _text: str) -> None:

        self.refresh()



    def _sort_changed(self, mode: str, reverse: bool) -> None:

        self.sort_mode = mode

        self.reverse = reverse

        self.refresh()



    def set_playing(self, path: Optional[str]) -> None:

        self.track_list.set_playing_path(path)



    def _on_scroll(self, value: int) -> None:

        bar = self.scroll.verticalScrollBar()

        self.track_list.maybe_load_more(value, bar.maximum())

        self.track_list.load_visible_covers(value, self.scroll.viewport().height())





# ============================================================================

# ИСТОРИЯ И СТАТИСТИКА ПРОСЛУШИВАНИЯ

# ============================================================================





class ListeningHistoryPage(QWidget):

    """Aggregated listening history: artists first, then their unique tracks."""



    track_activated = pyqtSignal(str)

    artist_clicked = pyqtSignal(str)



    def __init__(self, parent=None):

        super().__init__(parent)

        self.current_artist: Optional[str] = None

        self._row_artists: list[str] = []

        self._row_track_paths: list[str] = []



        root = QVBoxLayout(self)

        root.setContentsMargins(28, 10, 28, 24)

        root.setSpacing(18)



        heading = QHBoxLayout()

        title_box = QVBoxLayout()

        title_box.setSpacing(3)

        self.page_title = QLabel("История прослушивания")

        self.page_title.setObjectName("PageTitle")

        title_box.addWidget(self.page_title)

        self.subtitle = QLabel("Исполнители отсортированы по последнему прослушиванию")

        self.subtitle.setObjectName("MutedText")

        title_box.addWidget(self.subtitle)

        heading.addLayout(title_box)

        heading.addStretch()



        self.back_button = QPushButton("← Все исполнители")

        self.back_button.setObjectName("GhostButton")

        self.back_button.setVisible(False)

        self.back_button.clicked.connect(self._back_to_artists)

        heading.addWidget(self.back_button)



        refresh_button = QPushButton("↻  Обновить")

        refresh_button.setObjectName("GhostButton")

        refresh_button.clicked.connect(self.refresh)

        heading.addWidget(refresh_button)

        root.addLayout(heading)



        metrics = QHBoxLayout()

        metrics.setSpacing(12)

        self.total_time = self._metric_card("ВСЕГО ПРОСЛУШАНО", "—")

        self.total_sessions = self._metric_card("СЕССИЙ", "0")

        self.unique_tracks = self._metric_card("РАЗНЫХ ТРЕКОВ", "0")

        metrics.addWidget(self.total_time[0], 1)

        metrics.addWidget(self.total_sessions[0], 1)

        metrics.addWidget(self.unique_tracks[0], 1)

        root.addLayout(metrics)



        self.table = QTableWidget(0, 4)

        self.table.setObjectName("HistoryTable")

        self.table.setHorizontalHeaderLabels(

            ["Исполнитель", "Композиции / сессии", "Всего прослушано", "Последнее прослушивание"]

        )

        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)

        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)

        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)

        self.table.setShowGrid(False)

        self.table.verticalHeader().setVisible(False)

        self.table.verticalHeader().setDefaultSectionSize(54)

        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)

        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)

        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)

        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)

        self.table.setAlternatingRowColors(False)

        self.table.cellDoubleClicked.connect(self._activate_row)

        self.table.cellClicked.connect(self._artist_cell_clicked)

        root.addWidget(self.table, 1)



        self.empty = QLabel("История появится после начала прослушивания")

        self.empty.setObjectName("EmptyState")

        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.empty.setVisible(False)

        root.addWidget(self.empty)



    @staticmethod

    def _metric_card(caption: str, value: str):

        card = QFrame()

        card.setObjectName("HistoryMetricCard")

        layout = QVBoxLayout(card)

        layout.setContentsMargins(22, 18, 22, 20)

        layout.setSpacing(9)

        label = QLabel(caption)

        label.setObjectName("HistoryMetricCaption")

        metric = QLabel(value)

        metric.setObjectName("HistoryMetricValue")

        layout.addWidget(label)

        layout.addWidget(metric)

        return card, metric



    def _artist_cell_clicked(self, row: int, column: int) -> None:

        if column != 0:

            return

        item = self.table.item(row, 0)

        artist = item.text().strip() if item is not None else ""

        if artist:

            self.artist_clicked.emit(artist)



    def _activate_row(self, row: int, _column: int) -> None:

        if self.current_artist is None:

            if 0 <= row < len(self._row_artists) and self._row_artists[row]:

                self.current_artist = self._row_artists[row]

                self.refresh()

            return



        if 0 <= row < len(self._row_track_paths):

            path = self._row_track_paths[row]

            if path:

                self.track_activated.emit(path)



    def _back_to_artists(self) -> None:

        self.current_artist = None

        self.refresh()



    @staticmethod

    def _time_label(value) -> str:

        if value is None:

            return "—"

        try:

            return datetime.fromtimestamp(float(value)).strftime("%d.%m.%Y  %H:%M")

        except (ValueError, TypeError, OSError, OverflowError):

            return "—"



    def refresh(self, *_args) -> None:

        try:

            summary = fetch_listening_summary()

            rows = (

                fetch_artist_track_history(self.current_artist)

                if self.current_artist is not None

                else fetch_listening_view("Исполнители")

            )

        except Exception as exc:

            self.subtitle.setText(f"Не удалось прочитать статистику: {exc}")

            return



        self.total_time[1].setText(format_listening_ms(summary["listened_ms"]))

        self.total_sessions[1].setText(f'{summary["sessions"]:,}'.replace(",", " "))

        self.unique_tracks[1].setText(f'{summary["tracks"]:,}'.replace(",", " "))



        if self.current_artist is None:

            self.page_title.setText("История прослушивания")

            self.subtitle.setText(

                "Исполнители по дате последнего прослушивания · двойной щелчок открывает композиции"

            )

            self.back_button.setVisible(False)

            self.table.setHorizontalHeaderLabels(

                ["Исполнитель", "Композиции / сессии", "Всего прослушано", "Последнее прослушивание"]

            )

        else:

            self.page_title.setText(self.current_artist)

            self.subtitle.setText(

                "Композиции, которые вы слушали чаще всего · время показано суммарно"

            )

            self.back_button.setVisible(True)

            self.table.setHorizontalHeaderLabels(

                ["Композиция", "Альбом / сессии", "Всего прослушано", "Последнее прослушивание"]

            )



        self.table.setUpdatesEnabled(False)

        self.table.setRowCount(0)

        self._row_artists = []

        self._row_track_paths = []

        for row in rows:

            index = self.table.rowCount()

            title = str(row.get("title") or "—")

            details = str(row.get("album") or "—")

            listened = format_listening_ms(row.get("listened_ms"))

            last_played = self._time_label(row.get("last_played"))



            if self.current_artist is None:

                self._row_artists.append(title)

                self._row_track_paths.append("")

            else:

                sessions = int(row.get("sessions") or 0)

                if sessions > 1:

                    details += f" · {sessions} сессий"

                self._row_artists.append("")

                self._row_track_paths.append(str(row.get("file_path") or ""))



            self.table.insertRow(index)

            values = (title, details, listened, last_played)

            for column, value in enumerate(values):

                item = QTableWidgetItem(value)

                if column == 2:

                    item.setTextAlignment(

                        Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter

                    )

                    item.setToolTip(f"Всего прослушано: {listened}")

                self.table.setItem(index, column, item)



        self.table.setUpdatesEnabled(True)

        self.empty.setVisible(not rows)

        self.table.setVisible(bool(rows))





class PlayerBar(QFrame):

    open_now_playing = pyqtSignal()

    artist_clicked = pyqtSignal(str)

    album_clicked = pyqtSignal(int, str)

    play_pause = pyqtSignal()

    previous = pyqtSignal()

    next = pyqtSignal()

    shuffle = pyqtSignal(bool)

    repeat = pyqtSignal()

    volume = pyqtSignal(int)

    seek = pyqtSignal(int)

    queue_clicked = pyqtSignal(int)

    favorite_changed = pyqtSignal(bool)



    def __init__(self, parent=None, *, lunar=False):

        super().__init__(parent)

        self.setObjectName("LunarPlayer" if lunar else "PlayerBar")

        self.setFixedHeight(lunar_flow.LAYOUT["player_height"] if lunar else BOTTOM_PLAYER_HEIGHT)

        self._seeking = False

        self._queue_block = False

        self.current_track: dict = {}

        self.current_ms = self.total_ms = 0



        root = QHBoxLayout(self)

        root.setContentsMargins(18, 8, 18, 8)

        root.setSpacing(16)



        left = QHBoxLayout()

        left.setSpacing(12)

        self.cover = AsyncCover(72 if lunar else 68, 14)

        left.addWidget(self.cover)



        info = QVBoxLayout()

        info.setContentsMargins(0, 3, 0, 3)

        info.setSpacing(2)

        self.title = _lunar_ui_widget(ElidedLabel("Ничего не играет", TEXT), "Ничего не играет")

        f = QFont("Segoe UI", 10)

        f.setWeight(QFont.Weight.DemiBold)

        self.title.setFont(f)

        self.title.setMinimumHeight(20)

        info.addWidget(self.title)

        self.artist = ClickableElidedLabel("—", MUTED, compact=True)

        self.artist.setFont(QFont("Segoe UI", 9))

        self.artist.setMinimumHeight(18)

        self.artist.clicked.connect(lambda: self.artist_clicked.emit(self.artist.full_text()))

        info.addWidget(self.artist)

        self.album = ClickableElidedLabel("—", DIM, compact=True)

        self.album.setFont(QFont("Segoe UI", 8))

        self.album.setMinimumHeight(16)

        self.album.clicked.connect(lambda: self.album_clicked.emit(int(self.current_track.get("album_id") or 0), self.album.full_text()))

        info.addWidget(self.album)

        left.addLayout(info)

        left_widget = PlayerBarTrackArea()

        left_widget.setLayout(left)

        left_widget.setMinimumWidth(270)

        left_widget.setMaximumWidth(360)

        if lunar:

            left_widget.setFixedWidth(lunar_flow.LAYOUT["player_wing_width"])

        left_widget.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

        _lunar_ui_set(left_widget, 'setToolTip', "Открыть экран текущего трека")

        left_widget.clicked.connect(self.open_now_playing.emit)

        for clickable_child in (self.cover, self.title):

            clickable_child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        root.addWidget(left_widget)



        center = QVBoxLayout()

        center.setSpacing(lunar_flow.LAYOUT["player_control_gap"] if lunar else 4)

        if lunar:

            center.setAlignment(Qt.AlignmentFlag.AlignVCenter)



        controls = QHBoxLayout()

        controls.setSpacing(11 if lunar else 7)

        controls.addStretch()



        self.shuffle_btn = PlayerModeButton("shuffle")

        self.shuffle_btn.toggled.connect(self.shuffle.emit)

        controls.addWidget(self.shuffle_btn)



        self.previous_btn = TransportButton("previous", "Предыдущий трек")

        self.previous_btn.clicked.connect(self.previous.emit)

        controls.addWidget(self.previous_btn)



        self.play_btn = PlayerPlayButton()

        self.play_btn.clicked.connect(self.play_pause.emit)

        controls.addWidget(self.play_btn)



        self.next_btn = TransportButton("next", "Следующий трек")

        self.next_btn.clicked.connect(self.next.emit)

        controls.addWidget(self.next_btn)



        self.repeat_btn = PlayerModeButton("repeat")

        self.repeat_btn.clicked.connect(self.repeat.emit)

        controls.addWidget(self.repeat_btn)



        self.favorite_btn = PlayerFavoriteButton()

        self.favorite_btn.toggled.connect(self.favorite_changed.emit)

        self.favorite_btn.setEnabled(False)

        if lunar:

            left.addWidget(self.favorite_btn)

        else:

            controls.addWidget(self.favorite_btn)

        controls.addStretch()

        center.addLayout(controls)



        progress_row = QHBoxLayout()

        progress_row.setSpacing(8)

        self.time = QLabel("00:00")

        self.time.setObjectName("TinyText")

        self.time.setFixedWidth(50)

        self.time.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        progress_row.addWidget(self.time)



        if lunar:

            self.progress = SeekSlider(handle_radius=lunar_flow.LAYOUT["player_thumb_radius"],

                                       track_height=lunar_flow.LAYOUT["player_track_height"])

        else:

            self.progress = SeekSlider()

        self.progress.setObjectName("ProgressSlider")

        self.progress.setRange(0, 1000)

        self.progress.sliderPressed.connect(lambda: setattr(self, "_seeking", True))

        self.progress.sliderReleased.connect(self._seek_released)

        self.progress.keyboard_seek.connect(self.seek.emit)

        progress_row.addWidget(self.progress, 1)



        self.duration = QLabel("00:00")

        self.duration.setObjectName("TinyText")

        self.duration.setFixedWidth(50)

        progress_row.addWidget(self.duration)

        center.addLayout(progress_row)

        root.addLayout(center, 1)



        right = QHBoxLayout()

        right.setSpacing(10)

        self.volume_label = QLabel("🔊")

        self.volume_label.setObjectName("VolumeIcon")

        right.addWidget(self.volume_label)

        self.volume_slider = QSlider(Qt.Orientation.Horizontal)

        self.volume_slider.setObjectName("VolumeSlider")

        self.volume_slider.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        self.volume_slider.setRange(0, 100)

        self.volume_slider.setValue(70)

        self.volume_slider.setFixedWidth(112)

        self.volume_slider.valueChanged.connect(self._volume_changed)

        right.addWidget(self.volume_slider)



        self.queue = QueueComboBox()

        self.queue.setObjectName("QueueCombo")

        self.queue.setMinimumWidth(168)

        self.queue.setFixedHeight(40)

        _lunar_ui_set(self.queue, 'setToolTip', "Открыть очередь воспроизведения")

        self.queue.currentIndexChanged.connect(self._queue_changed)

        right.addWidget(self.queue)

        if lunar:

            right_widget = QWidget()

            right_widget.setFixedWidth(lunar_flow.LAYOUT["player_wing_width"])

            right_widget.setLayout(right)

            root.addWidget(right_widget)

        else:

            root.addLayout(right)



    def _volume_changed(self, value: int) -> None:

        self.volume.emit(value)



    def _seek_released(self) -> None:

        self._seeking = False

        self.seek.emit(self.progress.value())



    def _queue_changed(self, index: int) -> None:

        if not self._queue_block and index >= 0:

            self.queue_clicked.emit(index)



    def set_track(self, track: Optional[dict]) -> None:

        if not track:

            self.current_track = {}

            _lunar_ui_set(self.title, 'setText', "Ничего не играет")

            self.artist.setText("—")

            self.album.setText("—")

            self.cover.reset()

            self.favorite_btn.blockSignals(True)

            self.favorite_btn.setChecked(False)

            self.favorite_btn.setEnabled(False)

            _lunar_ui_set(self.favorite_btn, 'setToolTip', "Добавить в избранное")

            self.favorite_btn.blockSignals(False)

            return

        self.current_track = dict(track)

        self.title.setText(safe_text(track.get("track_name"), "Неизвестный трек"))

        self.artist.setText(safe_text(track.get("track_artist") or track.get("artist"), "Неизвестный исполнитель"))

        self.album.setText(safe_text(track.get("album"), "—"))

        self.favorite_btn.blockSignals(True)

        is_favorite = bool(track.get("favorite"))

        self.favorite_btn.setChecked(is_favorite)

        self.favorite_btn.setEnabled(bool(track.get("id")))

        _lunar_ui_set(self.favorite_btn, 'setToolTip', "Убрать из избранного" if is_favorite else "Добавить в избранное")

        self.favorite_btn.blockSignals(False)

        cover = track.get("cover_path") or ""

        fallback = cover if is_valid_cover_file(cover) else ""

        audio_path = str(track.get("file_path") or "")

        if audio_path and Path(audio_path).is_file():

            self.cover.load_track(audio_path, fallback)

        else:

            self.cover.load(fallback)



    def set_playing(self, playing: bool) -> None:

        self.play_btn.set_playing(playing)



    def set_shuffle(self, enabled: bool) -> None:

        self.shuffle_btn.blockSignals(True)

        self.shuffle_btn.setChecked(enabled)

        self.shuffle_btn.blockSignals(False)

        self.shuffle_btn.update()



    def set_repeat(self, mode: int) -> None:

        self.repeat_btn.set_repeat_mode(mode)

        self.repeat_btn.setProperty("repeatActive", mode != 0)

        self.repeat_btn.setProperty("repeatOne", mode == 2)

        self.repeat_btn.style().unpolish(self.repeat_btn)

        self.repeat_btn.style().polish(self.repeat_btn)



    def set_progress(self, current_ms: int, total_ms: int) -> None:

        total_ms = max(0, int(total_ms or 0))

        current_ms = max(0, int(current_ms or 0))

        self.current_ms, self.total_ms = current_ms, total_ms

        if not self._seeking:

            value = int(current_ms * 1000 / total_ms) if total_ms > 0 else 0

            self.progress.blockSignals(True)

            self.progress.setValue(max(0, min(1000, value)))

            self.progress.blockSignals(False)

        self.time.setText(format_ms(current_ms))

        self.duration.setText(format_ms(total_ms))



    def set_queue(self, queue: list[dict], current_index: int) -> None:

        self._queue_block = True

        try:

            if getattr(self, "_queue_tracks", None) is not queue:

                self._queue_tracks = queue
                self.queue.tracks = queue
                if self.queue.popup_list is not None:
                    self.queue.popup_list.hide()
                    self.queue.popup_list.entries([])

                self.queue.clear()

                self.queue.addItems([

                    f"{safe_text(track.get('track_name'), 'Трек')}  —  "

                    f"{safe_text(track.get('artist'), 'Исполнитель')}" for track in queue

                ])

                self.queue.set_summary_text(f"Очередь · {len(queue)}" if queue else "Очередь")

            if 0 <= current_index < self.queue.count():

                self.queue.setCurrentIndex(current_index)

        finally:

            self._queue_block = False





class FavoritesPage(QWidget):

    track_clicked = pyqtSignal(int)

    play_all = pyqtSignal()

    shuffle_all = pyqtSignal()



    def __init__(self, music_folder: Path, parent=None):

        super().__init__(parent)

        self.music_folder = music_folder

        self.results: list[dict] = []

        root = QVBoxLayout(self)

        root.setContentsMargins(28, 12, 28, 24)

        root.setSpacing(14)

        heading = QHBoxLayout()

        titles = QVBoxLayout()

        self.title = _lunar_ui_widget(QLabel("Любимые треки"), "Любимые треки")

        self.title.setObjectName("PageTitle")

        titles.addWidget(self.title)

        self.count = _lunar_ui_widget(QLabel("0 треков"), "0 треков")

        self.count.setObjectName("MutedText")

        titles.addWidget(self.count)

        heading.addLayout(titles)

        heading.addStretch()

        shuffle = PlayerModeButton("shuffle")

        shuffle.setCheckable(False)

        _lunar_ui_set(shuffle, 'setToolTip', "Перемешать любимые треки")

        shuffle.clicked.connect(self.shuffle_all.emit)

        heading.addWidget(shuffle)

        play = _lunar_ui_widget(QPushButton("▶  Слушать всё"), "▶  Слушать всё")

        play.setObjectName("AccentButton")

        play.clicked.connect(self.play_all.emit)

        heading.addWidget(play)

        root.addLayout(heading)

        self.empty = _lunar_ui_widget(QLabel("Здесь появятся треки, которым ты поставишь лайк"), "Здесь появятся треки, которым ты поставишь лайк")

        self.empty.setObjectName("EmptyState")

        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)

        root.addWidget(self.empty)

        self.scroll = QScrollArea()

        self.scroll.setObjectName("ScrollArea")

        self.scroll.setWidgetResizable(True)

        self.scroll.setFrameShape(QFrame.Shape.NoFrame)

        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self.track_list = TrackList(self.music_folder)

        self.track_list.track_clicked.connect(self.track_clicked.emit)

        self.scroll.setWidget(self.track_list)

        root.addWidget(self.scroll, 1)

        self.scroll.verticalScrollBar().valueChanged.connect(self._on_scroll)



    def refresh(self) -> None:

        try:

            self.results = fetch_favorite_tracks(self.music_folder)

        except Exception as exc:

            self.results = []

            self.count.setToolTip(str(exc))

        self.count.setText(f"{len(self.results)} треков")

        self.empty.setVisible(not self.results)

        self.scroll.setVisible(bool(self.results))

        self.track_list.set_tracks(self.results)

        QTimer.singleShot(0, lambda: self.track_list.load_visible_covers(0, self.scroll.viewport().height()))



    def set_playing(self, path: str) -> None:

        self.track_list.set_playing_path(path)



    def _on_scroll(self, value: int) -> None:

        bar = self.scroll.verticalScrollBar()

        self.track_list.maybe_load_more(value, bar.maximum())

        self.track_list.load_visible_covers(value, self.scroll.viewport().height())





class NowPlayingPage(QWidget):

    back_requested = pyqtSignal()

    artist_clicked = pyqtSignal(str)

    play_pause = pyqtSignal()

    previous = pyqtSignal()

    next = pyqtSignal()

    favorite_changed = pyqtSignal(bool)

    seek = pyqtSignal(int)

    open_album = pyqtSignal()



    def __init__(self, parent=None):

        super().__init__(parent)

        self._seeking = False

        root = QVBoxLayout(self)

        root.setContentsMargins(28, 16, 28, 20)

        root.setSpacing(16)

        top = QHBoxLayout()

        back = _lunar_ui_widget(QPushButton("←  Назад"), "←  Назад")

        back.setObjectName("GhostButton")

        back.clicked.connect(self.back_requested.emit)

        top.addWidget(back)

        top.addStretch()

        root.addLayout(top)

        content = QHBoxLayout()

        content.setSpacing(32)

        self.cover = AsyncCover(340, 24)

        self.cover.setFixedSize(340, 340)

        content.addWidget(self.cover, alignment=Qt.AlignmentFlag.AlignVCenter)

        details = QVBoxLayout()

        details.setSpacing(12)

        caption = _lunar_ui_widget(QLabel("СЕЙЧАС ИГРАЕТ"), "СЕЙЧАС ИГРАЕТ")

        caption.setObjectName("AccentCaption")

        details.addWidget(caption)

        self.title = _lunar_ui_widget(QLabel("Ничего не играет"), "Ничего не играет")

        self.title.setObjectName("PageTitleLarge")

        self.title.setWordWrap(True)

        details.addWidget(self.title)

        self.artist = ClickableElidedLabel("—", "#f0f0f3")

        self.artist.setObjectName("HeroArtist")

        self.artist.clicked.connect(lambda: self.artist_clicked.emit(self.artist.full_text()))

        details.addWidget(self.artist)

        self.album = _lunar_ui_widget(ClickableElidedLabel("Альбом: —", "#b1b1b5"), "Альбом: —")

        self.album.setObjectName("HeroMeta")

        self.album.clicked.connect(self.open_album.emit)

        details.addWidget(self.album)

        self.meta = QLabel("—")

        self.meta.setObjectName("HeroMetaSecondary")

        details.addWidget(self.meta)

        details.addSpacing(18)

        progress = QHBoxLayout()

        self.elapsed = QLabel("00:00")

        self.elapsed.setObjectName("TinyText")

        self.elapsed.setFixedWidth(52)

        progress.addWidget(self.elapsed)

        self.slider = SeekSlider()

        self.slider.setObjectName("ProgressSlider")

        self.slider.setRange(0, 1000)

        self.slider.sliderPressed.connect(lambda: setattr(self, "_seeking", True))

        self.slider.sliderReleased.connect(self._seek_released)

        progress.addWidget(self.slider, 1)

        self.total = QLabel("00:00")

        self.total.setObjectName("TinyText")

        self.total.setFixedWidth(52)

        progress.addWidget(self.total)

        details.addLayout(progress)

        controls = QHBoxLayout()

        controls.setSpacing(10)

        prev = TransportButton("previous", "Предыдущий трек")

        prev.clicked.connect(self.previous.emit)

        controls.addWidget(prev)

        self.play_button = PlayerPlayButton()

        self.play_button.setFixedSize(60, 60)

        self.play_button.clicked.connect(self.play_pause.emit)

        controls.addWidget(self.play_button)

        nxt = TransportButton("next", "Следующий трек")

        nxt.clicked.connect(self.next.emit)

        controls.addWidget(nxt)

        self.favorite = PlayerFavoriteButton()

        self.favorite.toggled.connect(self.favorite_changed.emit)

        controls.addWidget(self.favorite)

        album_btn = _lunar_ui_widget(QPushButton("Открыть альбом"), "Открыть альбом")

        album_btn.setObjectName("GhostButton")

        album_btn.clicked.connect(self.open_album.emit)

        controls.addWidget(album_btn)

        controls.addStretch()

        details.addLayout(controls)

        details.addStretch()

        content.addLayout(details, 1)

        root.addLayout(content, 1)



    def _seek_released(self) -> None:

        self._seeking = False

        self.seek.emit(self.slider.value())



    def set_track(self, track: Optional[dict], position: int = 0,

                  total: int = 0, playing: bool = False) -> None:

        if not track:

            _lunar_ui_set(self.title, 'setText', "Ничего не играет")

            self.artist.setText("—")

            _lunar_ui_set(self.album, 'setText', "Альбом: —")

            self.meta.setText("—")

            self.cover.reset()

            self.set_favorite(False, enabled=False)

            self.set_progress(0, 0, False)

            return

        self.title.setText(safe_text(track.get("track_name"), "Неизвестный трек"))

        self.artist.setText(safe_text(track.get("track_artist") or track.get("artist"), "Неизвестный исполнитель"))

        self.album.setText(f"Альбом: {safe_text(track.get('album'), '—')}")

        self.meta.setText(f"{safe_text(track.get('genre'), 'Разное')} · {track.get('year') or '—'} · {format_ms(track.get('duration_ms'))}")

        cover_path = track.get("cover_path") or ""

        self.cover.load_track(str(track.get("file_path") or ""), cover_path if is_valid_cover_file(cover_path) else "")

        self.set_favorite(bool(track.get("favorite")), enabled=bool(track.get("id")))

        self.set_progress(position, total, playing)



    def set_favorite(self, value: bool, enabled: bool = True) -> None:

        self.favorite.blockSignals(True)

        self.favorite.setChecked(bool(value))

        self.favorite.setEnabled(enabled)

        _lunar_ui_set(self.favorite, 'setToolTip', "Убрать из избранного" if value else "Добавить в избранное")

        self.favorite.blockSignals(False)



    def set_playing(self, playing: bool) -> None:

        self.play_button.set_playing(playing)



    def set_progress(self, current: int, total: int, playing: bool) -> None:

        if not self._seeking:

            value = int(current * 1000 / total) if total > 0 else 0

            self.slider.blockSignals(True)

            self.slider.setValue(max(0, min(1000, value)))

            self.slider.blockSignals(False)

        self.elapsed.setText(format_ms(current))

        self.total.setText(format_ms(total))

        self.set_playing(playing)





# ============================================================================

# ГЛАВНОЕ ОКНО

# ============================================================================





class YearlyRecapTaskSignals(QObject):

    finished = pyqtSignal(int, int, object, object, str)





class YearlyRecapTask(QRunnable):

    def __init__(self, generation: int, requested_year: Optional[int]):

        super().__init__()

        self.generation = int(generation)

        self.requested_year = requested_year

        self.signals = YearlyRecapTaskSignals()



    def run(self) -> None:

        conn = None

        try:

            conn = db_connect()

            years = fetch_available_years(conn)

            if self.requested_year is not None and int(self.requested_year) in years:

                selected_year = int(self.requested_year)

            elif years:

                selected_year = int(years[0])

            else:

                selected_year = int(self.requested_year or datetime.now().year)

            data = fetch_yearly_recap(conn, selected_year)

            self.signals.finished.emit(

                self.generation, selected_year, years, data, ""

            )

        except Exception as exc:

            self.signals.finished.emit(

                self.generation,

                int(self.requested_year or datetime.now().year),

                [],

                {},

                str(exc),

            )

        finally:

            if conn is not None:

                conn.close()





from musiclocal.navigation import LunarNavigation, navigable



# LUNAR_NAVIGATION_10

class MainWindow(QMainWindow):

    vlc_init_completed = pyqtSignal(object, object)

    startup_stage = pyqtSignal(str)

    startup_finished = pyqtSignal(str)

    def __init__(self):

        super().__init__()

        self.setWindowTitle(APP_NAME)

        runtime_icon = _create_runtime_icon()

        if runtime_icon and runtime_icon.is_file():

            self.setWindowIcon(QIcon(str(runtime_icon)))

        self.setMinimumSize(1200, 720)



        self.settings = load_settings()

        self._lunar = LUNAR_FLOW_ENABLED

        self._lunar_motion = self.settings.get("lunar_motion", "full")

        configured_folder = configured_music_folder(self.settings)

        self._music_folder_configured = configured_folder is not None

        # Keep a harmless Path placeholder for older UI components; never treat

        # it as a selected library unless the user actually configured a folder.

        self.music_folder = configured_folder or Path()



        self._profile_ready = False

        self._startup_pending = True

        self._startup_scan_pending = False

        self._deferred_play = False

        self._deferred_mix = None

        self._index_task = None

        self._queue_restore_task = None

        self._startup_pool = QThreadPool(self)

        self._startup_pool.setMaxThreadCount(2)

        self._write_pool = QThreadPool(self)

        self._write_pool.setMaxThreadCount(1)

        self._library_writes = set()

        self._recent_query = collection_pages.PageQuery(self)

        self.vlc_instance = None

        self.player: AudioEngine | None = None

        self._vlc_init_task = None

        self._vlc_init_pending = False

        self._vlc_init_completed = False

        self._play_after_vlc_init = False

        self.vlc_init_completed.connect(self._on_vlc_init_completed)

        self.current_path = ""

        self._player_media_path = ""

        self.current_track: Optional[dict] = None

        self._resume_position_pending = 0

        self._last_progress_saved_ms = 0

        self.queue: list[dict] = []

        self.queue_index = -1

        self._mix_active = None

        self._mix_selected = self.settings.get("lunar_mix_selected", "all")

        self._mix_groups = {}

        self._mix_generation = 0

        self._mix_task = None

        self._unavailable_queue_items = set()

        self.history: list[int] = []

        self.history_pos = -1

        self.shuffle_enabled = bool(self.settings.get("shuffle", False))

        self.repeat_mode = int(self.settings.get("repeat_mode", 0) or 0)

        self.track_duration = 0

        self._listening_session_id: Optional[int] = None

        self._listening_generation = 0

        self._listening_active = False

        self._session_error_generation: Optional[int] = None

        self._session_writer = ListeningSessionWriter()

        self._session_writer.signals.started.connect(self._on_listening_session_started)

        self._session_writer.signals.error.connect(self._on_listening_session_error)

        self._listening_session_ms = 0

        self._listening_base_ms = 0

        self._listening_last_sample: Optional[float] = None

        self._listening_last_flush_ms = 0

        self.scan_running = False

        self.scan_silent = False

        self.scan_overlay = None

        self.scan_progress = None

        self.scan_detail = None

        self._scan_task = None

        self._cover_repair_task = None

        self._online_cover_repair_task = None

        self._yearly_recap_generation = 0

        self._yearly_recap_task = None

        self._profile_task = None

        self._closing = False



        self._settings_timer = QTimer(self)

        self._settings_timer.setSingleShot(True)

        self._settings_timer.setInterval(450)

        self._settings_timer.timeout.connect(lambda: save_settings(self.settings))



        self._build_ui()

        self._lunar_navigation = LunarNavigation(self)

        self._install_lunar_navigation()



        # LUNAR_INTERACTION_10

        from musiclocal.lunar_interaction import LunarInteraction



        self._lunar_interaction = LunarInteraction(self)

        QApplication.instance().installEventFilter(self)

        extra = (lunar_flow.stylesheet() + listening_view.stylesheet()
                 + collection_design.stylesheet()) if self._lunar else ""
        apply_stylesheet(self, extra)
        if self._lunar:
            self._set_lunar_motion(self._lunar_motion)

        self._load_saved_view_state()

        self.player_bar.volume_slider.setValue(int(self.settings.get("volume", 70)))

        self.player_bar.set_shuffle(self.shuffle_enabled)

        self.player_bar.set_repeat(self.repeat_mode)



        self.playback_timer = QTimer(self)

        self.playback_timer.setInterval(220)

        self.playback_timer.timeout.connect(self._tick)

        self.playback_timer.start()



        QTimer.singleShot(0, self._post_start)



    # ------------------------------------------------------------------ UI

    def _update_ambient_background(self, _index: int = 0) -> None:

        background = getattr(self, "content_background", None)

        if background is None:

            return

        if getattr(self, "_lunar", False):

            page = self.stack.currentWidget()

            recap_visible = page is self.yearly_recap_page

            background.solid_background = not recap_visible

            background.set_lunar_painter(

                self.overview.hero.paint_ambient if recap_visible else None,

                lunar_flow.MOTION["frame_ms"],

            )

            background.set_ambient_enabled(recap_visible and not self.isMinimized() and self._lunar_motion == "full" and self.settings.get("lunar_waves", True))

            background.update()

        else:

            background.set_ambient_enabled(True)



    def _set_lunar_motion(self, mode) -> None:

        self._lunar_motion = mode if mode in ("full", "reduced", "off") else "full"

        self.overview.hero.set_motion(self._lunar_motion)

        self.now_playing_page.set_motion(self._lunar_motion)

        self._cover_transition.cancel()

        self.sidebar.set_motion(self._lunar_motion)

        from musiclocal.lunar_cat import LunarCat



        for cat_widget in self.findChildren(LunarCat):

            cat_widget.set_motion(self._lunar_motion)



        self.stack.set_transition_duration(

            lunar_flow.MOTION["page_ms"] if self._lunar_motion == "full" else 0

        )

        self._update_ambient_background()
        from musiclocal.visual_preferences import apply_visual_preferences
        apply_visual_preferences(self)



    def changeEvent(self, event) -> None:

        super().changeEvent(event)

        if (event.type() == QEvent.Type.WindowStateChange and getattr(self, "_lunar", False)

                and hasattr(self, "overview")):

            self.overview.hero.sync_timer()

            self.now_playing_page.stage.sync_timer()

            self._update_ambient_background()



    def _build_ui(self) -> None:

        central = QWidget()

        self.setCentralWidget(central)

        outer = QVBoxLayout(central)

        outer.setContentsMargins(0, 0, 0, 0)

        outer.setSpacing(0)

        root = QHBoxLayout()

        root.setContentsMargins(0, 0, 0, 0)

        root.setSpacing(0)

        outer.addLayout(root, 1)



        self.sidebar = Sidebar(lunar=self._lunar)

        self.sidebar.home_clicked.connect(self.show_home)

        self.sidebar.tracks_clicked.connect(self.show_library)

        self.sidebar.artists_clicked.connect(self.show_artists)

        self.sidebar.genres_clicked.connect(self.show_genres)

        self.sidebar.playlists_clicked.connect(self.show_playlists)

        self.sidebar.btn_profile.clicked.connect(self.show_profile_menu)

        self.sidebar.collection_clicked.connect(self.show_albums)

        self.sidebar.history_clicked.connect(self.show_history)

        self.sidebar.yearly_recap_clicked.connect(self.show_yearly_recap)

        self.sidebar.search_clicked.connect(self.show_search)

        self.sidebar.favorites_clicked.connect(self.show_favorites)

        self.sidebar.folder_clicked.connect(self.choose_music_folder)

        root.addWidget(self.sidebar)



        # The transparent recap borrows the home renderer and its phase.

        content = WaveBackground()

        self.content_background = content

        content.setObjectName("Content")

        content_layout = QVBoxLayout(content)

        content_layout.setContentsMargins(0, 0, 0, 0)

        content_layout.setSpacing(0)

        root.addWidget(content, 1)



        self.search_header = SearchHeader()

        if self._lunar:

            self.search_header.setObjectName("LunarSearchHeader")

            self.search_header.setFixedHeight(lunar_flow.LAYOUT["header_height"])

            self.search_header.layout().setContentsMargins(lunar_flow.SPACE["gutter"], 0, lunar_flow.SPACE["gutter"], 0)

            self.search_header.edit.setFixedHeight(40)
            self.search_header.edit.setMaximumWidth(820)
            _lunar_ui_set(self.search_header.edit, "setPlaceholderText", "Поиск по медиатеке")
            hint = QLabel("Ctrl  +  F", objectName="SearchHint")
            hint.setFixedHeight(25)
            self.search_header.layout().insertWidget(2, hint, 0, Qt.AlignmentFlag.AlignVCenter)
            self.search_header.layout().addStretch(0)

            self.search_header.edit.addAction(lunar_flow.icon("search"), QLineEdit.ActionPosition.LeadingPosition)

            self.search_header.icon.hide()

        self.search_header.submitted.connect(self.search_now)

        content_layout.addWidget(self.search_header)



        self.stack = AnimatedStackedWidget()

        if self._lunar:

            self.catalog_shelf = collection_design.CoverShelf(
                load_qimage_from_cover, resolve_track_cover_path, self
            )
            self.overview = lunar_flow.LunarOverview(self.catalog_shelf, AsyncCover(384, 22))
            self.overview.artist.clicked.connect(
                lambda: self.show_artist_tracks(self.overview.artist.full_text())
            )
            self.overview.recent.favorite.connect(self._toggle_collection_favorite)
            self.overview.recent.menu.connect(self._track_menu)

            self.overview.history_requested.connect(self.show_history)

            self.overview.favorites_requested.connect(self.show_favorites)

            self.overview.mix_requested.connect(self._start_mix)

            self.overview.mix_toggle_requested.connect(self._toggle_mix)

        else:

            self.overview = OverviewPage(AsyncCover(92, 12))

        self.overview.continue_requested.connect(self.toggle_play_pause)

        self.overview.library_requested.connect(self.show_library)

        self.overview.playlists_requested.connect(self.show_playlists)

        self.overview.recap_requested.connect(self.show_yearly_recap)

        self.overview.track_requested.connect(self.play_history_path)

        if self._lunar:

            self._build_lunar_library()

        else:

            self.artists_page = BrowsePage("Исполнители", "Найти исполнителя")

            self.artists_page.selected.connect(self.show_artist_tracks)

            self.genres_page = BrowsePage("Жанры", "Найти жанр")

            self.genres_page.selected.connect(self.show_genre_tracks)

            self.playlists_page = PlaylistsPage(db_connect)

            self.album_page = AlbumPage(self.music_folder)

            self.library = LibraryPage(self.music_folder)

            self.history_page = ListeningHistoryPage()

            self.favorites_page = FavoritesPage(self.music_folder)

        self.playlists_page.create_requested.connect(self.create_playlist)

        self.playlists_page.rename_requested.connect(self.rename_playlist)

        self.playlists_page.delete_requested.connect(self.delete_playlist)

        self.playlists_page.remove_requested.connect(self.remove_playlist_track)

        self.playlists_page.move_requested.connect(self.move_playlist_track)

        self.playlists_page.play_requested.connect(self.play_playlist)

        self.home = HomePage()

        self.home.album_selected.connect(self.show_album)

        self.home.artist_selected.connect(self.show_artist_tracks)

        self.home.album_play_requested.connect(self.play_album_from_zero)

        self.home.now.open_album_requested.connect(self._open_current_album)

        self.home.now.open_folder_requested.connect(self._open_current_folder)

        self.home.play_all.connect(self.play_all)

        self.home.shuffle_all.connect(self.shuffle_all)

        self.home.sort_changed.connect(self.home_sort_changed)

        self.home.online_cover_search_requested.connect(self.start_online_cover_repair)



        self.album_page.back.connect(self.show_albums)

        self.album_page.artist_clicked.connect(self.show_artist_tracks)

        self.album_page.play_from.connect(self.play_album_index)

        self.album_page.track_list.favorite_changed.connect(self._track_favorite_changed)

        self.album_page.track_list.artist_clicked.connect(self.show_artist_tracks)

        self.album_page.track_list.playlist_requested.connect(self.add_to_playlist)

        self.album_page.track_list.album_clicked.connect(self._open_album_from_link)



        self.library.track_clicked.connect(self.play_library_index)

        self.library.track_list.favorite_changed.connect(self._track_favorite_changed)

        self.library.track_list.artist_clicked.connect(self.show_artist_tracks)

        self.library.track_list.playlist_requested.connect(self.add_to_playlist)

        self.library.track_list.album_clicked.connect(self._open_album_from_link)

        self.library.play_all.connect(self.play_library_all)

        self.library.shuffle_all.connect(self.shuffle_library)



        self.history_page.track_activated.connect(self.play_history_path)

        self.history_page.artist_clicked.connect(self.show_artist_tracks)

        self.yearly_recap_page = YearlyRecapPage()

        self.yearly_recap_page.year_selected.connect(self.load_yearly_recap)

        self.yearly_recap_page.playback_requested.connect(self._start_yearly_recap_playback)

        self.favorites_page.track_clicked.connect(self.play_favorite_index)

        self.favorites_page.track_list.favorite_changed.connect(self._track_favorite_changed)

        self.favorites_page.track_list.artist_clicked.connect(self.show_artist_tracks)

        self.favorites_page.track_list.playlist_requested.connect(self.add_to_playlist)

        self.favorites_page.track_list.album_clicked.connect(self._open_album_from_link)

        self.favorites_page.play_all.connect(self.play_favorites_all)

        self.favorites_page.shuffle_all.connect(self.shuffle_favorites)

        if self._lunar:

            cover = AsyncCover(640, 24)

            self.now_playing_page = listening_view.ListeningPage(cover)

            self.now_playing_page.playlist_requested.connect(lambda: self.add_to_playlist(self.current_track))

            self.now_playing_page.seek_ms.connect(self._seek_position_ms)

            self._cover_transition = listening_view.CoverTransition(central)

            self.stack.currentChanged.connect(lambda _: self._cover_transition.page_changed(self))

        else:

            self.now_playing_page = NowPlayingPage()

        self.now_playing_page.back_requested.connect(self.back_from_now_playing)

        self.now_playing_page.play_pause.connect(self.toggle_play_pause)

        self.now_playing_page.previous.connect(self.play_previous)

        self.now_playing_page.next.connect(self.play_next)

        self.now_playing_page.favorite_changed.connect(self._current_favorite_changed)

        self.now_playing_page.seek.connect(self.seek_to)

        self.now_playing_page.open_album.connect(self._open_current_album)

        self.now_playing_page.artist_clicked.connect(self.show_artist_tracks)

        self.home.now.artist_clicked.connect(self.show_artist_tracks)



        self.stack.addWidget(self.overview)

        self.stack.addWidget(self.artists_page)

        self.stack.addWidget(self.genres_page)

        self.stack.addWidget(self.playlists_page)

        self.stack.addWidget(self.library)

        self.stack.addWidget(self.home)

        self.stack.addWidget(self.album_page)

        self.stack.addWidget(self.history_page)

        self.stack.addWidget(self.yearly_recap_page)

        self.stack.addWidget(self.favorites_page)

        self.stack.addWidget(self.now_playing_page)

        if self._lunar:

            for page in (self.artist_detail, self.genre_detail, self.album_grid, self.search_page):

                self.stack.addWidget(page)

        content_layout.addWidget(self.stack, 1)

        self.stack.currentChanged.connect(self._update_ambient_background)

        self._update_ambient_background(self.stack.currentIndex())



        self.player_bar = PlayerBar(lunar=self._lunar)
        if self._lunar:
            combo = self.player_bar.queue
            popup = collection_design.EntryView(self.catalog_shelf)
            popup.setParent(combo, Qt.WindowType.Popup)
            combo.popup_list = popup
            combo.tracks = []
            popup.opened.connect(lambda entry: (popup.hide(), self.on_queue_clicked(entry.key)))
            popup.artist_clicked.connect(lambda artist: (popup.hide(), self.show_artist_tracks(artist)))
            popup.favorite.connect(self._toggle_collection_favorite)
            popup.menu.connect(self._track_menu)

        self.player_bar.open_now_playing.connect(self.show_now_playing)

        self.player_bar.play_pause.connect(self.toggle_play_pause)

        self.player_bar.previous.connect(self.play_previous)

        self.player_bar.next.connect(self.play_next)

        self.player_bar.shuffle.connect(self.toggle_shuffle)

        self.player_bar.repeat.connect(self.cycle_repeat)

        self.player_bar.volume.connect(self.change_volume)

        self.player_bar.seek.connect(self.seek_to)

        self.player_bar.queue_clicked.connect(self.on_queue_clicked)

        self.player_bar.favorite_changed.connect(self._current_favorite_changed)

        self.player_bar.artist_clicked.connect(self.show_artist_tracks)

        self.player_bar.album_clicked.connect(self._open_album_from_link)

        self.player_bar.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)

        self.player_bar.customContextMenuRequested.connect(lambda _pos: self._player_context_menu())

        player_bar_container = QWidget()

        player_bar_container.setObjectName("PlayerBarContainer")

        player_bar_layout = QHBoxLayout(player_bar_container)

        player_bar_layout.setContentsMargins(12, 6, 12, 8)

        player_bar_layout.setSpacing(0)

        player_bar_layout.addWidget(self.player_bar)

        if self._lunar:

            self.player_bar.volume_label.setPixmap(lunar_flow.icon("volume").pixmap(20, 20))

            player_bar_layout.setContentsMargins(0, 0, 0, 0)

            outer.addWidget(player_bar_container)

        else:

            content_layout.addWidget(player_bar_container)



        self.statusBar().setObjectName("LunarStatus" if self._lunar else "StatusBar")

        self.statusBar().showMessage(_lunar_ui_tr("Готово"))



        self.sidebar.set_music_path(

            self.music_folder

            if self._music_folder_configured and self.music_folder.exists() and self.music_folder.is_dir()

            else None

        )

        self.show_home()



        from musiclocal.settings_integration import install

        install(self)



    def clear_lunar_memory_cache(self):
        COVER_CACHE.clear()
        shelf = getattr(self, "catalog_shelf", None)
        if shelf is not None:
            shelf.invalidate()
        message = "Artwork memory cache cleared" if self.settings.get("language") == "en" else "Оперативный кеш обложек очищен"
        self.statusBar().showMessage(message, 5000)

    def show_settings(self):

        from musiclocal.settings_integration import show_settings

        return show_settings(self)





    def _build_lunar_library(self):

        shelf = self.catalog_shelf

        self.library = collection_pages.TracksPage(shelf, self._track_menu, "Композиции", sort=True)

        self.favorites_page = collection_pages.TracksPage(

            shelf, self._track_menu, "Избранное",

            kind="favorites", sort=True

        )

        self.artist_detail = collection_pages.TracksPage(

            shelf, self._track_menu, "Исполнитель", kind="artists", back=True, sort=True

        )

        self.genre_detail = collection_pages.TracksPage(

            shelf, self._track_menu, "Жанр", kind="genres", back=True, sort=True

        )

        for page, back in ((self.artist_detail, self.show_artists), (self.genre_detail, self.show_genres)):

            page.back.connect(back)

            page.track_clicked.connect(lambda index, panel=page: self._set_queue(panel.results, index))

            page.play_all.connect(lambda panel=page: self._set_queue(panel.results))

            page.shuffle_all.connect(lambda panel=page: self._shuffle_tracks(panel.results))

            page.track_list.favorite_changed.connect(self._track_favorite_changed)

            page.track_list.artist_clicked.connect(self.show_artist_tracks)

            page.track_list.album_clicked.connect(self._open_album_from_link)

            page.track_list.playlist_requested.connect(self.add_to_playlist)

        self.album_page = collection_pages.AlbumDetails(

            shelf, self._track_menu, AsyncCover(176, 14), fetch_album_info, fetch_album_tracks

        )

        self.album_page.play_all.connect(lambda: self._set_queue(self.album_page.tracks))

        self.album_page.shuffle_all.connect(lambda: self._shuffle_tracks(self.album_page.tracks))

        self.artists_page = collection_pages.GridPage(shelf, "Исполнители", "Найти исполнителя", "artists")

        self.artists_page.selected.connect(self.show_artist_tracks)

        self.artists_page.menu.connect(self._collection_menu)

        self.genres_page = collection_pages.GridPage(shelf, "Жанры", "Найти направление", "genres")

        self.genres_page.selected.connect(self.show_genre_tracks)

        self.genres_page.menu.connect(self._collection_menu)

        self.album_grid = collection_pages.GridPage(shelf, "Альбомы", "Найти альбом", "albums", tall=True)

        self.album_grid.selected.connect(self.show_album)

        self.album_grid.menu.connect(self._collection_menu)

        self.album_sort = QComboBox(objectName="LunarLibrarySelect")

        self.album_sort.addItems(("Название", "Исполнитель", "Год", "Количество треков"))

        _lunar_ui_set(self.album_sort, 'setAccessibleName', "Сортировка альбомов")

        self.album_sort.currentTextChanged.connect(lambda: self.show_albums())

        self.album_grid.filter_controls.addWidget(self.album_sort)

        self.album_reverse = False

        self.album_direction = collection_design.action("По возрастанию", "next", self._toggle_album_direction)

        self.album_grid.filter_controls.addWidget(self.album_direction)

        self.album_grid.items.album_play.connect(self.play_album_from_zero)

        self.album_grid.random_album_button = collection_design.action("Случайный альбом", "play", self._play_random_album, primary=True)

        self.album_grid.random_album_button.setEnabled(False)

        self.album_grid.header.actions.insertWidget(0, self.album_grid.random_album_button)

        self.online_covers_button = collection_design.action("Обложки онлайн", "albums", self.start_online_cover_repair)

        self.album_grid.filter_controls.addWidget(self.online_covers_button)

        self.playlists_page = collection_pages.LibraryPlaylists(shelf, db_connect)

        self.playlists_page.shuffle_requested.connect(lambda: self.play_playlist(-1, shuffle=True))

        self.playlists_page.items.favorite.connect(self._toggle_collection_favorite)

        self.playlists_page.items.menu.connect(self._track_menu)

        self.history_page = collection_pages.TimelinePage(

            shelf, lambda period: collection_queries.timeline(

                db_connect, period

            )

        )

        self.search_page = collection_pages.SearchPage(

            shelf, lambda query: collection_queries.search(db_connect, self.music_folder, query, genre_display_name)

        )

        self.search_page.opened.connect(self._open_search_entry)

        self.search_page.query_requested.connect(self.search_now)



        from PyQt6.QtGui import QShortcut, QKeySequence



        self._lunar_search_shortcut = QShortcut(

            QKeySequence("Ctrl+F"), self

        )



        self._lunar_search_shortcut.activated.connect(

            self.show_search

        )

        for view in (self.overview.recent, self.history_page.items,
                     self.search_page.items, self.playlists_page.items):
            view.artist_clicked.connect(self.show_artist_tracks)
        self.history_page.items.menu.connect(self._history_menu)
        self.search_page.menu.connect(self._collection_menu)

        self.search_page.favorite.connect(self._toggle_collection_favorite)

        self._catalog_audio_query = collection_pages.PageQuery(self)



    def _shuffle_tracks(self, tracks):

        tracks = list(tracks)

        random.shuffle(tracks)

        self._set_queue(tracks, shuffle=True)



    def _toggle_collection_favorite(self, entry):

        track = entry.track or {}

        self._track_favorite_changed(track.get("id"), not track.get("favorite", False))



    def _history_menu(self, entry, position):
        if entry.kind == "history":
            track = library.find_history_track(db_connect, entry.key)
            if track:
                self._track_menu(collection_design.track_entry(track, entry.key), position)

    def _track_menu(self, entry, position, view=None):

        track = entry.track

        if track is None:

            return

        menu = QMenu(self)

        artist = track.get("track_artist") or track.get("artist", "")

        if view is not None:

            menu.addAction(_lunar_ui_tr("Воспроизвести"), lambda: view.track_clicked.emit(entry.key))

        else:

            menu.addAction(_lunar_ui_tr("Воспроизвести"), lambda: self._set_queue([track]))

        menu.addAction(_lunar_ui_tr("Убрать из избранного" if track.get("favorite") else "Добавить в избранное"),

                       lambda: self._toggle_collection_favorite(entry))

        menu.addAction(_lunar_ui_tr("Добавить в плейлист…"), lambda: self.add_to_playlist(track))

        if artist:

            menu.addAction(_lunar_ui_tr("Открыть исполнителя"), lambda: self.show_artist_tracks(artist))

        menu.addAction(_lunar_ui_tr("Открыть альбом"), lambda: self._open_album_from_link(track.get("album_id"), track.get("album", "")))

        menu.addSeparator()
        menu.addAction(_lunar_ui_tr("Удалить файл"), lambda: self._delete_file(track))
        menu.exec(position)

    def _delete_file(self, track):
        folder = self.music_folder
        path = Path(track["file_path"])
        released = False
        playing = False
        position = 0

        def release():
            nonlocal released, playing, position
            if self.player and self._player_media_path and Path(self._player_media_path) == path:
                playing = self.player.state() == PlaybackState.PLAYING
                position = max(0, self.player.position_ms())
                self._stop_playback()
                released = True
                self.player.unload()

        try:
            if not self._music_folder_configured:
                raise ValueError("Сначала выберите папку медиатеки.")
            identity = recycle.inspect_file(folder, path)
            dialog = QMessageBox(self)
            dialog.setWindowTitle(_lunar_ui_tr("Удалить файл"))
            dialog.setTextFormat(Qt.TextFormat.PlainText)
            dialog.setText(_lunar_ui_tr("Переместить файл в корзину?"))
            dialog.setInformativeText(f"{track['track_name']}\n{path}")
            dialog.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel)
            dialog.button(QMessageBox.StandardButton.Yes).setText(_lunar_ui_tr("В корзину"))
            dialog.button(QMessageBox.StandardButton.Cancel).setText(_lunar_ui_tr("Отмена"))
            dialog.setDefaultButton(QMessageBox.StandardButton.Cancel)
            if dialog.exec() != QMessageBox.StandardButton.Yes:
                return
            if self.scan_running or self.music_folder != folder or self._closing:
                raise ValueError("Дождитесь окончания обновления медиатеки.")
            recycle.recycle_track(db_connect, folder, track, identity, release)
        except (OSError, sqlite3.Error, ValueError, RuntimeError) as exc:
            if released and path.is_file():
                self._resume_position_pending = position
                if playing:
                    self._start_current()
            QMessageBox.warning(self, _lunar_ui_tr("Удалить файл"), str(exc))
            return
        self._file_recycled(path, playing)

    def _file_recycled(self, path, playing):
        self._queue_restore_task = None
        self._catalog_audio_query.active = None
        current = bool(self.current_path and Path(self.current_path) == path)
        keep = [i for i, t in enumerate(self.queue) if Path(t["file_path"]) != path]
        remap = {old: new for new, old in enumerate(keep)}
        self.queue = [self.queue[i] for i in keep]
        self._unavailable_queue_items = {remap[i] for i in self._unavailable_queue_items if i in remap}
        self.history_pos = sum(i in remap for i in self.history[:self.history_pos + 1]) - 1
        self.history = [remap[i] for i in self.history if i in remap]
        if current:
            self._play_after_vlc_init = self._deferred_play = False
            self._resume_position_pending = 0
            self.current_path = self._player_media_path = ""
            self.current_track = None
            self.track_duration = 0
            previous = self.queue_index
            self.queue_index = -1
            if self.queue:
                next_index = min(len(self.queue) - 1, sum(i < previous for i in keep))
                self._apply_selected_track(next_index, False)
                if playing:
                    self._start_current()
            else:
                self._set_mix_mode(None)
                self.player_bar.set_track(None)
                self.player_bar.set_progress(0, 0)
                self.now_playing_page.set_track(None)
                self.home.set_now_playing(None)
                self.overview.set_track(None)
                self.settings.update(last_track_rel="", last_track_media_id="", last_position_ms=0)
                self._settings_timer.start()
        else:
            self.queue_index = remap.get(self.queue_index, -1)
        self.player_bar.set_queue(self.queue, self.queue_index)
        try:
            playback_queue.save_queue(QUEUE_PATH, self.music_folder, self.queue, mix=self._mix_active)
        except OSError as exc:
            self.statusBar().showMessage(f"Не удалось сохранить очередь: {exc}", 5000)
        self._mark_lunar_views(self.current_path)
        self.album_page.set_playing(self.current_path)
        for page in (self.library, self.favorites_page, self.artist_detail, self.genre_detail):
            page.set_playing(self.current_path)
            page.refresh(clear=True)
        if self.album_page.album_id is not None:
            self.album_page.load(self.album_page.album_id)
        for grid in (self.album_grid, self.artists_page, self.genres_page):
            if hasattr(grid, "reader"):
                grid.refresh(grid.reader)
        self.search_page.groups = {}
        self.search_page.search(self.search_page.query)
        self.playlists_page.refresh()
        self.history_page.refresh()
        self._refresh_recent()
        for key, tracks in self._mix_groups.items():
            self._mix_groups[key] = [t for t in tracks if Path(t["file_path"]) != path]
        self._refresh_mix()

    def _collection_menu(self, entry, position):

        if entry.track is not None:

            self._track_menu(entry, position)

            return

        root = self.music_folder

        if entry.kind == "albums":

            reader = partial(fetch_album_tracks, entry.key)

        elif entry.kind == "artists":

            reader = partial(search_tracks, "", None, "Название", False, root, artist=entry.key)

        elif entry.kind == "genres" and isinstance(entry.key, tuple) and len(entry.key) in (2, 3) and entry.key[0] != "expand":

            tags = (entry.key[2],) if len(entry.key) == 3 else tuple(row[1] for row in entry.key[1])

            reader = partial(search_tracks, "", tags, "Название", False, root)

        else:

            return

        menu = QMenu(self)

        play = menu.addAction(_lunar_ui_tr("Слушать"))

        shuffle = menu.addAction(_lunar_ui_tr("Перемешать"))

        selected = menu.exec(position)

        if selected in (play, shuffle):

            self._catalog_audio_query.load(reader, lambda tracks, error: self._play_catalog(tracks, error, selected is shuffle))



    def _play_catalog(self, tracks, error, shuffle):

        if error is not None or not tracks:

            self.statusBar().showMessage(f"Не удалось открыть подборку: {error or 'нет композиций'}", 5000)

        elif shuffle:

            self._shuffle_tracks(tracks)

        else:

            self._set_queue(tracks)





    def _install_lunar_navigation(self):

        if not self._lunar:

            return



        for page, previous in (

            (self.artist_detail, self.show_artists),

            (self.genre_detail, self.show_genres),

            (self.album_page, self.show_albums),

        ):

            page.back.disconnect(previous)

            page.back.connect(self._lunar_back)



        panel = self.playlists_page



        panel.grid.selected.disconnect()

        panel.grid.selected.connect(self.show_playlist_detail)



        from PyQt6.QtWidgets import QPushButton



        for button in panel.header.findChildren(QPushButton):

            if button.text() == "К плейлистам":

                button.clicked.disconnect()

                button.clicked.connect(self._lunar_back)

                break



    def _lunar_back(self):

        self._lunar_navigation.back()



    @navigable

    def show_playlist_detail(self, playlist_id):

        self.stack.setCurrentWidget(self.playlists_page)

        self.sidebar.set_active(self.sidebar.btn_playlists)

        self.playlists_page.refresh(playlist_id)



    def _open_search_entry(self, entry):

        if entry.kind == "tracks":

            self._set_queue([row.track for row in self.search_page.groups.get("tracks", ())], entry.key)

        elif entry.kind == "albums":

            self.show_album(entry.key)

        elif entry.kind == "artists":

            self.show_artist_tracks(entry.key)

        elif entry.kind == "genres":

            self.show_genre_tracks(entry.key)

        elif entry.kind == "playlist":

            self.show_playlist_detail(entry.key)



    def _load_saved_view_state(self) -> None:

        geometry = self.settings.get("geometry")

        try:

            if isinstance(geometry, dict):

                self.setGeometry(

                    int(geometry.get("x", 100)),

                    int(geometry.get("y", 100)),

                    int(geometry.get("w", 1280)),

                    int(geometry.get("h", 800)),

                )

        except Exception:

            pass



    def _post_start(self) -> None:

        create_desktop_shortcut_async()

        self._request_vlc_initialization()

        self._validate_music_folder()



    # ------------------------------------------------------------------ folder

    def _validate_music_folder(self) -> None:

        root = self.music_folder if self._music_folder_configured else None

        saved_rel = self.settings.get("last_track_rel", "")

        saved_id = self.settings.get("last_track_media_id", "")

        self.startup_stage.emit("Открываем локальную медиатеку")

        task = startup.ResultTask(lambda: startup.open_library(DB_PATH, root, saved_rel, saved_id))

        self._index_task = task

        task.signals.finished.connect(self._on_index_opened)

        self._startup_pool.start(task)



    def _on_index_opened(self, result, error) -> None:

        self._index_task = None

        self._startup_pending = False

        if self._closing:

            return

        if self._lunar:

            self.overview.set_startup_pending(False)

        if error is not None:

            self._deferred_play = False

            self._deferred_mix = None

            self.startup_finished.emit(str(error))

            self.statusBar().showMessage(f"Не удалось открыть медиатеку: {error}")

            if self._lunar:

                self.overview.set_mix_catalog({}, self._mix_selected)

            return



        self._profile_ready = True

        same_root, track = result

        if same_root:

            self.startup_stage.emit("Восстанавливаем выбранную композицию")

            self._startup_scan_pending = self._lunar

            self._select_first_track()

            if track is not None:
                saved_rel = self.settings.get("last_track_rel", "")
                saved_id = self.settings.get("last_track_media_id", "")
                matches = track.get("media_id") == saved_id if saved_id else bool(saved_rel and track.get("relative_path") == saved_rel)
                if not matches or not (self.settings.get("restore_queue", True) or self.settings.get("restore_position", True)):
                    track = None
            self._lunar_autoplay_pending = bool(self.settings.get("autoplay_on_start", False))
            if track is not None:

                self.queue = [track]

                saved_rel = self.settings.get("last_track_rel")

                saved_id = self.settings.get("last_track_media_id")

                is_saved = track["relative_path"] == saved_rel or bool(saved_id and track.get("media_id") == saved_id)

                self._apply_selected_track(0, is_saved)

            self._refresh_mix()

            self.library.invalidate_results()

            if not self._lunar:

                self.start_scan(silent=True)

        elif self._music_folder_configured and self.music_folder.is_dir():

            self.start_scan(silent=True)

        else:

            self._cancel_play_request()

            if self._lunar:

                self.overview.set_mix_catalog({}, self._mix_selected)

            QTimer.singleShot(0, lambda: self.choose_music_folder(initial=True))

        from musiclocal.page_preferences import restore
        if same_root:
            restore(self)
        self.startup_finished.emit("")

        QTimer.singleShot(0, self._refresh_recent)

        if track is not None:

            self._play_selected_if_requested()



    def choose_music_folder(self, initial: bool = False) -> None:

        if self.scan_running:

            self.statusBar().showMessage(_lunar_ui_tr("Дождись завершения текущего сканирования."), 5000)

            return

        start = str(

            self.music_folder

            if self._music_folder_configured

            and self.music_folder.exists()

            and self.music_folder.is_dir()

            else Path.home()

        )

        folder = QFileDialog.getExistingDirectory(self, "Выберите папку с музыкой", start)

        if not folder:

            if initial:

                self.statusBar().showMessage(_lunar_ui_tr("Папка с музыкой не выбрана"))

            return

        self._play_after_vlc_init = False

        self._deferred_play = False

        self._deferred_mix = None

        self._queue_restore_task = None

        self._startup_scan_pending = False

        self._finish_listening_session(completed=False)

        if self.player is not None:

            try:

                self.player.stop()

            except Exception:

                pass

        self.current_track = None

        self.current_path = ""

        self.track_duration = 0

        self.queue = []

        self._unavailable_queue_items.clear()

        self.queue_index = -1

        self._mix_generation += 1

        self._mix_groups = {}

        self._set_mix_mode(None)

        if self._lunar:

            self.overview.set_mix_catalog({}, self._mix_selected)

            self.overview.set_mix_loading()

        self.history = []

        self.history_pos = -1

        self.player_bar.set_track(None)

        self.player_bar.set_playing(False)

        self.player_bar.set_queue([], -1)

        self._player_media_path = ""

        self.home.set_now_playing(None)

        self.overview.set_track(None)

        self.album_page.track_list.set_playing_path(None)

        self.library.set_playing(None)



        self.music_folder = Path(folder).resolve()

        self._music_folder_configured = True

        self.settings["music_folder"] = str(self.music_folder)

        save_settings(self.settings)

        self.sidebar.set_music_path(self.music_folder)

        for page in (self.album_page, self.library, self.favorites_page):

            page.music_folder = self.music_folder

            page.track_list.music_folder = self.music_folder

        self._reset_library_views()

        self.start_scan()



    def _reset_library_views(self) -> None:

        self.home._loaded_once = False

        self.library.results = []

        self.library.track_list.set_tracks([])

        self.history_page.refresh()



    def _make_cover_repair_task(self) -> CoverRepairTask:

        task = CoverRepairTask(self.music_folder)

        task.signals.finished.connect(self._cover_repair_finished)

        task.signals.error.connect(

            lambda message: self.statusBar().showMessage(f"Обложки: {message}", 5000)

        )

        return task



    def start_scan(self, silent: bool = False) -> None:

        if not self._profile_ready or self.scan_running or not self.music_folder:

            return



        self.scan_running = True

        self.scan_silent = bool(silent)

        self.scan_overlay = None

        self.scan_progress = None

        self.scan_detail = None



        if not self.scan_silent:

            overlay = QFrame(self)

            overlay.setObjectName("ScanOverlay")

            overlay.setGeometry(self.rect())

            outer = QVBoxLayout(overlay)

            outer.setAlignment(Qt.AlignmentFlag.AlignCenter)



            card = QFrame()

            card.setObjectName("ScanCard")

            card.setFixedWidth(590)

            layout = QVBoxLayout(card)

            layout.setContentsMargins(34, 30, 34, 30)

            layout.setSpacing(13)



            title = _lunar_ui_widget(QLabel("Индексируем музыкальную библиотеку"), "Индексируем музыкальную библиотеку")

            title.setObjectName("ScanTitle")

            layout.addWidget(title)

            folder_label = QLabel(str(self.music_folder))

            folder_label.setObjectName("MutedText")

            folder_label.setWordWrap(True)

            layout.addWidget(folder_label)



            self.scan_progress = QProgressBar()

            self.scan_progress.setRange(0, 100)

            self.scan_progress.setValue(0)

            layout.addWidget(self.scan_progress)

            self.scan_detail = _lunar_ui_widget(QLabel("Подготовка…"), "Подготовка…")

            self.scan_detail.setObjectName("DimText")

            layout.addWidget(self.scan_detail)



            outer.addWidget(card)

            overlay.show()

            self.scan_overlay = overlay

            self.statusBar().showMessage(_lunar_ui_tr("Сканирование библиотеки…"))

        else:

            self.statusBar().showMessage(_lunar_ui_tr("Проверяем изменения в медиатеке в фоне…"))



        task = ScanTask(self.music_folder)

        self._scan_task = task

        task.signals.progress.connect(self._scan_progress)

        task.signals.finished.connect(self._scan_finished)

        task.signals.error.connect(self._scan_error)

        QThreadPool.globalInstance().start(task)



    def _scan_progress(self, current: int, total: int, title: str) -> None:

        if self.scan_silent:

            self.statusBar().showMessage(

                f"Проверяем медиатеку: {current:,} / {total:,} • {title}".replace(",", " ")

            )

        elif self.scan_progress is not None and self.scan_detail is not None:

            self.scan_progress.setValue(int(current * 100 / total) if total else 0)

            self.scan_detail.setText(f"{current:,} / {total:,}   •   {title}".replace(",", " "))



    def _dispose_scan_overlay(self) -> None:

        overlay = self.scan_overlay

        self.scan_overlay = None

        self.scan_progress = None

        self.scan_detail = None

        if overlay is not None:

            overlay.hide()

            overlay.deleteLater()



    def _scan_finished(self, success: int, failed: int) -> None:

        if self._closing:

            return

        was_silent = self.scan_silent

        self.scan_running = False

        self.scan_silent = False

        self._dispose_scan_overlay()

        self._scan_task = None



        current_page = self.stack.currentWidget()

        if current_page is self.home:

            mode, reverse = self.home.sort.current()

            self.home.load_albums(mode, reverse)

        else:

            # Avoid constructing a potentially huge album grid while it is hidden.

            self.home._loaded_once = False



        if not self._lunar:

            self.library.reload_genres()

        self.library.invalidate_results()

        self.library.set_playing(self.current_path)

        if current_page is self.favorites_page:

            self.favorites_page.refresh()

            self.favorites_page.set_playing(self.current_path)

        if current_page is self.album_page and self.album_page.album_id is not None:

            self.album_page.load(self.album_page.album_id)

            self.album_page.track_list.set_playing_path(self.current_path)

        if current_page is self.history_page:

            self.history_page.refresh()

        if current_page is self.artists_page:

            self.show_artists()

        if current_page is self.genres_page:

            self.show_genres()

        if self._lunar and current_page is self.album_grid:

            self.show_albums()

        if current_page is self.playlists_page:

            self.playlists_page.refresh()

        if not self.current_track or not self.current_path or not Path(self.current_path).is_file():

            self._select_first_track()

        self._refresh_mix()



        self._cover_repair_task = self._make_cover_repair_task()

        QThreadPool.globalInstance().start(self._cover_repair_task, -2)



        summary = f"Библиотека готова: {success:,} треков".replace(",", " ")

        if failed:

            summary += f" • пропущено: {failed:,}".replace(",", " ")

        if was_silent:

            summary = "Медиатека проверена · " + summary

        self.statusBar().showMessage(summary, 7000)



    def _scan_error(self, message: str) -> None:

        was_silent = self.scan_silent

        self.scan_running = False

        self.scan_silent = False

        self._deferred_play = False

        self._deferred_mix = None

        self._dispose_scan_overlay()

        self._scan_task = None



        if was_silent:

            # Cached tracks remain visible; a later manual scan can retry.

            self.statusBar().showMessage(

                f"Не удалось проверить медиатеку: {message}",

                12000,

            )

        else:

            QMessageBox.critical(self, "Ошибка сканирования", message)



    def _cover_repair_finished(self, repaired: int) -> None:

        self._cover_repair_task = None

        if repaired:

            COVER_CACHE.clear()

            if self._lunar:

                self.catalog_shelf.invalidate()

            current_page = self.stack.currentWidget()

            if current_page is self.home:

                mode, reverse = self.home.sort.current()

                self.home.load_albums(mode, reverse)

            else:

                self.home._loaded_once = False

            # Re-query all views whose album-level cover paths may have changed.

            self.library.invalidate_results()

            self.library.set_playing(self.current_path)

            if current_page is self.album_page and self.album_page.album_id is not None:

                self.album_page.load(self.album_page.album_id)

                self.album_page.track_list.set_playing_path(self.current_path)

            if self.current_track:

                album_info = fetch_album_info(int(self.current_track.get("album_id") or 0))

                self.current_track["cover_path"] = album_info.get("cover_path", "") if album_info else ""

                for queued_track in self.queue:

                    if (

                        queued_track.get("artist") == self.current_track.get("artist")

                        and queued_track.get("album") == self.current_track.get("album")

                    ):

                        queued_track["cover_path"] = self.current_track["cover_path"]

                self.player_bar.set_track(self.current_track)

                self.home.set_now_playing(self.current_track)

            self.statusBar().showMessage(

                f"Обложки восстановлены из метаданных: {repaired} альбомов", 7000

            )

        else:

            self.statusBar().showMessage(

                "Проверка обложек завершена: встроенные изображения не обнаружены.", 7000

            )



    def start_online_cover_repair(self) -> None:

        if self._cover_repair_task is not None:

            self._cover_repair_task.cancel()

        if self._online_cover_repair_task is not None:

            self._online_cover_repair_task.cancel()

            button = self.online_covers_button if self._lunar else self.home.online_covers_button

            button.setEnabled(False)

            _lunar_ui_set(button, 'setText', "Останавливаем…")

            return

        button = self.online_covers_button if self._lunar else self.home.online_covers_button

        button.setEnabled(True)

        _lunar_ui_set(button, 'setText', "Остановить поиск")

        self.statusBar().showMessage("Ищем недостающие обложки в MusicBrainz / Cover Art Archive…")

        task = OnlineCoverRepairTask()

        self._online_cover_repair_task = task

        task.signals.progress.connect(self._online_cover_progress)

        task.signals.finished.connect(self._online_cover_finished)

        task.signals.error.connect(self._online_cover_error)

        QThreadPool.globalInstance().start(task, -2)



    def _online_cover_progress(self, current: int, total: int, album_label: str) -> None:

        self.statusBar().showMessage(

            f"Поиск обложек: {current:,}/{total:,} · {album_label}".replace(",", " ")

        )



    def _online_cover_finished(self, found: int, misses: int, total: int, cancelled: bool) -> None:

        self._online_cover_repair_task = None

        button = self.online_covers_button if self._lunar else self.home.online_covers_button

        button.setEnabled(True)

        _lunar_ui_set(button, 'setText', "Обложки онлайн")

        if found:

            COVER_CACHE.clear()

            if self._lunar:

                self.catalog_shelf.invalidate()

                if self.stack.currentWidget() is self.album_grid:

                    self.show_albums()

                self.library.refresh()

            else:

                mode, reverse = self.home.sort.current()

                self.home.load_albums(mode, reverse)

                self.library.refresh(

                    self.search_header.edit.text().strip()

                    if self.sidebar.btn_search.isChecked() else ""

                )

            self.library.set_playing(self.current_path)

            if self.album_page.album_id is not None and self.stack.currentWidget() is self.album_page:

                self.album_page.load(self.album_page.album_id)

                self.album_page.track_list.set_playing_path(self.current_path)

            if self.current_track:

                conn = db_connect()

                try:

                    cover_row = conn.execute(

                        "SELECT cover_path FROM albums WHERE artist=? AND album_name=?",

                        (self.current_track.get("artist"), self.current_track.get("album")),

                    ).fetchone()

                finally:

                    conn.close()

                self.current_track["cover_path"] = cover_row[0] if cover_row and cover_row[0] else ""

                for queued_track in self.queue:

                    if (

                        queued_track.get("artist") == self.current_track.get("artist")

                        and queued_track.get("album") == self.current_track.get("album")

                    ):

                        queued_track["cover_path"] = self.current_track["cover_path"]

                self.home.set_now_playing(self.current_track)

                self.player_bar.set_track(self.current_track)

        if total == 0:

            message = "Все альбомы уже с обложками или недавно проверялись онлайн."

        elif cancelled:

            message = f"Поиск остановлен: найдено {found}, не найдено {misses}, обработано {total}."

        else:

            message = f"Поиск обложек завершён: найдено {found}, не найдено {misses} (проверено {total})."

        self.statusBar().showMessage(message, 10000)



    def _online_cover_error(self, message: str) -> None:

        self._online_cover_repair_task = None

        button = self.online_covers_button if self._lunar else self.home.online_covers_button

        button.setEnabled(True)

        _lunar_ui_set(button, 'setText', "Обложки онлайн")

        self.statusBar().showMessage(f"Не удалось выполнить поиск обложек: {message}", 10000)



    # ---------------------------------------------------------------- navigation

    def _clear_search(self) -> None:

        self.search_header._timer.stop()

        self.search_header.edit.blockSignals(True)

        self.search_header.edit.clear()

        self.search_header.edit.blockSignals(False)

        if self.search_header.edit.hasFocus():

            self.stack.setFocus(Qt.FocusReason.OtherFocusReason)



    @navigable

    def show_home(self) -> None:

        self._clear_search()

        self.stack.setCurrentWidget(self.overview)

        self.sidebar.set_active(self.sidebar.btn_home)

        self.overview.set_track(self.current_track)

        self.overview.set_playing(self.player_bar.play_btn._playing)

        self._refresh_recent()



    def _refresh_recent(self) -> None:

        if not self._profile_ready or self._closing:

            return

        self._recent_query.load(

            lambda: library.recent_tracks(db_connect, fetch_listening_view("История", limit=20))
            if self._lunar else fetch_listening_view("История", limit=20),

            lambda rows, error: self.overview.set_recent(rows or [], error=error is not None)

            if not self._closing else None,

        )



    def _show_track_filter(self, button, title, *, artist="", genres=None) -> None:

        self._clear_search()

        self.library.set_filter(title, artist=artist, genres=genres)

        self.library.refresh("")

        self.library.set_playing(self.current_path)

        self.stack.setCurrentWidget(self.library)

        self.sidebar.set_active(button)



    @navigable

    def show_library(self) -> None:

        if self._lunar:

            self._clear_search()

            root = self.music_folder

            self.library.configure(

                lambda query, sort, reverse, genre: search_tracks(

                    query, genre, sort, reverse, root

                ),

                title="Композиции",

                caption="Вся твоя музыка. В одном месте.",

                genres=lunar_tracks_genre_options(),

            )

            self.stack.setCurrentWidget(self.library)

            self.sidebar.set_active(self.sidebar.btn_tracks)

            return

        self._show_track_filter(self.sidebar.btn_tracks, "Все композиции")



    @navigable

    def show_artists(self) -> None:

        self._clear_search()

        self.stack.setCurrentWidget(self.artists_page)

        self.sidebar.set_active(self.sidebar.btn_artists)

        if self._lunar:

            self.artists_page.refresh(lambda: collection_queries.artists(db_connect))

            return

        try:

            self.artists_page.load([

                (artist["name"], f"Треков {artist['track_count']}", artist["name"])

                for artist in library.fetch_artists(db_connect)

            ])

        except sqlite3.Error:

            self.artists_page.load([], error=True)



    @navigable

    def show_artist_tracks(self, artist) -> None:

        if self._lunar:

            self._clear_search()

            root = self.music_folder

            self.artist_detail.configure(

                lambda query, sort, reverse, _: search_tracks(query, None, sort, reverse, root, artist=artist),

                title=artist, caption="Исполнитель",

            )

            self.stack.setCurrentWidget(self.artist_detail)

            self.sidebar.set_active(self.sidebar.btn_artists)

            return

        self._show_track_filter(self.sidebar.btn_artists, artist, artist=artist)



    @navigable

    def show_genres(self) -> None:

        self._clear_search()

        self.stack.setCurrentWidget(self.genres_page)

        self.sidebar.set_active(self.sidebar.btn_genres)

        if self._lunar:

            self.genres_page.refresh(lambda: collection_queries.genres(db_connect, genre_display_name))

            return

        try:

            self.genres_page.load([

                (label, "", values) for label, values in genre_display_options(fetch_genres())

            ])

        except sqlite3.Error:

            self.genres_page.load([], error=True)



    @navigable

    def show_genre_tracks(self, genres) -> None:

        if self._lunar:

            self._clear_search()

            category, subgenres, *selected = genres

            root = self.music_folder

            tags = tuple(row[1] for row in subgenres)

            self.genre_detail.configure(

                lambda query, sort, reverse, tag: search_tracks(query, tags if tag is None else (tag,), sort, reverse, root),

                title=lunar_mix.labels()[category], genres=subgenres,

            )

            if selected:

                self.genre_detail.genre_combo.setCurrentIndex(self.genre_detail.genre_combo.findData(selected[0]))

            self.stack.setCurrentWidget(self.genre_detail)

            self.sidebar.set_active(self.sidebar.btn_genres)

            return

        genres = tuple(genres)

        self._show_track_filter(self.sidebar.btn_genres, genre_display_name(genres[0]), genres=genres)



    @navigable

    def show_playlists(self) -> None:

        self._clear_search()

        self.stack.setCurrentWidget(self.playlists_page)

        self.sidebar.set_active(self.sidebar.btn_playlists)

        if self._lunar:

            self.playlists_page.browse()

        else:

            self.playlists_page.refresh()



    def create_playlist(self, on_created=None) -> None:

        name, accepted = QInputDialog.getText(self, "Новый плейлист", "Название")

        if not accepted:

            return



        def write():

            with closing(db_connect()) as conn:

                return playlists.create_playlist(conn, name)



        def complete(playlist_id, error):

            if error is not None:

                self.statusBar().showMessage(str(error), 6000)

            elif on_created is not None:

                on_created(playlist_id)

            else:

                self.playlists_page.refresh(playlist_id)



        self._write_library(write, complete)



    def rename_playlist(self) -> None:

        playlist_id, old_name = self.playlists_page.selected_playlist()

        name, accepted = QInputDialog.getText(self, "Переименовать плейлист", "Название", text=old_name)

        if accepted:

            self._edit_playlist(playlists.rename_playlist, playlist_id, name)



    def delete_playlist(self) -> None:

        playlist_id, name = self.playlists_page.selected_playlist()

        answer = QMessageBox.question(

            self, "Удалить плейлист", f"Удалить плейлист «{name}»?",

            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,

            QMessageBox.StandardButton.No,

        )

        if answer == QMessageBox.StandardButton.Yes:

            self._edit_playlist(playlists.delete_playlist, playlist_id)



    def remove_playlist_track(self) -> None:

        self._edit_playlist(

            playlists.remove_track, self.playlists_page.selected_playlist()[0], self.playlists_page.selected_media()

        )



    def move_playlist_track(self, direction) -> None:

        media_id = self.playlists_page.selected_media()

        self._edit_playlist(

            playlists.move_track, self.playlists_page.selected_playlist()[0], media_id, direction, media_id=media_id

        )



    def _edit_playlist(self, operation, playlist_id, *args, media_id="") -> None:

        def write():

            with closing(db_connect()) as conn:

                operation(conn, playlist_id, *args)



        def complete(_result, error):

            if error is not None:

                self.statusBar().showMessage(f"Не удалось изменить плейлист: {error}", 6000)

            elif self.playlists_page.selected_playlist()[0] == playlist_id:

                self.playlists_page.refresh(playlist_id, media_id)



        self._write_library(write, complete)



    def _write_library(self, write, complete):

        task = startup.ResultTask(write)

        self._library_writes.add(task)



        def finish(result, error):

            self._library_writes.discard(task)

            if not self._closing:

                complete(result, error)



        task.signals.finished.connect(finish)

        self._write_pool.start(task)



    def add_to_playlist(self, track) -> None:

        if not track:

            return

        try:

            if not track.get("media_id"):

                track = library.find_history_track(db_connect, track.get("file_path", "")) or track

            media_id = track.get("media_id")

            if not media_id:

                self.statusBar().showMessage("Дождись завершения сканирования этого трека.", 5000)

                return

            with closing(db_connect()) as conn:

                lists = playlists.list_playlists(conn)

            menu = QMenu(self)

            new_list = menu.addAction(_lunar_ui_tr("Новый плейлист…"))

            if lists:

                menu.addSeparator()

            actions = {menu.addAction(name): playlist_id for playlist_id, name, _ in lists}

            action = menu.exec(QCursor.pos())

            if not action:

                return

            if action == new_list:

                self.create_playlist(lambda playlist_id: self._save_playlist_track(playlist_id, media_id, track))

            else:

                self._save_playlist_track(actions[action], media_id, track)

        except sqlite3.Error as exc:

            self.statusBar().showMessage(f"Не удалось добавить трек: {exc}", 5000)



    def _save_playlist_track(self, playlist_id, media_id, track):

        def write():

            with closing(db_connect()) as conn:

                playlists.add_track(

                    conn, playlist_id, media_id, track["track_name"], track.get("track_artist") or track["artist"]

                )



        def complete(_result, error):

            if error is not None:

                self.statusBar().showMessage(f"Не удалось добавить трек: {error}", 5000)

            else:

                self.playlists_page.refresh(playlist_id, media_id)

                self.statusBar().showMessage(_lunar_ui_tr("Трек есть в плейлисте."), 3500)



        self._write_library(write, complete)



    def play_playlist(self, row: int, *, shuffle=False) -> None:

        tracks = [track for _, _, _, track in self.playlists_page.tracks if track is not None]

        if shuffle:

            self._shuffle_tracks(tracks)

            return

        if row >= 0:

            selected = self.playlists_page.tracks[row][3]

            if selected is None:

                self.statusBar().showMessage(_lunar_ui_tr("Файл из плейлиста пока недоступен."), 5000)

                return

            index = tracks.index(selected)

        else:

            index = 0

        self._set_queue(tracks, index, False)



    def show_profile_menu(self) -> None:

        menu = QMenu(self)

        export_action = menu.addAction(_lunar_ui_tr("Экспортировать профиль…"))

        import_action = menu.addAction(_lunar_ui_tr("Импортировать профиль…"))

        motion_options = {}

        if self._lunar:

            motion = menu.addMenu(_lunar_ui_tr("Движение"))

            for mode, title in (("full", "Полное"), ("reduced", "Сниженное"), ("off", "Выключено")):

                action = motion.addAction(title)

                action.setCheckable(True)

                action.setChecked(mode == self._lunar_motion)

                motion_options[action] = mode

        button = self.sidebar.btn_profile

        chosen = menu.exec(button.mapToGlobal(button.rect().bottomLeft()))

        if chosen in (export_action, import_action):

            self._start_profile_transfer(importing=chosen == import_action)

        elif chosen in motion_options:

            self._set_lunar_motion(motion_options[chosen])

            self.settings["lunar_motion"] = self._lunar_motion

            self._settings_timer.start()



    def _start_profile_transfer(self, *, importing: bool) -> None:

        if self._profile_task is not None:

            return

        if importing:

            path, _ = QFileDialog.getOpenFileName(self, "Импорт профиля", "", "Профиль Music Local (*.json)")

        else:

            path, _ = QFileDialog.getSaveFileName(

                self, "Экспорт профиля", str(Path.home() / "music-local-profile.json"), "Профиль Music Local (*.json)"

            )

        if not path:

            return

        profile_path = Path(path)

        if not importing and (profile_path.suffix.lower() != ".json" or

                              profile_path.resolve() in {SETTINGS_PATH.resolve(), QUEUE_PATH.resolve()}):

            self.statusBar().showMessage("Выбери отдельный файл профиля с расширением .json.", 6000)

            return

        operation = transfer.import_profile if importing else transfer.export_profile

        task = ProfileTask(db_connect, operation, profile_path, importing)

        task.signals.finished.connect(self._profile_transfer_finished)

        self._profile_task = task

        self.sidebar.btn_profile.setEnabled(False)

        self.statusBar().showMessage(_lunar_ui_tr("Переносим пользовательские данные…"))

        QThreadPool.globalInstance().start(task)



    def _profile_transfer_finished(self, importing, result, error) -> None:

        self._profile_task = None

        self.sidebar.btn_profile.setEnabled(True)

        if error:

            self.statusBar().showMessage(_lunar_ui_tr("Не удалось перенести данные."), 5000)

            QMessageBox.warning(self, "Перенос данных профиля", error)

            return

        if importing:

            self.favorites_page.refresh()

            self.library.refresh()

            self.playlists_page.refresh()

            if self.stack.currentWidget() is self.overview:

                self.show_home()

            elif self.stack.currentWidget() is self.history_page:

                self.history_page.refresh()

            elif self.stack.currentWidget() is self.yearly_recap_page:

                self.load_yearly_recap(self.yearly_recap_page.selected_year())

        action = "Импортировано" if importing else "Экспортировано"

        self.statusBar().showMessage(

            f"{action} · избранное {result['favorites']} · плейлисты {result['playlists']} · "

            f"сессии {result['history']}", 9000,

        )



    def _toggle_album_direction(self):

        self.album_reverse = not self.album_reverse

        self.album_direction.setText("По убыванию" if self.album_reverse else "По возрастанию")

        self.show_albums()



    def _play_random_album(self):

        query = self.album_grid.filter.text().strip().casefold()

        entries = [e for e in self.album_grid.data if e.album_count and query in (e.title + " " + e.subtitle).casefold()]

        if entries and self.album_grid.collection_ready and not self.album_grid.collection_error:

            self.play_album_from_zero(random.choice(entries).key)



    @navigable

    def show_albums(self) -> None:

        if self._lunar:

            self._clear_search()

            self.stack.setCurrentWidget(self.album_grid)

            self.sidebar.set_active(self.sidebar.btn_collection)

            mode = self.album_sort.currentText()

            reverse = self.album_reverse

            self.album_grid.refresh(lambda: collection_queries.albums(db_connect, mode, reverse))

            return

        self.stack.setCurrentWidget(self.home)

        self.sidebar.set_active(self.sidebar.btn_collection)

        self.home.set_now_playing(self.current_track)

        if not self.home._loaded_once:

            mode, reverse = self.home.sort.current()

            self.home.load_albums(mode, reverse)



    @navigable

    def show_history(self) -> None:

        self.stack.setCurrentWidget(self.history_page)

        self.sidebar.set_active(self.sidebar.btn_history)

        self.history_page.refresh()



    @navigable

    def show_yearly_recap(self) -> None:

        self.stack.setCurrentWidget(self.yearly_recap_page)

        self.sidebar.set_active(self.sidebar.btn_yearly)

        self.load_yearly_recap(self.yearly_recap_page.selected_year())



    def load_yearly_recap(self, year: Optional[int] = None) -> None:

        self._yearly_recap_generation += 1

        generation = self._yearly_recap_generation

        self.yearly_recap_page.set_loading()

        task = YearlyRecapTask(generation, year)

        self._yearly_recap_task = task

        task.signals.finished.connect(self._yearly_recap_loaded)

        QThreadPool.globalInstance().start(task, 1)



    def _yearly_recap_loaded(

        self,

        generation: int,

        year: int,

        years: list,

        data: dict,

        error: str,

    ) -> None:

        if generation != self._yearly_recap_generation:

            return

        self._yearly_recap_task = None

        if error:

            self.yearly_recap_page.set_error(error)

            self.statusBar().showMessage(f"Не удалось подготовить итоги года: {error}", 7000)

            return

        self.yearly_recap_page.set_years(years, year)

        self.yearly_recap_page.set_data(data)

        if data.get("has_data"):

            self.statusBar().showMessage(f"Итоги прослушиваний за {year} год готовы.", 4000)

        else:

            self.statusBar().showMessage(f"За {year} год пока нет сохранённых прослушиваний.", 5000)



    def _start_yearly_recap_playback(self, data: dict) -> None:

        if not data or not data.get("has_data"):

            return

        if not self._music_folder_configured or not self.music_folder.exists():

            self.yearly_recap_page.playback_note.setText(

                "Выбери доступную папку с музыкой, чтобы включить песни из итогов."

            )

            return



        playable = []

        root = self.music_folder.resolve()

        for item in data.get("top_tracks") or []:

            track = dict(item)

            raw_path = str(track.get("file_path") or "")

            if not raw_path:

                continue

            try:

                path = Path(raw_path).resolve()

                if not path.is_file():

                    continue

                relative = path.relative_to(root)

            except (OSError, ValueError):

                continue

            track["file_path"] = str(path)

            track["relative_path"] = relative.as_posix()

            if str(track.get("track_key", "")).startswith(MEDIA_PREFIX):

                track["media_id"] = track["track_key"]

            track["track_name"] = track.get("track_name") or "Неизвестный трек"

            track["track_artist"] = track.get("track_artist") or track.get("artist") or "Неизвестный исполнитель"

            track["artist"] = track.get("artist") or track["track_artist"]

            track["album"] = track.get("album") or "Без названия"

            track["cover_path"] = track.get("cover_path") or ""

            playable.append(track)



        if not playable:

            self.yearly_recap_page.playback_note.setText(

                "Итоги готовы, но файлы из годовой подборки не найдены в выбранной папке."

            )

            self.statusBar().showMessage(

                "Не удалось запустить фоновую подборку: локальные файлы не найдены.",

                6000,

            )

            return



        self._set_queue(playable, 0, False)

        self.yearly_recap_page.playback_note.setText(

            f"В фоне играет годовая подборка · {len(playable)} треков."

        )

        self.statusBar().showMessage(

            f"Запущена годовая подборка: {len(playable)} самых прослушиваемых треков.",

            5000,

        )



    @navigable

    def show_favorites(self) -> None:

        self.stack.setCurrentWidget(self.favorites_page)

        self.sidebar.set_active(self.sidebar.btn_favorites)

        if self._lunar:

            root = self.music_folder

            self.favorites_page.configure(

                lambda query, sort, reverse, _: (

                    collection_queries.favorite_collection(

                        fetch_favorite_tracks(root),

                        query, sort, reverse

                    )

                )

            )

        else:

            self.favorites_page.refresh()

        self.favorites_page.set_playing(self.current_path)



    @navigable

    def show_now_playing(self) -> None:

        if self.stack.currentWidget() is self.now_playing_page:

            return

        self._now_playing_return_widget = self.stack.currentWidget()

        self._now_playing_return_button = next(

            (button for button in (

                self.sidebar.btn_home, self.sidebar.btn_collection, self.sidebar.btn_history,

                self.sidebar.btn_yearly, self.sidebar.btn_search, self.sidebar.btn_favorites,

                self.sidebar.btn_tracks, self.sidebar.btn_artists, self.sidebar.btn_genres, self.sidebar.btn_playlists

            ) if button.isChecked()),

            None

        )

        self.now_playing_page.set_track(

            self.current_track, self.player_bar.current_ms, self.player_bar.total_ms,

            self.player_bar.play_btn._playing

        )

        self.stack.setCurrentWidget(self.now_playing_page)

        self.sidebar.set_active(None)

        if self._lunar and self._lunar_motion == "full" and self.current_track:

            self._cover_transition.fly(self.player_bar.cover, self.now_playing_page.cover)



    def back_from_now_playing(self) -> None:

        if self._lunar and hasattr(self, '_lunar_navigation'):

            self._lunar_back()

            return

        target = getattr(self, "_now_playing_return_widget", None)

        if target is None or target is self.now_playing_page:

            self.show_home()

            return

        self.stack.setCurrentWidget(target)

        self.sidebar.set_active(getattr(self, "_now_playing_return_button", None))

        if self._lunar and self._lunar_motion == "full" and self.current_track:

            self._cover_transition.fly(self.now_playing_page.cover, self.player_bar.cover)



    def play_favorites_all(self) -> None:

        tracks = self.favorites_page.results if self._lunar else fetch_favorite_tracks(self.music_folder)

        self._set_queue(tracks)



    def shuffle_favorites(self) -> None:

        tracks = self.favorites_page.results if self._lunar else fetch_favorite_tracks(self.music_folder)

        self._shuffle_tracks(tracks)



    def play_favorite_index(self, index: int) -> None:

        if self.favorites_page.results:

            self._set_queue(self.favorites_page.results, index, False)



    def play_history_path(self, path: str) -> None:

        try:

            track = library.find_history_track(db_connect, path)

        except sqlite3.Error:

            track = None

        if track and Path(resolve_track_path(track, self.music_folder)).is_file():

            self._set_queue([track])

            return

        self.statusBar().showMessage(

            "Этот трек не входит в текущую библиотеку. Обнови папку музыки или выполни сканирование.",

            7000,

        )



    @navigable

    def show_search(self) -> None:

        if self._lunar:

            self.search_now(self.search_header.edit.text())

            self.search_header.edit.setFocus()

            return

        self.library.set_filter("Поиск")

        self.stack.setCurrentWidget(self.library)

        self.sidebar.set_active(self.sidebar.btn_search)

        self.search_header.edit.setFocus()

        self.library.refresh(self.search_header.edit.text().strip())

        self.library.set_playing(self.current_path)



    @navigable

    def search_now(self, query: str) -> None:

        if self._lunar:

            query = str(query or "").strip()

            self.stack.setCurrentWidget(self.search_page)

            self.sidebar.set_active(self.sidebar.btn_search)

            self.search_header._timer.stop()

            if self.search_header.edit.text() != query:

                self.search_header.edit.blockSignals(True)

                self.search_header.edit.setText(query)

                self.search_header.edit.blockSignals(False)

            self.search_page.search(query)

            return

        if not self.sidebar.btn_search.isChecked():

            self.library.set_filter("Поиск")

        query = str(query or "").strip()

        self.search_header._timer.stop()

        self.search_header.edit.blockSignals(True)

        if self.search_header.edit.text() != query:

            self.search_header.edit.setText(query)

        self.search_header.edit.blockSignals(False)

        self.stack.setCurrentWidget(self.library)

        self.sidebar.set_active(self.sidebar.btn_search)

        self.library.refresh(query)

        self.library.set_playing(self.current_path)

        self.statusBar().showMessage(f"Поиск: {query}" if query else "Вся библиотека", 2500)



    def home_sort_changed(self, mode: str, reverse: bool) -> None:

        self.home.load_albums(mode, reverse)



    def _open_album_from_link(self, album_id: int, album_name: str = "") -> None:

        if album_id:

            self.show_album(album_id)

        elif album_name:

            self.search_now(album_name)



    @navigable

    def show_album(self, album_id: int) -> None:

        if self._lunar:
            transition = self._cover_transition
            transition.album_snapshot = transition.album_origin(self.album_grid.items, album_id)
        self.album_page.load(album_id)

        self.album_page.track_list.set_playing_path(self.current_path)

        self.stack.setCurrentWidget(self.album_page)
        if self._lunar and transition.album_snapshot:
            image, rect, _ = transition.album_snapshot
            target = self.album_page.cover
            transition.travel(image, rect, transition._bounds(target), target)

        self.sidebar.set_active(self.sidebar.btn_collection if self._lunar else None)



    # ---------------------------------------------------------------- playback

    @staticmethod

    def _normalise_track(track: dict) -> dict:

        result = dict(track)

        defaults = {

            "track_name": "Неизвестный трек",

            "artist": "Неизвестный исполнитель",

            "album": "Без названия",

            "genre": "Разное",

            "year": None,

            "duration_ms": 0,

            "file_size": 0,

            "mtime": 0,

            "cover_path": "",

            "file_path": "",

            "relative_path": "",

            "favorite": False,

            "listened_ms": 0,

        }

        for key, value in defaults.items():

            result.setdefault(key, value)

        return result



    def _refresh_mix(self) -> None:

        if not self._lunar or not self.music_folder:

            return

        self._mix_generation += 1

        self._mix_task = lunar_flow.MixCatalogTask(

            self._mix_generation, lambda: library.fetch_mix_tracks(db_connect),

        )

        self._mix_task.signals.finished.connect(self._mix_catalog_ready)

        QThreadPool.globalInstance().start(self._mix_task)



    def _mix_catalog_ready(self, generation, data) -> None:

        if self._closing or generation != self._mix_generation:

            return

        self._mix_task = None

        if self._startup_scan_pending:

            self._startup_scan_pending = False

            QTimer.singleShot(0, lambda: self.start_scan(silent=True) if not self._closing else None)

        if isinstance(data, Exception):

            self._deferred_mix = None

            self.overview.set_mix_catalog({}, self._mix_selected)

            self.statusBar().showMessage(f"Lunar Mix · {data}", 5000)

            return

        self._mix_groups = data

        if self._mix_selected not in data and not self._mix_active:

            self._mix_selected = "all"

        self.overview.set_mix_catalog({key: len(rows) for key, rows in data.items()}, self._mix_selected)

        requested, self._deferred_mix = self._deferred_mix, None

        if requested is not None:

            self._start_mix(requested if requested in data else self._mix_selected)



    def _set_mix_mode(self, category) -> None:

        self._mix_active = category

        self.player_bar.shuffle_btn.setEnabled(category is None)

        self.player_bar.repeat_btn.setEnabled(category is None)

        if self._lunar:

            self.overview.select_mix(self._mix_selected, category)



    def _start_mix(self, category) -> None:

        tracks = self._mix_groups.get(category)

        if not tracks:

            if self._startup_pending or self._mix_task is not None or self.scan_running:

                self._deferred_play = False

                self._deferred_mix = category

                self.statusBar().showMessage(_lunar_ui_tr("Lunar Mix запустится после подготовки подборки"))

            else:

                self.statusBar().showMessage(_lunar_ui_tr("В этой подборке нет доступных композиций"), 5000)

            return

        self._mix_selected = category

        self.settings["lunar_mix_selected"] = category

        last = lunar_mix.track_key(self.current_track) if self.current_track else None

        self.overview.hero.pulse(self.overview.hero.rect().center().toPointF())

        self._set_queue(lunar_mix.shuffled_cycle(tracks, last), mix=category)



    def _toggle_mix(self) -> None:

        if self._mix_active == self._mix_selected:

            self.toggle_play_pause()

        else:

            self._start_mix(self._mix_selected)



    def _set_queue(self, tracks: list[dict], index: int = 0, shuffle: bool = False, *, mix=None) -> None:

        tracks = [self._normalise_track(track) for track in tracks]

        if not tracks:

            return

        self._queue_restore_task = None
        self._lunar_autoplay_pending = False

        self._deferred_play = False

        self._deferred_mix = None

        self._resume_position_pending = 0

        self.settings["last_position_ms"] = 0

        self.queue = tracks

        self._set_mix_mode(mix)

        self._unavailable_queue_items.clear()

        try:

            playback_queue.save_queue(QUEUE_PATH, self.music_folder, tracks, mix=mix)

        except OSError as exc:

            self.statusBar().showMessage(f"Не удалось сохранить очередь: {exc}", 5000)

        self.queue_index = max(0, min(index, len(tracks) - 1))

        self.history = [self.queue_index]

        self.history_pos = 0

        self.shuffle_enabled = shuffle

        self.player_bar.set_shuffle(shuffle)

        self._start_current()



    def play_all(self) -> None:

        tracks = fetch_all_tracks(self.music_folder, "Название", False)

        self._set_queue(tracks, 0, False)



    def shuffle_all(self) -> None:

        tracks = fetch_all_tracks(self.music_folder, "Название", False)

        random.shuffle(tracks)

        self._set_queue(tracks, 0, True)



    def play_album_from_zero(self, album_id: int) -> None:

        tracks = fetch_album_tracks(album_id)

        self._set_queue(tracks, 0, False)



    def play_album_index(self, index: int) -> None:

        tracks = list(self.album_page.tracks)

        if tracks:

            self._set_queue(tracks, index, False)



    def play_library_index(self, index: int) -> None:

        results = self.library.results

        if results:

            self._set_queue(results, index, False)



    def play_library_all(self) -> None:

        if self.library.results:

            self._set_queue(list(self.library.results), 0, False)



    def shuffle_library(self) -> None:

        tracks = list(self.library.results)

        random.shuffle(tracks)

        self._set_queue(tracks, 0, True)



    def _ensure_player(self) -> bool:

        if self.player is not None and self.vlc_instance is not None:

            return True

        if self._vlc_init_completed and self.vlc_instance is not None:

            try:

                self.player = VlcAudioEngine(self.vlc_instance, self._log_playback_timing)

                self.player.set_volume(int(self.player_bar.volume_slider.value()))

                return True

            except Exception as exc:

                if self.player is not None:

                    self.player.release()

                    self.player = None

                self.vlc_instance.release()

                self.vlc_instance = None

                self._vlc_init_completed = False

                QMessageBox.warning(self, "Не удалось запустить аудиодвижок", str(exc))

                return False

        return False



    def _request_vlc_initialization(self) -> None:

        if self._vlc_init_pending or self._vlc_init_completed:

            return

        self._vlc_init_started_at = time.perf_counter()



        self._vlc_init_pending = True

        self.statusBar().showMessage(_lunar_ui_tr("Первый запуск аудиодвижка — подготовка в фоне…"), 0)

        task = VLCInitTask()

        self._vlc_init_task = task

        task.signals.finished.connect(self.vlc_init_completed)

        self._startup_pool.start(task, 2)



    def _on_vlc_init_completed(self, instance, error) -> None:

        self._vlc_init_pending = False

        self._vlc_init_task = None

        if self._closing:

            if instance is not None:

                instance.release()

            return

        if error is not None or instance is None:

            self._play_after_vlc_init = False

            self.statusBar().showMessage(f"Не удалось запустить VLC: {error or 'аудиодвижок недоступен'}")

            return

        self.vlc_instance = instance

        self._vlc_init_completed = True

        init_ms = (

            (time.perf_counter() - self._vlc_init_started_at) * 1000

            if getattr(self, "_vlc_init_started_at", None) is not None

            else 0.0

        )

        self._log_playback_timing("vlc_engine_initialization", init_ms)

        self.statusBar().showMessage(_lunar_ui_tr("Аудиодвижок готов."), 2500)

        # Warming the engine leaves playback paused unless the user requested Play.

        if self._play_after_vlc_init:

            self._play_after_vlc_init = False

            self._start_current_after_vlc_ready()



    def _start_current(self) -> None:

        if not (0 <= self.queue_index < len(self.queue)):

            return

        track = self.queue[self.queue_index]

        path = resolve_track_path(track, self.music_folder)

        if not path or not Path(path).is_file():

            self._skip_failed_track("Файл больше недоступен")

            return

        if self.player is None and not self._vlc_init_completed:

            self._play_after_vlc_init = True

            self._request_vlc_initialization()

            return

        self._start_current_after_vlc_ready()



    def _log_playback_timing(self, stage: str, elapsed_ms: float) -> None:

        try:

            log_dir = APP_DIR / "logs"

            log_dir.mkdir(parents=True, exist_ok=True)

            log_path = log_dir / "playback.log"

            with log_path.open("a", encoding="utf-8") as log:

                log.write(

                    f"{datetime.now().isoformat(timespec='milliseconds')} "

                    f"{stage}: {elapsed_ms:.1f} ms\n"

                )

        except Exception:

            pass



    def _start_current_after_vlc_ready(self) -> None:

        if not (0 <= self.queue_index < len(self.queue)):

            return

        track = self.queue[self.queue_index]

        path = resolve_track_path(track, self.music_folder)

        if not path or not Path(path).is_file():

            self._skip_failed_track("Файл больше недоступен")

            return

        stage = time.perf_counter()

        self._finish_listening_session(completed=False)

        self._log_playback_timing("finish_session", (time.perf_counter() - stage) * 1000)

        stage = time.perf_counter()

        if not self._ensure_player():

            self._log_playback_timing("ensure_player", (time.perf_counter() - stage) * 1000)

            return

        self._log_playback_timing("ensure_player", (time.perf_counter() - stage) * 1000)

        try:

            stage = time.perf_counter()

            self.player.stop()

            self._log_playback_timing("player_stop", (time.perf_counter() - stage) * 1000)

            self.player.load(path)

            stage = time.perf_counter()

            self.player.set_volume(self.player_bar.volume_slider.value())

            self._log_playback_timing("set_volume", (time.perf_counter() - stage) * 1000)

            stage = time.perf_counter()

            self.player.play()

            self._log_playback_timing("play_call", (time.perf_counter() - stage) * 1000)

            self._player_media_path = path

        except Exception as exc:

            self._skip_failed_track(f"Ошибка воспроизведения: {exc}")

            return



        stage = time.perf_counter()

        track["file_path"] = path

        self.current_path = path

        self.current_track = track

        self.track_duration = int(track.get("duration_ms") or 0)

        self.player_bar.set_track(track)

        start_position_ms = self._resume_position_pending

        self.now_playing_page.set_track(

            track, start_position_ms, self.track_duration, True

        )

        self.favorites_page.set_playing(path)

        self.player_bar.set_playing(True)

        self.player_bar.set_queue(self.queue, self.queue_index)

        self.player_bar.set_progress(start_position_ms, self.track_duration)

        self._last_progress_saved_ms = start_position_ms

        self.home.set_now_playing(track, playing=True)

        self.overview.set_track(track)

        self.overview.set_playing(True)

        self.album_page.track_list.set_playing_path(path)

        self.library.set_playing(path)

        self._mark_lunar_views(path)

        self._begin_listening_session(track)

        self.settings["last_track_rel"] = track.get("relative_path", "")

        self.settings["last_track_media_id"] = track.get("media_id", "")

        if not self._resume_position_pending:

            self.settings["last_position_ms"] = 0

        self.settings["shuffle"] = self.shuffle_enabled

        self.settings["repeat_mode"] = self.repeat_mode

        self._settings_timer.start()

        self._log_playback_timing("post_playback_ui_and_session", (time.perf_counter() - stage) * 1000)



    def toggle_play_pause(self) -> None:
        self._lunar_autoplay_pending = False

        self._deferred_mix = None

        if self.queue_index < 0:

            if self._startup_pending or self._queue_restore_task is not None or self.scan_running:

                self._deferred_play = True

                self.statusBar().showMessage(_lunar_ui_tr("Воспроизведение начнётся после выбора композиции"))
            elif self._music_folder_configured:
                self._deferred_play = True
                self._select_first_track(manual=True)
            return

        if (

            self.player is None

            or not self.current_path

            or self._player_media_path != self.current_path

        ):

            self._start_current()

            return

        try:

            state = self.player.state()

            if state == PlaybackState.PLAYING:

                self.player.pause()

                try:

                    self.settings["last_track_rel"] = (self.current_track or {}).get("relative_path", "")

                    self.settings["last_position_ms"] = max(0, int(self.player.position_ms()))

                    self._last_progress_saved_ms = self.settings["last_position_ms"]

                    self._settings_timer.start()

                except Exception:

                    pass

                self.player_bar.set_playing(False)

                self.home.now.set_playing(False)

                self.overview.set_playing(False)

                self.now_playing_page.set_playing(False)

            else:

                self.player.play()

                self.player_bar.set_playing(True)

                self.home.now.set_playing(True)

                self.overview.set_playing(True)

                self.now_playing_page.set_playing(True)

        except Exception:

            try:

                self.player.play()

                self.player_bar.set_playing(True)

                self.home.now.set_playing(True)

                self.now_playing_page.set_playing(True)

            except Exception:

                pass



    def _skip_failed_track(self, reason: str) -> None:

        index = self.queue_index

        track = self.queue[index]

        self._unavailable_queue_items.add(index)

        self.statusBar().showMessage(f"{reason} · {track['track_name']}", 6000)

        self._stop_playback()

        queue = self.queue



        def advance() -> None:

            if self.queue is queue and self.queue_index == index:

                self.play_next()



        QTimer.singleShot(0, advance)



    def _stop_playback(self) -> None:

        self._finish_listening_session(completed=False)

        self._player_media_path = ""

        if self.player is not None:

            self.player.stop()

        self.player_bar.set_playing(False)

        self.home.now.set_playing(False)

        self.overview.set_playing(False)

        self.now_playing_page.set_playing(False)



    def play_next(self, *, ended: bool = False) -> None:

        if not self.queue:

            return

        if ended and self.repeat_mode == 2 and not self._mix_active:

            self._resume_position_pending = 0

            self._start_current()

            return



        index = playback_queue.next_index(

            len(self.queue), self.queue_index, shuffle=self.shuffle_enabled,

            wrap=self.repeat_mode == 1 and not self._mix_active, unavailable=self._unavailable_queue_items,

        )

        if index is None:

            if self._mix_active and len(self._unavailable_queue_items) < len(self.queue):

                last = lunar_mix.track_key(self.current_track) if self.current_track else None

                unavailable = {lunar_mix.track_key(self.queue[i]) for i in self._unavailable_queue_items}

                tracks = [track for track in self._mix_groups.get(self._mix_active, self.queue)

                          if lunar_mix.track_key(track) not in unavailable]

                if tracks:

                    self._set_queue(lunar_mix.shuffled_cycle(tracks, last), mix=self._mix_active)

                    return

            self._stop_playback()

            return

        self._resume_position_pending = 0

        self.queue_index = index

        self.history = self.history[:self.history_pos + 1]

        self.history.append(index)

        self.history_pos = len(self.history) - 1

        self._start_current()



    def play_previous(self) -> None:

        self._resume_position_pending = 0

        if self.history_pos > 0:

            self.history_pos -= 1

            self.queue_index = self.history[self.history_pos]

            self._start_current()

            return

        if not self.shuffle_enabled and self.queue_index > 0:

            self.queue_index -= 1

            self._start_current()



    def toggle_shuffle(self, enabled: bool) -> None:

        if self._mix_active:

            return

        self.shuffle_enabled = bool(enabled)

        self.settings["shuffle"] = self.shuffle_enabled

        self._settings_timer.start()

        self.statusBar().showMessage(

            _lunar_ui_tr("Случайный порядок: включён" if enabled else "Случайный порядок: выключен"),

            2000,

        )



    def cycle_repeat(self) -> None:

        if self._mix_active:

            return

        self.repeat_mode = (self.repeat_mode + 1) % 3

        self.player_bar.set_repeat(self.repeat_mode)

        self.settings["repeat_mode"] = self.repeat_mode

        self._settings_timer.start()

        names = {0: "Повтор выключен", 1: "Повтор очереди", 2: "Повтор одного трека"}

        self.statusBar().showMessage(names[self.repeat_mode], 1800)



    def change_volume(self, value: int) -> None:

        if self.player is not None:

            self.player.set_volume(int(value))

        self.settings["volume"] = int(value)

        self._settings_timer.start()



    def seek_to(self, promille: int) -> None:

        length = self.player_bar.total_ms or self.track_duration

        self._seek_position_ms(int(length * max(0, min(1000, promille)) / 1000))



    def _seek_position_ms(self, position: int) -> None:

        if not self.current_track:

            return

        try:

            active_media = self.player is not None and self._player_media_path == self.current_path

            native_length = self.player.duration_ms() if active_media else 0

            length = native_length if native_length > 0 else self.track_duration

            if length <= 0:

                return

            position = max(0, min(length, position))

            if active_media and native_length > 0:

                self.player.seek(position)

                self._resume_position_pending = 0

            else:

                # The restored track stays paused until the user presses Play.

                self._resume_position_pending = position

            self.player_bar.set_progress(position, length)

            self.now_playing_page.set_progress(position, length, self.player_bar.play_btn._playing)

            self.settings["last_position_ms"] = position

            self._last_progress_saved_ms = position

            self._settings_timer.start()

        except Exception:

            pass



    def on_queue_clicked(self, index: int) -> None:

        if 0 <= index < len(self.queue):

            self._unavailable_queue_items.discard(index)

            self._resume_position_pending = 0

            self.queue_index = index

            self.history = [index]

            self.history_pos = 0

            self._start_current()



    def _begin_listening_session(self, track: dict) -> None:

        self._listening_generation += 1

        self._listening_session_id = None

        self._listening_active = True

        self._session_error_generation = None

        self._listening_session_ms = 0

        self._listening_base_ms = int(track.get("listened_ms") or 0)

        self._listening_last_sample = None

        self._listening_last_flush_ms = 0

        self._session_writer.start_session(self._listening_generation, track)



    def _on_listening_session_started(

        self, generation: int, session_id, error: str

    ) -> None:

        if generation != self._listening_generation or not self._listening_active:

            return

        self._listening_session_id = int(session_id) if session_id else None

        if error and self._session_error_generation != generation:

            self._session_error_generation = generation

            self.statusBar().showMessage(

                f"Историю прослушивания не удалось сохранить: {error}", 7000

            )



    def _on_listening_session_error(self, generation: int, message: str) -> None:

        if generation != self._listening_generation or not self._listening_active:

            return

        if self._session_error_generation == generation:

            return

        self._session_error_generation = generation

        self.statusBar().showMessage(

            f"История прослушивания временно задержана: {message}", 7000

        )



    def _finish_listening_session(self, completed: bool = False) -> None:

        if not self._listening_active:

            return

        generation = self._listening_generation

        total_ms = max(0, int(self._listening_session_ms))

        track_path = self.current_path

        track_total_ms = self._listening_base_ms + total_ms

        self._session_writer.finish_session(

            generation, total_ms, completed=completed

        )

        self._listening_session_id = None

        self._listening_active = False

        self._listening_last_sample = None

        if self.current_track and self.current_track.get("file_path") == track_path:

            self.current_track["listened_ms"] = track_total_ms

        for queued in self.queue:

            if queued.get("file_path") == track_path:

                queued["listened_ms"] = track_total_ms

        if self.stack.currentWidget() is self.history_page:

            self.history_page.refresh()



    def _select_first_track(self, manual=False) -> None:

        if self._queue_restore_task is not None:

            return

        root = self.music_folder

        saved_rel = self.settings.get("last_track_rel", "")

        saved_id = self.settings.get("last_track_media_id", "")

        restore_queue = self.settings.get("restore_queue", True)
        restore_position = self.settings.get("restore_position", True)
        task = startup.ResultTask(

            lambda: startup.restore_library_queue(db_connect, root, QUEUE_PATH, saved_rel, saved_id, restore_queue=restore_queue, restore_position=restore_position, manual=manual)

        )

        self._queue_restore_task = task

        task.signals.finished.connect(

            lambda data, error: self._on_queue_restored(task, data, error, manual=manual)

        )

        self._startup_pool.start(task)



    def _on_queue_restored(self, task, result, error, manual=False):

        if self._closing or task is not self._queue_restore_task:

            return

        self._queue_restore_task = None

        if error is not None:

            self._deferred_play = False

            self.statusBar().showMessage(f"Не удалось восстановить очередь: {error}", 5000)

            return

        queue, mix, index, saved, unavailable = result

        if index < 0:
            self._lunar_autoplay_pending = False
            if self._deferred_play and not manual:
                self._select_first_track(manual=True)
            else:
                self._deferred_play = False
            return

        continuing = bool(self.current_track and (self._player_media_path or self._play_after_vlc_init))

        if continuing:

            key = lunar_mix.track_key(self.current_track)

            match = next((i for i, track in enumerate(queue) if lunar_mix.track_key(track) == key), None)

            if match is None:

                queue.insert(0, self.current_track)

                unavailable = {i + 1 for i in unavailable}

                index = 0

                mix = None

            else:

                index = match

                queue[index] = self.current_track

                unavailable.discard(index)

        self.queue = queue

        self._unavailable_queue_items = unavailable

        if self._lunar and mix in lunar_mix.labels():

            self._mix_selected = mix

            self.shuffle_enabled = False

        else:

            mix = None

        self._set_mix_mode(mix)

        if continuing:

            self.queue_index = index

            self.history = [index]

            self.history_pos = 0

            self.player_bar.set_queue(queue, index)

            self.player_bar.set_shuffle(self.shuffle_enabled)

            return

        self._finish_listening_session(completed=False)

        if self.player is not None:

            try:

                self.player.stop()

            except Exception:

                pass

        self._player_media_path = ""

        self._apply_selected_track(index, index == saved)
        if getattr(self, "_lunar_autoplay_pending", False) and index == saved and not manual:
            self._deferred_play = True
        self._lunar_autoplay_pending = False
        self._play_selected_if_requested()



    def _play_selected_if_requested(self):

        if self._deferred_play and self.queue_index >= 0:

            self._deferred_play = False

            self._start_current()



    def _apply_selected_track(self, index, is_saved):

        self.queue_index = index

        track = self.queue[index]

        path = track["file_path"]

        self.history = [self.queue_index]

        self.history_pos = 0

        self.player_bar.set_shuffle(self.shuffle_enabled)



        track["file_path"] = path

        self.current_path = path

        self.current_track = track

        self.track_duration = int(track.get("duration_ms") or 0)

        self.player_bar.set_track(track)

        resume_ms = saved_resume_position_ms(

            track.get("relative_path", ""),

            track.get("relative_path", "") if is_saved else "",

            (
                self.settings.get("last_position_ms", 0)
                if self.settings.get("restore_position", True)
                else 0
            ),

            self.track_duration,

        )

        self._resume_position_pending = resume_ms

        self._last_progress_saved_ms = resume_ms

        self.now_playing_page.set_track(

            track, resume_ms, self.track_duration, False

        )

        self.favorites_page.set_playing(path)

        self.player_bar.set_playing(False)

        self.player_bar.set_queue(self.queue, self.queue_index)

        self.player_bar.set_progress(resume_ms, self.track_duration)

        self.home.set_now_playing(track, playing=False)

        self.overview.set_track(track)

        self.album_page.track_list.set_playing_path(path)

        self.library.set_playing(path)

        self._mark_lunar_views(path)

        self.settings["last_track_rel"] = track.get("relative_path", "")

        self.settings["last_track_media_id"] = track.get("media_id", "")

        self.settings["last_position_ms"] = resume_ms

        self._settings_timer.start()



    def _tick(self) -> None:

        if not self._player_media_path or self.player is None:

            return

        try:

            state = self.player.state()

            if state == PlaybackState.ENDED:

                self._finish_listening_session(completed=True)

                self.play_next(ended=True)

                return

            if state == PlaybackState.ERROR:

                self._skip_failed_track("Аудиодвижок не смог прочитать файл")

                return



            current = max(0, self.player.position_ms())

            if self._resume_position_pending > 0 and state == PlaybackState.PLAYING:

                resume_at = self._resume_position_pending

                self._resume_position_pending = 0

                try:

                    self.player.seek(resume_at)

                    current = max(0, self.player.position_ms())

                    if current < resume_at - 1000:

                        current = resume_at

                except Exception:

                    current = resume_at

            total = self.player.duration_ms()

            if total <= 0:

                total = self.track_duration

            self.player_bar.set_progress(current, total)

            is_playing = state == PlaybackState.PLAYING

            relative_path = str((self.current_track or {}).get("relative_path") or "")

            if relative_path and is_playing and not self._resume_position_pending:

                self.settings["last_track_rel"] = relative_path

                self.settings["last_position_ms"] = current

                if abs(current - self._last_progress_saved_ms) >= 1500:

                    self._last_progress_saved_ms = current

                    self._settings_timer.start()

            self.player_bar.set_playing(is_playing)

            self.overview.set_playing(is_playing)

            self.now_playing_page.set_progress(current, total, is_playing)



            if self._listening_active and is_playing:

                now = time.monotonic()

                if self._listening_last_sample is not None:

                    elapsed_ms = int((now - self._listening_last_sample) * 1000)

                    # Ignore long UI stalls rather than inflating listening time.

                    if 0 < elapsed_ms <= 1500:

                        self._listening_session_ms += elapsed_ms

                self._listening_last_sample = now

                if self._listening_session_ms - self._listening_last_flush_ms >= 5000:

                    # Never let periodic history writes wait on SQLite from the GUI.

                    self._session_writer.update_session(

                        self._listening_generation, self._listening_session_ms

                    )

                    self._listening_last_flush_ms = self._listening_session_ms

                    if not self._lunar and self.stack.currentWidget() is self.history_page:

                        self.history_page.refresh()

            else:

                self._listening_last_sample = None

        except Exception:

            pass



    # ---------------------------------------------------------------- favorites

    def _mark_lunar_views(self, path):

        if self._lunar:

            for view in (self.artist_detail.track_list, self.genre_detail.track_list,

                         self.search_page.items, self.playlists_page.items,
                         self.overview.recent, self.player_bar.queue.popup_list):

                view.entry_model.set_playing(path)



    def _track_favorite_changed(self, track_id: int, value: bool) -> None:

        if not track_id:

            return

        self._write_library(

            lambda: set_favorite(track_id, value),

            lambda updated, error: self._favorite_written(updated, error, value),

        )



    def _favorite_written(self, updated, error, value):

        if error is not None:

            self.statusBar().showMessage(f"Не удалось обновить избранное: {error}", 5000)

            return

        visible_lists = (self.library.track_list, self.album_page.track_list, self.favorites_page.track_list)

        if self._lunar:

            for page_list in (*visible_lists, self.artist_detail.track_list, self.genre_detail.track_list,

                              self.search_page.items, self.playlists_page.items,
                              self.overview.recent, self.player_bar.queue.popup_list):

                page_list.entry_model.set_favorites(updated, value)

            for entry in self.search_page.groups.get("tracks", ()):

                if entry.track.get("id") in updated:

                    entry.track["favorite"] = value

        else:

            for page_list in visible_lists:

                for track in page_list.tracks:

                    if track.get("id") in updated:

                        track["favorite"] = value

                for row in page_list.rows:

                    if row.track.get("id") in updated:

                        row.set_favorite(value)

        for track in self.queue:

            if track.get("id") in updated:

                track["favorite"] = value

        if self.current_track and self.current_track.get("id") in updated:

            self.current_track["favorite"] = value

            for button in (self.now_playing_page.favorite, self.player_bar.favorite_btn):

                button.blockSignals(True)

                button.setChecked(value)

                _lunar_ui_set(button, 'setToolTip', "Убрать из избранного" if value else "Добавить в избранное")

                button.blockSignals(False)

        if self._lunar:
            if value and updated and self._lunar_motion == "full":
                self.overview.live_cat.notice_favorite()
            for tracks in self._mix_groups.values():
                for track in tracks:
                    if track.get("id") in updated:
                        track["favorite"] = value
        if self.favorites_page.isVisible():

            self.favorites_page.refresh()

            self.favorites_page.set_playing(self.current_path)



    def _current_favorite_changed(self, value: bool) -> None:

        if self.current_track:

            self._track_favorite_changed(int(self.current_track.get("id") or 0), value)



    # ---------------------------------------------------------------- utility

    def _player_context_menu(self) -> None:

        if self.current_track:

            menu = QMenu(self.player_bar)

            add = menu.addAction(_lunar_ui_tr("Добавить в плейлист…"))

            if menu.exec(QCursor.pos()) == add:

                self.add_to_playlist(self.current_track)



    def _open_current_folder(self) -> None:

        if not self.current_path:

            return

        try:

            from PyQt6.QtGui import QDesktopServices

            QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(self.current_path).parent)))

        except Exception:

            pass



    def _open_current_album(self) -> None:

        if not self.current_track:

            return

        # Находим альбом по совпадению названия + исполнителя.

        conn = db_connect()

        try:

            row = conn.execute(

                "SELECT id FROM albums WHERE artist=? AND album_name=? LIMIT 1",

                (self.current_track.get("artist"), self.current_track.get("album")),

            ).fetchone()

        finally:

            conn.close()

        if row:

            self.show_album(int(row[0]))



    # ---------------------------------------------------------------- keyboard

    def eventFilter(self, source, event):

        if (event.type() != QEvent.Type.KeyPress or not isinstance(source, QWidget)

                or source.window() is not self or QApplication.activeModalWidget() is not None

                or QApplication.activePopupWidget() is not None):

            return super().eventFilter(source, event)

        key = event.key()
        if not self.settings.get("keyboard_shortcuts", True) and key != Qt.Key.Key_Escape:
            return super().eventFilter(source, event)

        if key in (Qt.Key.Key_F11, Qt.Key.Key_Escape):

            if event.modifiers() == Qt.KeyboardModifier.NoModifier:

                if not event.isAutoRepeat():

                    if key == Qt.Key.Key_F11:

                        self._lunar_navigation.toggle_fullscreen()

                    elif self._lunar:

                        self._lunar_navigation.escape()

                    else:

                        self._lunar_navigation.exit_fullscreen()

                return True

        if key == Qt.Key.Key_Space:

            if event.modifiers() != Qt.KeyboardModifier.NoModifier:

                return False

            focus = QApplication.focusWidget() or source

            while focus is not None and focus is not self:

                if isinstance(focus, (QLineEdit, QTextEdit, QPlainTextEdit, QAbstractSpinBox,

                                      QComboBox, QMenu)):

                    return False

                if isinstance(focus, QAbstractItemView) and focus.selectionMode() in (

                    QAbstractItemView.SelectionMode.MultiSelection, QAbstractItemView.SelectionMode.ExtendedSelection,

                ):

                    return False

                focus = focus.parentWidget()

            if not event.isAutoRepeat():

                self.toggle_play_pause()

            return True



        if key in (Qt.Key.Key_MediaPlay, Qt.Key.Key_MediaPause, Qt.Key.Key_MediaTogglePlayPause,

                   Qt.Key.Key_MediaNext, Qt.Key.Key_MediaPrevious, Qt.Key.Key_MediaStop):

            if event.isAutoRepeat():

                return True

            playing = self.player is not None and self.player.state() == PlaybackState.PLAYING

            if key == Qt.Key.Key_MediaNext:

                self.play_next()

            elif key == Qt.Key.Key_MediaPrevious:

                self.play_previous()

            elif key == Qt.Key.Key_MediaStop:

                self._cancel_play_request()

                self._stop_playback()

            elif key == Qt.Key.Key_MediaPause:

                self._cancel_play_request()

                if playing:

                    self.toggle_play_pause()

            elif key == Qt.Key.Key_MediaTogglePlayPause or not playing:

                self.toggle_play_pause()

            return True

        return super().eventFilter(source, event)



    def _cancel_play_request(self):
        self._lunar_autoplay_pending = False

        self._play_after_vlc_init = False

        self._deferred_play = False

        self._deferred_mix = None



    def keyPressEvent(self, event) -> None:
        if not self.settings.get("keyboard_shortcuts", True):
            return super().keyPressEvent(event)

        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:

            if event.key() == Qt.Key.Key_K:

                self.search_header.edit.setFocus()

                self.search_header.edit.selectAll()

                return

            if event.key() == Qt.Key.Key_O:

                self.choose_music_folder()

                return

            if event.key() == Qt.Key.Key_R:

                self.start_scan()

                return



        if event.key() == Qt.Key.Key_Left:

            try:

                current = max(0, self.player.position_ms() - 5000)

                self.player.seek(current)

            except Exception:

                pass

            return

        if event.key() == Qt.Key.Key_Right:

            try:

                current = max(0, self.player.position_ms() + 5000)

                self.player.seek(current)

            except Exception:

                pass

            return

        if event.key() == Qt.Key.Key_Up:

            self.player_bar.volume_slider.setValue(min(100, self.player_bar.volume_slider.value() + 5))

            return

        if event.key() == Qt.Key.Key_Down:

            self.player_bar.volume_slider.setValue(max(0, self.player_bar.volume_slider.value() - 5))

            return

        super().keyPressEvent(event)



    # ---------------------------------------------------------------- close

    def closeEvent(self, event) -> None:
        from musiclocal.page_preferences import remember
        remember(self)

        self._closing = True

        QApplication.instance().removeEventFilter(self)
        self._lunar_interaction.shutdown()
        self.stack.set_transition_duration(0)

        self._cancel_play_request()

        if self._lunar:

            self._cover_transition.cancel()

        self.content_background.set_ambient_enabled(False)

        if self._scan_task is not None:

            self._scan_task.cancel()

        if self._online_cover_repair_task is not None:

            self._online_cover_repair_task.cancel()

        self.playback_timer.stop()

        self._settings_timer.stop()

        self.settings["shuffle"] = self.shuffle_enabled

        self.settings["repeat_mode"] = self.repeat_mode

        self.settings["maximized"] = self.isMaximized()

        if self.current_track:

            self.settings["last_track_rel"] = self.current_track.get("relative_path", "")

            self.settings["last_track_media_id"] = self.current_track.get("media_id", "")

            if self.player is not None and self._player_media_path and not self._resume_position_pending:

                position = self.player.position_ms()

                if position >= 0:

                    self.settings["last_position_ms"] = position

        if not self.isMaximized():

            geometry = self.geometry()

            self.settings["geometry"] = {

                "x": geometry.x(), "y": geometry.y(), "w": geometry.width(), "h": geometry.height(),

            }

        try:

            if self.queue and not QUEUE_PATH.is_file():

                playback_queue.save_queue(QUEUE_PATH, self.music_folder, self.queue, mix=self._mix_active)

            save_settings(self.settings)

        except OSError as exc:

            print(f"Не удалось сохранить настройки: {exc}", file=sys.stderr)



        self._finish_listening_session(completed=False)

        self._session_writer.wait_for_idle(timeout=0.35)

        self._session_writer.shutdown()

        if self.player is not None:

            self.player.stop()

            self.player.release()

            self.player = None

        if self.vlc_instance is not None:

            self.vlc_instance.release()

            self.vlc_instance = None

        super().closeEvent(event)





def main() -> int:

    app = QApplication(sys.argv)

    app.setApplicationName(APP_NAME)

    app.setStyle("Fusion")

    window = None

    settings = load_settings()

    splash = startup_view.StartupWindow(settings.get("lunar_motion", "full"))

    splash.dismissed.connect(app.quit)

    requested_play = False



    def request_play():

        nonlocal requested_play

        if window is None:

            requested_play = True

        else:

            window.toggle_play_pause()



    def finish_startup(error):

        if error:

            splash.show_error(error)

        else:

            splash.open_main_window(window)



            def focus_playback_window():

                if window is None or not window.isVisible():

                    return



                if QApplication.activeModalWidget() is not None:

                    return



                if QApplication.activePopupWidget() is not None:

                    return



                window.setFocusPolicy(

                    Qt.FocusPolicy.StrongFocus

                )



                if QApplication.activeWindow() is window:

                    window.setFocus(

                        Qt.FocusReason.OtherFocusReason

                    )



            QTimer.singleShot(

                0, focus_playback_window

            )



    def build_window():

        nonlocal window

        splash.set_stage("Подготавливаем интерфейс")

        if window is not None:

            window._startup_pending = True

            window._validate_music_folder()

            return

        try:

            window = MainWindow()

        except Exception as error:

            splash.show_error(str(error))

            return

        window.startup_stage.connect(splash.set_stage)

        window.startup_finished.connect(finish_startup)

        if requested_play:

            window.toggle_play_pause()



    splash.play_requested.connect(request_play)

    splash.retry_requested.connect(build_window)

    splash.show()

    QTimer.singleShot(0, build_window)

    try:

        return app.exec()

    except Exception as exc:

        QMessageBox.critical(None, f"Ошибка запуска {APP_NAME}", str(exc))

        return 1

    finally:

        if window is not None:

            if not window._closing:

                window.close()

            pool = QThreadPool.globalInstance()

            pool.clear()

            pool.waitForDone()

            window._startup_pool.waitForDone()

            window._write_pool.waitForDone()

            window.deleteLater()

            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)





if __name__ == "__main__":

    sys.exit(main())



# LUNAR_SETTINGS_INTEGRATION_31

