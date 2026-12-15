package io.github.andreyfdfd.musiclocal.playback

import android.app.PendingIntent
import android.content.Intent
import android.os.Bundle
import android.os.SystemClock
import android.util.Log
import androidx.annotation.OptIn
import androidx.core.net.toUri
import androidx.media3.common.AudioAttributes
import androidx.media3.common.C
import androidx.media3.common.Player
import androidx.media3.common.Timeline
import androidx.media3.common.util.UnstableApi
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.exoplayer.source.ShuffleOrder
import androidx.media3.session.MediaSession
import androidx.media3.session.MediaSessionService
import androidx.media3.session.SessionCommand
import androidx.media3.session.SessionResult
import com.google.common.util.concurrent.Futures
import com.google.common.util.concurrent.ListenableFuture
import io.github.andreyfdfd.musiclocal.MainActivity
import io.github.andreyfdfd.musiclocal.MusicLocalApp
import io.github.andreyfdfd.musiclocal.library.AudioIdentity
import io.github.andreyfdfd.musiclocal.library.canOpenAudio
import io.github.andreyfdfd.musiclocal.library.canReadAudio
import io.github.andreyfdfd.musiclocal.library.identifyAudio
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

internal val restoreQueueCommand = SessionCommand("io.github.andreyfdfd.musiclocal.RESTORE_QUEUE", Bundle.EMPTY)

