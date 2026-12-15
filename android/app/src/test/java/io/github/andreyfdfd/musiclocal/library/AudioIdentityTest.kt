package io.github.andreyfdfd.musiclocal.library

import io.github.andreyfdfd.musiclocal.storage.LocalTrack
import org.junit.Assert.assertEquals
import org.junit.Test

class AudioIdentityTest {
    @Test
    fun matchesWindowsVectorsAtAndAroundTheSamplingBoundary() {
        val vectors = checkNotNull(javaClass.getResource("/media-id-vectors.tsv")).readText().lineSequence()
            .filter(String::isNotBlank)
        for (vector in vectors) {
            val (length, expected) = vector.split('\t')
            val size = length.toInt()
            val audio = ByteArray(size) { ((it * 73) xor (it shr 4) xor (it shr 13)).toByte() }
            val actual = sampleMediaId(size.toLong()) { offset, output, count ->
                audio.copyInto(output, 0, offset.toInt(), offset.toInt() + count)
            }
            assertEquals("Fixture of $size bytes", expected, actual)
        }
    }

    @Test
    fun exposesDuplicateCandidatesWithoutSelectingAnyOfThem() {
        val first = LocalTrack("content://media/external/audio/media/1", "A", null)
        val second = first.copy(contentUri = "content://media/external/audio/media/2")
        assertEquals(AudioMatch.Missing, classifyAudioMatches(emptyList()))
        assertEquals(AudioMatch.Unique(first), classifyAudioMatches(listOf(first)))
        assertEquals(AudioMatch.Ambiguous(listOf(first, second)), classifyAudioMatches(listOf(first, second)))
    }
}
