"""Read lyrics and stream info from local files without touching the index."""

import re
from dataclasses import dataclass
from pathlib import Path

from mutagen import File, MutagenError

MAX_TEXT_BYTES = 512 * 1024
MAX_CUES = 12_000
TIME = r"(\d{1,4}):([0-5]\d)(?:[.:](\d{1,3}))?"
TIMESTAMP = re.compile(r"\s*\[" + TIME + r"\]")
WORD_TIMESTAMP = re.compile(r"<" + TIME + r">")
OFFSET = re.compile(r"^\s*\[offset\s*:\s*([+-]?\d{1,9})\s*\]\s*$", re.I | re.M)
LRC_HEADER = re.compile(r"^\s*\[(?:al|ar|au|by|length|offset|re|ti|ve):[^\]]*\]\s*$", re.I)
TAG_NAMES = {
    "lyrics", "unsyncedlyrics", "unsynchronizedlyrics", "©lyr", "wm/lyrics",
    "syncedlyrics", "synchronizedlyrics", "synclyrics", "lyricssync",
}


@dataclass(frozen=True)
class LyricCue:
    ms: int
    text: str


@dataclass(frozen=True)
class Lyrics:
    cues: tuple[LyricCue, ...] = ()
    text: str = ""


@dataclass(frozen=True)
class TrackDetails:
    lyrics: Lyrics = Lyrics()
    format: str = ""
    bitrate: int = 0
    sample_rate: int = 0


def _ordered_cues(rows) -> tuple[LyricCue, ...]:
    grouped = {}
    for ms, text in rows:
        if len(grouped) >= MAX_CUES:
            break
        texts = grouped.setdefault(max(0, ms), [])
        if text and text not in texts:
            texts.append(text)
    if not any(grouped.values()):
        return ()
    return tuple(LyricCue(ms, "\n".join(texts)) for ms, texts in sorted(grouped.items()))


def parse_lrc(text: str) -> Lyrics:
    text = text[:MAX_TEXT_BYTES].lstrip("\ufeff")
    offset_match = OFFSET.search(text)
    offset = int(offset_match[1]) if offset_match else 0
    rows = []
    plain_lines = []
    for line in text.splitlines():
        if LRC_HEADER.fullmatch(line):
            continue
        start = len(line) - len(line.lstrip())
        times = []
        while match := TIMESTAMP.match(line, start):
            minutes, seconds, fraction = match.groups()
            ms = (int(minutes) * 60 + int(seconds)) * 1000 + int((fraction or "").ljust(3, "0"))
            times.append(ms - offset)
            start = match.end()
        if times:
            words = WORD_TIMESTAMP.sub("", line[start:]).strip()
            rows.extend((ms, words) for ms in times[:MAX_CUES - len(rows)])
            if len(rows) >= MAX_CUES:
                break
        else:
            plain_lines.append(line)
    cues = _ordered_cues(rows)
    return Lyrics(cues=cues) if cues else Lyrics(text="\n".join(plain_lines).strip())


def _read_sidecar(path: Path) -> str:
    try:
        with path.open("rb") as stream:
            data = stream.read(MAX_TEXT_BYTES + 1)
    except OSError:
        return ""
    if len(data) > MAX_TEXT_BYTES:
        return ""
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", errors="replace")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1251", errors="replace")


def _sylt_cues(frame, info) -> tuple[LyricCue, ...]:
    if frame.type not in (0, 1, 2):
        return ()
    if frame.format == 2:
        multiplier = 1
    elif frame.format == 1 and getattr(info, "sample_rate", 0) and getattr(info, "layer", 0) in (1, 2, 3):
        samples = 384 if info.layer == 1 else 576 if info.layer == 3 and info.version >= 2 else 1152
        multiplier = 1000 * samples / info.sample_rate
    else:
        return ()
    entries = frame.text[:MAX_CUES]
    # SYLT can timestamp whole lines or individual fragments separated by line breaks.
    fragment_mode = any("\n" in text or "\r" in text for text, _ in entries)
    rows = []
    if fragment_mode:
        line_ms = 0
        line = []
        for text, ms in entries:
            for index, phrase in enumerate(text.replace("\r\n", "\n").replace("\r", "\n").split("\n")):
                if index and line:
                    rows.append((line_ms, "".join(line).strip()))
                    line.clear()
                if phrase:
                    if not line:
                        line_ms = round(ms * multiplier)
                    line.append(phrase)
        if line:
            rows.append((line_ms, "".join(line).strip()))
    else:
        rows = [(round(ms * multiplier), text.strip()) for text, ms in entries]
    return _ordered_cues(rows)


def _tag_texts(tags):
    if not tags:
        return
    for key, value in tags.items():
        # ID3 custom frames and MP4 freeform values store the field name after a colon.
        key = str(key)
        name = re.sub(r"[ _-]", "", key.rsplit(":", 1)[-1].casefold())
        if name not in TAG_NAMES and not key.startswith("USLT:"):
            continue
        values = getattr(value, "text", value)
        if not isinstance(values, (tuple, list)):
            values = [values]
        for item in values:
            if isinstance(item, bytes):
                item = item[:MAX_TEXT_BYTES].decode("utf-8-sig", errors="replace")
            elif not isinstance(item, str):
                item = str(item)  # ASF wraps string attributes.
            if item.strip():
                yield item[:MAX_TEXT_BYTES]


def read_track_details(filename: str) -> TrackDetails:
    path = Path(filename)
    try:
        audio = File(path)
    except (OSError, ValueError, MutagenError):
        audio = None
    tags = getattr(audio, "tags", None)
    info = getattr(audio, "info", None)
    codec = getattr(info, "codec", "")
    file_format = "AAC" if codec.startswith("mp4a") else "ALAC" if codec == "alac" else path.suffix[1:].upper()

    lyrics = parse_lrc(_read_sidecar(path.with_suffix(".lrc")))
    if not lyrics.cues:
        if hasattr(tags, "getall"):
            for frame in tags.getall("SYLT"):
                if cues := _sylt_cues(frame, info):
                    lyrics = Lyrics(cues=cues)
                    break
        if not lyrics.cues:
            for value in _tag_texts(tags):
                embedded = parse_lrc(value)
                if embedded.cues:
                    lyrics = embedded
                    break
                if not lyrics.text and embedded.text:
                    lyrics = embedded
        if not lyrics.cues and not lyrics.text:
            text = _read_sidecar(path.with_suffix(".txt"))
            lyrics = Lyrics(text="\n".join(text.splitlines()).strip())

    return TrackDetails(lyrics, file_format, int(getattr(info, "bitrate", 0) or 0),
                        int(getattr(info, "sample_rate", 0) or 0))
