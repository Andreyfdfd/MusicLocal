package io.github.andreyfdfd.musiclocal.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.BlendMode
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import io.github.andreyfdfd.musiclocal.R
import io.github.andreyfdfd.musiclocal.playback.PlaybackState
import io.github.andreyfdfd.musiclocal.playback.PlaybackStatus
import io.github.andreyfdfd.musiclocal.playback.RepeatMode
import io.github.andreyfdfd.musiclocal.storage.LocalTrack

internal enum class LibraryStatus { Loading, PermissionRequired, Error, Ready }

@Composable
internal fun MusicHome(
    status: LibraryStatus,
    tracks: List<LocalTrack>,
    playback: PlaybackState,
    onPermission: () -> Unit,
    onSettings: () -> Unit,
    onRefresh: () -> Unit,
    onPlay: (Int) -> Unit,
    onToggle: () -> Unit,
    onPrevious: () -> Unit,
    onNext: () -> Unit,
    onShuffle: () -> Unit,
    onRepeat: () -> Unit,
) {
    Scaffold(
        bottomBar = {
            PlayerBar(playback, onToggle, onPrevious, onNext, onShuffle, onRepeat)
        },
    ) { insets ->
        LazyColumn(
            modifier = Modifier.fillMaxSize().padding(insets).consumeWindowInsets(insets),
            contentPadding = PaddingValues(LunarFlow.medium),
            verticalArrangement = Arrangement.spacedBy(LunarFlow.small),
        ) {
            item { LunarHero() }

            item {
                Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                    Text(
                        stringResource(R.string.library),
                        style = MaterialTheme.typography.titleLarge,
                        modifier = Modifier.weight(1f),
                    )
                    if (status == LibraryStatus.Ready || status == LibraryStatus.Error) {
                        TextButton(onClick = onRefresh) { Text(stringResource(R.string.refresh)) }
                    }
                }
            }

            when (status) {
                LibraryStatus.PermissionRequired -> item {
                    LibraryMessage(R.string.permission_title, R.string.permission_body) {
                        Row(horizontalArrangement = Arrangement.spacedBy(LunarFlow.small)) {
                            Button(onClick = onPermission) { Text(stringResource(R.string.allow_audio)) }
                            TextButton(onClick = onSettings) { Text(stringResource(R.string.settings)) }
                        }
                    }
                }
                LibraryStatus.Loading -> item { LibraryMessage(R.string.loading) }
                LibraryStatus.Error -> item { LibraryMessage(R.string.library_error) }
                LibraryStatus.Ready -> if (tracks.isEmpty()) {
                    item { LibraryMessage(R.string.empty, R.string.empty_body) }
                }
            }

            if (status == LibraryStatus.Ready || status == LibraryStatus.Error) {
                itemsIndexed(tracks, key = { _, track -> track.contentUri }) { index, track ->
                    TrackRow(track, track.contentUri == playback.currentUri, playback.canSelectTrack) {
                        onPlay(index)
                    }
                }
            }
        }
    }
}

@Composable
private fun LunarHero() {
    val shape = RoundedCornerShape(LunarFlow.heroRadius)
    Box(
        Modifier.fillMaxWidth()
            .clip(shape)
            .background(LunarFlow.deepBackground)
            .border(1.dp, LunarFlow.border, shape)
            .heightIn(min = 200.dp),
        contentAlignment = Alignment.CenterStart,
    ) {
        Image(
            painter = painterResource(R.drawable.local_music_moon),
            contentDescription = null,
            modifier = Modifier.align(Alignment.CenterEnd)
                .padding(end = LunarFlow.small)
                .size(160.dp)
                .graphicsLayer { blendMode = BlendMode.Screen },
        )
        Column(Modifier.fillMaxWidth(0.64f).padding(LunarFlow.medium)) {
            Text(stringResource(R.string.app_name), color = LunarFlow.accent, style = MaterialTheme.typography.labelLarge)
            Text(
                stringResource(R.string.hero_title),
                style = MaterialTheme.typography.displaySmall.copy(lineHeight = 46.sp),
            )
            Text(
                stringResource(R.string.hero_subtitle),
                color = LunarFlow.muted,
                style = MaterialTheme.typography.bodyMedium,
                modifier = Modifier.padding(top = LunarFlow.small),
            )
        }
    }
}

@Composable
private fun LibraryMessage(
    title: Int,
    body: Int? = null,
    actions: @Composable () -> Unit = {},
) {
    Surface(shape = RoundedCornerShape(LunarFlow.cardRadius)) {
        Column(
            Modifier.fillMaxWidth().padding(LunarFlow.medium),
            verticalArrangement = Arrangement.spacedBy(LunarFlow.small),
        ) {
            Text(stringResource(title), style = MaterialTheme.typography.titleMedium)
            if (body != null) {
                Text(stringResource(body), color = LunarFlow.muted)
            }
            actions()
        }
    }
}

