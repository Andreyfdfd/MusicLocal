package io.github.andreyfdfd.musiclocal.lyrics

import org.junit.Assert.assertEquals
import org.junit.Test

class LyricsTest {
    @Test
    fun ordersRepeatedTimestampsAndAppliesOffset() {
        val lines = parseLyrics("[offset:-25]\n[00:02.03][00:01.5]Луна")
        assertEquals(listOf(1475L, 2005L), lines.map { it.timeMs })
        assertEquals(listOf("Луна", "Луна"), lines.map { it.text })
        assertEquals(-1, lines.activeLine(1474))
        assertEquals(1, lines.activeLine(2005))
    }

    @Test
    fun leavesPlainTextUntimed() {
        val lines = parseLyrics("Moon\nLuna")
        assertEquals(listOf(LyricLine(null, "Moon"), LyricLine(null, "Luna")), lines)
        assertEquals(-1, lines.activeLine(99_000))
    }
}
