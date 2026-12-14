import hashlib
import tempfile
import unittest
import wave
from pathlib import Path

from mutagen import File
from mutagen.id3 import SYLT, USLT

from musiclocal.lyrics import LyricCue, parse_lrc, read_track_details


class LyricsTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.track = Path(self.directory.name) / "Проверка.wav"
        with wave.open(str(self.track), "wb") as stream:
            stream.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
            stream.writeframes(bytes(16000))

    def tag(self, *frames):
        audio = File(self.track)
        audio.add_tags()
        for frame in frames:
            audio.tags.add(frame)
        audio.save()

    def test_lrc_sorts_repeats_and_applies_offset_without_inventing_timing(self):
        lyrics = parse_lrc(
            "[ar:Проверка]\n[00:04.25][00:01.2]<00:01.300>Строка A\n"
            "[00:04.25]Строка Б\n[00:00.01]начало\n[00:06.0]\n[offset:+125]"
        )
        self.assertEqual(lyrics.cues, (
            LyricCue(0, "начало"), LyricCue(1075, "Строка A"),
            LyricCue(4125, "Строка A\nСтрока Б"), LyricCue(5875, ""),
        ))
        self.assertEqual(lyrics.text, "")
        self.assertEqual(parse_lrc("Обычный текст\n[abc]").text, "Обычный текст\n[abc]")
        self.assertEqual(parse_lrc("[offset:-125]\n[00:00.01]начало").cues, (LyricCue(135, "начало"),))

    def test_embedded_sylt_and_uslt_are_read_without_modifying_audio(self):
        self.tag(
            USLT(encoding=3, lang="rus", text="Несинхронизированная версия"),
            SYLT(encoding=3, lang="rus", format=2, type=1,
                 text=[("Строка ", 125), ("A\nСтрока Б", 420)]),
        )
        before = hashlib.sha256(self.track.read_bytes()).digest()
        details = read_track_details(str(self.track))
        self.assertEqual(details.lyrics.cues, (LyricCue(125, "Строка A"), LyricCue(420, "Строка Б")))
        self.assertEqual((details.format, details.bitrate, details.sample_rate), ("WAV", 128000, 8000))
        self.assertEqual(hashlib.sha256(self.track.read_bytes()).digest(), before)

    def test_sync_sidecar_overrides_plain_tag_and_supports_unicode(self):
        self.tag(USLT(encoding=3, lang="rus", text="Встроенный текст"))
        sidecar = self.track.with_suffix(".lrc")
        sidecar.write_text("[00:00.20]Синхронный текст", encoding="utf-16")
        text = self.track.with_suffix(".txt")
        text.write_text("Текст из файла", encoding="utf-8")
        self.assertEqual(read_track_details(str(self.track)).lyrics.cues, (LyricCue(200, "Синхронный текст"),))
        sidecar.unlink()
        self.assertEqual(read_track_details(str(self.track)).lyrics.text, "Встроенный текст")

    def test_plain_sidecar_and_absent_text(self):
        self.assertEqual(read_track_details(str(self.track)).lyrics.text, "")
        self.track.with_suffix(".txt").write_text("Обычный текст\nВторая строка", encoding="cp1251")
        details = read_track_details(str(self.track))
        self.assertEqual(details.lyrics.text, "Обычный текст\nВторая строка")
        self.assertEqual(details.lyrics.cues, ())

    def test_timestamped_tag_and_damaged_audio_fall_back_locally(self):
        self.tag(USLT(encoding=3, lang="rus", text="[00:02.30]Временная метка"))
        self.assertEqual(read_track_details(str(self.track)).lyrics.cues, (LyricCue(2300, "Временная метка"),))
        self.track.write_bytes(b"Invalid WAV")
        self.track.with_suffix(".txt").write_text("Локальная копия текста", encoding="utf-8-sig")
        self.assertEqual(read_track_details(str(self.track)).lyrics.text, "Локальная копия текста")