@Composable
private fun TrackRow(track: LocalTrack, selected: Boolean, enabled: Boolean, onPlay: () -> Unit) {
    val shape = RoundedCornerShape(LunarFlow.cardRadius)
    val color = if (selected) LunarFlow.selectedSurface else LunarFlow.surface

    Row(
        Modifier.fillMaxWidth().clip(shape).background(color)
            .clickable(
                enabled = enabled,
                role = Role.Button,
                onClickLabel = stringResource(R.string.play),
                onClick = onPlay,
            )
            .padding(LunarFlow.medium),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(LunarFlow.medium),
    ) {
        ControlGlyph(R.string.play, if (selected) LunarFlow.accent else LunarFlow.muted)
        Column(Modifier.weight(1f)) {
            Text(track.title, maxLines = 1, overflow = TextOverflow.Ellipsis)
            Text(
                track.artist ?: stringResource(R.string.unknown_artist),
                color = LunarFlow.muted,
                style = MaterialTheme.typography.bodySmall,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
        }
    }
}

@Composable
private fun PlayerBar(
    playback: PlaybackState,
    onToggle: () -> Unit,
    onPrevious: () -> Unit,
    onNext: () -> Unit,
    onShuffle: () -> Unit,
    onRepeat: () -> Unit,
) {
    Surface {
        Column(Modifier.fillMaxWidth().navigationBarsPadding()) {
            HorizontalDivider(color = LunarFlow.border)
            Row(
                Modifier.fillMaxWidth().padding(horizontal = LunarFlow.medium, vertical = LunarFlow.small),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Column(Modifier.weight(1f).padding(end = LunarFlow.small)) {
                    Text(
                        playback.title ?: stringResource(R.string.no_selection),
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                    PlaybackDetail(playback)
                }

                PlayerButton(R.string.previous, playback.hasPrevious, onPrevious)
                PlayerButton(
                    if (playback.wantsPlay) R.string.pause else R.string.play,
                    playback.canToggle,
                    onToggle,
                    highlighted = true,
                )
                PlayerButton(R.string.next, playback.hasNext, onNext)
            }
            if (playback.currentUri != null) {
                Row(
                    Modifier.fillMaxWidth().padding(horizontal = LunarFlow.medium),
                    horizontalArrangement = Arrangement.SpaceBetween,
                ) {
                    val shuffleLabel = if (playback.shuffleEnabled) R.string.shuffle_on else R.string.shuffle_off
                    TextButton(onClick = onShuffle, enabled = playback.canShuffle) {
                        Text(stringResource(shuffleLabel))
                    }
                    val repeatLabel = when (playback.repeatMode) {
                        RepeatMode.Off -> R.string.repeat_off
                        RepeatMode.One -> R.string.repeat_one
                        RepeatMode.All -> R.string.repeat_all
                    }
                    TextButton(onClick = onRepeat, enabled = playback.canRepeat) {
                        Text(stringResource(repeatLabel))
                    }
                }
            }
        }
    }
}

@Composable
private fun PlaybackDetail(playback: PlaybackState) {
    val error = when {
        playback.connectionFailed -> R.string.connection_error
        playback.playbackErrorCode != null -> R.string.playback_error
        else -> null
    }
    val detail = when {
        error != null -> stringResource(error)
        playback.status == PlaybackStatus.Buffering -> stringResource(R.string.buffering)
        playback.currentUri == null -> return
        else -> {
            val position = playback.positionMs.playbackTime()
            val duration = playback.durationMs?.playbackTime()
            if (duration == null) position else stringResource(R.string.playback_time, position, duration)
        }
    }
    Text(
        detail,
        color = if (error == null) LunarFlow.muted else LunarFlow.danger,
        style = MaterialTheme.typography.bodySmall,
    )
}

private fun Long.playbackTime(): String {
    val seconds = this / 1_000
    val remainder = (seconds % 60).toString().padStart(2, '0')
    return "${seconds / 60}:$remainder"
}

@Composable
private fun PlayerButton(label: Int, enabled: Boolean, onClick: () -> Unit, highlighted: Boolean = false) {
    val description = stringResource(label)
    IconButton(
        onClick = onClick,
        enabled = enabled,
        modifier = Modifier.semantics { contentDescription = description },
    ) {
        val emphasis = highlighted && enabled
        Box(
            Modifier.size(40.dp).background(if (emphasis) LunarFlow.accent else Color.Transparent, CircleShape),
            contentAlignment = Alignment.Center,
        ) {
            val ink = when {
                emphasis -> LunarFlow.deepBackground
                enabled -> LunarFlow.foreground
                else -> LunarFlow.dim
            }
            ControlGlyph(label, ink)
        }
    }
}

@Composable
private fun ControlGlyph(label: Int, color: Color) {
    Canvas(Modifier.size(20.dp)) {
        val w = size.width
        val h = size.height
        if (label == R.string.pause) {
            for (left in listOf(0.28f, 0.56f)) {
                drawRect(color, Offset(w * left, h * 0.2f), Size(w * 0.16f, h * 0.6f))
            }
        } else {
            val previous = label == R.string.previous
            val triangle = Path().apply {
                moveTo(w * (if (previous) 0.72f else 0.24f), h * 0.17f)
                lineTo(w * (if (previous) 0.24f else 0.76f), h * 0.5f)
                lineTo(w * (if (previous) 0.72f else 0.24f), h * 0.83f)
                close()
            }
            drawPath(triangle, color)
            if (label == R.string.previous || label == R.string.next) {
                drawRect(color, Offset(w * (if (previous) 0.14f else 0.76f), h * 0.17f), Size(w * 0.1f, h * 0.66f))
            }
        }
    }
}
