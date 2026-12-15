package io.github.andreyfdfd.musiclocal.playback

import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json

@Serializable
internal data class QueueTrack(
    val contentUri: String,
    val title: String,
    val artist: String?,
    val portableMediaId: String?,
) {
    init {
        require(contentUri.startsWith("content://media/"))
    }
}

@Serializable
enum class RepeatMode { Off, One, All }

@Serializable
internal data class SavedQueue(
    val tracks: List<QueueTrack>,
    val currentIndex: Int?,
    val positionMs: Long,
    val shuffleEnabled: Boolean,
    val shuffleOrder: List<Int>,
    val repeatMode: RepeatMode,
) {
    init {
        require(positionMs >= 0)
        require(if (tracks.isEmpty()) currentIndex == null else currentIndex != null && currentIndex in tracks.indices)
        require(shuffleOrder.size == tracks.size && shuffleOrder.toSet() == tracks.indices.toSet())
    }

    /**
     * Keeps the same item and position when readable. With a missing current item, selects
     * the next survivor in queue order, or the last surviving predecessor.
     */
    fun withReadableTracks(isReadable: (QueueTrack) -> Boolean): SavedQueue? {
        val selected = currentIndex ?: return this
        val survivors = tracks.indices.filter { isReadable(tracks[it]) }
        val chosen = survivors.firstOrNull { it >= selected } ?: survivors.lastOrNull() ?: return null
        val newIndices = survivors.withIndex().associate { it.value to it.index }
        return copy(
            tracks = survivors.map(tracks::get),
            currentIndex = newIndices.getValue(chosen),
            positionMs = if (chosen == selected) positionMs else 0,
            shuffleOrder = shuffleOrder.mapNotNull(newIndices::get),
        )
    }
}

internal object QueueCodec {
    private const val VERSION = 1

    @Serializable
    private data class QueueFile(val version: Int, val queue: SavedQueue)

    fun encode(snapshot: SavedQueue): ByteArray =
        Json.encodeToString(QueueFile(VERSION, snapshot)).encodeToByteArray()

    fun decode(bytes: ByteArray): SavedQueue {
        val payload = Json.decodeFromString<QueueFile>(bytes.decodeToString(throwOnInvalidSequence = true))
        require(payload.version == VERSION) { "Unsupported playback queue version" }
        return payload.queue
    }
}