@OptIn(UnstableApi::class)
class PlaybackService : MediaSessionService() {
    private lateinit var session: MediaSession
    private lateinit var player: ExoPlayer
    private val store by lazy { (application as MusicLocalApp).playbackStore }
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)
    private var restoreJob: Job? = null
    private var positionJob: Job? = null
    private var tracks = emptyList<QueueTrack>()
    private var shuffleOrder = emptyList<Int>()
    private var lastSnapshot: SavedQueue? = null
    private var hasHadQueue = false

    private val listener = object : Player.Listener {
        override fun onTimelineChanged(timeline: Timeline, reason: Int) {
            if (reason == Player.TIMELINE_CHANGE_REASON_PLAYLIST_CHANGED) readPlaylist()
        }

        override fun onEvents(player: Player, events: Player.Events) {
            if (events.containsAny(
                    Player.EVENT_TIMELINE_CHANGED,
                    Player.EVENT_MEDIA_ITEM_TRANSITION,
                    Player.EVENT_POSITION_DISCONTINUITY,
                    Player.EVENT_PLAY_WHEN_READY_CHANGED,
                    Player.EVENT_SHUFFLE_MODE_ENABLED_CHANGED,
                    Player.EVENT_REPEAT_MODE_CHANGED,
                    Player.EVENT_PLAYBACK_STATE_CHANGED,
                )
            ) {
                checkpoint()
            }
            if (events.contains(Player.EVENT_IS_PLAYING_CHANGED)) updatePositionCheckpoint()
        }
    }

    override fun onCreate() {
        super.onCreate()
        player = ExoPlayer.Builder(this)
            .setAudioAttributes(
                AudioAttributes.Builder()
                    .setUsage(C.USAGE_MEDIA)
                    .setContentType(C.AUDIO_CONTENT_TYPE_MUSIC)
                    .build(),
                true,
            )
            .setHandleAudioBecomingNoisy(true)
            .build()

        val openPlayer = PendingIntent.getActivity(
            this, 0,
            Intent(this, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP),
            PendingIntent.FLAG_IMMUTABLE,
        )
        session = MediaSession.Builder(this, player)
            .setSessionActivity(openPlayer)
            .setCallback(SessionCallback())
            .build()
        player.addListener(listener)
        restoreIfEmpty()
    }

    override fun onGetSession(controllerInfo: MediaSession.ControllerInfo): MediaSession = session

    override fun onDestroy() {
        readPlaylist()
        checkpoint()
        scope.cancel()
        player.removeListener(listener)
        session.release()
        player.release()
        super.onDestroy()
    }

    private fun restoreIfEmpty() {
        if (hasHadQueue || player.mediaItemCount != 0 || !canReadAudio() || restoreJob?.isActive == true) return
        restoreJob = scope.launch {
            val saved = store.load() ?: return@launch
            val started = SystemClock.elapsedRealtime()
            val readable = withContext(Dispatchers.IO) {
                saved.withReadableTracks { track ->
                    ensureActive()
                    val uri = track.contentUri.toUri()
                    val portableId = track.portableMediaId
                    if (portableId == null) contentResolver.canOpenAudio(uri)
                    else contentResolver.identifyAudio(uri) == AudioIdentity.Identified(portableId)
                }
            } ?: return@launch
            val index = readable.currentIndex ?: return@launch
            if (hasHadQueue || player.mediaItemCount != 0 || !canReadAudio()) return@launch

            player.playWhenReady = false
            player.setMediaItems(readable.tracks.map(QueueTrack::mediaItem), index, readable.positionMs)
            player.setShuffleOrder(
                ShuffleOrder.DefaultShuffleOrder(readable.shuffleOrder.toIntArray(), System.nanoTime())
            )
            player.shuffleModeEnabled = readable.shuffleEnabled
            player.repeatMode = readable.repeatMode.asPlayerMode()
            readPlaylist()
            // Merely opening the app with a disk detached must not replace the saved queue.
            lastSnapshot = snapshot()
            player.prepare()
            Log.i("MusicLocal", "Restored ${readable.tracks.size} tracks paused in ${SystemClock.elapsedRealtime() - started} ms")
        }
    }

    private fun readPlaylist() {
        tracks = List(player.mediaItemCount) { player.getMediaItemAt(it).queueTrack() }
        val timeline = player.currentTimeline
        shuffleOrder = buildList(tracks.size) {
            var index = timeline.getFirstWindowIndex(true)
            while (index != C.INDEX_UNSET) {
                add(index)
                index = timeline.getNextWindowIndex(index, Player.REPEAT_MODE_OFF, true)
            }
        }
        if (tracks.isNotEmpty()) hasHadQueue = true
    }

    private fun snapshot() = SavedQueue(
        tracks = tracks,
        currentIndex = player.currentMediaItemIndex.takeIf { it in tracks.indices },
        positionMs = if (tracks.isEmpty()) 0 else player.currentPosition.coerceAtLeast(0),
        shuffleEnabled = player.shuffleModeEnabled,
        shuffleOrder = shuffleOrder,
        repeatMode = player.repeatMode.asRepeatMode(),
    )

    private fun checkpoint() {
        if (!hasHadQueue) return
        val snapshot = snapshot()
        if (snapshot == lastSnapshot) return
        lastSnapshot = snapshot
        store.save(snapshot)
    }

    private fun updatePositionCheckpoint() {
        if (!player.isPlaying) {
            positionJob?.cancel()
            positionJob = null
        } else if (positionJob == null) {
            positionJob = scope.launch {
                while (isActive) {
                    delay(3_000)
                    checkpoint()
                }
            }
        }
    }

    private inner class SessionCallback : MediaSession.Callback {
        override fun onConnectAsync(
            session: MediaSession,
            controller: MediaSession.ControllerInfo,
        ): ListenableFuture<MediaSession.ConnectionResult> {
            if (controller.packageName != packageName) return super.onConnectAsync(session, controller)
            val commands = MediaSession.ConnectionResult.DEFAULT_SESSION_COMMANDS.buildUpon()
                .add(restoreQueueCommand)
                .build()
            return Futures.immediateFuture(
                MediaSession.ConnectionResult.AcceptedResultBuilder(session, controller)
                    .setAvailableSessionCommands(commands)
                    .build()
            )
        }

        override fun onCustomCommand(
            session: MediaSession,
            controller: MediaSession.ControllerInfo,
            customCommand: SessionCommand,
            args: Bundle,
        ): ListenableFuture<SessionResult> {
            if (controller.packageName == packageName && customCommand == restoreQueueCommand) {
                restoreIfEmpty()
                return Futures.immediateFuture(SessionResult(SessionResult.RESULT_SUCCESS))
            }
            return super.onCustomCommand(session, controller, customCommand, args)
        }
    }
}
