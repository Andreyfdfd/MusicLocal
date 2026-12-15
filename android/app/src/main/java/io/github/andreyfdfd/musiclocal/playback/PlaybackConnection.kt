package io.github.andreyfdfd.musiclocal.playback

import android.content.ComponentName
import android.content.Context
import android.os.Handler
import android.os.Looper
import android.util.Log
import androidx.media3.common.MediaItem
import androidx.media3.common.MediaMetadata
import androidx.media3.common.Player
import androidx.media3.session.MediaController
import androidx.media3.session.SessionToken
import com.google.common.util.concurrent.ListenableFuture
import io.github.andreyfdfd.musiclocal.storage.LocalTrack
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import java.util.concurrent.ExecutionException

data class PlaybackState(
    val connected: Boolean = false,
    val connectionFailed: Boolean = false,
    val currentUri: String? = null,
    val title: String? = null,
    val wantsPlay: Boolean = false,
    val hasPrevious: Boolean = false,
    val hasNext: Boolean = false,
    val playbackFailed: Boolean = false,
)

internal class PlaybackConnection(private val context: Context) {
    private val mutableState = MutableStateFlow(PlaybackState())
    val state = mutableState.asStateFlow()

    private var pending: ListenableFuture<MediaController>? = null
    private var controller: MediaController? = null

    private val listener = object : Player.Listener {
        override fun onEvents(player: Player, events: Player.Events) {
            publish(player)
        }
    }

    fun connect() {
        if (pending != null) return

        val token = SessionToken(context, ComponentName(context, PlaybackService::class.java))
        val future = MediaController.Builder(context, token)
            .setListener(object : MediaController.Listener {
                override fun onDisconnected(controller: MediaController) {
                    if (controller != this@PlaybackConnection.controller) return
                    release()
                    mutableState.value = PlaybackState(connectionFailed = true)
                }
            })
            .buildAsync()
        pending = future
        future.addListener({
            if (pending === future) {
                try {
                    val player = future.get()
                    controller = player
                    player.addListener(listener)
                    publish(player)
                } catch (error: ExecutionException) {
                    Log.w("MusicLocal", "MediaSession connection failed", error)
                    release()
                    mutableState.value = PlaybackState(connectionFailed = true)
                }
            }
        }, { Handler(Looper.getMainLooper()).post(it) })
    }

    fun play(tracks: List<LocalTrack>, index: Int) {
        val player = controller ?: return
        val queue = tracks.map { track ->
            MediaItem.Builder()
                .setMediaId(track.contentUri)
                .setUri(track.contentUri)
                .setMediaMetadata(
                    MediaMetadata.Builder()
                        .setTitle(track.title)
                        .setArtist(track.artist)
                        .build()
                )
                .build()
        }
        player.setMediaItems(queue, index, 0)
        player.prepare()
        player.play()
    }

    fun toggle() {
        val player = controller ?: return
        when {
            player.playbackState == Player.STATE_ENDED -> {
                player.seekToDefaultPosition()
                player.play()
            }
            player.playbackState == Player.STATE_IDLE -> {
                player.prepare()
                player.play()
            }
            player.playWhenReady -> player.pause()
            else -> player.play()
        }
    }

    fun previous() = controller?.seekToPreviousMediaItem()
    fun next() = controller?.seekToNextMediaItem()

    fun release() {
        controller?.removeListener(listener)
        controller = null
        pending?.let(MediaController::releaseFuture)
        pending = null
    }

    private fun publish(player: Player) {
        mutableState.value = PlaybackState(
            connected = true,
            currentUri = player.currentMediaItem?.mediaId,
            title = player.mediaMetadata.title?.toString(),
            wantsPlay = player.playWhenReady &&
                player.playbackState != Player.STATE_ENDED &&
                player.playbackState != Player.STATE_IDLE,
            hasPrevious = player.hasPreviousMediaItem(),
            hasNext = player.hasNextMediaItem(),
            playbackFailed = player.playerError != null,
        )
    }
}
