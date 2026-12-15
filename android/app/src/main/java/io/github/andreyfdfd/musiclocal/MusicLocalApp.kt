package io.github.andreyfdfd.musiclocal

import android.app.Application
import androidx.room.Room
import io.github.andreyfdfd.musiclocal.library.AudioLibrary
import io.github.andreyfdfd.musiclocal.playback.PlaybackStore
import io.github.andreyfdfd.musiclocal.storage.LibraryDatabase
import java.io.File

class MusicLocalApp : Application() {
    internal val playbackStore by lazy { PlaybackStore(File(noBackupFilesDir, "playback-queue.json")) }

    internal val library by lazy {
        val database = Room.databaseBuilder(this, LibraryDatabase::class.java, "library.db").build()
        AudioLibrary(this, database.tracks(), database.browse(), database.userLibrary())
    }
}
