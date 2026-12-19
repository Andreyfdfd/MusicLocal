package io.github.andreyfdfd.musiclocal.profile

import android.content.ContentResolver
import android.net.Uri
import androidx.room.withTransaction
import io.github.andreyfdfd.musiclocal.library.searchKey
import io.github.andreyfdfd.musiclocal.storage.Favorite
import io.github.andreyfdfd.musiclocal.storage.LibraryDatabase
import io.github.andreyfdfd.musiclocal.storage.ListeningSession
import io.github.andreyfdfd.musiclocal.storage.Playlist
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.withContext
import java.io.ByteArrayOutputStream
import java.io.IOException
import kotlin.math.roundToLong

internal class ProfileTransfer(
    private val database: LibraryDatabase,
    private val resolver: ContentResolver,
) {
    private val maxProfileBytes = 16 * 1024 * 1024

    suspend fun import(uri: Uri, missingTrack: String) = withContext(Dispatchers.IO) {
        val json = resolver.openInputStream(uri)?.use { input ->
            val output = ByteArrayOutputStream()
            val block = ByteArray(8192)
            var size = input.read(block)
            while (size != -1) {
                ensureActive()
                if (output.size() + size > maxProfileBytes) throw IOException("Profile exceeds the size limit")
                output.write(block, 0, size)
                size = input.read(block)
            }
            output.toString(Charsets.UTF_8.name())
        } ?: throw IOException("Profile is unavailable")
        merge(ProfileReader.read(json), missingTrack)
    }

    suspend fun export(uri: Uri, unknownArtist: String, unknownAlbum: String) = withContext(Dispatchers.IO) {
        val json = ProfileReader.write(snapshot(unknownArtist, unknownAlbum))
        val bytes = json.toByteArray(Charsets.UTF_8)
        if (bytes.size > maxProfileBytes) throw IOException("Profile exceeds the import size limit")
        ProfileReader.read(json)
        ensureActive()
        val output = resolver.openOutputStream(uri, "wt") ?: throw IOException("Profile destination is unavailable")
        output.use { it.write(bytes) }
    }

    internal suspend fun merge(profile: PortableProfile, missingTrack: String) = database.withTransaction {
        val user = database.userLibrary()
        val trackInfo = database.tracks().snapshot().filter { it.portableMediaId != null }.associateBy { it.portableMediaId }
        val fallback = profile.playlists.flatMap { it.tracks }.associateBy { it.mediaId }
        user.mergeFavorites(profile.favorites.distinct().map { id ->
            val local = trackInfo[id]
            val portable = fallback[id]
            Favorite(id, local?.title ?: portable?.title ?: missingTrack, local?.artist ?: portable?.artist)
        })
        for (playlist in profile.playlists) {
            user.mergePlaylist(
                Playlist(playlist.id, playlist.name, searchKey(playlist.name)),
                playlist.tracks.map { Favorite(it.mediaId, it.title, it.artist) },
            )
        }
        val history = database.history()
        for (session in profile.history) {
            val dashedId = listOf(0..7, 8..11, 12..15, 16..19, 20..31)
                .joinToString("-") { session.id.substring(it) }
            val current = history.find(session.id) ?: history.find(dashedId)
            require(current == null || current.mediaId == session.track.mediaId) {
                "Conflicting listening session identity"
            }
            val end = session.endedAt?.let { (it * 1000).roundToLong() }
            val merged = if (current == null) {
                ListeningSession(
                    session.id, "", session.track.mediaId, session.track.title, session.track.artist,
                    (session.startedAt * 1000).roundToLong(), session.listenedMs,
                    session.albumArtist, session.album, end, session.completed,
                )
            } else {
                current.copy(
                    listenedMs = maxOf(current.listenedMs, session.listenedMs),
                    endedAtMs = current.endedAtMs ?: end,
                    completed = current.completed == true || session.completed,
                )
            }
            if (current != merged) history.save(merged)
        }
    }

    internal suspend fun snapshot(unknownArtist: String, unknownAlbum: String): PortableProfile = database.withTransaction {
        val user = database.userLibrary()
        val entries = user.portableEntries().groupBy { it.playlistId }
        val trackInfo = database.tracks().snapshot().filter { it.portableMediaId != null }.associateBy { it.portableMediaId }
        PortableProfile(
            favorites = user.portableFavorites(),
            playlists = user.portablePlaylists().map { playlist ->
                PortablePlaylist(playlist.id, playlist.name, entries[playlist.id].orEmpty().map {
                    PortableTrack(it.mediaId, it.title, it.artist?.takeIf(String::isNotBlank) ?: unknownArtist)
                })
            },
            history = database.history().portableSessions().map { session ->
                val local = trackInfo[session.mediaId]
                val artist = session.artist?.takeIf(String::isNotBlank) ?: unknownArtist
                PortableSession(
                    session.id.replace("-", ""),
                    PortableTrack(checkNotNull(session.mediaId), session.title, artist),
                    session.albumArtist ?: local?.albumArtist ?: artist, session.album ?: local?.album ?: unknownAlbum,
                    session.startedAtMs / 1000.0, session.endedAtMs?.div(1000.0),
                    session.listenedMs, session.completed == true,
                )
            },
        )
    }
}
