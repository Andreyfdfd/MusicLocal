"""Offline genre rules, cached groups and queue cycle construction."""

from functools import lru_cache
import json
from pathlib import Path
import random
import unicodedata

RULES_PATH = Path(__file__).resolve().parents[1] / "shared" / "lunar_mix" / "genre_mapping.json"


def tokens(value):
    text = unicodedata.normalize("NFKC", value or "").lower().replace("ё", "е")
    return " ".join(
        "".join(char if unicodedata.category(char)[0] in "LN" else " " for char in text).split()
    )


@lru_cache(maxsize=1)
def _rules():
    data = json.loads(RULES_PATH.read_text(encoding="utf-8"))
    if data["version"] != 1:
        raise ValueError("Unsupported Lunar Mix genre mapping")
    categories = data["categories"]
    aliases = {}
    for priority, category in enumerate(categories):
        for alias in category["aliases"]:
            aliases.setdefault(tokens(alias), (priority, category["id"]))
    return categories, aliases, max(map(lambda x: len(x.split()), aliases))


def labels():
    return {"all": "Всё", **{entry["id"]: entry["label"] for entry in _rules()[0]}}


@lru_cache(maxsize=4096)
def classify(genre):
    _, aliases, max_words = _rules()
    normalized = tokens(genre)
    literal = aliases.get(normalized)
    if literal is not None:
        return literal[1]
    words = normalized.split()
    hits = (
        aliases.get(" ".join(words[start:start + size]))
        for start in range(len(words))
        for size in range(1, min(max_words, len(words) - start) + 1)
    )
    return min((hit for hit in hits if hit is not None), default=(float("inf"), "other"))[1]


def track_key(track):
    return track.get("media_id") or track["file_path"]


def catalog(tracks):
    groups = {"all": {}}
    for track in tracks:
        if not track.get("file_path"):
            continue
        key = track_key(track)
        groups["all"].setdefault(key, track)
        groups.setdefault(classify(track.get("genre")), {}).setdefault(key, track)
    return {key: list(groups[key].values()) for key in labels() if groups.get(key)}


def shuffled_cycle(tracks, previous=None, rng=random):
    queue = list(tracks)
    rng.shuffle(queue)
    if len(queue) > 1 and track_key(queue[0]) == previous:
        other = rng.randrange(1, len(queue))
        queue[0], queue[other] = queue[other], queue[0]
    return queue
