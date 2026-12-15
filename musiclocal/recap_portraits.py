
"""Local, deterministic Lunar Recap portrait engine."""

from collections import Counter
import json
from pathlib import Path
import re
import unicodedata


def normalize_artist(value):
    value = unicodedata.normalize(
        "NFKC", str(value or "")
    ).casefold().replace("ё", "е")

    value = value.replace("’", "'")
    value = value.replace("'", "")

    value = re.sub(
        r"[\W_]+", " ", value,
        flags=re.UNICODE
    )

    return " ".join(value.split())


def load_catalog(directory=None):
    if directory is None:
        directory = (
            Path(__file__).resolve().parents[1]
            / "shared" / "lunar_recap"
        )

    directory = Path(directory)

    def read(name):
        return json.loads(
            (directory / name).read_text(
                encoding="utf-8"
            )
        )

    catalog = read("special_portraits.json")
    alias_groups = read("artist_aliases.json")["groups"]

    for portrait in catalog["portraits"]:
        group = alias_groups[portrait["id"]]
        portrait["aliases"] = group["aliases"]
        portrait["ambiguous_aliases"] = group.get(
            "ambiguous_aliases", []
        )

    return (
        catalog,
        read("genre_portraits.json"),
        read("portrait_rules.json")
    )


def alias_index(catalog):
    result = {}

    for portrait in catalog["portraits"]:
        for alias in portrait["aliases"]:
            key = normalize_artist(alias)

            if not key:
                raise ValueError("Empty artist alias")

            existing = result.get(key)

            if (
                existing is not None
                and existing != portrait["id"]
            ):
                raise ValueError(
                    "Conflicting artist alias: " + alias
                )

            result[key] = portrait["id"]

    return result


def choose_portrait(
    artist_times,
    genre_times,
    total_ms,
    *,
    top_track_ms=0,
    top_track_sessions=0,
    directory=None
):
    catalog, ordinary, rules = load_catalog(directory)
    aliases = alias_index(catalog)

    total_ms = max(0, int(total_ms))
    groups = Counter()

    for artist, listened_ms in artist_times.items():
        name = normalize_artist(artist)

        key = aliases.get(
            name, "ordinary:" + name
        )

        groups[key] += max(0, int(listened_ms))

    if groups and total_ms > 0:
        highest = max(groups.values())

        candidates = []

        for portrait in catalog["portraits"]:
            listened = groups[portrait["id"]]

            if listened < portrait["min_listened_ms"]:
                continue

            if listened / total_ms < portrait["min_share"]:
                continue

            if (
                rules["special_requires_first_place"]
                and listened != highest
            ):
                continue

            candidates.append((listened, portrait))

        if candidates:
            candidates.sort(
                key=lambda item: (
                    -item[0], item[1]["id"]
                )
            )

            listened, portrait = candidates[0]

            return {
                "id": portrait["id"],
                "special": True,
                "title": portrait["title"],
                "message": portrait["message"],
                "scene": portrait["scene"],
                "artist": portrait["artist"],
                "listened_ms": listened,
                "share": listened / total_ms
            }

    if total_ms < rules["minimum_history_ms"]:
        key = "small_history"

    elif (
        top_track_sessions
        >= rules["minimum_repeat_sessions"]
        and top_track_ms / max(1, total_ms)
        >= rules["repeat_track_share"]
    ):
        key = "repeat"

    elif genre_times:
        genres = sorted(
            (
                (str(name), max(0, int(value)))
                for name, value in genre_times.items()
            ),
            key=lambda item: (-item[1], item[0])
        )

        genre, listened = genres[0]

        if listened / max(1, total_ms) < (
            rules["minimum_genre_share"]
        ):
            key = "variety"
        else:
            key = genre if genre in ordinary else "other"

    else:
        key = "other"

    title, message, scene = ordinary[key]

    return {
        "id": key,
        "special": False,
        "title": title,
        "message": message,
        "scene": scene
    }
