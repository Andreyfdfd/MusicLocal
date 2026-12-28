"""Read-side data for the Lunar Flow library. No queries alter user records."""

from collections import defaultdict
from contextlib import closing
from datetime import datetime, timedelta

from . import library, lunar_mix
from .collection_design import Entry, track_entry
from .formatting import format_ms
from .lunar_flow import track_count


def artists(connect):
    with closing(connect()) as db:
        rows = db.execute(
            """SELECT MIN(COALESCE(t.track_artist, a.artist)),
                      COUNT(*), COUNT(DISTINCT a.id),
                      MIN(NULLIF(a.cover_path, ''))
               FROM tracks t JOIN albums a ON a.id=t.album_id
               GROUP BY CASEFOLD(COALESCE(t.track_artist, a.artist))
               ORDER BY CASEFOLD(MIN(COALESCE(t.track_artist, a.artist)))"""
        ).fetchall()
    return [
        Entry(name, name,
              f"{track_count(count)} · альбомов {albums}",
              cover=cover or "", kind="artists")
        for name, count, albums, cover in rows
    ]


def albums(connect, mode="Название", reverse=False):
    return [
        Entry(album["id"], album["album"], " · ".join(filter(None, (
            album["artist"], str(album["year"] or ""), track_count(album["track_count"])
        ))), cover=album["cover_path"], kind="albums", artwork_audio=album["sample_track_path"],
              detail=album["album"], album_count=album["track_count"])
        for album in library.fetch_albums(connect, mode, reverse, include_listened=False)
    ]


def genres(connect, display_name):
    with closing(connect()) as db:
        rows = db.execute("SELECT COALESCE(genre, ''), COUNT(*) FROM tracks GROUP BY COALESCE(genre, '')").fetchall()
    groups = defaultdict(list)
    for tag, count in rows:
        groups[lunar_mix.classify(tag)].append((display_name(tag) if tag else "Без жанра", tag, count))
    return [
        Entry((category, tuple(sorted(groups[category]))), label,
              f"{track_count(sum(row[2] for row in groups[category]))} · поджанров {len(groups[category])}",
              kind="genres")
        for category, label in lunar_mix.labels().items() if groups[category]
    ]


def search(connect, root, query, display_genre):
    import unicodedata
    from . import playlists

    def normalize(value):
        return " ".join(
            unicodedata.normalize(
                "NFKC", str(value or "")
            ).casefold().replace("ё", "е").split()
        )

    needle = normalize(query)

    def matches(value):
        return needle in normalize(value)

    def rank(title, subtitle=""):
        title = normalize(title)
        subtitle = normalize(subtitle)

        if title == needle:
            return 0
        if title.startswith(needle):
            return 1
        if needle in title:
            return 2
        if subtitle == needle:
            return 3
        if subtitle.startswith(needle):
            return 4
        return 5

    tracks = library.search_tracks(
        connect, query, None, "Название", False, root
    )

    tracks.sort(key=lambda track: (
        rank(
            track.get("track_name"),
            track.get("track_artist") or track.get("artist")
        ),
        normalize(track.get("track_name"))
    ))

    matching_artists = [
        entry for entry in artists(connect)
        if matches(entry.title)
    ]

    matching_albums = [
        entry for entry in albums(connect)
        if matches(entry.title) or matches(entry.subtitle)
    ]

    matching_genres = []

    for entry in genres(connect, display_genre):
        if matches(entry.title):
            matching_genres.append(entry)
            continue

        category, subgenres = entry.key

        for name, tag, count in subgenres:
            if matches(name) or matches(tag):
                matching_genres.append(
                    Entry(
                        (category, subgenres, tag),
                        name,
                        f"{entry.title} · {track_count(count)}",
                        kind="genres"
                    )
                )

    with closing(connect()) as db:
        matching_playlists = [
            Entry(
                key, name, track_count(count),
                kind="playlist"
            )
            for key, name, count
            in playlists.list_playlists(db)
            if matches(name)
        ]

    groups = {
        "tracks": [
            track_entry(track, index)
            for index, track in enumerate(tracks)
        ],
        "artists": matching_artists,
        "albums": matching_albums,
        "genres": matching_genres,
        "playlist": matching_playlists,
    }

    for key, entries in groups.items():
        if key != "tracks":
            entries.sort(key=lambda entry: (
                rank(entry.title, entry.subtitle),
                normalize(entry.title)
            ))

    return groups


