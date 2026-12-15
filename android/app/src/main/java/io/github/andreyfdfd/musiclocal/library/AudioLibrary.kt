package io.github.andreyfdfd.musiclocal.library

import android.Manifest
import android.content.ContentUris
import android.content.Context
import android.content.pm.PackageManager
import android.database.Cursor
import android.os.Build
import android.os.SystemClock
import android.provider.MediaStore
import android.provider.MediaStore.Audio.Media
import android.util.Log
import androidx.core.net.toUri
import io.github.andreyfdfd.musiclocal.storage.LocalTrack
import io.github.andreyfdfd.musiclocal.storage.TrackDao
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext

internal val audioPermission: String
    get() = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
        Manifest.permission.READ_MEDIA_AUDIO
    } else {
        Manifest.permission.READ_EXTERNAL_STORAGE
    }

internal fun Context.canReadAudio() =
    checkSelfPermission(audioPermission) == PackageManager.PERMISSION_GRANTED

internal sealed interface AudioMatch {
    data object Missing : AudioMatch
    data class Unique(val track: LocalTrack) : AudioMatch
    data class Ambiguous(val candidates: List<LocalTrack>) : AudioMatch
}

internal fun classifyAudioMatches(tracks: List<LocalTrack>): AudioMatch = when (tracks.size) {
    0 -> AudioMatch.Missing
    1 -> AudioMatch.Unique(tracks.single())
    else -> AudioMatch.Ambiguous(tracks)
}

class AudioLibrary(private val context: Context, private val dao: TrackDao) {
    val tracks = dao.observeAll()
    private val scanLock = Mutex()
    private val resolver = context.contentResolver

    suspend fun refresh() = scanLock.withLock {
        val start = SystemClock.elapsedRealtime()
        val previous = dao.snapshot().associateBy(LocalTrack::contentUri)
        val (indexed, volumes) = withContext(Dispatchers.IO) {
            checkPermission()
            val volumes = mountedVolumes()
            val indexed = readMediaStore().map { track ->
                ensureActive()
                val cached = previous[track.contentUri]?.takeIf {
                    track.sizeBytes != null &&
                        track.modifiedSeconds != null &&
                        it.sizeBytes == track.sizeBytes &&
                        it.modifiedSeconds == track.modifiedSeconds &&
                        it.generationModified == track.generationModified
                }?.portableMediaId
                val id = cached ?: when (val identity = resolver.identifyAudio(track.contentUri.toUri())) {
                    is AudioIdentity.Identified -> identity.mediaId
                    AudioIdentity.AccessDenied -> {
                        checkPermission()
                        null
                    }
                    AudioIdentity.Unreadable -> null
                }
                track.copy(portableMediaId = id)
            }
            check(mountedVolumes() == volumes) { "MediaStore volumes changed during scan" }
            indexed to volumes
        }
        checkPermission()
        val changes = dao.reconcile(indexed, volumes)
        Log.i("MusicLocal", "Index: ${indexed.size} scanned, $changes, ${SystemClock.elapsedRealtime() - start} ms")
    }

    /** Multiple readable candidates remain unresolved for a future importer. */
    internal suspend fun matchPortableId(mediaId: String): AudioMatch = withContext(Dispatchers.IO) {
        if (!context.canReadAudio()) return@withContext AudioMatch.Missing
        val readable = dao.candidates(mediaId).filter {
            resolver.canOpenAudio(it.contentUri.toUri())
        }
        classifyAudioMatches(readable)
    }

    private fun checkPermission() {
        if (!context.canReadAudio()) throw SecurityException("Audio permission was revoked")
    }

    private fun mountedVolumes(): Set<String> =
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) MediaStore.getExternalVolumeNames(context)
        else emptySet()

    private fun readMediaStore(): List<LocalTrack> {
        val projection = mutableListOf(
            Media._ID, Media.TITLE, Media.ARTIST, Media.DISPLAY_NAME, Media.SIZE, Media.DATE_MODIFIED,
        )
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) projection += Media.VOLUME_NAME
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) projection += Media.GENERATION_MODIFIED

        val cursor = checkNotNull(
            resolver.query(Media.EXTERNAL_CONTENT_URI, projection.toTypedArray(), null, null, null)
        ) { "MediaStore returned no cursor" }

        return cursor.use {
            val idColumn = it.getColumnIndexOrThrow(Media._ID)
            val titleColumn = it.getColumnIndexOrThrow(Media.TITLE)
            val artistColumn = it.getColumnIndexOrThrow(Media.ARTIST)
            val nameColumn = it.getColumnIndexOrThrow(Media.DISPLAY_NAME)
            val sizeColumn = it.getColumnIndexOrThrow(Media.SIZE)
            val modifiedColumn = it.getColumnIndexOrThrow(Media.DATE_MODIFIED)
            val volumeColumn = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                it.getColumnIndexOrThrow(Media.VOLUME_NAME)
            } else {
                -1
            }
            val generationColumn = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                it.getColumnIndexOrThrow(Media.GENERATION_MODIFIED)
            } else {
                -1
            }

            buildList {
                while (it.moveToNext()) {
                    val volume = if (volumeColumn >= 0) it.getString(volumeColumn) else null
                    val collection = volume?.let(Media::getContentUri) ?: Media.EXTERNAL_CONTENT_URI
                    val uri = ContentUris.withAppendedId(collection, it.getLong(idColumn))
                    val title = it.getString(titleColumn)?.takeIf(String::isNotBlank)
                        ?: it.getString(nameColumn)?.takeIf(String::isNotBlank)
                        ?: uri.lastPathSegment.orEmpty()
                    val artist = it.getString(artistColumn)
                        ?.takeIf { value -> value.isNotBlank() && value != "<unknown>" }
                    add(
                        LocalTrack(
                            contentUri = uri.toString(),
                            title = title,
                            artist = artist,
                            volumeName = volume,
                            sizeBytes = it.nonNegativeLong(sizeColumn),
                            modifiedSeconds = it.nonNegativeLong(modifiedColumn),
                            generationModified = it.nonNegativeLong(generationColumn),
                        )
                    )
                }
            }
        }
    }

    private fun Cursor.nonNegativeLong(column: Int): Long? =
        if (column >= 0 && !isNull(column)) getLong(column).takeIf { it >= 0 } else null
}
