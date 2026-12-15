"""Read-side data for the Lunar Flow library. No queries alter user records."""

from collections import defaultdict
from contextlib import closing
from datetime import datetime

from . import library, lunar_mix
from .collection_design import Entry, track_entry
from .formatting import format_ms
from .lunar_flow import track_count


def artists(connect):
    with closing(connect()) as db:
        rows = db.execute(
            """SELECT MIN(COALESCE(t.track_artist, a.artist)), COUNT(*), COUNT(DISTINCT a.id)
               FROM tracks t JOIN albums a ON a.id=t.album_id
               GROUP BY CASEFOLD(COALESCE(t.track_artist, a.artist))
               ORDER BY CASEFOLD(MIN(COALESCE(t.track_artist, a.artist)))"""
        ).fetchall()
    return [Entry(name, name, f"{track_count(count)} · альбомов {albums}", kind="artists")
            for name, count, albums in rows]


def albums(connect, mode="Название", reverse=False):
    return [
        Entry(album["id"], album["album"], " · ".join(filter(None, (
            album["artist"], str(album["year"] or ""), track_count(album["track_count"])
        ))), cover=album["cover_path"], kind="albums")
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
    needle = query.casefold()
    tracks = library.search_tracks(connect, query, None, "Название", False, root)
    matching_artists = [entry for entry in artists(connect) if needle in entry.title.casefold()]
    matching_albums = [entry for entry in albums(connect)
                       if needle in entry.title.casefold() or needle in entry.subtitle.casefold()]
    matching_genres = []
    for entry in genres(connect, display_genre):
        if needle in entry.title.casefold():
            matching_genres.append(entry)
            continue
        category, subgenres = entry.key
        for name, tag, count in subgenres:
            if needle in name.casefold() or needle in tag.casefold():
                matching_genres.append(Entry((category, subgenres, tag), name,
                                             f"{entry.title} · {track_count(count)}", kind="genres"))
    return {
        "tracks": [track_entry(track, index) for index, track in enumerate(tracks)],
        "artists": matching_artists,
        "albums": matching_albums,
        "genres": matching_genres,
    }


MONTHS = ("января", "февраля", "марта", "апреля", "мая", "июня", "июля",
          "августа", "сентября", "октября", "ноября", "декабря")


def timeline(connect):
    with closing(connect()) as db:
        rows = db.execute(
            """SELECT track_key, track_name, artist, album, started_at, listened_ms
               FROM listening_sessions WHERE listened_ms > 0
               ORDER BY started_at DESC, id DESC"""
        ).fetchall()
    entries = []
    previous_day = None
    today = datetime.now().date()
    total = 0
    for key, title, artist, album, started, listened in rows:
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
        entries.append(Entry(key, title, " · ".join(filter(None, (artist, album))),
                             f"{local:%H:%M}  ·  {format_ms(listened)}", kind="history"))
    caption = f"Прослушивания по дням · {len(rows):,} записей · {format_ms(total)}".replace(",", " ")
    return entries, caption
