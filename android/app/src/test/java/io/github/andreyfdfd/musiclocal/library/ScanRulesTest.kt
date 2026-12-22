package io.github.andreyfdfd.musiclocal.library

import org.junit.Assert.*
import org.junit.Test

class ScanRulesTest {
    private fun folder(path: String) = scanFolder("external_primary", path, null)

    @Test fun excludesRecordingsAndSystemFolders() {
        val rules = ScanRules()
        for (path in listOf(
            "Recordings/Call Recordings", "Music/CallRecord", "Record/Call Recorder", "Sounds/Voice Recorder",
            "ColorOS/Sound Recorder", "OPPO/Recoder/CallRecord", "OnePlus/Recorder/PhoneRecord",
            "Android/media/com.whatsapp/WhatsApp/Media/WhatsApp Voice Notes/202655",
            "Android/data/com.example/files", "Podcasts/Audio Cache",
            "Ringtones", "Alarms", "Notifications",
        )) assertFalse(path, rules.includes(folder(path), false))
        assertFalse(rules.includes(folder("Downloads"), true))
    }

    @Test fun preservesMusicWithoutTagsAndMatchesWholePaths() {
        val rules = ScanRules()
        for (path in listOf("Music", "Music/Call Recorder Orchestra", "Downloads/Alarms Live", "Record Labels", "Android/media/com.example/Music")) {
            assertTrue(path, rules.includes(folder(path), false))
        }
        assertTrue(rules.includes(null, false))
        assertEquals(folder("Music/Live"), folder("MUSIC\\Live/"))
        assertFalse(rules.includes(scanFolder(null, null, "/storage/emulated/0/Recordings/a.ogg"), false))
    }

    @Test fun exclusionsTakePrecedenceAndFullScanIgnoresClassification() {
        val rules = ScanRules(
            musicFolders = setOf(folder("Music")!!, folder("Ringtones")!!),
            excludedFolders = setOf(folder("Music/Hidden")!!),
        )
        assertTrue(rules.includes(folder("Music/Live"), false))
        assertTrue(rules.includes(folder("Ringtones"), true))
        assertFalse(rules.includes(folder("Music/Hidden/Album"), false))
        assertFalse(rules.includes(folder("Musical"), false))
        assertFalse(rules.copy(smart = false).includes(folder("Voice Recorder"), false))
        assertFalse(rules.copy(smart = false).includes(folder("Music/Hidden"), false))
        assertTrue(rules.copy(smart = false).includes(folder("Music/Live"), false))
        assertTrue(ScanRules(smart = false).includes(folder("Voice Recorder"), false))
    }
    @Test fun durationFilterPreservesUnknownAndBoundaryValues() {
        val rules = ScanRules(minimumSeconds = 30)
        val music = folder("Music")
        assertFalse(rules.includes(music, false, 29_999L))
        assertTrue(rules.includes(music, false, 30_000L))
        assertTrue(rules.includes(music, false, 30_001L))
        assertTrue(rules.includes(music, false, null))
        assertTrue(rules.includes(music, false, 0L))
        assertTrue(ScanRules().includes(music, false, 1_000L))
        assertFalse(rules.copy(smart = false).includes(music, false, 10_000L))
    }

    @Test fun messengerVoiceFoldersRemainExcludedInSelectedSources() {
        for (path in listOf("Telegram/Telegram Voice Notes", "WhatsApp/WhatsApp Voice", "Записи диктофона")) {
            val directory = checkNotNull(folder(path))
            assertFalse(path, ScanRules().includes(directory, false))
            assertEquals(path, path == "Записи диктофона", ScanRules(musicFolders = setOf(directory)).includes(directory, false))
        }
    }

    @org.junit.Test
    fun timestampRecordingNamesAreExcludedWithoutBlockingOrdinaryMusic() {
        val rules = ScanRules()
        val folder = "external_primary:download"
        org.junit.Assert.assertFalse(rules.includes(folder, false, 120000L, "Record_2025-12-04.mp3"))
        org.junit.Assert.assertFalse(rules.includes(folder, false, 120000L, "ScreenRecord_20261219.mp3"))
        org.junit.Assert.assertFalse(rules.includes(folder, false, 120000L, "Voice_Record_2026-12-19.mp3"))
        org.junit.Assert.assertTrue(rules.includes(folder, false, 120000L, "Record of Memories.mp3"))
        org.junit.Assert.assertTrue(rules.copy(smart = false).includes(folder, false, 120000L, "Record_2025-12-04.mp3"))
        org.junit.Assert.assertFalse(rules.copy(musicFolders = setOf(folder)).includes(folder, false, 120000L, "Record_2025-12-04.mp3"))
    }

    @Test fun vkVideoFoldersAreExcludedButMusicIsPreserved() {
        val rules = ScanRules()
        for (path in listOf("VK/Video", "VK Video/Extracted Audio", "Android/media/com.vkontakte.android/VideoAudio", "VK/Temp")) {
            assertFalse(path, rules.includes(folder(path), false))
        }
        for (path in listOf("VK/Music", "Download/VKontakte", "Music/VK", "Music/Video Game Soundtracks")) {
            assertTrue(path, rules.includes(folder(path), false))
        }
        val explicit = checkNotNull(folder("VK/Video"))
        assertFalse(rules.copy(musicFolders = setOf(explicit)).includes(explicit, false))
        assertTrue(rules.copy(smart = false).includes(explicit, false))
    }
    @Test fun messengerVoiceHeuristicsPreserveDownloadedMusic() {
        val rules = ScanRules()
        val ayu = folder("Download/AyuGram")
        assertFalse(rules.includes(ayu, false, 12000L, "2_54517316238107.ogg", "audio/ogg"))
        assertFalse(rules.includes(ayu, false, 12000L, "1797480307253.opus", "audio/opus"))
        assertTrue(rules.includes(ayu, false, 180000L, "1797480307253.mp3", "audio/mpeg"))
        assertTrue(rules.includes(ayu, false, 180000L, "Song.ogg", "audio/ogg"))
        assertTrue(rules.includes(folder("Telegram/Telegram Audio"), false, 180000L, "Song.mp3", "audio/mpeg"))
        assertTrue(rules.includes(folder("Music"), false, 12000L, "12345.ogg", "audio/ogg"))
        assertTrue(rules.copy(smart = false).includes(ayu, false, 12000L, "12345.ogg", "audio/ogg"))
    }
    @Test fun selectedMessengerParentDoesNotBypassSmartFilters() {
        val rules = ScanRules(musicFolders = setOf(checkNotNull(folder("Download"))))
        assertFalse(rules.includes(folder("Download/AyuGram"), false, 12000L, "12345.ogg", "audio/ogg"))
        assertFalse(rules.includes(folder("Download/VK/VideoAudio"), false))
        assertTrue(rules.includes(folder("Download/AyuGram"), false, 180000L, "Song.mp3", "audio/mpeg"))
        assertTrue(rules.includes(folder("Download/VK/Music"), false))
    }
}
