package io.github.andreyfdfd.musiclocal.library

import android.app.Application
import android.net.Uri
import android.util.Log
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import io.github.andreyfdfd.musiclocal.MusicLocalApp
import io.github.andreyfdfd.musiclocal.R
import io.github.andreyfdfd.musiclocal.playback.PlaybackConnection
import io.github.andreyfdfd.musiclocal.playback.QueueTrack
import io.github.andreyfdfd.musiclocal.playback.mediaItem
import io.github.andreyfdfd.musiclocal.updates.UpdateResult
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.asSharedFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.emitAll
import kotlinx.coroutines.flow.filterNotNull
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

internal enum class LibraryStatus { Loading, PermissionRequired, Error, Ready }

internal data class LibraryResult(val request: LibraryRequest, val content: LibraryContent?, val failed: Boolean = false)
internal data class TrackSelection(val uri: String?, val mediaId: String?, val canSelect: Boolean)
internal data class MixPlaybackState(val category: String? = null, val playing: Boolean = false, val ready: Boolean = false)

internal sealed interface PlaylistDialog {
    data class Pick(val track: LibraryTrack) : PlaylistDialog
    data class Edit(val playlist: LibraryPlaylist? = null, val firstTrack: LibraryTrack? = null) : PlaylistDialog
    data class Delete(val playlist: LibraryPlaylist) : PlaylistDialog
}

@OptIn(ExperimentalCoroutinesApi::class)
internal class LibraryViewModel(application: Application) : AndroidViewModel(application) {
    private val library = (application as MusicLocalApp).library
    private val mutableStatus = MutableStateFlow(LibraryStatus.Loading)
    private val mutableRequest = MutableStateFlow(LibraryRequest())
    private val mutableDialog = MutableStateFlow<PlaylistDialog?>(null)
    private val mutableMessages = MutableSharedFlow<Int>(extraBufferCapacity = 1)
    private val reload = MutableStateFlow(0)
    private var scan: Job? = null
    private val mutableScanning = MutableStateFlow(false)
    val scanning = mutableScanning.asStateFlow()
    private var manualScan = false

    fun refreshManually() {
        if (scan != null) return
        manualScan = true
        refresh()
    }
    private var refreshPending = false
    private var startPlayback: Job? = null

