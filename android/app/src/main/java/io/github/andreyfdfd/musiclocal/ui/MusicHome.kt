package io.github.andreyfdfd.musiclocal.ui

import androidx.activity.compose.BackHandler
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
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationBarItemDefaults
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
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.saveable.rememberSaveableStateHolder
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.LocalResources
import androidx.compose.ui.platform.LocalSoftwareKeyboardController
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import io.github.andreyfdfd.musiclocal.R
import io.github.andreyfdfd.musiclocal.LunarOptions
import io.github.andreyfdfd.musiclocal.LunarToggle
import io.github.andreyfdfd.musiclocal.MotionMode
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

private enum class Destination(val label: Int, val glyph: Glyph) {
    Home(R.string.home, Glyph.Note),
    Collection(R.string.collection, Glyph.Album),
    Search(R.string.search, Glyph.Search),
    Favorites(R.string.favorites, Glyph.Heart),
    Settings(R.string.settings, Glyph.More),
}

@Composable
internal fun MusicHome(
    model: LibraryViewModel,
    onPermission: () -> Unit,
    onSettings: () -> Unit,
    onLanguage: () -> Unit,
) {
    val options by model.preferences.options.collectAsStateWithLifecycle()
    val motion = options?.motion
    var destination by rememberSaveable { mutableStateOf(Destination.Home) }
    var collectionSection by rememberSaveable { mutableStateOf(LibrarySection.Tracks) }
    var searchQuery by rememberSaveable { mutableStateOf("") }
    var recapOpen by rememberSaveable { mutableStateOf(false) }
    var initializedSection by rememberSaveable { mutableStateOf(false) }
    val screenState = rememberSaveableStateHolder()
    val focus = LocalFocusManager.current
    fun navigate(target: Destination) {
        if (target == destination) return
        focus.clearFocus()
        destination = target
        model.preferences.rememberSection(target.name)
        when (target) {
            Destination.Collection -> model.select(collectionSection)
            Destination.Favorites -> model.select(LibrarySection.Favorites)
            Destination.Search -> {
                model.select(LibrarySection.Tracks)
                model.search(searchQuery)
            }
            Destination.Home -> model.select(LibrarySection.Tracks)
            Destination.Settings -> Unit
        }
    }
    LaunchedEffect(options != null) {
        val settings = options ?: return@LaunchedEffect
        if (!initializedSection) {
            initializedSection = true
            if (destination == Destination.Home && settings[LunarToggle.Section]) {
                Destination.entries.firstOrNull { it.name == settings.lastSection }?.let(::navigate)
            }
        }
        model.preferences.rememberSection(destination.name)
    }
    LaunchedEffect(model) {
        val existing = model.request.value
        if (existing == LibraryRequest()) {
            when (destination) {
                Destination.Collection -> model.select(collectionSection)
                Destination.Favorites -> model.select(LibrarySection.Favorites)
                Destination.Search -> model.search(searchQuery)
                Destination.Home, Destination.Settings -> Unit
            }
        }
    }
    val request by model.request.collectAsStateWithLifecycle()
    val result by model.result.collectAsStateWithLifecycle()
    val status by model.status.collectAsStateWithLifecycle()
    val recent by model.recent.collectAsStateWithLifecycle()
    val recentAlbums by model.recentAlbums.collectAsStateWithLifecycle()
    val selection by model.selection.collectAsStateWithLifecycle()
    val content = result.takeIf { it.request == request }?.content
    val isSection = request.page is LibraryPage.Section
    val snackbar = remember { SnackbarHostState() }
    val resources = LocalResources.current
    LaunchedEffect(model, snackbar, resources) {
        model.messages.collect { snackbar.showSnackbar(resources.getString(it)) }
    }
    val browsing = destination == Destination.Collection || destination == Destination.Search ||
        destination == Destination.Favorites || destination == Destination.Home && !isSection
    BackHandler(enabled = destination != Destination.Home || !isSection) {
        if (browsing && !isSection) model.back() else navigate(Destination.Home)
    }
    val selectSection: (LibrarySection) -> Unit = {
        collectionSection = it
        model.select(it)
    }
    Scaffold(
        bottomBar = {
            Column {
                PlayerDock(model, motion) { kind, group ->
                    navigate(Destination.Collection)
                    selectSection(if (kind == GroupKind.Album) LibrarySection.Albums else LibrarySection.Artists)
                    model.openGroup(kind, group)
                }
                NavigationBar(containerColor = LunarFlow.surface) {
                    for (tab in Destination.entries) {
                        val selected = tab == destination
                        NavigationBarItem(
                            selected = selected,
                            onClick = { navigate(tab) },
                            icon = { LunarGlyph(tab.glyph, if (selected) LunarFlow.accent else LunarFlow.muted) },
                            label = { Text(stringResource(tab.label), maxLines = 1, overflow = TextOverflow.Ellipsis) },
                            colors = NavigationBarItemDefaults.colors(indicatorColor = LunarFlow.background),
                        )
                    }
                }
            }
        },
        snackbarHost = { SnackbarHost(snackbar) },
    ) { insets ->
        BoxWithConstraints(Modifier.fillMaxSize().padding(insets).consumeWindowInsets(insets)) {
            LunarBackground(if (recapOpen) options?.copy(motion = MotionMode.Off) else options, Modifier.matchParentSize())
            val wide = maxWidth >= 700.dp && maxHeight >= 490.dp
            if (destination == Destination.Settings) {
                LunarSettings(model, options, model::refresh, onSettings, onLanguage)
                return@BoxWithConstraints
            }
            Row(Modifier.fillMaxSize()) {
                if (wide && destination == Destination.Collection) {
                    SectionRail(request.section, selectSection)
                }
                Column(Modifier.weight(1f).fillMaxHeight()) {
                    if (browsing || destination == Destination.Home && !isSection) LibraryHeader(
                        request, content, status, wide, model, Modifier.fillMaxWidth(),
                        showSearch = destination == Destination.Search,
                        showSections = destination == Destination.Collection,
                        onSearch = { searchQuery = it; model.search(it) },
                        onSelect = selectSection,
                    )
                    val personal = !request.searching && request.page.keepsUserDataVisible()
                    val denied = status == LibraryStatus.PermissionRequired
                    val visible = if (denied && !personal) null else content
                    val listKey = if (isSection) "${destination.name}:${if (destination == Destination.Collection) request.section.name else ""}"
                        else "${destination.name}:details"
                    screenState.SaveableStateProvider(listKey) {
                        if (destination == Destination.Collection && request.page == LibraryPage.Section(LibrarySection.Albums) &&
                            visible?.albums?.isNotEmpty() == true && status == LibraryStatus.Ready
                        ) {
                            AlbumGrid(visible.albums, model, selection.canSelect)
                            return@SaveableStateProvider
                        }
                        key(if (isSection) request.query else request.page) {
                            LazyColumn(
                                modifier = Modifier.fillMaxSize(),
                                contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = 8.dp, bottom = 16.dp),
                                verticalArrangement = Arrangement.spacedBy(8.dp),
                            ) {
                                if (destination == Destination.Home && isSection) {
                                    item(key = "lunar-mix", contentType = "hero") {
                                        LunarMixCard(model, enabled = !denied, options = if (recapOpen) options?.copy(motion = MotionMode.Off) else options)
                                        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                            Button(onClick = { navigate(Destination.Collection) }) {
                                                Text(stringResource(R.string.browse_collection))
                                            }
                                            TextButton(onClick = { recapOpen = true }) { Text(stringResource(R.string.recap)) }
                                        }
                                    }
                                }
                                if (destination == Destination.Home && isSection && !denied && recent.isNotEmpty()) {
                                    item(key = "recent-header") { GroupHeading(R.string.recently_played) }
                                    items(recent, key = { "recent:${it.key}" }) { track ->
                                        TrackRow(
                                            track, selected = selection.uri == track.contentUri && track.contentUri != null,
                                            playable = !denied && selection.canSelect && track.contentUri != null,
                                            unavailable = denied || track.contentUri == null,
                                            onPlay = { model.playRecent(track) },
                                            onFavorite = { model.toggleFavorite(track) },
                                            onAdd = { model.showDialog(PlaylistDialog.Pick(track)) },
            onExclude = track.contentUri?.let { { model.excludeTrack(track) } },
                                            onRemove = null, onMoveUp = null, onMoveDown = null,
                                            onFilesChanged = model::refresh,
                                        )
                                    }
                                }
                                if (destination == Destination.Home && isSection && !denied && recentAlbums.isNotEmpty()) {
                                    item(key = "recent-albums") {
                                        GroupHeading(R.string.recent_albums)
                                        RecentAlbums(recentAlbums, model, selection.canSelect)
                                    }
                                }
                                if (request.page is LibraryPage.Playlist && visible?.tracks?.any { it.contentUri != null } == true && !denied) {
                                    item(key = "play-playlist") {
                                        FlowRow {
                                            TextButton(onClick = { model.playPlaylist(false) }, enabled = selection.canSelect) {
                                                Text(stringResource(R.string.play))
                                            }
                                            TextButton(onClick = { model.playPlaylist(true) }, enabled = selection.canSelect) {
                                                Text(stringResource(R.string.shuffle_on))
                                            }
                                        }
                                    }
                                }
                                if (denied) item(key = "permission", contentType = "message") {
                                    LibraryMessage(R.string.permission_title, R.string.permission_body) {
                                        FlowRow(horizontalArrangement = Arrangement.spacedBy(LunarFlow.small)) {
                                            Button(onClick = onPermission) { Text(stringResource(R.string.allow_audio)) }
                                            TextButton(onClick = onSettings) { Text(stringResource(R.string.settings)) }
                                        }
                                    }
                                }
                                if (status == LibraryStatus.Error || browsing && result.failed) item(key = "error", contentType = "message") {
                                    LibraryMessage(R.string.library_error) {
                                        TextButton(onClick = model::refresh) { Text(stringResource(R.string.refresh)) }
                                    }
                                }
                                val blankSearch = destination == Destination.Search && isSection && !request.searching
                                if ((status == LibraryStatus.Loading || browsing && request.searching && visible == null) &&
                                    !denied && status != LibraryStatus.Error && !result.failed && visible?.isEmpty != false
                                ) {
                                    item(key = "loading", contentType = "message") {
                                        LinearProgressIndicator(Modifier.fillMaxWidth().padding(top = 8.dp))
                                        Text(stringResource(R.string.loading), modifier = Modifier.padding(vertical = 12.dp))
                                    }
                                } else if (blankSearch && !denied && status == LibraryStatus.Ready && !result.failed) {
                                    item(key = "search-prompt") {
                                        LunarCat(variant = CatVariant.Search, motion = motion, react = options?.get(LunarToggle.CatReaction) == true)
                                        LibraryMessage(R.string.search_prompt)
                                        if (!options?.recentQueries.isNullOrEmpty()) {
                                            GroupHeading(R.string.recent_searches)
                                            FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                                for (query in options?.recentQueries.orEmpty()) {
                                                    FilterChip(selected = false, onClick = {
                                                        searchQuery = query
                                                        model.preferences.rememberSearch(query)
                                                        model.search(query)
                                                    }, label = { Text(query, maxLines = 1, overflow = TextOverflow.Ellipsis) })
                                                }
                                            }
                                            TextButton(onClick = model.preferences::clearSearchHistory) {
                                                Text(stringResource(R.string.search_history_clear))
                                            }
                                        }
                                    }
                                } else if (browsing && visible?.isEmpty == true && !result.failed && status != LibraryStatus.Error) {
                                    item(key = "empty", contentType = "message") {
                                        LibraryEmpty(request, visible, model, options)
                                    }
                                }
                                if (browsing && !blankSearch && visible != null) {
                                    BrowseRows(visible, request, selection, !denied, model)
                                }
                            }
                        }
                    }
                }
            }
        }
    }
    PlaylistDialogs(model)
    if (recapOpen) LunarRecap(model, motion) { recapOpen = false }
}

