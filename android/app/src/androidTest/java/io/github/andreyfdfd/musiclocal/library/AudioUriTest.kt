package io.github.andreyfdfd.musiclocal.library

import android.content.ContentProvider
import android.content.ContentResolver
import android.content.ContentValues
import android.content.pm.ProviderInfo
import android.content.res.AssetFileDescriptor
import android.database.Cursor
import android.net.Uri
import android.os.ParcelFileDescriptor
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.filters.SdkSuppress
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File
import java.io.FileNotFoundException

@RunWith(AndroidJUnit4::class)
@SdkSuppress(minSdkVersion = 29)
class AudioUriTest {
    private val instrumentation = InstrumentationRegistry.getInstrumentation()
    private val uri = Uri.parse("content://fixture/audio")

    @Test
    fun androidUriMatchesSharedWindowsVectorsIncludingOffsetAssets() {
        val file = File.createTempFile("media-fixture", ".bin", instrumentation.targetContext.cacheDir)
        try {
            val fixture = instrumentation.context.assets.open("media-id-vectors.tsv")
                .bufferedReader().use { it.readLines() }
            for (vector in fixture.filter(String::isNotBlank)) {
                val (length, expected) = vector.split('\t')
                val size = length.toInt()
                val audio = ByteArray(size) { ((it * 73) xor (it shr 4) xor (it shr 13)).toByte() }
                val offset = 17L
                file.writeBytes(ByteArray(offset.toInt()) + audio + byteArrayOf(11, 22))
                val resolver = resolver { descriptor(file, offset, size.toLong()) }
                assertEquals("Fixture of $size bytes", AudioIdentity.Identified(expected), resolver.identifyAudio(uri))
            }
        } finally {
            file.delete()
        }
    }

    @Test
    fun shortReadAndNonSeekableProviderDoNotProduceHashes() {
        val file = File.createTempFile("short-media", ".bin", instrumentation.targetContext.cacheDir)
        try {
            file.writeBytes(byteArrayOf(1, 2, 3))
            assertEquals(AudioIdentity.Unreadable, resolver { descriptor(file, 0, 10) }.identifyAudio(uri))
            val pipe = resolver {
                val (read, write) = ParcelFileDescriptor.createPipe()
                write.close()
                AssetFileDescriptor(read, 0, 8)
            }
            assertEquals(AudioIdentity.Unreadable, pipe.identifyAudio(uri))
        } finally {
            file.delete()
        }
    }

    @Test
    fun deniedOrMissingUrisCannotBeOpened() {
        val denied = resolver { throw SecurityException("fixture access denied") }
        assertEquals(AudioIdentity.AccessDenied, denied.identifyAudio(uri))
        assertFalse(denied.canOpenAudio(uri))
        val missing = resolver { throw FileNotFoundException("fixture removed") }
        assertEquals(AudioIdentity.Unreadable, missing.identifyAudio(uri))
        assertFalse(missing.canOpenAudio(uri))
    }

    private fun resolver(open: () -> AssetFileDescriptor): ContentResolver {
        val provider = object : ContentProvider() {
            override fun onCreate() = true
            override fun getType(uri: Uri): String? = null
            override fun insert(uri: Uri, values: ContentValues?): Uri? = null
            override fun delete(uri: Uri, selection: String?, selectionArgs: Array<out String>?) = 0
            override fun update(uri: Uri, values: ContentValues?, selection: String?, selectionArgs: Array<out String>?) = 0
            override fun query(
                uri: Uri,
                projection: Array<out String>?,
                selection: String?,
                selectionArgs: Array<out String>?,
                sortOrder: String?,
            ): Cursor? = null

            override fun openAssetFile(uri: Uri, mode: String): AssetFileDescriptor = open()
        }
        provider.attachInfo(instrumentation.targetContext, ProviderInfo().apply { authority = "fixture" })
        return ContentResolver.wrap(provider)
    }

    private fun descriptor(file: File, offset: Long, length: Long) =
        AssetFileDescriptor(ParcelFileDescriptor.open(file, ParcelFileDescriptor.MODE_READ_ONLY), offset, length)
}
