package io.github.andreyfdfd.musiclocal.ui

import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.FilterChip
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Slider
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberSliderState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.draw.clip
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.BlendMode
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import io.github.andreyfdfd.musiclocal.MotionMode
import io.github.andreyfdfd.musiclocal.R
import io.github.andreyfdfd.musiclocal.library.GroupKind
import io.github.andreyfdfd.musiclocal.library.LibraryGroup
import io.github.andreyfdfd.musiclocal.library.LibraryTrack
import io.github.andreyfdfd.musiclocal.library.searchKey
import io.github.andreyfdfd.musiclocal.library.LibraryViewModel
import io.github.andreyfdfd.musiclocal.library.PlaylistDialog
import io.github.andreyfdfd.musiclocal.playback.PlaybackConnection
import io.github.andreyfdfd.musiclocal.playback.PlaybackState
import io.github.andreyfdfd.musiclocal.playback.PlaybackStatus
import io.github.andreyfdfd.musiclocal.playback.RepeatMode

@Composable
internal fun PlayerDock(
    model: LibraryViewModel,
    motion: MotionMode?,
    onGroup: (GroupKind, LibraryGroup) -> Unit,
) {
    val playback = model.playback
    val state by playback.state.collectAsStateWithLifecycle()
    var expanded by rememberSaveable { mutableStateOf(false) }
    var dockQueue by rememberSaveable { mutableStateOf(false) }
    Surface(color = LunarFlow.surface) {
        Column(Modifier.fillMaxWidth()) {
            HorizontalDivider(color = LunarFlow.border)
            if (state.currentUri != null) {
                val duration = state.durationMs?.takeIf { it > 0 }
                if (duration != null) key(state.currentUri) {
                    val progress = animateFloatAsState(
                        (state.positionMs.toFloat() / duration).coerceIn(0f, 1f),
                        animationSpec = tween(if (motion == MotionMode.Full) 150 else 0), label = "playback position",
                    )
                    LinearProgressIndicator(progress = { progress.value }, modifier = Modifier.fillMaxWidth())
                }
                Row(
                    Modifier.fillMaxWidth().padding(horizontal = 8.dp, vertical = 4.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Row(
                        Modifier.weight(1f)
                            .clickable(role = Role.Button, onClickLabel = stringResource(R.string.open_player)) { expanded = true }
                            .heightIn(min = 56.dp).padding(start = 4.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(10.dp),
                    ) {
                        TrackArtwork(
                            state.currentUri, state.portableMediaId,
                            Modifier.size(42.dp).clip(RoundedCornerShape(8.dp)), maxEdge = 128,
                        ) { MusicTile(Glyph.Album, true) }
                        Column(Modifier.weight(1f)) {
                            PlayerTitles(state)
                        }
                    }
                    PlayButton(state, playback::toggle)
                    GlyphButton(Glyph.Next, stringResource(R.string.next), playback::next, enabled = state.hasNext)
                    GlyphButton(Glyph.Playlist, stringResource(R.string.queue), { dockQueue = true }, enabled = state.queueSize > 0)
                }
            } else {
                val label = if (state.connectionFailed) R.string.connection_error else R.string.no_selection
                Text(
                    stringResource(label), modifier = Modifier.padding(horizontal = 16.dp, vertical = 12.dp),
                    color = LunarFlow.muted, style = MaterialTheme.typography.bodyMedium,
                )
            }
        }
    }
    if (dockQueue && state.queueSize > 0) QueueDialog(state, playback) { dockQueue = false }
    if (expanded && state.currentUri != null) {
        val track by model.playingTrack.collectAsStateWithLifecycle()
        ListeningScreen(
            state, playback, motion, track?.takeIf { it.contentUri == state.currentUri },
            onGroup = { kind, group -> expanded = false; onGroup(kind, group) },
            onFavorite = model::toggleFavorite,
            onAdd = { expanded = false; model.showDialog(PlaylistDialog.Pick(it)) },
            onClose = { expanded = false },
        )
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun ListeningScreen(
    state: PlaybackState,
    playback: PlaybackConnection,
    motion: MotionMode?,
    track: LibraryTrack?,
    onGroup: (GroupKind, LibraryGroup) -> Unit,
    onFavorite: (LibraryTrack) -> Unit,
    onAdd: (LibraryTrack) -> Unit,
    onClose: () -> Unit,
) {
    var showLyrics by rememberSaveable { mutableStateOf(false) }
    var showQueue by rememberSaveable { mutableStateOf(false) }
    Dialog(onDismissRequest = onClose, properties = DialogProperties(usePlatformDefaultWidth = false, decorFitsSystemWindows = false)) {
        Surface(color = LunarFlow.deepBackground, modifier = Modifier.fillMaxSize()) {
            Column(
                Modifier.fillMaxSize().safeDrawingPadding().verticalScroll(rememberScrollState()).padding(24.dp),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                    Text(
                        stringResource(R.string.now_playing), modifier = Modifier.weight(1f).semantics { heading() },
                        style = MaterialTheme.typography.titleLarge,
                    )
                    GlyphButton(Glyph.Close, stringResource(R.string.close_player), onClose)
                }
                TrackArtwork(
                    state.currentUri, state.portableMediaId,
                    Modifier.size(256.dp).clip(RoundedCornerShape(LunarFlow.heroRadius)), maxEdge = 512,
                ) {
                    Box(
                        Modifier.size(220.dp).background(LunarFlow.background, CircleShape),
                        contentAlignment = Alignment.Center,
                    ) {
                        Image(
                            painterResource(R.drawable.local_music_moon), null,
                            Modifier.size(180.dp).graphicsLayer { blendMode = BlendMode.Screen },
                        )
                    }
                }
                Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                    Column(Modifier.weight(1f)) {
                        PlayerTitles(state, showArtist = track?.artist == null)
                        track?.artist?.let { artist ->
                            Text(
                                artist, color = LunarFlow.muted,
                                modifier = Modifier.clickable(role = Role.Button) {
                                    onGroup(GroupKind.Artist, LibraryGroup(searchKey(artist), "", artist, null, 0))
                                }.padding(vertical = 6.dp),
                            )
                        }
                        val album = track?.album ?: state.album
                        if (album != null && track != null && track.album != null) {
                            val albumArtist = track.albumArtist ?: track.artist
                            Text(
                                album, color = LunarFlow.muted,
                                modifier = Modifier.clickable(role = Role.Button) {
                                    onGroup(GroupKind.Album, LibraryGroup(searchKey(album), searchKey(albumArtist), album, albumArtist, 0))
                                }.padding(vertical = 6.dp),
                            )
                        } else if (album != null) {
                            Text(album, color = LunarFlow.muted)
                        }
                    }
                    if (track?.mediaId != null) {
                        GlyphButton(
                            Glyph.Heart,
                            stringResource(if (track.favorite) R.string.remove_favorite else R.string.add_favorite, track.title),
                            onClick = { onFavorite(track) }, filled = track.favorite,
                            ink = if (track.favorite) LunarFlow.accent else LunarFlow.muted,
                        )
                        GlyphButton(Glyph.Add, stringResource(R.string.add_to_playlist), { onAdd(track) })
                    }
                }
                val duration = state.durationMs?.takeIf { it > 0 }
                if (duration != null) key(state.currentUri) {
                    val fraction = (state.positionMs.toFloat() / duration).coerceIn(0f, 1f)
                    val slider = rememberSliderState(value = fraction)
                    LaunchedEffect(slider, fraction) {
                        if (!slider.isDragging) slider.value = fraction
                    }
                    val label = stringResource(R.string.seek_position)
                    Slider(
                        state = slider,
                        onValueChange = { slider.value = it },
                        onValueChangeFinished = { playback.seek((slider.value * duration).toLong()) },
                        enabled = state.canSeek,
                        modifier = Modifier.semantics { contentDescription = label },
                    )
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                        Text(timeLabel((slider.value * duration).toLong()), color = LunarFlow.muted)
                        Text(timeLabel(duration), color = LunarFlow.muted)
                    }
                }
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(16.dp),
                ) {
                    GlyphButton(Glyph.Previous, stringResource(R.string.previous), playback::previous, enabled = state.hasPrevious)
                    PlayButton(state, playback::toggle)
                    GlyphButton(Glyph.Next, stringResource(R.string.next), playback::next, enabled = state.hasNext)
                }
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    TextButton(onClick = { showLyrics = true }) { Text(stringResource(R.string.lyrics)) }
                    TextButton(onClick = { showQueue = true }, enabled = state.queueSize > 0) {
                        Text(stringResource(R.string.queue))
                    }
                }
                FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    FilterChip(
                        selected = state.shuffleEnabled, onClick = playback::toggleShuffle, enabled = state.canShuffle,
                        leadingIcon = { LunarGlyph(Glyph.Shuffle, LunarFlow.muted) },
                        label = { Text(stringResource(if (state.shuffleEnabled) R.string.shuffle_on else R.string.shuffle_off)) },
                    )
                    val repeat = when (state.repeatMode) {
                        RepeatMode.Off -> R.string.repeat_off
                        RepeatMode.One -> R.string.repeat_one
                        RepeatMode.All -> R.string.repeat_all
                    }
                    FilterChip(
                        selected = state.repeatMode != RepeatMode.Off, onClick = playback::cycleRepeat, enabled = state.canRepeat,
                        leadingIcon = { LunarGlyph(Glyph.Repeat, LunarFlow.muted) }, label = { Text(stringResource(repeat)) },
                    )
                }
            }
        }
    }
    if (showLyrics) LyricsDialog(state, motion, playback::seek) { showLyrics = false }
    if (showQueue) QueueDialog(state, playback) { showQueue = false }
}

