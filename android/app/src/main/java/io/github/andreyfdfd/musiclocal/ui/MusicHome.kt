package io.github.andreyfdfd.musiclocal.ui

import androidx.activity.compose.BackHandler
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.core.tween
import androidx.compose.animation.expandVertically
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.shrinkVertically
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Button
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationRail
import androidx.compose.material3.NavigationRailItem
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.BlendMode
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.LocalResources
import androidx.compose.ui.platform.LocalSoftwareKeyboardController
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import io.github.andreyfdfd.musiclocal.R
import io.github.andreyfdfd.musiclocal.library.GroupKind
import io.github.andreyfdfd.musiclocal.library.LibraryContent
import io.github.andreyfdfd.musiclocal.library.LibraryPage
import io.github.andreyfdfd.musiclocal.library.LibraryRequest
import io.github.andreyfdfd.musiclocal.library.LibrarySection
import io.github.andreyfdfd.musiclocal.library.LibraryStatus
import io.github.andreyfdfd.musiclocal.library.LibraryViewModel
import io.github.andreyfdfd.musiclocal.library.PlaylistDialog
import io.github.andreyfdfd.musiclocal.library.TrackSelection
import io.github.andreyfdfd.musiclocal.library.TrackSort

@Composable
internal fun MusicHome(model: LibraryViewModel, onPermission: () -> Unit, onSettings: () -> Unit) {
    val request by model.request.collectAsStateWithLifecycle()
    val result by model.result.collectAsStateWithLifecycle()
    val status by model.status.collectAsStateWithLifecycle()
    val selection by model.selection.collectAsStateWithLifecycle()
    val content = result.takeIf { it.request == request }?.content
    val isSection = request.page is LibraryPage.Section
    val snackbar = remember { SnackbarHostState() }
    val resources = LocalResources.current
    LaunchedEffect(model, snackbar, resources) {
        model.messages.collect { snackbar.showSnackbar(resources.getString(it)) }
    }
    BackHandler(enabled = !isSection || request.query.isNotEmpty(), onBack = model::back)
    Scaffold(
        bottomBar = { PlayerDock(model.playback) },
        snackbarHost = { SnackbarHost(snackbar) },
    ) { insets ->
        BoxWithConstraints(Modifier.fillMaxSize().padding(insets).consumeWindowInsets(insets)) {
            val wide = maxWidth >= 700.dp && maxHeight >= 490.dp
            val short = maxHeight < 430.dp
            Row(Modifier.fillMaxSize()) {
                if (wide) {
                    SectionRail(request.section, model::select)
                }
                Column(Modifier.weight(1f).fillMaxHeight()) {
                    LibraryHeader(
                        request, content, status, wide, short, model, Modifier.fillMaxWidth()
                    )
                    val personal = !request.searching && request.page.keepsUserDataVisible()
                    val denied = status == LibraryStatus.PermissionRequired
                    val visible = if (denied && !personal) null else content
                    key(request.page, request.query) {
                        LazyColumn(
                            modifier = Modifier.fillMaxSize(),
                            contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = 8.dp, bottom = 16.dp),
                            verticalArrangement = Arrangement.spacedBy(4.dp),
                        ) {
                            if (denied) item(key = "permission", contentType = "message") {
                                LibraryMessage(R.string.permission_title, R.string.permission_body) {
                                    FlowRow(horizontalArrangement = Arrangement.spacedBy(LunarFlow.small)) {
                                        Button(onClick = onPermission) { Text(stringResource(R.string.allow_audio)) }
                                        TextButton(onClick = onSettings) { Text(stringResource(R.string.settings)) }
                                    }
                                }
                            }
                            if (status == LibraryStatus.Error || result.failed) item(key = "error", contentType = "message") {
                                LibraryMessage(R.string.library_error) {
                                    TextButton(onClick = model::refresh) { Text(stringResource(R.string.refresh)) }
                                }
                            }
                            if (status == LibraryStatus.Loading && visible?.isEmpty != false) {
                                item(key = "loading", contentType = "message") {
                                    LinearProgressIndicator(Modifier.fillMaxWidth().padding(top = 8.dp))
                                    Text(stringResource(R.string.loading), modifier = Modifier.padding(vertical = 12.dp))
                                }
                            } else if (visible?.isEmpty == true && !result.failed) {
                                item(key = "empty", contentType = "message") {
                                    LibraryEmpty(request, visible, model)
                                }
                            }
                            if (visible != null) {
                                BrowseRows(visible, request, selection, !denied, model)
                            }
                        }
                    }
                }
            }
        }
    }
    PlaylistDialogs(model)
}

