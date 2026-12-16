package io.github.andreyfdfd.musiclocal.profile

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.booleanOrNull
import kotlinx.serialization.json.doubleOrNull
import kotlinx.serialization.json.longOrNull
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put

internal data class PortableProfile(
    val favorites: List<String>,
    val playlists: List<PortablePlaylist>,
    val history: List<PortableSession>,
)

internal data class PortablePlaylist(val id: String, val name: String, val tracks: List<PortableTrack>)
internal data class PortableTrack(val mediaId: String, val title: String, val artist: String)

internal data class PortableSession(
    val id: String,
    val track: PortableTrack,
    val albumArtist: String,
    val album: String,
    val startedAt: Double,
    val endedAt: Double?,
    val listenedMs: Long,
    val completed: Boolean,
)

internal object ProfileReader {
    private val mediaIdPattern = Regex("(?:sha256-sample-v1|legacy-path-v1):[0-9a-f]{64}")
    private val publicIdPattern = Regex("[0-9a-f]{32}")
    private const val TIMESTAMP_LIMIT = 253370764800.0

    fun read(text: String): PortableProfile {
        val root = Json.parseToJsonElement(text.removePrefix("\uFEFF")).record()
        require(root["format"] == JsonPrimitive("music-local-profile")) { "Неизвестный формат профиля" }
        require(root["version"] == JsonPrimitive(1)) { "Неподдерживаемая версия профиля" }
        return PortableProfile(
            favorites = root.array("favorites").map { it.mediaId() },
            playlists = root.array("playlists").map { it.record().playlist() },
            history = root.array("history").map { it.record().session() },
        )
    }

    fun write(profile: PortableProfile): String = buildJsonObject {
        put("format", "music-local-profile")
        put("version", 1)
        put("favorites", JsonArray(profile.favorites.map(::JsonPrimitive)))
        put("playlists", JsonArray(profile.playlists.map { playlist ->
            buildJsonObject {
                put("id", playlist.id)
                put("name", playlist.name)
                put("tracks", JsonArray(playlist.tracks.map { track -> buildJsonObject { trackFields(track) } }))
            }
        }))
        put("history", JsonArray(profile.history.map { session ->
            buildJsonObject {
                put("id", session.id)
                trackFields(session.track)
                put("album_artist", session.albumArtist)
                put("album", session.album)
                put("started_at", session.startedAt)
                put("ended_at", session.endedAt?.let { JsonPrimitive(it) } ?: JsonNull)
                put("listened_ms", session.listenedMs)
                put("completed", session.completed)
            }
        }))
    }.toString()

    private fun kotlinx.serialization.json.JsonObjectBuilder.trackFields(track: PortableTrack) {
        put("media_id", track.mediaId)
        put("title", track.title)
        put("artist", track.artist)
    }

    private fun JsonObject.playlist(): PortablePlaylist {
        val name = this["name"].text("name")
        require(name.codePointCount(0, name.length) <= 160) { "Слишком длинное имя плейлиста" }
        return PortablePlaylist(
            id = publicId(),
            name = name,
            tracks = array("tracks").map { it.record().track() },
        )
    }

    private fun JsonObject.track() = PortableTrack(
        mediaId = this["media_id"].mediaId(),
        title = this["title"].text("title"),
        artist = this["artist"].text("artist"),
    )

    private fun JsonObject.session(): PortableSession {
        val duration = this["listened_ms"].scalar()?.longOrNull
        require(duration != null && duration >= 0) { "Неверная длительность сессии" }
        val completed = requireNotNull(this["completed"].scalar()?.booleanOrNull) {
            "Неверное состояние сессии"
        }
        val end = this["ended_at"]
        return PortableSession(
            id = publicId(),
            track = track(),
            albumArtist = this["album_artist"].text("album_artist"),
            album = this["album"].text("album"),
            startedAt = this["started_at"].timestamp("started_at"),
            endedAt = if (end == JsonNull) null else end.timestamp("ended_at"),
            listenedMs = duration,
            completed = completed,
        )
    }

    private fun JsonElement?.scalar() = (this as? JsonPrimitive)?.takeUnless { it.isString }

    private fun JsonElement?.timestamp(field: String): Double {
        val timestamp = scalar()?.doubleOrNull
        require(timestamp != null && timestamp >= 0 && timestamp < TIMESTAMP_LIMIT) {
            "Неверная отметка времени в $field"
        }
        return timestamp
    }

    private fun JsonElement?.record() = requireNotNull(this as? JsonObject) { "Ожидается объект JSON" }

    private fun JsonObject.array(field: String) =
        requireNotNull(this[field] as? JsonArray) { "Ожидается массив $field" }

    private fun JsonElement?.text(field: String): String {
        val value = this as? JsonPrimitive
        require(value != null && value.isString && value.content.isNotBlank()) { "Неверное поле $field" }
        return value.content
    }

    private fun JsonObject.publicId() = this["id"].text("id").also {
        require(publicIdPattern.matches(it)) { "Неверный идентификатор записи" }
    }

    private fun JsonElement?.mediaId() = text("media_id").also {
        require(mediaIdPattern.matches(it)) { "Неверный идентификатор аудио" }
    }
}