MONTHS = ("января", "февраля", "марта", "апреля", "мая", "июня", "июля",
          "августа", "сентября", "октября", "ноября", "декабря")


def timeline(connect, period="all"):
    today = datetime.now().date()

    days = {
        "today": 0,
        "yesterday": 1,
        "week": 6,
        "month": 29,
    }

    params = []
    condition = "s.listened_ms > 0"

    if period in days:
        first_day = today - timedelta(days=days[period])
        first_time = datetime.combine(
            first_day, datetime.min.time()
        ).timestamp()

        condition += " AND s.started_at >= ?"
        params.append(first_time)

        if period == "yesterday":
            condition += " AND s.started_at < ?"
            params.append(datetime.combine(
                today, datetime.min.time()
            ).timestamp())

    with closing(connect()) as db:
        rows = db.execute(
            """SELECT s.track_key, s.track_name, s.artist,
                      s.album, s.started_at, s.listened_ms,
                      s.file_path,
                      COALESCE(a.cover_path, '')
               FROM listening_sessions s
               LEFT JOIN tracks t ON t.file_path = s.file_path
               LEFT JOIN albums a ON a.id = t.album_id
               WHERE """ + condition +
            " ORDER BY s.started_at DESC, s.id DESC",
            params
        ).fetchall()

    # LUNAR_HISTORY_DEDUP_11
    import ntpath
    def identity(key, audio):
        return ntpath.normcase(ntpath.normpath(audio)) if audio else str(key or '')

    session_count = len(rows)
    grouped = {}
    for row in rows:
        ident = identity(row[0], row[6])
        if ident not in grouped:
            grouped[ident] = list(row)
        else:
            grouped[ident][5] += row[5]
    rows = list(grouped.values())
    entries = []
    previous_day = None
    total = 0

    for key, title, artist, album, started, listened, audio, cover in rows:
        local = datetime.fromtimestamp(started)
        day = local.date()

        if day != previous_day:
            label = f"{day.day} {MONTHS[day.month - 1]} {day.year}"

            if day == today:
                label = f"Сегодня · {label}"
            elif (today - day).days == 1:
                label = f"Вчера · {label}"

            entries.append(Entry(day, label, heading=True))
            previous_day = day

        total += listened

        entries.append(Entry(
            key,
            title,
            " · ".join(filter(None, (artist, album))),
            f"{local:%H:%M}  ·  {format_ms(listened)}",
            cover=cover or "",
            kind="history",
            artwork_audio=audio or "", artist=artist or ""
        ))

    caption = (
        f"{session_count:,} прослушиваний"
        f"  ·  {format_ms(total)}"
    ).replace(",", " ")

    return entries, caption



def favorite_collection(rows, query="", mode="Название",
                        reverse=False):
    needle = query.strip().casefold()

    def normalize(value):
        return str(value or "").casefold()

    def title(track):
        return normalize(
            track.get("track_name") or
            track.get("title") or
            track.get("name")
        )

    def number(value):
        try:
            return float(value or 0)
        except (ValueError, TypeError):
            return 0

    result = [
        track for track in rows
        if not needle or needle in " ".join((
            title(track),
            normalize(track.get("artist")),
            normalize(track.get("album")),
            normalize(track.get("genre"))
        ))
    ]

    keys = {
        "Название": title,
        "Исполнитель": lambda t: normalize(t.get("artist")),
        "Альбом": lambda t: normalize(t.get("album")),
        "Жанр": lambda t: normalize(t.get("genre")),
        "Год": lambda t: number(t.get("year")),
        "Длительность": lambda t: number(t.get("duration_ms")),
    }

    return sorted(
        result,
        key=keys.get(mode, title),
        reverse=reverse
    )
