package io.github.andreyfdfd.musiclocal.recap

import io.github.andreyfdfd.musiclocal.library.searchKey
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import java.time.YearMonth

internal data class RecapRow(
    val identity: String,
    val title: String,
    val artist: String?,
    val albumArtist: String?,
    val album: String?,
    val genre: String?,
    val startedAtMs: Long,
    val listenedMs: Long,
)

internal data class RecapIdentity(val identity: String, val artist: String?)
internal data class RecapRank(val title: String, val milliseconds: Long, val sessions: Int, val artworkIdentity: String? = null)
internal data class RecapResult(
    val milliseconds: Long,
    val tracks: List<RecapRank>,
    val artists: List<RecapRank>,
    val albums: List<RecapRank>,
    val genres: List<RecapRank>,
    val activeDays: Int,
    val peakMonth: YearMonth?,
    val newTracks: Int,
    val newArtists: Int,
    val portrait: String,
    val monthlyMs: List<Long> = emptyList(),
    val artwork: Map<String, String> = emptyMap(),
)

private val whitespace = Regex("""\s+""")
private val separators = Regex("""[^\p{L}\p{N}]+""")
private fun normalize(value: String?) = searchKey(value).replace('ё', 'е').replace(whitespace, " ")
private fun aliasKey(value: String?) = normalize(value).replace("’", "").replace("'", "")
    .replace(separators, " ").trim()

internal fun recapBounds(year: Int, zone: ZoneId): Pair<Long, Long> =
    LocalDate.of(year, 1, 1).atStartOfDay(zone).toInstant().toEpochMilli() to
        LocalDate.of(year + 1, 1, 1).atStartOfDay(zone).toInstant().toEpochMilli()

internal class PortraitRules(catalog: String, artistAliases: String, rules: String) {
    @Serializable
    private data class Portrait(
        @SerialName("id") val key: String,
        @SerialName("min_share") val minShare: Double,
        @SerialName("min_listened_ms") val minListenedMs: Long,
    )

    @Serializable
    private data class Catalog(val portraits: List<Portrait>)

    @Serializable
    private data class AliasGroup(val aliases: List<String>)

    @Serializable
    private data class Aliases(val groups: Map<String, AliasGroup>)

    @Serializable
    private data class Rules(
        @SerialName("minimum_history_ms") val minimumHistoryMs: Long,
        @SerialName("minimum_genre_share") val minimumGenreShare: Double,
        @SerialName("repeat_track_share") val repeatTrackShare: Double,
        @SerialName("minimum_repeat_sessions") val minimumRepeatSessions: Int,
        @SerialName("special_requires_first_place") val specialRequiresFirstPlace: Boolean,
    )

    private val json = Json { ignoreUnknownKeys = true }
    private val portraits = json.decodeFromString<Catalog>(catalog).portraits
    private val thresholds = json.decodeFromString<Rules>(rules)
    private val aliases = buildMap {
        for ((key, group) in json.decodeFromString<Aliases>(artistAliases).groups) {
            for (name in group.aliases) put(aliasKey(name), key)
        }
    }

    fun choose(artists: List<RecapRank>, genres: List<RecapRank>, total: Long, top: RecapRank?): String {
        if (total <= 0) return "small_history"
        val combined = artists.groupingBy { aliases[aliasKey(it.title)] ?: "ordinary:${aliasKey(it.title)}" }
            .fold(0L) { totalForArtist, artist -> totalForArtist + artist.milliseconds }
        val highest = combined.values.maxOrNull() ?: 0L
        val special = portraits.filter { portrait ->
            val duration = combined[portrait.key] ?: 0L
            duration >= portrait.minListenedMs && duration.toDouble() / total >= portrait.minShare &&
                (!thresholds.specialRequiresFirstPlace || duration == highest)
        }.sortedWith(compareByDescending<Portrait> { combined[it.key] }.thenBy { it.key }).firstOrNull()
        if (special != null) return special.key
        if (total < thresholds.minimumHistoryMs) return "small_history"
        if (top != null && top.sessions >= thresholds.minimumRepeatSessions &&
            top.milliseconds.toDouble() / total >= thresholds.repeatTrackShare
        ) return "repeat"
        val genre = genres.firstOrNull() ?: return "other"
        return if (genre.milliseconds.toDouble() / total < thresholds.minimumGenreShare) "variety" else genre.title
    }
}

internal fun calculateRecap(
    sessions: List<RecapRow>,
    earlier: List<RecapIdentity>,
    zone: ZoneId,
    classify: (String?) -> String,
    rules: PortraitRules,
): RecapResult {
    val rows = sessions.filter { it.listenedMs > 0 }
    fun rank(key: (RecapRow) -> String, label: (RecapRow) -> String): List<RecapRank> =
        rows.groupBy(key).values.map { group ->
            RecapRank(label(group.first()), group.sumOf { it.listenedMs }, group.size, group.first().identity)
        }.sortedWith(compareByDescending<RecapRank> { it.milliseconds }.thenByDescending { it.sessions }.thenBy { normalize(it.title) })

    val total = rows.sumOf { it.listenedMs }
    val tracks = rank(RecapRow::identity, RecapRow::title)
    val artists = rank({ normalize(it.artist) }, { it.artist.orEmpty() })
    val albums = rank({ normalize(it.albumArtist ?: it.artist) + "\u001f" + normalize(it.album) }, { it.album.orEmpty() })
    val classified = rows.map { it.genre }.distinct().associateWith(classify)
    val genres = rank({ classified.getValue(it.genre) }, { classified.getValue(it.genre) })
    val dates = rows.groupingBy { Instant.ofEpochMilli(it.startedAtMs).atZone(zone).toLocalDate() }
        .fold(0L) { duration, row -> duration + row.listenedMs }
    val months = dates.entries.groupingBy { YearMonth.from(it.key) }.fold(0L) { duration, day -> duration + day.value }
    val earlierTracks = earlier.mapTo(mutableSetOf()) { it.identity }
    val earlierArtists = earlier.mapTo(mutableSetOf()) { normalize(it.artist) }
    return RecapResult(
        total, tracks, artists, albums, genres, dates.size,
        months.entries.sortedWith(compareByDescending<Map.Entry<YearMonth, Long>> { it.value }.thenBy { it.key })
            .firstOrNull()?.key,
        rows.distinctBy { it.identity }.count { it.identity !in earlierTracks },
        rows.distinctBy { normalize(it.artist) }.count { !it.artist.isNullOrBlank() && normalize(it.artist) !in earlierArtists },
        rules.choose(artists, genres, total, tracks.firstOrNull()),
        List(12) { month -> months.entries.firstOrNull { it.key.monthValue == month + 1 }?.value ?: 0L },
    )
}
