package io.github.andreyfdfd.musiclocal.playback

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Test

class SavedQueueTest {
    private val tracks = List(4) { index ->
        QueueTrack("content://media/external_primary/audio/media/$index", "Трек $index", "Артист", null)
    }
    private val saved = SavedQueue(tracks, 1, 27_654, true, listOf(2, 0, 3, 1), RepeatMode.All)

    @Test
    fun roundTripKeepsOrderPositionModesAndNoAutoplayFlag() {
        val bytes = QueueCodec.encode(saved)
        assertEquals(saved, QueueCodec.decode(bytes))
        assertFalse(bytes.decodeToString().contains("playWhenReady"))
    }

    @Test
    fun unexpectedVersionMalformedJsonAndInvalidSelectionAreRejected() {
        val json = QueueCodec.encode(saved).decodeToString()
        for (invalid in listOf(
            json.replace("\"version\":1", "\"version\":2"),
            json.replace("\"currentIndex\":1", "\"currentIndex\":42"),
            json.replace("[2,0,3,1]", "[2,0,3,3]"),
            json.dropLast(10),
        )) {
            assertThrows(IllegalArgumentException::class.java) { QueueCodec.decode(invalid.encodeToByteArray()) }
        }
    }

    @Test
    fun accessibleCurrentTrackKeepsPositionWhenEarlierItemDisappears() {
        val restored = checkNotNull(saved.withReadableTracks { it != tracks[0] })
        assertEquals(tracks.drop(1), restored.tracks)
        assertEquals(0, restored.currentIndex)
        assertEquals(saved.positionMs, restored.positionMs)
        assertEquals(listOf(1, 2, 0), restored.shuffleOrder)
        assertEquals(saved.repeatMode, restored.repeatMode)
    }

    @Test
    fun missingCurrentTrackRebasesPositionAndKeepsSurvivorOrder() {
        val restored = checkNotNull(saved.withReadableTracks { it != tracks[1] })
        assertEquals(listOf(tracks[0], tracks[2], tracks[3]), restored.tracks)
        assertEquals(1, restored.currentIndex)
        assertEquals(0L, restored.positionMs)
        assertEquals(listOf(1, 0, 2), restored.shuffleOrder)
    }

    @Test
    fun fallsBackToPredecessorOrLeavesQueueUnrestoredWhenNothingCanOpen() {
        val predecessor = checkNotNull(saved.withReadableTracks { it == tracks[0] })
        assertEquals(listOf(tracks[0]), predecessor.tracks)
        assertEquals(0L, predecessor.positionMs)
        assertNull(saved.withReadableTracks { false })
    }

    @Test
    fun restoresMixAndRebasesStagedCycleAlongWithCurrentTrack() {
        val mix = SavedMix("rock", true, RepeatMode.One, nextCycleStart = 2)
        val snapshot = saved.copy(shuffleEnabled = false, repeatMode = RepeatMode.Off, mix = mix)
        val decoded = QueueCodec.decode(QueueCodec.encode(snapshot))
        assertEquals(snapshot, decoded)
        val restored = checkNotNull(decoded.withReadableTracks { it != tracks[0] })
        assertEquals(mix.copy(nextCycleStart = 1), restored.mix)
        assertEquals(0, restored.currentIndex)
        assertEquals(snapshot.positionMs, restored.positionMs)
    }
}
