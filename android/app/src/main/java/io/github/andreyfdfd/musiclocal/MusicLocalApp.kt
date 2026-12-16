package io.github.andreyfdfd.musiclocal

import android.app.Application
import android.util.Log
import androidx.room.Room
import io.github.andreyfdfd.musiclocal.library.AudioLibrary
import io.github.andreyfdfd.musiclocal.mix.MixCatalog
import io.github.andreyfdfd.musiclocal.playback.PlaybackStore
import io.github.andreyfdfd.musiclocal.storage.LibraryDatabase
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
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

    internal val library by lazy {
        val database = Room.databaseBuilder(this, LibraryDatabase::class.java, "library.db").build()
        AudioLibrary(this, database.tracks(), database.browse(), database.userLibrary())
    }
}
