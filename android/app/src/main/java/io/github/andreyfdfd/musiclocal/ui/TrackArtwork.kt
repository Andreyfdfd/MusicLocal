package io.github.andreyfdfd.musiclocal.ui

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.media.MediaMetadataRetriever
import android.util.LruCache
import androidx.compose.foundation.Image
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.produceState
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.core.net.toUri
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withPermit
import kotlinx.coroutines.withContext

private object ArtworkCache {
    private const val byteLimit = 12 * 1024 * 1024
    private val images = object : LruCache<String, Bitmap>(byteLimit) {
        override fun sizeOf(key: String, value: Bitmap): Int = value.allocationByteCount
    }
    private val missing = LruCache<String, Boolean>(512)
    private val reads = Semaphore(2)

    fun clear() {
        images.evictAll()
        missing.evictAll()
    }

    suspend fun load(context: Context, uri: String, mediaId: String?, maxEdge: Int): Bitmap? =
        withContext(Dispatchers.IO) {
            val key = "${mediaId ?: uri}:$maxEdge"
            reads.withPermit {
                images.get(key)?.let { return@withPermit it }
                if (missing.get(key) == true) return@withPermit null
                val bytes = try {
                    val retriever = MediaMetadataRetriever()
                    try {
                        retriever.setDataSource(context, uri.toUri())
                        retriever.embeddedPicture
                    } finally {
                        retriever.release()
                    }
                } catch (_: RuntimeException) {
                    return@withPermit null
                } catch (_: java.io.IOException) {
                    return@withPermit null
                }
                if (bytes == null || bytes.size > byteLimit) {
                    missing.put(key, true)
                    return@withPermit null
                }
                val options = BitmapFactory.Options().apply { inJustDecodeBounds = true }
                BitmapFactory.decodeByteArray(bytes, 0, bytes.size, options)
                val imageEdge = maxOf(options.outWidth, options.outHeight)
                if (imageEdge <= 0) {
                    missing.put(key, true)
                    return@withPermit null
                }
                var sample = 1
                while (imageEdge / sample > maxEdge * 2) sample *= 2
                options.inJustDecodeBounds = false
                options.inSampleSize = sample
                val bitmap = BitmapFactory.decodeByteArray(bytes, 0, bytes.size, options)
                if (bitmap == null) missing.put(key, true) else images.put(key, bitmap)
                bitmap
            }
        }
}

internal fun clearCoverCache() = ArtworkCache.clear()

@Composable
internal fun TrackArtwork(
    uri: String?,
    mediaId: String?,
    modifier: Modifier,
    maxEdge: Int,
    fallback: @Composable () -> Unit,
) {
    val context = LocalContext.current.applicationContext
    key(uri, mediaId, maxEdge) {
        val art by produceState<Bitmap?>(null) {
            value = uri?.let { ArtworkCache.load(context, it, mediaId, maxEdge) }
        }
        val bitmap = art
        if (bitmap == null) fallback() else Image(
            bitmap = bitmap.asImageBitmap(),
            contentDescription = null,
            modifier = modifier,
            contentScale = ContentScale.Crop,
        )
    }
}
