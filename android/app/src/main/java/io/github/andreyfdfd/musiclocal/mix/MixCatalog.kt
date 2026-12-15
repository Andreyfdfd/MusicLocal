package io.github.andreyfdfd.musiclocal.mix

import io.github.andreyfdfd.musiclocal.playback.QueueTrack
import kotlin.random.Random

internal const val ALL_MUSIC = "all"

internal data class MixSourceTrack(
    val contentUri: String,
    val title: String,
    val artist: String?,
    val portableMediaId: String?,
    val genre: String?,
)

internal data class MixOption(val id: String, val label: String, val count: Int)

internal class MixCatalog(rules: GenreRules, tracks: List<MixSourceTrack>) {
    private val groups = buildMap<String, LinkedHashMap<String, QueueTrack>> {
        val all = linkedMapOf<String, QueueTrack>()
        put(ALL_MUSIC, all)
        val genreIds = mutableMapOf<String?, String>()
        for (track in tracks) {
            val item = QueueTrack(track.contentUri, track.title, track.artist, track.portableMediaId?.takeIf(String::isNotBlank))
            val genre = genreIds.getOrPut(track.genre) { rules.classify(track.genre) }
            all.putIfAbsent(item.mixKey, item)
            getOrPut(genre) { linkedMapOf() }.putIfAbsent(item.mixKey, item)
        }
    }

    val options = listOf(MixOption(ALL_MUSIC, "Всё", groups.getValue(ALL_MUSIC).size)) +
        rules.categories.mapNotNull { category ->
            groups[category.id]?.let { MixOption(category.id, category.label, it.size) }
        }

    fun cycle(
        category: String,
        previous: String? = null,
        unavailableUris: Set<String> = emptySet(),
        random: Random = Random.Default,
    ): List<QueueTrack> {
        val tracks = groups[category].orEmpty().values.filterNotTo(mutableListOf()) {
            it.contentUri in unavailableUris
        }
        tracks.shuffle(random)
        if (tracks.size > 1 && tracks[0].mixKey == previous) {
            val replacement = random.nextInt(1, tracks.size)
            val first = tracks[0]
            tracks[0] = tracks[replacement]
            tracks[replacement] = first
        }
        return tracks
    }
}

internal val QueueTrack.mixKey: String
    get() = portableMediaId ?: contentUri
