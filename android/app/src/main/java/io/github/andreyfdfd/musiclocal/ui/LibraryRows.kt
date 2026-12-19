package io.github.andreyfdfd.musiclocal.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import io.github.andreyfdfd.musiclocal.R
import io.github.andreyfdfd.musiclocal.library.GroupKind
import io.github.andreyfdfd.musiclocal.library.LibraryGroup
import io.github.andreyfdfd.musiclocal.library.LibraryPlaylist
import io.github.andreyfdfd.musiclocal.library.LibraryTrack
import io.github.andreyfdfd.musiclocal.library.LibraryViewModel
import io.github.andreyfdfd.musiclocal.library.PlaylistDialog

@Composable
internal fun TrackRow(
    track: LibraryTrack,
    selected: Boolean,
    playable: Boolean,
    unavailable: Boolean,
    onPlay: () -> Unit,
    onFavorite: () -> Unit,
    onAdd: () -> Unit,
    onRemove: (() -> Unit)?,
    onMoveUp: (() -> Unit)?,
    onMoveDown: (() -> Unit)?,
    onExclude: (() -> Unit)? = null,
) {
    val shape = RoundedCornerShape(LunarFlow.cardRadius)
    Row(
        Modifier.fillMaxWidth().clip(shape).background(if (selected) LunarFlow.selectedSurface else LunarFlow.surface)
            .heightIn(min = 60.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Row(
            Modifier.weight(1f)
                .clickable(enabled = playable, role = Role.Button, onClickLabel = stringResource(R.string.play), onClick = onPlay)
                .semantics { this.selected = selected }
                .padding(start = 10.dp, end = 4.dp, top = 8.dp, bottom = 8.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            TrackArtwork(
                track.contentUri.takeUnless { unavailable }, track.mediaId,
                Modifier.size(42.dp).clip(RoundedCornerShape(8.dp)), maxEdge = 128,
            ) { MusicTile(if (selected) Glyph.Play else Glyph.Note, selected) }
            val artist = track.artist ?: stringResource(R.string.unknown_artist)
            val details = when {
                unavailable -> stringResource(R.string.track_unavailable)
                track.album == null -> artist
                else -> stringResource(R.string.artist_album, artist, track.album)
            }
            val metadata = if (track.durationMs == null || unavailable) details else
                stringResource(R.string.artist_album, details, timeLabel(track.durationMs))
            val context = androidx.compose.ui.platform.LocalContext.current
            val date = androidx.compose.runtime.remember(track.listenedAtMs, context) {
                track.listenedAtMs?.let {
                    val time = java.util.Date(it)
                    "${android.text.format.DateFormat.getDateFormat(context).format(time)} ${android.text.format.DateFormat.getTimeFormat(context).format(time)}"
                }
            }
            RowText(track.title, metadata, date)
        }
        val favoriteLabel = when {
            track.mediaId == null -> stringResource(R.string.identification_pending)
            track.favorite -> stringResource(R.string.remove_favorite, track.title)
            else -> stringResource(R.string.add_favorite, track.title)
        }
        GlyphButton(
            Glyph.Heart, favoriteLabel, onFavorite, enabled = track.mediaId != null,
            ink = if (track.favorite) LunarFlow.accent else LunarFlow.muted, filled = track.favorite,
        )
        if (track.mediaId != null || onExclude != null) {
            RowMenu(stringResource(R.string.track_actions, track.title)) { close ->
                if (track.mediaId != null) DropdownMenuItem(
                    text = { Text(stringResource(R.string.add_to_playlist)) },
                    onClick = { close(); onAdd() },
                )
                if (onExclude != null) DropdownMenuItem(
                    text = { Text(stringResource(R.string.scan_exclude_track)) },
                    onClick = { close(); onExclude() },
                )
                if (onMoveUp != null) DropdownMenuItem(
                    text = { Text(stringResource(R.string.move_up)) },
                    onClick = { close(); onMoveUp() },
                )
                if (onMoveDown != null) DropdownMenuItem(
                    text = { Text(stringResource(R.string.move_down)) },
                    onClick = { close(); onMoveDown() },
                )
                if (onRemove != null) DropdownMenuItem(
                    text = { Text(stringResource(R.string.remove_from_playlist)) },
                    onClick = { close(); onRemove() },
                )
            }
        }
    }
}

@Composable
internal fun GroupRow(kind: GroupKind, group: LibraryGroup, onOpen: () -> Unit) {
    val symbol = when (kind) {
        GroupKind.Album -> Glyph.Album
        GroupKind.Artist -> Glyph.Artist
        GroupKind.Genre -> Glyph.Genre
    }
    val count = pluralStringResource(R.plurals.track_count, group.trackCount, group.trackCount)
    val subtitle = group.subtitle?.let { stringResource(R.string.artist_album, it, count) } ?: count
    CollectionRow(symbol, group.title, subtitle, onOpen)
}

@Composable
internal fun PlaylistRow(playlist: LibraryPlaylist, onOpen: () -> Unit) {
    CollectionRow(
        Glyph.Playlist, playlist.name,
        pluralStringResource(R.plurals.track_count, playlist.trackCount, playlist.trackCount), onOpen,
    )
}

@Composable
private fun CollectionRow(symbol: Glyph, title: String, subtitle: String, onOpen: () -> Unit) {
    Row(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(LunarFlow.cardRadius)).background(LunarFlow.surface)
            .clickable(role = Role.Button, onClick = onOpen).heightIn(min = 62.dp).padding(horizontal = 10.dp, vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        MusicTile(symbol)
        Column(Modifier.weight(1f)) { RowText(title, subtitle) }
        LunarGlyph(Glyph.Forward, LunarFlow.muted)
    }
}

@Composable
internal fun MusicTile(symbol: Glyph, selected: Boolean = false) {
    Box(
        Modifier.size(40.dp).background(
            if (selected) LunarFlow.accent.copy(alpha = 0.13f) else LunarFlow.deepBackground,
            RoundedCornerShape(LunarFlow.controlRadius),
        ),
        contentAlignment = Alignment.Center,
    ) {
        LunarGlyph(symbol, if (selected) LunarFlow.accent else LunarFlow.muted)
    }
}

@Composable
private fun RowText(title: String, subtitle: String, date: String? = null) {
    Column {
        Text(title, style = MaterialTheme.typography.bodyLarge, maxLines = 1, overflow = TextOverflow.Ellipsis)
        Text(
            subtitle,
            color = LunarFlow.muted,
            style = MaterialTheme.typography.bodySmall,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
        )
        if (date != null) {
            Text(date, color = LunarFlow.dim, style = MaterialTheme.typography.bodySmall)
        }
    }
}

@Composable
internal fun PlaylistMenu(playlist: LibraryPlaylist, model: LibraryViewModel) {
    RowMenu(stringResource(R.string.playlist_actions)) { close ->
        DropdownMenuItem(
            text = { Text(stringResource(R.string.rename_playlist)) },
            onClick = { close(); model.showDialog(PlaylistDialog.Edit(playlist)) },
        )
        DropdownMenuItem(
            text = { Text(stringResource(R.string.delete_playlist), color = LunarFlow.danger) },
            onClick = { close(); model.showDialog(PlaylistDialog.Delete(playlist)) },
        )
    }
}

@Composable
private fun RowMenu(label: String, items: @Composable (() -> Unit) -> Unit) {
    var open by remember { mutableStateOf(false) }
    Box {
        GlyphButton(Glyph.More, label, { open = true }, ink = LunarFlow.muted)
        DropdownMenu(expanded = open, onDismissRequest = { open = false }) {
            items { open = false }
        }
    }
}
