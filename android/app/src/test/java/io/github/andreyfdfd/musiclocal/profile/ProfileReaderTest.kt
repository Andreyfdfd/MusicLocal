package io.github.andreyfdfd.musiclocal.profile

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class ProfileReaderTest {
    private val exported = checkNotNull(javaClass.getResource("/windows-profile-v1.json")).readText()

    @Test
    fun readsWindowsExportAndKeepsPlaylistOrder() {
        val profile = ProfileReader.read(exported)
        val missing = "legacy-path-v1:57306c27f9fa6ef25c1133986803c2edde4d6623429c83f9204520d30227f4c5"
        val audio = "sha256-sample-v1:6b24f9a33c85c63f0aee32988ef1c1dcb5070c15aa74cd89d217c4607a08494f"

        assertEquals(listOf(missing, audio), profile.favorites)
        val playlist = profile.playlists.single()
        assertEquals("a".repeat(32), playlist.id)
        assertEquals("Вечер", playlist.name)
        assertEquals(listOf(missing, audio), playlist.tracks.map { it.mediaId })
        assertEquals(listOf("Пропавший трек", "Ночной трек"), playlist.tracks.map { it.title })

        val (open, finished) = profile.history
        assertEquals("1".repeat(32), open.id)
        assertEquals(audio, open.track.mediaId)
        assertEquals("Артист", open.track.artist)
        assertEquals("Группа", open.albumArtist)
        assertEquals("Альбом", open.album)
        assertEquals(1760000000.25, open.startedAt, 0.0)
        assertNull(open.endedAt)
        assertEquals(123L, open.listenedMs)
        assertFalse(open.completed)
        assertEquals(1760000002.5, checkNotNull(finished.endedAt), 0.0)
        assertTrue(finished.completed)
    }

    @Test
    fun acceptsBomEmptySectionsAndExtraFields() {
        assertEquals(ProfileReader.read(exported), ProfileReader.read("\uFEFF$exported"))
        val empty = """{"format":"music-local-profile","version":1,"favorites":[],"playlists":[],"history":[],"extra":{}}"""
        assertEquals(PortableProfile(emptyList(), emptyList(), emptyList()), ProfileReader.read(empty))
    }

    @Test
    fun rejectsWrongFormatAndNonIntegerVersion() {
        assertRejected("music-local-profile", "other-format")
        assertRejected("\"version\": 1", "\"version\": 2")
        assertRejected("\"version\": 1", "\"version\": \"1\"")
        assertRejected("\"version\": 1", "\"version\": 1.0")
    }

    @Test
    fun rejectsMalformedRecordsAndNonPortableIds() {
        assertRejected("legacy-path-v1:", "file:///C:/test/")
        assertRejected("a".repeat(32), "A".repeat(32))
        assertRejected("\"name\": \"Вечер\"", "\"name\": \"   \"")
        assertRejected("\"name\": \"Вечер\"", "\"name\": \"${"я".repeat(161)}\"")
        assertRejected("\"tracks\": [", "\"tracks\": [null,")
        assertRejected("\"ended_at\": null, ", "")
        assertRejected("\"started_at\": 1760000000.25", "\"started_at\": -1")
        assertRejected("\"ended_at\": null", "\"ended_at\": 253370764800")
        assertRejected("\"listened_ms\": 123", "\"listened_ms\": 9223372036854775808")
        assertRejected("\"listened_ms\": 123", "\"listened_ms\": 123.0")
        assertRejected("\"completed\": false", "\"completed\": 0")
    }

    private fun assertRejected(before: String, after: String) {
        assertTrue(exported.contains(before))
        assertThrows(IllegalArgumentException::class.java) {
            ProfileReader.read(exported.replace(before, after))
        }
    }
}
