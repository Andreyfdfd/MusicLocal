
"""Extended local statistics for Lunar Recap 2.0."""

from collections import Counter, defaultdict
from datetime import datetime
from importlib import import_module
import unicodedata

from .recap_portraits import choose_portrait


MONTHS = (
    "Январь", "Февраль", "Март",
    "Апрель", "Май", "Июнь",
    "Июль", "Август", "Сентябрь",
    "Октябрь", "Ноябрь", "Декабрь"
)

WEEKDAYS = (
    "Понедельник", "Вторник", "Среда",
    "Четверг", "Пятница", "Суббота",
    "Воскресенье"
)

DAY_PERIODS = (
    "Ночь", "Утро", "День", "Вечер"
)


def normalize(value):
    return " ".join(
        unicodedata.normalize(
            "NFKC", str(value or "")
        ).casefold().replace("ё", "е").split()
    )


def bounds(year):
    return (
        datetime(year, 1, 1).timestamp(),
        datetime(year + 1, 1, 1).timestamp()
    )


def resolve_classifier():
    for name in (
        "musiclocal.lunar_mix",
        "lunar_mix"
    ):
        try:
            module = import_module(name)
        except ModuleNotFoundError as error:
            if error.name != name:
                raise
            continue

        classify = getattr(module, "classify", None)

        if callable(classify):
            return classify

    return None


def ranked(counter):
    return sorted(
        counter.items(),
        key=lambda item: (-item[1], str(item[0]))
    )


def share(value, total):
    return value / total if total > 0 else 0.0


