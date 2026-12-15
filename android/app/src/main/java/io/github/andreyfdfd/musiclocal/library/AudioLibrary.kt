package io.github.andreyfdfd.musiclocal.library

import android.Manifest
import android.content.ContentResolver
import android.content.ContentUris
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import android.provider.MediaStore.Audio.Media
import io.github.andreyfdfd.musiclocal.storage.LocalTrack
import io.github.andreyfdfd.musiclocal.storage.TrackDao
import kotlinx.coroutines.Dispatchers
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

class AudioLibrary(private val resolver: ContentResolver, private val dao: TrackDao) {
    val tracks = dao.observeAll()
    private val scanLock = Mutex()

    suspend fun refresh() = scanLock.withLock {
        val tracks = withContext(Dispatchers.IO) { readMediaStore() }
        dao.replaceAll(tracks)
    }

    private fun readMediaStore(): List<LocalTrack> {
        val projection = mutableListOf(Media._ID, Media.TITLE, Media.ARTIST, Media.DISPLAY_NAME)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) projection += Media.VOLUME_NAME

        val cursor = checkNotNull(
            resolver.query(Media.EXTERNAL_CONTENT_URI, projection.toTypedArray(), null, null, null)
        ) { "MediaStore returned no cursor" }

        return cursor.use {
            val idColumn = it.getColumnIndexOrThrow(Media._ID)
            val titleColumn = it.getColumnIndexOrThrow(Media.TITLE)
            val artistColumn = it.getColumnIndexOrThrow(Media.ARTIST)
            val nameColumn = it.getColumnIndexOrThrow(Media.DISPLAY_NAME)
            val volumeColumn = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                it.getColumnIndexOrThrow(Media.VOLUME_NAME)
            } else {
                -1
            }

            buildList {
                while (it.moveToNext()) {
                    val collection = it.getStringOrNull(volumeColumn)?.let(Media::getContentUri)
                        ?: Media.EXTERNAL_CONTENT_URI
                    val uri = ContentUris.withAppendedId(collection, it.getLong(idColumn))
                    val title = it.getString(titleColumn)?.takeIf(String::isNotBlank)
                        ?: it.getString(nameColumn)?.takeIf(String::isNotBlank)
                        ?: uri.lastPathSegment.orEmpty()
                    val artist = it.getString(artistColumn)
                        ?.takeIf { value -> value.isNotBlank() && value != "<unknown>" }
                    add(LocalTrack(uri.toString(), title, artist))
                }
            }
        }
    }

    private fun android.database.Cursor.getStringOrNull(column: Int): String? =
        if (column >= 0) getString(column) else null
}
