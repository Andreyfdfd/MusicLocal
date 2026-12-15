package io.github.andreyfdfd.musiclocal

import android.app.Application
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.provider.Settings
import android.util.Log
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import io.github.andreyfdfd.musiclocal.library.audioPermission
import io.github.andreyfdfd.musiclocal.library.canReadAudio
import io.github.andreyfdfd.musiclocal.playback.PlaybackConnection
import io.github.andreyfdfd.musiclocal.storage.LocalTrack
import io.github.andreyfdfd.musiclocal.ui.LibraryStatus
import io.github.andreyfdfd.musiclocal.ui.LunarFlowTheme
import io.github.andreyfdfd.musiclocal.ui.MusicHome
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

class MainActivity : ComponentActivity() {
    private val model by viewModels<HomeViewModel>()
    private val requestAudio = registerForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        if (granted) model.playback.requestRestore()
        model.refresh()
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge(SystemBarStyle.dark(0), SystemBarStyle.dark(0))
        setContent {
            val status = model.status.collectAsStateWithLifecycle().value
            val tracks = model.tracks.collectAsStateWithLifecycle().value
            val playback = model.playback.state.collectAsStateWithLifecycle().value
            LunarFlowTheme {
                MusicHome(
                    status = status,
                    tracks = tracks,
                    playback = playback,
                    onPermission = { requestAudio.launch(audioPermission) },
                    onSettings = ::openSettings,
                    onRefresh = model::refresh,
                    onPlay = { model.playback.play(tracks, it) },
                    onToggle = model.playback::toggle,
                    onPrevious = { model.playback.previous() },
                    onNext = { model.playback.next() },
                    onShuffle = model.playback::toggleShuffle,
                    onRepeat = model.playback::cycleRepeat,
                )
            }
        }
    }

    override fun onResume() {
        super.onResume()
        model.playback.connect()
        model.refresh()
    }

    override fun onStart() {
        super.onStart()
        model.playback.setVisible(true)
    }

    override fun onStop() {
        model.playback.setVisible(false)
        super.onStop()
    }

    private fun openSettings() {
        val uri = Uri.fromParts("package", packageName, null)
        startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, uri))
    }
}

internal class HomeViewModel(application: Application) : AndroidViewModel(application) {
    private val library = (application as MusicLocalApp).library
    private val mutableStatus = MutableStateFlow(LibraryStatus.Loading)
    private var scan: Job? = null

    val status = mutableStatus.asStateFlow()
    val tracks = library.tracks.stateIn(viewModelScope, SharingStarted.Lazily, emptyList<LocalTrack>())
    val playback = PlaybackConnection(application, viewModelScope)

    fun refresh() {
        if (!getApplication<Application>().canReadAudio()) {
            scan?.cancel()
            mutableStatus.value = LibraryStatus.PermissionRequired
            return
        }
        if (scan?.isActive == true) return

        scan = viewModelScope.launch {
            if (mutableStatus.value != LibraryStatus.Ready) {
                mutableStatus.value = LibraryStatus.Loading
            }
            try {
                library.refresh()
                mutableStatus.value = LibraryStatus.Ready
            } catch (error: CancellationException) {
                throw error
            } catch (error: SecurityException) {
                Log.w("MusicLocal", "Audio access was denied during scan", error)
                mutableStatus.value = LibraryStatus.PermissionRequired
            } catch (error: RuntimeException) {
                Log.w("MusicLocal", "Audio library scan failed", error)
                mutableStatus.value = LibraryStatus.Error
            }
        }
    }

    override fun onCleared() {
        playback.release()
    }
}
