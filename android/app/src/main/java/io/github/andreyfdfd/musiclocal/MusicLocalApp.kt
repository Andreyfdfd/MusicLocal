package io.github.andreyfdfd.musiclocal

import android.app.Application
import androidx.room.Room
import io.github.andreyfdfd.musiclocal.library.AudioLibrary
import io.github.andreyfdfd.musiclocal.storage.LibraryDatabase

class MusicLocalApp : Application() {
    val library by lazy {
        val database = Room.databaseBuilder(this, LibraryDatabase::class.java, "library.db").build()
        AudioLibrary(contentResolver, database.tracks())
    }
}
