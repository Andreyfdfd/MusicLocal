package io.github.andreyfdfd.musiclocal.lyrics

internal data class LyricLine(val timeMs: Long?, val text: String)

internal fun parseLyrics(text: String): List<LyricLine> {
    val clock = Regex("""\[(\d{1,5}):([0-5]\d)(?:[.:](\d{1,3}))?]""")
    val offsetTag = Regex("""(?im)^\s*\[offset:([+-]?\d{1,9})]\s*$""")
    val offset = offsetTag.find(text)?.groupValues?.get(1)?.toLongOrNull() ?: 0L
    val plain = mutableListOf<LyricLine>()
    val timed = mutableListOf<LyricLine>()
    for (line in text.removePrefix("\uFEFF").lineSequence()) {
        val input = line.trimStart()
        var stamp = clock.matchAt(input, 0)
        if (stamp == null) {
            if (line.isNotBlank()) plain += LyricLine(null, line)
            continue
        }
        val times = mutableListOf<Long>()
        var lyricStart = 0
        while (stamp != null) {
            val (minutes, seconds, fraction) = stamp.destructured
            val milliseconds = fraction.padEnd(3, '0').toLong()
            val time = minutes.toLong() * 60_000 + seconds.toLong() * 1_000 + milliseconds
            times += (time + offset).coerceAtLeast(0)
            lyricStart = stamp.range.last + 1
            stamp = clock.matchAt(input, lyricStart)
        }
        val lyric = input.substring(lyricStart).trim()
        for (time in times) timed += LyricLine(time, lyric)
    }
    return if (timed.isEmpty()) plain else timed.sortedBy { it.timeMs }
}

internal fun List<LyricLine>.activeLine(positionMs: Long): Int {
    if (firstOrNull()?.timeMs == null) return -1
    var low = 0
    var high = size
    while (low < high) {
        val middle = (low + high) ushr 1
        if (checkNotNull(this[middle].timeMs) <= positionMs) low = middle + 1 else high = middle
    }
    return low - 1
}