def fetch_extended_recap(
    conn, year, *, classifier=None
):
    year = int(year)
    start, end = bounds(year)

    if classifier is None:
        classifier = resolve_classifier()

    # Each session is joined to at most one local track.
    # This prevents duplicate audio files from inflating
    # listening time.

    rows = conn.execute(
        """
        SELECT
            s.track_key,
            s.track_name,
            s.artist,
            s.album_artist,
            s.album,
            s.file_path,
            s.started_at,
            MAX(0, COALESCE(s.listened_ms, 0)),
            COALESCE(t.genre, ''),
            COALESCE(a.cover_path, ''),
            COALESCE(s.completed, 0)
        FROM listening_sessions AS s
        LEFT JOIN tracks AS t
            ON t.id = COALESCE(
                (
                    SELECT MIN(local.id)
                    FROM tracks AS local
                    WHERE local.media_id = s.track_key
                ),
                (
                    SELECT MIN(local.id)
                    FROM tracks AS local
                    WHERE local.file_path = s.file_path
                )
            )
        LEFT JOIN albums AS a
            ON a.id = t.album_id
        WHERE s.started_at >= ?
          AND s.started_at < ?
          AND s.listened_ms > 0
        """,
        (start, end)
    ).fetchall()

    month_times = Counter()
    weekday_times = Counter()
    period_times = Counter()
    daily_times = Counter()
    artist_times = Counter()
    genre_times = Counter()
    raw_genre_times = Counter()

    artist_names = {}
    track_stats = {}
    album_stats = {}

    total = 0
    completed = 0
    unknown_genre_ms = 0

    genre_cache = {}

    for row in rows:
        (
            track_key, track_name, artist,
            album_artist, album, file_path,
            started_at, listened_ms, genre,
            cover_path, is_completed
        ) = row

        ms = int(listened_ms)
        total += ms
        completed += int(bool(is_completed))

        date = datetime.fromtimestamp(started_at)

        month_times[date.month] += ms
        weekday_times[date.weekday()] += ms
        period_times[date.hour // 6] += ms
        daily_times[date.date().isoformat()] += ms

        artist = str(artist or "").strip()
        artist_key = normalize(artist)

        artist_names.setdefault(artist_key, artist)
        artist_times[artist_key] += ms

        key = normalize(track_key)

        if not key:
            key = normalize(file_path)

        if not key:
            key = (
                artist_key + "\x1f" +
                normalize(album) + "\x1f" +
                normalize(track_name)
            )

        track = track_stats.setdefault(
            key,
            {
                "track_key": str(track_key or ""),
                "track_name": str(track_name or ""),
                "artist": artist,
                "artist_key": artist_key,
                "album": str(album or ""),
                "file_path": str(file_path or ""),
                "cover_path": str(cover_path or ""),
                "listened_ms": 0,
                "sessions": 0
            }
        )

        track["listened_ms"] += ms
        track["sessions"] += 1

        album_artist = str(album_artist or artist)
        album_key = (
            normalize(album_artist),
            normalize(album)
        )

        album_item = album_stats.setdefault(
            album_key,
            {
                "album": str(album or ""),
                "artist": album_artist,
                "cover_path": str(cover_path or ""),
                "file_path": str(file_path or ""),
                "listened_ms": 0,
                "sessions": 0,
                "_tracks": set()
            }
        )

        album_item["listened_ms"] += ms
        album_item["sessions"] += 1
        album_item["_tracks"].add(key)

        if cover_path and not album_item["cover_path"]:
            album_item["cover_path"] = str(cover_path)

        genre = str(genre or "").strip()

        if not genre:
            unknown_genre_ms += ms

        raw_genre_times[genre or "Разное"] += ms

        if genre not in genre_cache:
            group = (
                classifier(genre)
                if classifier is not None and genre
                else "other"
            )

            if not isinstance(group, str):
                raise TypeError(
                    "Unexpected Lunar Mix classification"
                )

            genre_cache[genre] = group

        genre_times[genre_cache[genre]] += ms

    tracks = sorted(
        track_stats.values(),
        key=lambda item: (
            -item["listened_ms"],
            -item["sessions"],
            normalize(item["track_name"]),
            item["track_key"]
        )
    )

    for item in tracks:
        item["share"] = share(
            item["listened_ms"], total
        )

    albums = []

    for item in album_stats.values():
        item["tracks"] = len(item.pop("_tracks"))
        item["share"] = share(
            item["listened_ms"], total
        )
        albums.append(item)

    albums.sort(
        key=lambda item: (
            -item["listened_ms"],
            -item["tracks"],
            normalize(item["artist"]),
            normalize(item["album"])
        )
    )

    artists = []

    for key, ms in ranked(artist_times):
        own_tracks = [
            item for item in tracks
            if item["artist_key"] == key
        ]

        artists.append({
            "artist": artist_names[key],
            "listened_ms": ms,
            "share": share(ms, total),
            "tracks": len(own_tracks),
            "top_track": (
                own_tracks[0] if own_tracks else None
            )
        })

    # Discoveries mean first recorded listening.
    # They do not prove when a user first heard an artist.

    earlier_tracks = set()
    earlier_artists = set()

    previous = conn.execute(
        """
        SELECT DISTINCT track_key, artist, file_path
        FROM listening_sessions
        WHERE started_at > 0
          AND started_at < ?
          AND listened_ms > 0
        """,
        (start,)
    )

    for key, artist, path in previous:
        identity = normalize(key) or normalize(path)

        if identity:
            earlier_tracks.add(identity)

        earlier_artists.add(normalize(artist))

    discovered_tracks = [
        item for key, item in track_stats.items()
        if key not in earlier_tracks
    ]

    discovered_tracks.sort(
        key=lambda item: -item["listened_ms"]
    )

    discovered_artists = [
        item for item in artists
        if normalize(item["artist"])
        not in earlier_artists
    ]

    portrait = choose_portrait(
        {
            artist_names[key]: ms
            for key, ms in artist_times.items()
        },
        dict(genre_times),
        total,
        top_track_ms=(
            tracks[0]["listened_ms"] if tracks else 0
        ),
        top_track_sessions=(
            tracks[0]["sessions"] if tracks else 0
        )
    )

    def activity(counter, names, first=0):
        return [
            {
                "index": index,
                "label": label,
                "listened_ms": counter[index],
                "share": share(counter[index], total)
            }
            for index, label in enumerate(names, first)
        ]

    def peak(counter, names=None, first=0):
        if not counter:
            return None

        key, ms = ranked(counter)[0]

        return {
            "index": key,
            "label": (
                names[key - first]
                if names is not None else str(key)
            ),
            "listened_ms": ms
        }

    return {
        "schema_version": 1,
        "year": year,
        "has_data": bool(rows),
        "listened_ms": total,
        "sessions": len(rows),
        "completed_sessions": completed,
        "unique_tracks": len(track_stats),
        "unique_artists": len(artist_times),
        "unique_albums": len(album_stats),
        "active_days": len(daily_times),
        "average_active_day_ms": (
            total // len(daily_times)
            if daily_times else 0
        ),
        "top_tracks": tracks[:10],
        "top_artists": artists[:5],
        "top_albums": albums[:5],
        "genres": [
            {
                "id": key,
                "listened_ms": ms,
                "share": share(ms, total)
            }
            for key, ms in ranked(genre_times)
        ],
        "raw_genres": [
            {
                "name": key,
                "listened_ms": ms,
                "share": share(ms, total)
            }
            for key, ms in ranked(raw_genre_times)
        ],
        "activity": {
            "months": activity(
                month_times, MONTHS, 1
            ),
            "weekdays": activity(
                weekday_times, WEEKDAYS
            ),
            "day_periods": activity(
                period_times, DAY_PERIODS
            ),
            "top_month": peak(
                month_times, MONTHS, 1
            ),
            "top_weekday": peak(
                weekday_times, WEEKDAYS
            ),
            "top_day_period": peak(
                period_times, DAY_PERIODS
            ),
            "top_day": peak(daily_times)
        },
        "discoveries": {
            "tracks": len(discovered_tracks),
            "artists": len(discovered_artists),
            "top_track": (
                discovered_tracks[0]
                if discovered_tracks else None
            ),
            "top_artist": (
                discovered_artists[0]
                if discovered_artists else None
            ),
            "has_previous_history": bool(
                earlier_tracks or earlier_artists
            )
        },
        "portrait": portrait,
        "quality": {
            "genre_classifier_available":
                classifier is not None,
            "unknown_genre_ms": unknown_genre_ms,
            "known_genre_share": share(
                total - unknown_genre_ms, total
            ),
            "activity_attribution": "session_start",
            "genre_source": "current_library_metadata",
            "discovery_definition":
                "first_recorded_listening",
            "ranking": "actively_listened_ms",
            "zero_duration_sessions_excluded": True
        }
    }