@Composable
private fun QueueDialog(state: PlaybackState, playback: PlaybackConnection, onClose: () -> Unit) {
    val list = rememberLazyListState(initialFirstVisibleItemIndex = state.queueIndex.coerceAtLeast(0))
    AlertDialog(
        onDismissRequest = onClose,
        title = { Text(stringResource(R.string.queue)) },
        text = {
            LazyColumn(state = list, modifier = Modifier.heightIn(max = 350.dp)) {
                items(state.queueSize, key = { index -> "${state.queueRevision}:$index" }) { index ->
                    val title = remember(state.queueRevision, index) { playback.queueTitle(index) }
                    TextButton(
                        onClick = { playback.playQueueIndex(index) },
                        enabled = state.canSeekQueue,
                        modifier = Modifier.fillMaxWidth(),
                    ) {
                        Text(
                            title ?: stringResource(R.string.no_selection),
                            color = if (index == state.queueIndex) LunarFlow.accent else LunarFlow.foreground,
                        )
                    }
                }
            }
        },
        confirmButton = { TextButton(onClick = onClose) { Text(stringResource(R.string.back)) } },
    )
}

@Composable
private fun PlayerTitles(state: PlaybackState, showArtist: Boolean = true) {
    Text(
        state.title ?: stringResource(R.string.no_selection),
        style = MaterialTheme.typography.bodyLarge,
        maxLines = 1,
        overflow = TextOverflow.Ellipsis,
    )
    if (!showArtist && state.playbackErrorCode == null && state.status != PlaybackStatus.Buffering) return
    val label = when {
        state.playbackErrorCode != null -> stringResource(R.string.playback_error)
        state.status == PlaybackStatus.Buffering -> stringResource(R.string.buffering)
        else -> state.artist ?: stringResource(R.string.unknown_artist)
    }
    Text(
        label, maxLines = 1, overflow = TextOverflow.Ellipsis, style = MaterialTheme.typography.bodySmall,
        color = if (state.playbackErrorCode == null) LunarFlow.muted else LunarFlow.danger,
    )
}

@Composable
private fun PlayButton(state: PlaybackState, onClick: () -> Unit) {
    val description = stringResource(if (state.wantsPlay) R.string.pause else R.string.play)
    IconButton(
        onClick = onClick, enabled = state.canToggle,
        modifier = Modifier.semantics { contentDescription = description },
    ) {
        Box(Modifier.size(42.dp).background(LunarFlow.accent, CircleShape), contentAlignment = Alignment.Center) {
            LunarGlyph(if (state.wantsPlay) Glyph.Pause else Glyph.Play, LunarFlow.deepBackground)
        }
    }
}

internal fun timeLabel(position: Long): String {
    val seconds = position / 1_000
    return "${seconds / 60}:${(seconds % 60).toString().padStart(2, '0')}"
}
