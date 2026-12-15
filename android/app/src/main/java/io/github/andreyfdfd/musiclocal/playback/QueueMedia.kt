package io.github.andreyfdfd.musiclocal.playback

import android.os.Bundle
import androidx.media3.common.MediaItem
import androidx.media3.common.MediaMetadata
import androidx.media3.common.Player
import io.github.andreyfdfd.musiclocal.storage.LocalTrack

private const val PORTABLE_MEDIA_ID = "portableMediaId"

internal fun LocalTrack.toQueueTrack() = QueueTrack(contentUri, title, artist, portableMediaId)

internal fun QueueTrack.mediaItem(): MediaItem = MediaItem.Builder()
    .setMediaId(contentUri)
    .setUri(contentUri)
    .setMediaMetadata(
        MediaMetadata.Builder()
            .setTitle(title)
            .setArtist(artist)
            .setExtras(Bundle().apply { putString(PORTABLE_MEDIA_ID, portableMediaId) })
            .build()
    )
    .build()

internal val MediaItem.portableMediaId: String?
    get() = mediaMetadata.extras?.getString(PORTABLE_MEDIA_ID)

internal fun MediaItem.queueTrack(): QueueTrack = QueueTrack(
    contentUri = mediaId,
    title = mediaMetadata.title?.toString().orEmpty(),
    artist = mediaMetadata.artist?.toString(),
    portableMediaId = portableMediaId,
)

internal fun Int.asRepeatMode() = when (this) {
    Player.REPEAT_MODE_ONE -> RepeatMode.One
    Player.REPEAT_MODE_ALL -> RepeatMode.All
    else -> RepeatMode.Off
}

internal fun RepeatMode.asPlayerMode() = when (this) {
    RepeatMode.Off -> Player.REPEAT_MODE_OFF
    RepeatMode.One -> Player.REPEAT_MODE_ONE
    RepeatMode.All -> Player.REPEAT_MODE_ALL
}
