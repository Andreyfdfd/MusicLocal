package io.github.andreyfdfd.musiclocal.playback

import android.util.AtomicFile
import android.util.Log
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import java.io.File
import java.io.FileNotFoundException
import java.io.IOException

/**
 * App-scoped writer so that a final service checkpoint can finish after the service is released.
 * The mutex serializes restore and queued writes across service instances in this process.
 */
internal class PlaybackStore(file: File) {
    private val file = AtomicFile(file)
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)
    private val lock = Mutex()
    private var persisted: SavedQueue? = null

    suspend fun load(): SavedQueue? = lock.withLock {
        withContext(Dispatchers.IO) {
            try {
                QueueCodec.decode(file.readFully()).also { persisted = it }
            } catch (_: FileNotFoundException) {
                null
            } catch (error: IOException) {
                Log.w("MusicLocal", "Could not read playback queue", error)
                null
            } catch (error: IllegalArgumentException) {
                Log.w("MusicLocal", "Invalid playback queue", error)
                null
            }
        }
    }

    fun save(snapshot: SavedQueue) {
        scope.launch {
            lock.withLock {
                if (snapshot == persisted) return@withLock
                withContext(Dispatchers.IO) {
                    try {
                        val output = file.startWrite()
                        try {
                            output.write(QueueCodec.encode(snapshot))
                            file.finishWrite(output)
                            persisted = snapshot
                        } catch (error: IOException) {
                            file.failWrite(output)
                            throw error
                        }
                    } catch (error: IOException) {
                        Log.w("MusicLocal", "Could not save playback queue", error)
                    }
                }
            }
        }
    }
}
