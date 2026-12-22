package io.github.andreyfdfd.musiclocal.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import io.github.andreyfdfd.musiclocal.R
import io.github.andreyfdfd.musiclocal.library.GroupKind
import io.github.andreyfdfd.musiclocal.library.LibraryGroup
import io.github.andreyfdfd.musiclocal.library.LibraryViewModel

private fun LibraryGroup.albumKey() = "${key.length}:$key$qualifier"

@Composable
internal fun AlbumGrid(albums: List<LibraryGroup>, model: LibraryViewModel, canPlay: Boolean) {
    LazyVerticalGrid(
        columns = GridCells.Adaptive(144.dp),
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(16.dp),
        horizontalArrangement = Arrangement.spacedBy(12.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        items(albums, key = { it.albumKey() }, contentType = { "album" }) {
            AlbumCard(it, model, canPlay)
        }
    }
}

@Composable
internal fun RecentAlbums(albums: List<LibraryGroup>, model: LibraryViewModel, canPlay: Boolean) {
    LazyRow(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
        items(albums, key = { it.albumKey() }) { album ->
            AlbumCard(album, model, canPlay, Modifier.width(144.dp))
        }
    }
}

@Composable
private fun AlbumCard(album: LibraryGroup, model: LibraryViewModel, canPlay: Boolean, modifier: Modifier = Modifier) {
    val shape = RoundedCornerShape(LunarFlow.cardRadius)
    Column(
        modifier.fillMaxWidth().clip(shape).background(LunarFlow.surface).border(1.dp, LunarFlow.border, shape)
            .clickable(role = Role.Button) { model.openGroup(GroupKind.Album, album) },
    ) {
        Box(Modifier.fillMaxWidth().aspectRatio(1f).background(LunarFlow.accentSurface), contentAlignment = Alignment.Center) {
            TrackArtwork(album.artworkUri, null, Modifier.fillMaxSize(), maxEdge = 320) {
                LunarGlyph(Glyph.Album, LunarFlow.accent, modifier = Modifier.fillMaxWidth(0.35f).aspectRatio(1f))
            }
        }
        Row(Modifier.padding(start = 10.dp), verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f).padding(vertical = 8.dp)) {
                Text(album.title, maxLines = 2, overflow = TextOverflow.Ellipsis, style = MaterialTheme.typography.titleMedium)
                album.subtitle?.let { Text(it, maxLines = 1, overflow = TextOverflow.Ellipsis, color = LunarFlow.muted) }
                val tracks = pluralStringResource(R.plurals.track_count, album.trackCount, album.trackCount)
                Text(
                    if (album.year == null) tracks else stringResource(R.string.artist_album, album.year.toString(), tracks),
                    style = MaterialTheme.typography.bodySmall, color = LunarFlow.muted,
                )
            }
            GlyphButton(Glyph.Play, stringResource(R.string.play), { model.playAlbum(album) }, enabled = canPlay)
        }
    }
}