@Composable
private fun LibraryHeader(
    request: LibraryRequest,
    content: LibraryContent?,
    status: LibraryStatus,
    wide: Boolean,
    model: LibraryViewModel,
    modifier: Modifier,
    showSearch: Boolean,
    showSections: Boolean,
    onSearch: (String) -> Unit,
    onSelect: (LibrarySection) -> Unit,
) {
    val page = request.page
    Column(modifier.padding(start = 16.dp, end = 16.dp, top = 8.dp)) {
        Row(
            Modifier.fillMaxWidth().heightIn(min = 48.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            if (page !is LibraryPage.Section) {
                GlyphButton(Glyph.Back, stringResource(R.string.back), model::back)
            }
            val title = when (page) {
                is LibraryPage.Section -> stringResource(when {
                    showSearch -> R.string.search
                    page.section == LibrarySection.Tracks -> R.string.all_tracks
                    else -> sectionLabel(page.section)
                })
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
            when (page) {
                is LibraryPage.Playlist -> content?.playlist?.let { PlaylistMenu(it, model) }
                is LibraryPage.Section -> if (page.section == LibrarySection.Playlists && !request.searching) {
                    GlyphButton(Glyph.Add, stringResource(R.string.create_playlist), { model.showDialog(PlaylistDialog.Edit()) })
                }
                is LibraryPage.Group -> Unit
            }
            if (request.canSort()) SortMenu(request.sort, model::sort)
            if (page is LibraryPage.Section && status != LibraryStatus.PermissionRequired) {
                val scanning by model.scanning.collectAsStateWithLifecycle()
                if (scanning) {
                    androidx.compose.material3.CircularProgressIndicator(modifier = Modifier.padding(12.dp).then(Modifier.size(24.dp)), strokeWidth = 2.dp)
                } else {
                    GlyphButton(Glyph.Refresh, stringResource(R.string.refresh), model::refreshManually)
                }
            }
        }
        if (page is LibraryPage.Section) {
            if (showSearch) SearchField(request.query, onSearch) { model.preferences.rememberSearch(request.query) }
            if (showSections && !wide) SectionChips(request.section, onSelect)
        }
        if (content != null && (!showSearch || request.searching)) {
            val counts = listOf(
                R.string.all_tracks to content.tracks.size,
                R.string.albums to content.albums.size,
                R.string.artists to content.artists.size,
                R.string.genres to content.genres.size,
                R.string.playlists to content.playlists.size,
            ).filter { it.second > 0 }
            if (counts.isNotEmpty()) {
                FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.padding(vertical = 6.dp)) {
                    counts.forEach { (label, count) ->
                        Surface(shape = RoundedCornerShape(12.dp), color = LunarFlow.selectedSurface) {
                            Text("${stringResource(label)} · $count", modifier = Modifier.padding(horizontal = 10.dp, vertical = 5.dp), style = MaterialTheme.typography.labelMedium, color = LunarFlow.muted)
                        }
                    }
                }
            }
        }
        if (page is LibraryPage.Group && page.group.subtitle != null) {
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
private fun SearchField(query: String, onChange: (String) -> Unit, onSubmit: () -> Unit) {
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
        keyboardActions = KeyboardActions(onSearch = { onSubmit(); keyboard?.hide() }),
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
        LibrarySection.entries.filterNot { it == LibrarySection.Favorites }.forEach { section ->
            FilterChip(
                selected = section == selected,
                onClick = { focus.clearFocus(); onSelect(section) },
                label = { Text(stringResource(sectionLabel(section))) },
                leadingIcon = { LunarGlyph(sectionGlyph(section), if (section == selected) LunarFlow.accent else LunarFlow.muted, Modifier.size(18.dp)) },
            )
        }
    }
}

@Composable
private fun SectionRail(selected: LibrarySection, onSelect: (LibrarySection) -> Unit) {
    val focus = LocalFocusManager.current
    NavigationRail(containerColor = LunarFlow.deepBackground, modifier = Modifier.fillMaxHeight()) {
        LibrarySection.entries.filterNot { it == LibrarySection.Favorites }.forEach { section ->
            NavigationRailItem(
                selected = section == selected,
                onClick = { focus.clearFocus(); onSelect(section) },
                icon = { LunarGlyph(sectionGlyph(section), if (section == selected) LunarFlow.accent else LunarFlow.muted) },
                label = { Text(stringResource(sectionLabel(section))) },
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
            onPlay = { focus.clearFocus(); model.preferences.rememberSearch(request.query); model.play(track) },
            onFavorite = { model.toggleFavorite(track) },
            onAdd = { model.showDialog(PlaylistDialog.Pick(track)) },
            onExclude = track.contentUri?.let { { model.excludeTrack(track) } },
            onFilesChanged = model::refresh,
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
            val label = when (kind) {
                GroupKind.Album -> R.string.albums
                GroupKind.Artist -> R.string.artists
                GroupKind.Genre -> R.string.genres
            }
            item(key = "group-header:$kind", contentType = "heading") { GroupHeading(label) }
        }
        items(groups, key = { "group:$kind:${it.key.length}:${it.key}${it.qualifier}" }, contentType = { "group" }) {
            val focus = LocalFocusManager.current
            GroupRow(kind, it) { focus.clearFocus(); model.preferences.rememberSearch(request.query); model.openGroup(kind, it) }
        }
    }
    if (request.searching && content.playlists.isNotEmpty()) {
        item(key = "playlists-header", contentType = "heading") { GroupHeading(R.string.playlists) }
    }
    items(content.playlists, key = { "playlist:${it.id}" }, contentType = { "group" }) {
        PlaylistRow(it) { model.preferences.rememberSearch(request.query); model.openPlaylist(it) }
    }
}

@Composable
private fun GroupHeading(label: Int) {
    Text(
        stringResource(label),
        modifier = Modifier.fillMaxWidth().padding(vertical = 8.dp).semantics { heading() },
        style = MaterialTheme.typography.titleLarge,
        color = LunarFlow.foreground,
    )
    HorizontalDivider(color = LunarFlow.border.copy(alpha = 0.6f))
}

@Composable
private fun LibraryEmpty(request: LibraryRequest, content: LibraryContent, model: LibraryViewModel, options: LunarOptions?) {
    val section = request.page as? LibraryPage.Section
    val cat = when {
        request.searching -> CatVariant.Search
        section?.section == LibrarySection.Playlists -> CatVariant.Music
        section?.section == LibrarySection.Albums -> CatVariant.Album
        section?.section == LibrarySection.Favorites -> CatVariant.Heart
        section?.section == LibrarySection.History -> CatVariant.History
        else -> null
    }
    cat?.let { LunarCat(variant = it, motion = options?.motion, react = options?.get(LunarToggle.CatReaction) == true) }
    when {
        request.searching -> LibraryMessage(R.string.search_empty, R.string.search_empty_body)
        section?.section == LibrarySection.Playlists -> LibraryMessage(R.string.playlists_empty, R.string.playlists_empty_body) {
            TextButton(onClick = { model.showDialog(PlaylistDialog.Edit()) }) { Text(stringResource(R.string.create_playlist)) }
        }
        section?.section == LibrarySection.Favorites -> {
            LibraryMessage(R.string.favorites_empty, R.string.favorites_empty_body)
        }
        section?.section == LibrarySection.History -> LibraryMessage(R.string.history_empty)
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
        (section == LibrarySection.Favorites || section == LibrarySection.Playlists || section == LibrarySection.History)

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
    LibrarySection.History -> R.string.history
}

private fun sectionGlyph(section: LibrarySection) = when (section) {
    LibrarySection.Tracks -> Glyph.Note
    LibrarySection.Albums -> Glyph.Album
    LibrarySection.Artists -> Glyph.Artist
    LibrarySection.Genres -> Glyph.Genre
    LibrarySection.Favorites -> Glyph.Heart
    LibrarySection.Playlists -> Glyph.Playlist
    LibrarySection.History -> Glyph.Repeat
}
