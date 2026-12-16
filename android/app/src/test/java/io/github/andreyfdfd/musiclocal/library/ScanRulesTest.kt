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
            "Telegram/Telegram Audio", "Android/data/com.example/files", "Podcasts/Audio Cache",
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
        assertTrue(rules.copy(smart = false).includes(folder("Voice Recorder"), false))
        assertFalse(rules.copy(smart = false).includes(folder("Music/Hidden"), false))
    }
}
