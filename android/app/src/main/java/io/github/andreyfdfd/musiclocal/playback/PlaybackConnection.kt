package io.github.andreyfdfd.musiclocal.playback

import android.content.ComponentName
import android.content.Context
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.util.Log
import androidx.media3.common.C
import androidx.media3.common.MediaItem
import androidx.media3.common.Player
import androidx.media3.session.MediaController
import androidx.media3.session.SessionToken
import com.google.common.util.concurrent.ListenableFuture
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import java.util.concurrent.ExecutionException

enum class PlaybackStatus { Idle, Buffering, Ready, Ended }

data class PlaybackState(
    val connectionFailed: Boolean = false,
    val currentUri: String? = null,
    val portableMediaId: String? = null,
    val title: String? = null,
    val artist: String? = null,
    val album: String? = null,
    val positionMs: Long = 0,
    val durationMs: Long? = null,
    val status: PlaybackStatus = PlaybackStatus.Idle,
    val isPlaying: Boolean = false,
    val wantsPlay: Boolean = false,
    val shuffleEnabled: Boolean = false,
    val repeatMode: RepeatMode = RepeatMode.Off,
    val playbackErrorCode: Int? = null,
    val canSelectTrack: Boolean = false,
    val canToggle: Boolean = false,
    val canSeek: Boolean = false,
    val canShuffle: Boolean = false,
    val canRepeat: Boolean = false,
    val hasPrevious: Boolean = false,
    val hasNext: Boolean = false,
    val mixCategory: String? = null,
    val queueSize: Int = 0,
    val queueIndex: Int = -1,
    val queueRevision: Int = 0,
    val canSeekQueue: Boolean = false,
)

internal class PlaybackConnection(private val context: Context, private val scope: CoroutineScope) {
    private val mutableState = MutableStateFlow(PlaybackState())
    val state = mutableState.asStateFlow()

    private var pending: ListenableFuture<MediaController>? = null
    private var controller: MediaController? = null
    private var visible = false
    private var positionJob: Job? = null
    private var queueRevision = 0

    private val listener = object : Player.Listener {
        override fun onEvents(player: Player, events: Player.Events) {
            if (events.contains(Player.EVENT_TIMELINE_CHANGED)) queueRevision++
            publish(player)
            updatePositionObserver()
        }
    }

