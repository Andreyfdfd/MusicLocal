package io.github.andreyfdfd.musiclocal.playback

import android.os.Bundle
import androidx.media3.common.MediaItem
import androidx.media3.common.MediaMetadata
import androidx.media3.common.Player

private const val PORTABLE_MEDIA_ID = "portableMediaId"
private const val MIX_CATEGORY = "mixCategory"

internal fun QueueTrack.mediaItem(mixCategory: String? = null): MediaItem = MediaItem.Builder()
    .setMediaId(contentUri)
    .setUri(contentUri)
    .setMediaMetadata(
        MediaMetadata.Builder()
            .setTitle(title)
            .setArtist(artist)
            .setAlbumTitle(album)
            .setExtras(Bundle().apply {
                putString(PORTABLE_MEDIA_ID, portableMediaId)
                putString(MIX_CATEGORY, mixCategory)
            })
            .build()
    )
    .build()

internal val MediaItem.portableMediaId: String?
    get() = mediaMetadata.extras?.getString(PORTABLE_MEDIA_ID)

internal val MediaItem.mixCategory: String?
    get() = mediaMetadata.extras?.getString(MIX_CATEGORY)

internal fun MediaItem.queueTrack(): QueueTrack = QueueTrack(
    contentUri = mediaId,
    title = mediaMetadata.title?.toString().orEmpty(),
    artist = mediaMetadata.artist?.toString(),
    portableMediaId = portableMediaId,
    album = mediaMetadata.albumTitle?.toString(),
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