    val status = mutableStatus.asStateFlow()
    val request = mutableRequest.asStateFlow()
    val dialog = mutableDialog.asStateFlow()
    val messages = mutableMessages.asSharedFlow()
    val recentAlbums = library.recentAlbums.stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), emptyList())
    val recent = library.recent.stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), emptyList())
    val playlists = library.playlists.stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), emptyList())
    val playback = PlaybackConnection(application, viewModelScope)
    val playingTrack = playback.state.map { it.currentUri }.distinctUntilChanged()
        .flatMapLatest { uri -> if (uri == null) flowOf(null) else library.playingTrack(uri) }
        .catch { error -> Log.w("MusicLocal", "Could not read the current track", error); emit(null) }
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), null)
    private val profileTransfer = (application as MusicLocalApp).profileTransfer
    private val mutableProfileBusy = MutableStateFlow(false)
    val profileBusy = mutableProfileBusy.asStateFlow()
    private val updates = (application as MusicLocalApp).updates
    private val mutableUpdateResult = MutableStateFlow<UpdateResult?>(null)
    private val mutableCheckingUpdate = MutableStateFlow(false)
    val updateResult = mutableUpdateResult.asStateFlow()
    val checkingUpdate = mutableCheckingUpdate.asStateFlow()
    val preferences = (application as MusicLocalApp).preferences
    val mixes = (application as MusicLocalApp).mixes
    val mixPlayback = playback.state.map {
        MixPlaybackState(it.mixCategory, it.mixCategory != null && it.wantsPlay, it.canSelectTrack)
    }.distinctUntilChanged().stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), MixPlaybackState())
    val selection = playback.state.map {
        TrackSelection(it.currentUri, it.portableMediaId, it.canSelectTrack)
    }.distinctUntilChanged().stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), TrackSelection(null, null, false))

    val result = combine(mutableRequest, reload) { requested, revision -> requested to revision }
        .flatMapLatest { (requested, _) ->
            flow {
                emit(LibraryResult(requested, null))
                if (requested.searching) delay(180)
                emitAll(library.observe(requested).map { LibraryResult(requested, it) })
            }.catch { error ->
                Log.w("MusicLocal", "Could not read the library", error)
                emit(LibraryResult(requested, null, failed = true))
            }
        }.stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), LibraryResult(LibraryRequest(), null))

    fun select(section: LibrarySection) {
        mutableRequest.update { it.copy(section = section, page = LibraryPage.Section(section), query = "") }
    }

    fun search(query: String) {
        mutableRequest.update { it.copy(page = LibraryPage.Section(it.section), query = query) }
    }

    fun sort(sort: TrackSort) {
        mutableRequest.update { it.copy(sort = sort) }
    }

    fun openGroup(kind: GroupKind, group: LibraryGroup) {
        mutableRequest.update { it.copy(page = LibraryPage.Group(kind, group)) }
    }

    fun openPlaylist(playlist: LibraryPlaylist) {
        mutableRequest.update { it.copy(page = LibraryPage.Playlist(playlist.id)) }
    }

    fun back() {
        mutableRequest.update {
            if (it.page !is LibraryPage.Section) it.copy(page = LibraryPage.Section(it.section))
            else it.copy(query = "")
        }
    }

    fun checkUpdates() {
        if (mutableCheckingUpdate.value) return
        mutableCheckingUpdate.value = true
        viewModelScope.launch {
            try {
                mutableUpdateResult.value = updates.check()
            } finally {
                mutableCheckingUpdate.value = false
            }
        }
    }

    suspend fun firstRecapYear() = library.firstRecapYear()
    suspend fun recap(year: Int) = library.recap(year)

    fun importProfile(uri: Uri) = transferProfile {
        profileTransfer.import(uri, getApplication<Application>().getString(R.string.track_unavailable))
    }

    fun exportProfile(uri: Uri) = transferProfile {
        val app = getApplication<Application>()
        profileTransfer.export(uri, app.getString(R.string.unknown_artist), app.getString(R.string.unknown_album))
    }

    private fun transferProfile(action: suspend () -> Unit) {
        if (mutableProfileBusy.value) return
        mutableProfileBusy.value = true
        viewModelScope.launch {
            try {
                action()
                mutableMessages.emit(R.string.profile_done)
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                Log.w("MusicLocal", "Could not transfer the profile", error)
                mutableMessages.emit(R.string.profile_error)
            } finally {
                mutableProfileBusy.value = false
            }
        }
    }

    val scanFolders = library.folders

    fun excludeTrack(track: LibraryTrack) {
        val uri = track.contentUri ?: return
        val rules = preferences.options.value?.scanRules ?: return
        setScanRules(rules.copy(excludedUris = rules.excludedUris + uri))
    }

    fun setScanRules(rules: ScanRules) {
        preferences.setScanRules(rules)
        refresh()
    }

    fun refresh() {
        if (!getApplication<Application>().canReadAudio()) {
            refreshPending = false
            scan?.cancel()
            mutableStatus.value = LibraryStatus.PermissionRequired
            return
        }
        if (scan != null) {
            refreshPending = true
            return
        }
        if (result.value.failed) reload.update { it + 1 }

        val notify = manualScan
        manualScan = false
        mutableScanning.value = true
        scan = viewModelScope.launch(start = CoroutineStart.LAZY) {
            if (mutableStatus.value != LibraryStatus.Ready) mutableStatus.value = LibraryStatus.Loading
            try {
                val changes = library.refresh(preferences.options.filterNotNull().first().scanRules)
                if (notify) {
                    val app = getApplication<Application>()
                    android.widget.Toast.makeText(app, app.getString(R.string.scan_finished_counts, changes.added, changes.updated, changes.removed, changes.unavailable), android.widget.Toast.LENGTH_LONG).show()
                }
                mutableStatus.value = LibraryStatus.Ready
            } catch (error: CancellationException) {
                throw error
            } catch (error: SecurityException) {
                Log.w("MusicLocal", "Audio access was denied during scan", error)
                mutableStatus.value = LibraryStatus.PermissionRequired
            } catch (error: Exception) {
                Log.w("MusicLocal", "Audio library scan failed", error)
                mutableStatus.value = LibraryStatus.Error
            } finally {
                scan = null
                mutableScanning.value = false
                if (refreshPending) {
                    refreshPending = false
                    refresh()
                }
            }
        }
        scan?.start()
    }

    fun play(track: LibraryTrack) {
        val current = result.value
        val tracks = current.content?.tracks ?: return
        if (current.request != mutableRequest.value) return
        playFrom(track, tracks)
    }

    fun playRecent(track: LibraryTrack) = playFrom(track, recent.value)

    fun playAlbum(group: LibraryGroup) {
        startPlayback?.cancel()
        val originatingRequest = request.value
        startPlayback = viewModelScope.launch {
            try {
                val tracks = library.tracksInAlbum(group)
                val uri = tracks.firstNotNullOfOrNull { it.contentUri } ?: return@launch
                playQueue(uri, tracks, originatingRequest, shuffle = false)
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                Log.w("MusicLocal", "Could not read album tracks", error)
                mutableMessages.emit(R.string.library_error)
            }
        }
    }

    fun playPlaylist(shuffle: Boolean) {
        val current = result.value
        if (current.request != request.value) return
        val tracks = current.content?.tracks.orEmpty()
        if (shuffle) {
            tracks.filter { it.contentUri != null }.randomOrNull()?.let { playFrom(it, tracks, shuffle = true) }
        } else {
            tracks.firstOrNull { it.contentUri != null }?.let { playFrom(it, tracks, shuffle = false) }
        }
    }

    private fun playFrom(track: LibraryTrack, tracks: List<LibraryTrack>, shuffle: Boolean? = null) {
        val uri = track.contentUri ?: return
        val requestAtStart = mutableRequest.value
        startPlayback?.cancel()
        startPlayback = viewModelScope.launch { playQueue(uri, tracks, requestAtStart, shuffle) }
    }

    private suspend fun playQueue(
        uri: String,
        tracks: List<LibraryTrack>,
        originatingRequest: LibraryRequest,
        shuffle: Boolean?,
    ) {
        val (items, index) = withContext(Dispatchers.Default) {
            val songs = tracks.filter { it.contentUri != null }.distinctBy { it.contentUri }
            val index = songs.indexOfFirst { it.contentUri == uri }
            songs.map {
                QueueTrack(checkNotNull(it.contentUri), it.title, it.artist, it.mediaId, it.album).mediaItem()
            } to index
        }
        if (index >= 0 && originatingRequest == request.value && getApplication<Application>().canReadAudio()) {
            playback.play(items, index, shuffle)
        }
    }

    fun playMix(category: String) {
        if (!getApplication<Application>().canReadAudio()) return
        startPlayback?.cancel()
        playback.playMix(category)
    }

    fun toggleFavorite(track: LibraryTrack) = updateLibrary { library.toggleFavorite(track) }

    fun showDialog(dialog: PlaylistDialog?) {
        mutableDialog.value = dialog
    }

    fun savePlaylist(edit: PlaylistDialog.Edit, name: String) {
        showDialog(null)
        updateLibrary {
            if (edit.playlist == null) library.createPlaylist(name, edit.firstTrack)
            else library.renamePlaylist(edit.playlist.id, name)
        }
    }

    fun deletePlaylist(playlist: LibraryPlaylist) {
        showDialog(null)
        updateLibrary {
            library.deletePlaylist(playlist.id)
            if (mutableRequest.value.page == LibraryPage.Playlist(playlist.id)) back()
        }
    }

    fun addToPlaylist(playlist: LibraryPlaylist, track: LibraryTrack) {
        showDialog(null)
        updateLibrary {
            val added = library.addToPlaylist(playlist.id, track)
            mutableMessages.emit(if (added) R.string.track_added else R.string.track_already_saved)
        }
    }

    fun removeFromPlaylist(id: String, track: LibraryTrack) =
        updateLibrary { library.removeFromPlaylist(id, track) }

    fun moveInPlaylist(id: String, track: LibraryTrack, up: Boolean) =
        updateLibrary { library.moveInPlaylist(id, track, up) }

    private fun updateLibrary(action: suspend () -> Unit) {
        viewModelScope.launch {
            try {
                action()
            } catch (error: CancellationException) {
                throw error
            } catch (error: RuntimeException) {
                Log.w("MusicLocal", "Could not update user library", error)
                mutableMessages.emit(R.string.save_library_error)
            }
        }
    }

    override fun onCleared() {
        playback.release()
    }
}