@Composable
private fun LibraryHeader(
    request: LibraryRequest,
    content: LibraryContent?,
    status: LibraryStatus,
    wide: Boolean,
    short: Boolean,
    model: LibraryViewModel,
    modifier: Modifier,
) {
    val page = request.page
    val showHero = !short && page == LibraryPage.Section(LibrarySection.Tracks) && !request.searching
    Column(modifier.padding(start = 16.dp, end = 16.dp, top = 8.dp)) {
        AnimatedVisibility(
            visible = showHero,
            enter = expandVertically(tween(160)) + fadeIn(tween(140)),
            exit = shrinkVertically(tween(140)) + fadeOut(tween(100)),
        ) { LunarHero() }
        Row(
            Modifier.fillMaxWidth().heightIn(min = 48.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            if (page !is LibraryPage.Section) {
                GlyphButton(Glyph.Back, stringResource(R.string.back), model::back)
            }
            if (!showHero) {
                val title = when (page) {
                    is LibraryPage.Section -> stringResource(if (request.searching) R.string.search else sectionLabel(page.section))
                    is LibraryPage.Group -> page.group.title
                    is LibraryPage.Playlist -> content?.playlist?.name ?: stringResource(R.string.playlists)
                }
                Text(
                    title,
                    modifier = Modifier.weight(1f).semantics { heading() },
                    style = MaterialTheme.typography.titleLarge,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
            } else {
                Text(
                    stringResource(R.string.all_tracks),
                    modifier = Modifier.weight(1f).semantics { heading() },
                    style = MaterialTheme.typography.titleLarge,
                )
            }
            when (page) {
                is LibraryPage.Playlist -> content?.playlist?.let { PlaylistMenu(it, model) }
                is LibraryPage.Section -> if (page.section == LibrarySection.Playlists && !request.searching) {
                    GlyphButton(Glyph.Add, stringResource(R.string.create_playlist), { model.showDialog(PlaylistDialog.Edit()) })
                }
                is LibraryPage.Group -> Unit
            }
            if (request.canSort()) SortMenu(request.sort, model::sort)
            if (page is LibraryPage.Section && status != LibraryStatus.PermissionRequired) {
                GlyphButton(Glyph.Refresh, stringResource(R.string.refresh), model::refresh)
            }
        }
        if (page is LibraryPage.Section) {
            SearchField(request.query, model::search)
            if (!wide) SectionChips(request.section, model::select)
        } else if (page is LibraryPage.Group && page.group.subtitle != null) {
            Text(
                page.group.subtitle,
                style = MaterialTheme.typography.bodyMedium,
                color = LunarFlow.muted,
                modifier = Modifier.padding(start = 48.dp, bottom = 4.dp),
            )
        }
    }
}

@Composable
private fun SearchField(query: String, onChange: (String) -> Unit) {
    val keyboard = LocalSoftwareKeyboardController.current
    OutlinedTextField(
        value = query,
        onValueChange = onChange,
        modifier = Modifier.fillMaxWidth().padding(bottom = 6.dp),
        label = { Text(stringResource(R.string.search_library)) },
        leadingIcon = { LunarGlyph(Glyph.Search, LunarFlow.muted) },
        trailingIcon = if (query.isNotEmpty()) {
            { GlyphButton(Glyph.Close, stringResource(R.string.clear_search), { onChange("") }) }
        } else null,
        shape = RoundedCornerShape(LunarFlow.cardRadius),
        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
        keyboardActions = KeyboardActions(onSearch = { keyboard?.hide() }),
        singleLine = true,
    )
}

@Composable
private fun SectionChips(selected: LibrarySection, onSelect: (LibrarySection) -> Unit) {
    val focus = LocalFocusManager.current
    FlowRow(
        Modifier.fillMaxWidth().padding(top = 2.dp),
        horizontalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        LibrarySection.entries.forEach { section ->
            FilterChip(
                selected = section == selected,
                onClick = { focus.clearFocus(); onSelect(section) },
                label = { Text(stringResource(sectionLabel(section))) },
            )
        }
    }
}

@Composable
private fun SectionRail(selected: LibrarySection, onSelect: (LibrarySection) -> Unit) {
    val focus = LocalFocusManager.current
    NavigationRail(containerColor = LunarFlow.deepBackground, modifier = Modifier.fillMaxHeight()) {
        LibrarySection.entries.forEach { section ->
            NavigationRailItem(
                selected = section == selected,
                onClick = { focus.clearFocus(); onSelect(section) },
                icon = { LunarGlyph(sectionGlyph(section), if (section == selected) LunarFlow.accent else LunarFlow.muted) },
                label = { Text(stringResource(sectionLabel(section))) },
            )
        }
    }
}

@Composable
private fun LunarHero() {
    val shape = RoundedCornerShape(LunarFlow.heroRadius)
    BoxWithConstraints(
        Modifier.fillMaxWidth().heightIn(min = 132.dp).clip(shape).background(LunarFlow.deepBackground)
            .border(1.dp, LunarFlow.border, shape),
        contentAlignment = Alignment.CenterStart,
    ) {
        Image(
            painterResource(R.drawable.local_music_moon), null,
            Modifier.align(Alignment.CenterEnd).padding(end = 4.dp).size(minOf(maxWidth * 0.43f, 154.dp))
                .graphicsLayer { blendMode = BlendMode.Screen },
        )
        Column(Modifier.fillMaxWidth(0.67f).padding(LunarFlow.medium)) {
            Text(stringResource(R.string.app_name), style = MaterialTheme.typography.labelLarge, color = LunarFlow.accent)
            Text(
                stringResource(R.string.library),
                style = MaterialTheme.typography.headlineLarge,
                modifier = Modifier.semantics { heading() },
            )
        }
    }
}

private fun LazyListScope.BrowseRows(
    content: LibraryContent,
    request: LibraryRequest,
    selection: TrackSelection,
    canRead: Boolean,
    model: LibraryViewModel,
) {
    if (request.searching && content.tracks.isNotEmpty()) {
        item(key = "tracks-header", contentType = "heading") { GroupHeading(R.string.all_tracks) }
    }
    val playlist = request.page as? LibraryPage.Playlist
    itemsIndexed(content.tracks, key = { _, track -> "track:${track.key}" }, contentType = { _, _ -> "track" }) { index, track ->
        val focus = LocalFocusManager.current
        val selected = selection.uri?.let { it == track.contentUri } == true || track.key == selection.mediaId
        TrackRow(
            track = track,
            selected = selected,
            playable = canRead && selection.canSelect && track.contentUri != null,
            unavailable = !canRead || track.contentUri == null,
            onPlay = { focus.clearFocus(); model.play(track) },
            onFavorite = { model.toggleFavorite(track) },
            onAdd = { model.showDialog(PlaylistDialog.Pick(track)) },
            onRemove = playlist?.let { { model.removeFromPlaylist(it.id, track) } },
            onMoveUp = playlist?.takeIf { index > 0 }?.let { { model.moveInPlaylist(it.id, track, true) } },
            onMoveDown = playlist?.takeIf { index < content.tracks.lastIndex }?.let { { model.moveInPlaylist(it.id, track, false) } },
        )
    }
    for ((kind, groups) in listOf(
        GroupKind.Album to content.albums,
        GroupKind.Artist to content.artists,
        GroupKind.Genre to content.genres,
    )) {
        if (request.searching && groups.isNotEmpty()) {
            val label = if (kind == GroupKind.Album) R.string.albums else R.string.artists
            item(key = "group-header:$kind", contentType = "heading") { GroupHeading(label) }
        }
        items(groups, key = { "group:$kind:${it.key.length}:${it.key}${it.qualifier}" }, contentType = { "group" }) {
            val focus = LocalFocusManager.current
            GroupRow(kind, it) { focus.clearFocus(); model.openGroup(kind, it) }
        }
    }
    items(content.playlists, key = { "playlist:${it.id}" }, contentType = { "group" }) {
        PlaylistRow(it) { model.openPlaylist(it) }
    }
}

@Composable
private fun GroupHeading(label: Int) {
    Text(
        stringResource(label),
        modifier = Modifier.fillMaxWidth().padding(vertical = 8.dp).semantics { heading() },
        style = MaterialTheme.typography.titleMedium,
    )
    HorizontalDivider(color = LunarFlow.border)
}

@Composable
private fun LibraryEmpty(request: LibraryRequest, content: LibraryContent, model: LibraryViewModel) {
    val section = request.page as? LibraryPage.Section
    when {
        request.searching -> LibraryMessage(R.string.search_empty, R.string.search_empty_body)
        section?.section == LibrarySection.Playlists -> LibraryMessage(R.string.playlists_empty, R.string.playlists_empty_body) {
            TextButton(onClick = { model.showDialog(PlaylistDialog.Edit()) }) { Text(stringResource(R.string.create_playlist)) }
        }
        section?.section == LibrarySection.Favorites -> LibraryMessage(R.string.favorites_empty, R.string.favorites_empty_body)
        section?.section == LibrarySection.Genres -> LibraryMessage(R.string.genres_empty, R.string.genres_empty_body)
        request.page is LibraryPage.Playlist && content.playlist == null -> LibraryMessage(R.string.playlist_missing)
        request.page is LibraryPage.Playlist -> LibraryMessage(R.string.playlist_empty, R.string.playlist_empty_body)
        else -> LibraryMessage(R.string.empty, R.string.empty_body)
    }
}

@Composable
internal fun LibraryMessage(title: Int, body: Int? = null, actions: @Composable () -> Unit = {}) {
    Surface(shape = RoundedCornerShape(LunarFlow.cardRadius), color = LunarFlow.surface) {
        Column(
            Modifier.fillMaxWidth().padding(LunarFlow.medium),
            verticalArrangement = Arrangement.spacedBy(LunarFlow.small),
        ) {
            Text(stringResource(title), style = MaterialTheme.typography.titleMedium)
            if (body != null) Text(stringResource(body), color = LunarFlow.muted)
            actions()
        }
    }
}

@Composable
private fun SortMenu(selected: TrackSort, onSort: (TrackSort) -> Unit) {
    var open by remember { mutableStateOf(false) }
    Box {
        GlyphButton(Glyph.Sort, stringResource(R.string.sort), { open = true })
        DropdownMenu(expanded = open, onDismissRequest = { open = false }) {
            TrackSort.entries.forEach { sort ->
                val label = when (sort) {
                    TrackSort.Title -> R.string.sort_title
                    TrackSort.Artist -> R.string.sort_artist
                    TrackSort.Album -> R.string.sort_album
                }
                DropdownMenuItem(
                    text = { Text(stringResource(label), color = if (sort == selected) LunarFlow.accent else LunarFlow.foreground) },
                    onClick = { open = false; onSort(sort) },
                )
            }
        }
    }
}

private fun LibraryPage.keepsUserDataVisible() =
    this is LibraryPage.Playlist || this is LibraryPage.Section &&
        (section == LibrarySection.Favorites || section == LibrarySection.Playlists)

private fun LibraryRequest.canSort() =
    searching || page == LibraryPage.Section(LibrarySection.Tracks) ||
        (page is LibraryPage.Group && page.kind != GroupKind.Album)

private fun sectionLabel(section: LibrarySection) = when (section) {
    LibrarySection.Tracks -> R.string.all_tracks
    LibrarySection.Albums -> R.string.albums
    LibrarySection.Artists -> R.string.artists
    LibrarySection.Genres -> R.string.genres
    LibrarySection.Favorites -> R.string.favorites
    LibrarySection.Playlists -> R.string.playlists
}

private fun sectionGlyph(section: LibrarySection) = when (section) {
    LibrarySection.Tracks -> Glyph.Note
    LibrarySection.Albums -> Glyph.Album
    LibrarySection.Artists -> Glyph.Artist
    LibrarySection.Genres -> Glyph.Genre
    LibrarySection.Favorites -> Glyph.Heart
    LibrarySection.Playlists -> Glyph.Playlist
}
