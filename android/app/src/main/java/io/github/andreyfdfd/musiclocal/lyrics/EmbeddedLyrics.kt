package io.github.andreyfdfd.musiclocal.lyrics

import java.io.InputStream
import java.nio.charset.Charset

private const val maxTagBytes = 1024 * 1024

internal fun readEmbeddedLyrics(input: InputStream): String? {
    val header = input.readExactly(10) ?: return null
    if (!header.copyOfRange(0, 3).contentEquals(byteArrayOf(73, 68, 51))) return null
    val version = header[3].toInt()
    if (version !in 3..4 || header[5].toInt() != 0) return null
    val bytes = frameSize(header, 6, syncSafe = true)
    if (bytes !in 10..maxTagBytes) return null
    val tag = input.readExactly(bytes) ?: return null
    var offset = 0
    while (offset + 10 <= tag.size && tag[offset] != 0.toByte()) {
        val size = frameSize(tag, offset + 4, syncSafe = version == 4)
        val start = offset + 10
        if (size <= 0 || size > tag.size - start) return null
        val id = tag.decodeToString(offset, offset + 4)
        if (id == "USLT" && tag[offset + 8] == 0.toByte() && tag[offset + 9] == 0.toByte()) {
            decodeUntimedLyrics(tag, start, start + size)?.let { return it }
        }
        offset = start + size
    }
    return null
}

private fun frameSize(source: ByteArray, offset: Int, syncSafe: Boolean): Int {
    var size = 0L
    for (index in offset until offset + 4) {
        val byte = source[index].toInt() and 0xFF
        if (syncSafe && byte > 127) return -1
        size = (size shl (if (syncSafe) 7 else 8)) or byte.toLong()
    }
    return if (size <= maxTagBytes) size.toInt() else -1
}

private fun decodeUntimedLyrics(tag: ByteArray, start: Int, end: Int): String? {
    if (end - start < 5) return null
    val encoding = tag[start].toInt()
    val charset = when (encoding) {
        0 -> Charsets.ISO_8859_1
        1 -> Charsets.UTF_16
        2 -> Charsets.UTF_16BE
        3 -> Charsets.UTF_8
        else -> return null
    }
    val delimiterSize = if (encoding in 1..2) 2 else 1
    val description = start + 4
    var pos = description
    while (pos + delimiterSize <= end) {
        val delimiter = tag[pos] == 0.toByte() && (delimiterSize == 1 || tag[pos + 1] == 0.toByte())
        if (delimiter) {
            val textStart = pos + delimiterSize
            val lyricsCharset = if (encoding == 1) utf16LyricsCharset(tag, description, textStart, end) else charset
            return String(tag, textStart, end - textStart, lyricsCharset)
                .trim('\u0000', '\uFEFF', '\n', '\r').takeIf { it.isNotBlank() }
        }
        pos += delimiterSize
    }
    return null
}

private fun utf16LyricsCharset(tag: ByteArray, description: Int, start: Int, end: Int): Charset {
    val littleEndian = 0xFF.toByte() to 0xFE.toByte()
    val bigEndian = littleEndian.second to littleEndian.first
    if (start + 1 < end) {
        val marker = tag[start] to tag[start + 1]
        if (marker == littleEndian || marker == bigEndian) return Charsets.UTF_16
    }
    return if (tag[description] to tag[description + 1] == littleEndian) Charsets.UTF_16LE else Charsets.UTF_16BE
}

private fun InputStream.readExactly(length: Int): ByteArray? {
    val buffer = ByteArray(length)
    var offset = 0
    while (offset < length) {
        val actual = read(buffer, offset, length - offset)
        if (actual <= 0) return null
        offset += actual
    }
    return buffer
}