    fun connect() {
        requestRestore()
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
                    updatePositionObserver()
                } catch (error: ExecutionException) {
                    Log.w("MusicLocal", "MediaSession connection failed", error)
                    release()
                    mutableState.value = PlaybackState(connectionFailed = true)
                }
            }
        }, { Handler(Looper.getMainLooper()).post(it) })
    }

    fun play(queue: List<MediaItem>, index: Int, shuffle: Boolean? = null) {
        val player = controller?.takeIf { mutableState.value.canSelectTrack } ?: return
        player.setMediaItems(queue, index, 0)
        if (shuffle != null && player.isCommandAvailable(Player.COMMAND_SET_SHUFFLE_MODE)) {
            player.shuffleModeEnabled = shuffle
        }
        player.prepare()
        player.play()
    }

    fun playMix(category: String) {
        val player = controller ?: return
        if (player.currentMediaItem?.mixCategory == category) {
            toggle()
        } else if (player.isSessionCommandAvailable(playMixCommand)) {
            player.sendCustomCommand(playMixCommand, Bundle().apply { putString(MIX_CATEGORY_ARG, category) })
        }
    }

    fun toggle() {
        val player = controller?.takeIf { mutableState.value.canToggle } ?: return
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

    fun previous() {
        val player = controller?.takeIf { mutableState.value.hasPrevious } ?: return
        player.seekToPreviousMediaItem()
        if (player.playbackState == Player.STATE_IDLE && player.isCommandAvailable(Player.COMMAND_PREPARE)) player.prepare()
    }

    fun next() {
        val player = controller?.takeIf { mutableState.value.hasNext } ?: return
        player.seekToNextMediaItem()
        if (player.playbackState == Player.STATE_IDLE && player.isCommandAvailable(Player.COMMAND_PREPARE)) player.prepare()
    }

    fun seek(positionMs: Long) {
        val player = controller?.takeIf { mutableState.value.canSeek } ?: return
        player.seekTo(positionMs.coerceAtLeast(0))
    }

    fun queueTitle(index: Int): String? {
        val player = controller ?: return null
        if (!player.isCommandAvailable(Player.COMMAND_GET_TIMELINE) || index !in 0 until player.mediaItemCount) return null
        return player.getMediaItemAt(index).mediaMetadata.title?.toString()
    }

    fun playQueueIndex(index: Int) {
        val player = controller ?: return
        if (!state.value.canSeekQueue || index !in 0 until player.mediaItemCount) return
        player.seekToDefaultPosition(index)
        if (player.playbackState == Player.STATE_IDLE && player.isCommandAvailable(Player.COMMAND_PREPARE)) player.prepare()
        if (player.isCommandAvailable(Player.COMMAND_PLAY_PAUSE)) player.play()
    }

    fun toggleShuffle() {
        val player = controller?.takeIf { mutableState.value.canShuffle } ?: return
        player.shuffleModeEnabled = !player.shuffleModeEnabled
    }

    fun cycleRepeat() {
        val player = controller?.takeIf { mutableState.value.canRepeat } ?: return
        player.repeatMode = when (player.repeatMode) {
            Player.REPEAT_MODE_OFF -> Player.REPEAT_MODE_ALL
            Player.REPEAT_MODE_ALL -> Player.REPEAT_MODE_ONE
            else -> Player.REPEAT_MODE_OFF
        }
    }

    fun requestRestore() {
        val player = controller ?: return
        if (player.currentMediaItem == null && player.isSessionCommandAvailable(restoreQueueCommand)) {
            player.sendCustomCommand(restoreQueueCommand, Bundle.EMPTY)
        }
    }

    fun setVisible(visible: Boolean) {
        this.visible = visible
        controller?.let(::publish)
        updatePositionObserver()
    }

    fun release() {
        controller?.removeListener(listener)
        controller = null
        pending?.let(MediaController::releaseFuture)
        pending = null
        positionJob?.cancel()
        positionJob = null
    }

    private fun publish(player: Player) {
        val item = player.currentMediaItem
        val hasItem = item != null
        val mixCategory = item?.mixCategory
        mutableState.value = PlaybackState(
            currentUri = item?.mediaId,
            portableMediaId = item?.portableMediaId,
            title = player.mediaMetadata.title?.toString(),
            artist = player.mediaMetadata.artist?.toString(),
            album = player.mediaMetadata.albumTitle?.toString(),
            positionMs = player.currentPosition.coerceAtLeast(0),
            durationMs = player.duration.takeUnless { it == C.TIME_UNSET },
            status = when (player.playbackState) {
                Player.STATE_BUFFERING -> PlaybackStatus.Buffering
                Player.STATE_READY -> PlaybackStatus.Ready
                Player.STATE_ENDED -> PlaybackStatus.Ended
                else -> PlaybackStatus.Idle
            },
            isPlaying = player.isPlaying,
            wantsPlay = player.playWhenReady &&
                player.playbackState != Player.STATE_ENDED &&
                player.playbackState != Player.STATE_IDLE,
            shuffleEnabled = player.shuffleModeEnabled,
            repeatMode = player.repeatMode.asRepeatMode(),
            playbackErrorCode = player.playerError?.errorCode,
            canSelectTrack = player.isCommandAvailable(Player.COMMAND_CHANGE_MEDIA_ITEMS) &&
                player.isCommandAvailable(Player.COMMAND_PREPARE) &&
                player.isCommandAvailable(Player.COMMAND_PLAY_PAUSE),
            canToggle = hasItem && player.isCommandAvailable(Player.COMMAND_PLAY_PAUSE),
            canSeek = hasItem && player.isCurrentMediaItemSeekable &&
                player.isCommandAvailable(Player.COMMAND_SEEK_IN_CURRENT_MEDIA_ITEM),
            canShuffle = hasItem && mixCategory == null && player.isCommandAvailable(Player.COMMAND_SET_SHUFFLE_MODE),
            canRepeat = hasItem && mixCategory == null && player.isCommandAvailable(Player.COMMAND_SET_REPEAT_MODE),
            hasPrevious = player.hasPreviousMediaItem() &&
                player.isCommandAvailable(Player.COMMAND_SEEK_TO_PREVIOUS_MEDIA_ITEM),
            hasNext = player.hasNextMediaItem() && player.isCommandAvailable(Player.COMMAND_SEEK_TO_NEXT_MEDIA_ITEM),
            mixCategory = mixCategory,
            queueSize = if (player.isCommandAvailable(Player.COMMAND_GET_TIMELINE)) player.mediaItemCount else 0,
            queueIndex = player.currentMediaItemIndex,
            queueRevision = queueRevision,
            canSeekQueue = player.isCommandAvailable(Player.COMMAND_SEEK_TO_MEDIA_ITEM),
        )
    }

    private fun updatePositionObserver() {
        val player = controller
        if (!visible || player?.isPlaying != true) {
            positionJob?.cancel()
            positionJob = null
        } else if (positionJob == null) {
            positionJob = scope.launch {
                while (isActive) {
                    delay(500)
                    publish(player)
                }
            }
        }
    }
}
