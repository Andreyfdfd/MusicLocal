package io.github.andreyfdfd.musiclocal.library

import android.content.ContentResolver
import android.net.Uri
import android.system.ErrnoException
import android.system.Os
import java.io.EOFException
import java.io.IOException
import java.nio.ByteBuffer
import java.security.MessageDigest

internal const val SAMPLE_BYTES = 32_768

/** readAt fills the requested portion or throws. Offsets are relative to the audio asset. */
internal fun sampleMediaId(
    size: Long,
    readAt: (offset: Long, buffer: ByteArray, length: Int) -> Unit,
): String {
    require(size >= 0)
    val digest = MessageDigest.getInstance("SHA-256")
    digest.update(ByteBuffer.allocate(Long.SIZE_BYTES).putLong(size).array())
    val buffer = ByteArray(SAMPLE_BYTES)

    fun sample(offset: Long, length: Int) {
        readAt(offset, buffer, length)
        digest.update(buffer, 0, length)
    }

    if (size <= 3L * SAMPLE_BYTES) {
        var offset = 0L
        while (offset < size) {
            val length = minOf(SAMPLE_BYTES.toLong(), size - offset).toInt()
            sample(offset, length)
            offset += length
        }
    } else {
        val last = size - SAMPLE_BYTES
        sample(0, SAMPLE_BYTES)
        sample(last / 2, SAMPLE_BYTES)
        sample(last, SAMPLE_BYTES)
    }

    return "sha256-sample-v1:" + digest.digest().toHexString()
}

internal sealed interface AudioIdentity {
    data class Identified(val mediaId: String) : AudioIdentity
    data object AccessDenied : AudioIdentity
    data object Unreadable : AudioIdentity
}

/** Runs on a worker thread. Providers that cannot support positional reads stay unresolved. */
internal fun ContentResolver.identifyAudio(uri: Uri): AudioIdentity {
    return try {
        val asset = openAssetFileDescriptor(uri, "r") ?: return AudioIdentity.Unreadable
        asset.use {
            val start = it.startOffset
            val descriptor = it.parcelFileDescriptor
            val statSize = descriptor.statSize
            val length = if (it.declaredLength >= 0) it.declaredLength else statSize
            if (length < 0 || start < 0 || start > Long.MAX_VALUE - length) {
                return AudioIdentity.Unreadable
            }

            val id = sampleMediaId(length) { offset, bytes, count ->
                var filled = 0
                while (filled < count) {
                    val read = Os.pread(descriptor.fileDescriptor, bytes, filled, count - filled, start + offset + filled)
                    if (read <= 0) throw EOFException("Incomplete audio sample")
                    filled += read
                }
            }
            if (statSize >= 0 && (start + length > statSize || descriptor.statSize != statSize)) {
                return AudioIdentity.Unreadable
            }
            AudioIdentity.Identified(id)
        }
    } catch (_: SecurityException) {
        AudioIdentity.AccessDenied
    } catch (_: IOException) {
        AudioIdentity.Unreadable
    } catch (_: ErrnoException) {
        AudioIdentity.Unreadable
    }
}

internal fun ContentResolver.canOpenAudio(uri: Uri): Boolean =
    try {
        openAssetFileDescriptor(uri, "r")?.use { true } ?: false
    } catch (_: IOException) {
        false
    } catch (_: SecurityException) {
        false
    }
