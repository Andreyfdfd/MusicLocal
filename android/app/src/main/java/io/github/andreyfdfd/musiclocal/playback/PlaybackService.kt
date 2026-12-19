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
import androidx.media3.common.PlaybackException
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
import io.github.andreyfdfd.musiclocal.LunarToggle
import io.github.andreyfdfd.musiclocal.MusicLocalApp
import io.github.andreyfdfd.musiclocal.library.AudioIdentity
import io.github.andreyfdfd.musiclocal.library.canOpenAudio
import io.github.andreyfdfd.musiclocal.library.canReadAudio
import io.github.andreyfdfd.musiclocal.library.identifyAudio
import io.github.andreyfdfd.musiclocal.mix.mixKey
import io.github.andreyfdfd.musiclocal.storage.ListeningSession
import java.util.UUID
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.flow.filterNotNull
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import kotlinx.coroutines.yield

internal val restoreQueueCommand = SessionCommand("io.github.andreyfdfd.musiclocal.RESTORE_QUEUE", Bundle.EMPTY)
internal val playMixCommand = SessionCommand("io.github.andreyfdfd.musiclocal.PLAY_MIX", Bundle.EMPTY)
internal const val MIX_CATEGORY_ARG = "category"

@OptIn(UnstableApi::class)
class PlaybackService : MediaSessionService() {
    private lateinit var session: MediaSession
    private lateinit var player: ExoPlayer
    private val app get() = application as MusicLocalApp
    private val store by lazy { app.playbackStore }
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)
    private var restoreJob: Job? = null
    private var positionJob: Job? = null
    private var tracks = emptyList<QueueTrack>()
    private var shuffleOrder = emptyList<Int>()
    private var lastSnapshot: SavedQueue? = null
    private var hasHadQueue = false
    private var changingQueue = false
    private var mix: SavedMix? = null
    private var mixStartJob: Job? = null
    private var cycleJob: Job? = null
    private val listening = ListeningTracker()
    private val failedUris = mutableSetOf<String>()

    private val listener = object : Player.Listener {
        override fun onTimelineChanged(timeline: Timeline, reason: Int) {
            if (reason != Player.TIMELINE_CHANGE_REASON_PLAYLIST_CHANGED) return
            readPlaylist()
            if (!changingQueue && player.currentMediaItem?.mixCategory == null) {
                if (player.mediaItemCount > 0) restoreJob?.cancel()
                leaveMix()
            }
        }

        override fun onEvents(player: Player, events: Player.Events) {
            if (changingQueue) return
            if (events.containsAny(Player.EVENT_IS_PLAYING_CHANGED, Player.EVENT_MEDIA_ITEM_TRANSITION)) {
                if (events.contains(Player.EVENT_MEDIA_ITEM_TRANSITION) || !player.isPlaying) {
                    saveListeningCheckpoint(finished = true)
                }
                beginListening()
            }
            if (events.contains(Player.EVENT_IS_PLAYING_CHANGED)) updatePositionCheckpoint()
            val active = mix
            val boundary = active?.nextCycleStart
            if (active != null && boundary != null && player.currentMediaItemIndex >= boundary) {
                mix = active.copy(nextCycleStart = null)
                this@PlaybackService.player.removeMediaItems(0, boundary)
                return
            }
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
            if (events.containsAny(
                    Player.EVENT_MEDIA_ITEM_TRANSITION,
                    Player.EVENT_PLAY_WHEN_READY_CHANGED,
                    Player.EVENT_PLAYBACK_STATE_CHANGED,
                    Player.EVENT_TIMELINE_CHANGED,
                )
            ) {
                extendMix()
            }
        }

        override fun onPlayerError(error: PlaybackException) {
            val failed = player.currentMediaItem ?: return
            if (mix == null) return
            if (!failedUris.add(failed.mediaId)) {
                player.pause()
                return
            }
            scope.launch {
                yield()
                if (player.currentMediaItem != failed || player.playerError != error) return@launch
                if (player.hasNextMediaItem()) {
                    player.seekToNextMediaItem()
                    player.prepare()
                } else {
                    extendMix()
                }
            }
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
        scope.launch {
            app.library.exclusions.collect { excluded ->
                if (excluded.isNotEmpty()) {
                    for (index in player.mediaItemCount - 1 downTo 0) {
                        if (player.getMediaItemAt(index).mediaId !in excluded) continue
                        val active = mix
                        val boundary = active?.nextCycleStart
                        if (active != null && boundary != null && index < boundary) {
                            mix = active.copy(nextCycleStart = (boundary - 1).takeIf { it > 0 })
                        }
                        player.removeMediaItem(index)
                    }
                }
            }
        }
        restoreIfEmpty()
    }

    override fun onGetSession(controllerInfo: MediaSession.ControllerInfo): MediaSession = session

    override fun onDestroy() {
        saveListeningCheckpoint(finished = true)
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
            val settings = app.preferences.options.filterNotNull().first()
            if (!settings[LunarToggle.Queue]) return@launch
            val saved = store.load() ?: return@launch
            val excluded = try {
                app.library.queueExclusions(settings.scanRules)
            } catch (error: CancellationException) {
                throw error
            } catch (error: RuntimeException) {
                Log.w("MusicLocal", "Could not check restored queue against library rules", error)
                return@launch
            }
            val started = SystemClock.elapsedRealtime()
            val restored = withContext(Dispatchers.IO) {
                val checkedUris = mutableMapOf<QueueTrack, Boolean>()
                saved.withReadableTracks { track ->
                    ensureActive()
                    track.contentUri !in excluded && checkedUris.getOrPut(track) {
                        val uri = track.contentUri.toUri()
                        val portableId = track.portableMediaId
                        if (portableId == null) contentResolver.canOpenAudio(uri)
                        else contentResolver.identifyAudio(uri) == AudioIdentity.Identified(portableId)
                    }
                }?.let { readable ->
                    readable to readable.tracks.map { it.mediaItem(readable.mix?.category) }
                }
            } ?: return@launch
            val (readable, items) = restored
            val index = readable.currentIndex ?: return@launch
            if (hasHadQueue || player.mediaItemCount != 0 || !canReadAudio()) return@launch

            changingQueue = true
            try {
                mix = readable.mix
                player.playWhenReady = settings[LunarToggle.Autoplay]
                player.setMediaItems(items, index, if (settings[LunarToggle.Position]) readable.positionMs else 0L)
                player.setShuffleOrder(
                    ShuffleOrder.DefaultShuffleOrder(readable.shuffleOrder.toIntArray(), System.nanoTime())
                )
                player.shuffleModeEnabled = readable.shuffleEnabled
                player.repeatMode = readable.repeatMode.asPlayerMode()
                readPlaylist()
                // Merely opening the app with a disk detached must not replace the saved queue.
                lastSnapshot = snapshot()
                player.prepare()
            } finally {
                changingQueue = false
            }
            Log.i("MusicLocal", "Restored ${readable.tracks.size} tracks paused in ${SystemClock.elapsedRealtime() - started} ms")
        }
    }

    private fun startMix(category: String) {
        mixStartJob?.cancel()
        restoreJob?.cancel()
        mixStartJob = scope.launch {
            val items = buildCycle(category)
            if (items.isEmpty() || !canReadAudio()) return@launch
            restoreJob?.cancel()
            cycleJob?.cancel()
            failedUris.clear()
            val previous = mix
            changingQueue = true
            try {
                mix = SavedMix(
                    category,
                    previous?.regularShuffle ?: player.shuffleModeEnabled,
                    previous?.regularRepeat ?: player.repeatMode.asRepeatMode(),
                )
                player.shuffleModeEnabled = false
                player.repeatMode = Player.REPEAT_MODE_OFF
                player.setMediaItems(items, 0, 0)
                player.prepare()
                player.play()
            } finally {
                changingQueue = false
            }
            checkpoint()
            updatePositionCheckpoint()
            extendMix()
        }
    }

    private fun leaveMix() {
        mixStartJob?.cancel()
        cycleJob?.cancel()
        failedUris.clear()
        val previous = mix ?: return
        mix = null
        player.shuffleModeEnabled = previous.regularShuffle
        player.repeatMode = previous.regularRepeat.asPlayerMode()
    }

    private suspend fun buildCycle(
        category: String,
        previous: String? = null,
        unavailable: Set<String> = emptySet(),
    ) = try {
        withContext(Dispatchers.Default) {
            val catalog = app.mixes.value ?: app.library.mixes.first()
            catalog.cycle(category, previous, unavailable + app.library.exclusions.value).map { it.mediaItem(category) }
        }
    } catch (error: CancellationException) {
        throw error
    } catch (error: RuntimeException) {
        Log.w("MusicLocal", "Could not build Lunar Mix cycle", error)
        emptyList()
    }

    private fun extendMix() {
        val active = mix ?: return
        val index = player.currentMediaItemIndex
        if (!player.playWhenReady || active.nextCycleStart != null || cycleJob?.isActive == true ||
            index != tracks.lastIndex || index < 0 || !canReadAudio()
        ) return
        val previous = tracks[index].mixKey
        cycleJob = scope.launch {
            val items = buildCycle(active.category, previous, failedUris.toSet())
            if (mix !== active || !canReadAudio()) return@launch
            cycleJob = null
            if (player.currentMediaItemIndex != player.mediaItemCount - 1) return@launch
            if (items.isEmpty()) {
                if (player.playerError != null) player.pause()
                return@launch
            }
            val start = player.mediaItemCount
            val needsAdvance = player.playbackState == Player.STATE_ENDED || player.playerError != null
            mix = active.copy(nextCycleStart = start)
            player.addMediaItems(items)
            if (needsAdvance) {
                player.seekToDefaultPosition(start)
                player.prepare()
            }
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
        mix = mix,
    )

    private fun checkpoint() {
        if (!hasHadQueue) return
        val snapshot = snapshot()
        if (snapshot == lastSnapshot) return
        lastSnapshot = snapshot
        store.save(snapshot)
    }

    private fun beginListening() {
        if (!player.isPlaying || listening.active) return
        val item = player.currentMediaItem ?: return
        val track = item.queueTrack()
        listening.begin(
            ListeningSession(
                UUID.randomUUID().toString().replace("-", ""), track.contentUri, track.portableMediaId,
                track.title, track.artist, System.currentTimeMillis(), 0, album = track.album,
            ),
            SystemClock.elapsedRealtime(),
        )
    }

    private fun saveListeningCheckpoint(finished: Boolean = false) {
        listening.checkpoint(SystemClock.elapsedRealtime(), finished)?.let(app::saveListeningSession)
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
                    saveListeningCheckpoint()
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
                .add(playMixCommand)
                .build()
            return Futures.immediateFuture(
                MediaSession.ConnectionResult.AcceptedResultBuilder(session, controller)
                    .setAvailableSessionCommands(commands)
                    .build()
            )
        }

        @Deprecated("MediaSession command interception")
        override fun onPlayerCommandRequest(
            session: MediaSession,
            controller: MediaSession.ControllerInfo,
            playerCommand: Int,
        ): Int {
            if (mix != null && (playerCommand == Player.COMMAND_SET_REPEAT_MODE ||
                    playerCommand == Player.COMMAND_SET_SHUFFLE_MODE)
            ) return SessionResult.RESULT_ERROR_NOT_SUPPORTED
            return SessionResult.RESULT_SUCCESS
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
            if (controller.packageName == packageName && customCommand == playMixCommand && canReadAudio()) {
                val category = args.getString(MIX_CATEGORY_ARG)
                if (!category.isNullOrBlank()) {
                    startMix(category)
                    return Futures.immediateFuture(SessionResult(SessionResult.RESULT_SUCCESS))
                }
            }
            return super.onCustomCommand(session, controller, customCommand, args)
        }
    }
}
