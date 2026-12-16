package io.github.andreyfdfd.musiclocal.recap

import org.junit.Assert.assertEquals
import org.junit.Test
import java.io.File
import java.time.Instant
import java.time.ZoneId

class RecapTest {
    private val catalog = File(System.getProperty("lunar.shared"), "lunar_recap")
    private val rules = PortraitRules(
        catalog.resolve("special_portraits.json").readText(),
        catalog.resolve("artist_aliases.json").readText(),
        catalog.resolve("portrait_rules.json").readText(),
    )

    @Test
    fun combinesArtistAliasesForSpecialPortraitAndIgnoresZeroSessions() {
        val zone = ZoneId.of("Europe/Moscow")
        val start = Instant.parse("2025-12-31T21:00:00Z").toEpochMilli()
        val rows = listOf(
            RecapRow("one", "Track", "Егор Летов", null, "Album", "Rock", start, 1_000_000),
            RecapRow("one", "Track", "Egor Letov", null, "Album", "Rock", start + 1, 900_000),
            RecapRow("zero", "Zero", "Else", null, null, null, start + 2, 0),
        )
        val recap = calculateRecap(rows, listOf(RecapIdentity("one", "Егор Летов")), zone, { "rock" }, rules)
        assertEquals(1_900_000L, recap.milliseconds)
        assertEquals(2, recap.tracks.single().sessions)
        assertEquals("letov", recap.portrait)
        assertEquals(0, recap.newTracks)
        assertEquals(1, recap.activeDays)
        assertEquals(start, recapBounds(2026, zone).first)
    }

    @Test
    fun appliesRepeatAndSmallHistoryThresholdsFromWindows() {
        assertEquals("small_history", rules.choose(emptyList(), emptyList(), 500, null))
        assertEquals("repeat", rules.choose(emptyList(), emptyList(), 3_000_000, RecapRank("Track", 1_000_000, 5)))
    }
}
