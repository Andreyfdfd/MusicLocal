package io.github.andreyfdfd.musiclocal

import android.app.Application
import android.util.Log
import androidx.room.Room
import io.github.andreyfdfd.musiclocal.library.AudioLibrary
import io.github.andreyfdfd.musiclocal.mix.MixCatalog
import io.github.andreyfdfd.musiclocal.playback.PlaybackStore
import io.github.andreyfdfd.musiclocal.profile.ProfileTransfer
import io.github.andreyfdfd.musiclocal.storage.LibraryDatabase
import io.github.andreyfdfd.musiclocal.updates.AndroidUpdates
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import io.github.andreyfdfd.musiclocal.storage.ListeningSession
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.stateIn
import java.io.File

class MusicLocalApp : Application() {
    internal val playbackStore by lazy { PlaybackStore(File(noBackupFilesDir, "playback-queue.json")) }
    private val catalogScope = CoroutineScope(SupervisorJob() + Dispatchers.Default)

    internal val preferences by lazy { LunarPreferences(this, catalogScope) }

    internal val mixes: StateFlow<MixCatalog?> by lazy {
        library.mixes.catch { error ->
            Log.w("MusicLocal", "Could not read Lunar Mix catalog", error)
        }.stateIn(catalogScope, SharingStarted.WhileSubscribed(5_000, 0), null)
    }

    private val database by lazy { Room.databaseBuilder(this, LibraryDatabase::class.java, "library.db").build() }
    internal val updates = AndroidUpdates(BuildConfig.VERSION_NAME)
    internal val profileTransfer by lazy { ProfileTransfer(database, contentResolver) }
    private val historyScope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)
    private val historyWrites = Mutex()
    internal val library by lazy {
        AudioLibrary(this, database.tracks(), database.browse(), database.userLibrary(), database.history())
    }

    internal fun saveListeningSession(session: ListeningSession) {
        historyScope.launch {
            historyWrites.withLock {
                try {
                    database.history().save(session)
                } catch (error: CancellationException) {
                    throw error
                } catch (error: Exception) {
                    Log.w("MusicLocal", "Could not write listening history", error)
                }
            }
        }
    }
}
