package io.github.andreyfdfd.musiclocal.mix

import kotlinx.serialization.json.Json
import java.io.File
import kotlin.random.Random
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class LunarMixTest {
    private val shared = File(checkNotNull(System.getProperty("lunar.shared")))
    private val rules = GenreRules.parse(shared.resolve("lunar_mix/genre_mapping.json").readText())

    @Test
    fun matchesEveryWindowsFixture() {
        val vectors = Json.decodeFromString<List<List<String?>>>(shared.resolve("test-fixtures/lunar_mix_genres.json").readText())
        for ((genre, expected) in vectors) assertEquals(genre, expected, rules.classify(genre))
        assertEquals(43, vectors.size)
    }

    @Test
    fun deduplicatesWithinGroupsAndExhaustsEachCycleBeforeRepeating() {
        val catalog = MixCatalog(rules, listOf(
            track(1, "same", "Folk Metal"), track(2, "same", "Power Metal"),
            track(3, null, "Metal"), track(4, "", "Metal"), track(5, "same", "Rock"),
        ))
        assertEquals(mapOf("all" to 3, "metal" to 3, "rock" to 1),
            catalog.options.associate { it.id to it.count })
        val random = Random(23)
        var previous: String? = null
        repeat(30) {
            val cycle = catalog.cycle("metal", previous, random = random)
            assertEquals(setOf("same", track(3, null, "").contentUri, track(4, null, "").contentUri),
                cycle.map { it.mixKey }.toSet())
            assertEquals(3, cycle.size)
            assertNotEquals(previous, cycle.first().mixKey)
            previous = cycle.last().mixKey
        }
        assertEquals("same", catalog.cycle("rock", "same").single().mixKey)
        assertTrue(catalog.cycle("rock", unavailableUris = setOf(track(5, "same", "").contentUri)).isEmpty())
    }

    private fun track(index: Int, id: String?, genre: String) =
        MixSourceTrack("content://media/external_primary/audio/media/$index", "Track $index", null, id, genre)
}
