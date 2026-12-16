package io.github.andreyfdfd.musiclocal.ui

import android.content.ContentResolver
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import androidx.core.net.toUri
import io.github.andreyfdfd.musiclocal.MotionMode
import io.github.andreyfdfd.musiclocal.R
import io.github.andreyfdfd.musiclocal.lyrics.LyricLine
import io.github.andreyfdfd.musiclocal.lyrics.activeLine
import io.github.andreyfdfd.musiclocal.lyrics.parseLyrics
import io.github.andreyfdfd.musiclocal.lyrics.readEmbeddedLyrics
import io.github.andreyfdfd.musiclocal.playback.PlaybackState
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.ByteArrayOutputStream
import java.io.IOException
import java.nio.ByteBuffer
import java.nio.charset.CharacterCodingException

private data class LyricsFile(val track: String, val document: Uri)

@Composable
internal fun LyricsDialog(
    playback: PlaybackState,
    motion: MotionMode?,
    onSeek: (Long) -> Unit,
    onClose: () -> Unit,
) {
    var selection by remember { mutableStateOf<LyricsFile?>(null) }
    var requestedFor by remember { mutableStateOf<String?>(null) }
    val track = playback.portableMediaId ?: playback.currentUri
    val launcher = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null && requestedFor == track && track != null) selection = LyricsFile(track, uri)
    }
    val resolver = LocalContext.current.contentResolver
    val document = selection?.takeIf { it.track == track }?.document
    val source = document ?: playback.currentUri?.toUri()
    val result by produceState<Pair<Uri, Result<List<LyricLine>>>?>(null, source, document) {
        value = source?.let { uri ->
            val lines = try {
                Result.success(withContext(Dispatchers.IO) {
                    if (document != null) {
                        readLyrics(resolver, uri)
                    } else {
                        resolver.openInputStream(uri)?.use(::readEmbeddedLyrics)?.let(::parseLyrics).orEmpty()
                    }
                })
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                Result.failure(error)
            }
            uri to lines
        }
    }

    AlertDialog(
        onDismissRequest = onClose,
        title = { Text(stringResource(R.string.lyrics)) },
        text = {
            val current = result?.takeIf { it.first == source }?.second
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                when {
                    source == null -> Text(stringResource(R.string.lyrics_prompt))
                    current == null -> LinearProgressIndicator()
                    document == null && current.getOrNull().isNullOrEmpty() -> Text(stringResource(R.string.lyrics_prompt))
                    current.isFailure -> Text(stringResource(R.string.lyrics_error))
                    current.getOrThrow().isEmpty() -> Text(stringResource(R.string.lyrics_empty))
                    else -> LyricsLines(current.getOrThrow(), playback, motion, onSeek)
                }
            }
        },
        confirmButton = {
            TextButton(onClick = {
                requestedFor = track
                launcher.launch(arrayOf("*/*"))
            }) { Text(stringResource(R.string.lyrics_open)) }
        },
        dismissButton = { TextButton(onClick = onClose) { Text(stringResource(R.string.cancel)) } },
    )
}

@Composable
private fun LyricsLines(
    lines: List<LyricLine>,
    playback: PlaybackState,
    motion: MotionMode?,
    onSeek: (Long) -> Unit,
) {
    val scroll = rememberLazyListState()
    val active = lines.activeLine(playback.positionMs)
    LaunchedEffect(lines, active, motion) {
        if (active >= 0) {
            val index = (active - 2).coerceAtLeast(0)
            if (motion == MotionMode.Full) scroll.animateScrollToItem(index) else scroll.scrollToItem(index)
        }
    }
    LazyColumn(state = scroll, modifier = Modifier.heightIn(max = 340.dp)) {
        itemsIndexed(lines, key = { index, _ -> index }) { index, line ->
            val time = line.timeMs
            Text(
                line.text,
                color = if (index == active) LunarFlow.accent else LunarFlow.foreground,
                modifier = Modifier.then(
                    if (time != null && playback.canSeek) Modifier.clickable { onSeek(time) } else Modifier
                ).padding(vertical = 8.dp),
            )
        }
    }
}

private fun readLyrics(resolver: ContentResolver, uri: Uri): List<LyricLine> {
    val bytes = resolver.openInputStream(uri)?.use { input ->
        val output = ByteArrayOutputStream()
        val buffer = ByteArray(4096)
        var size = input.read(buffer)
        while (size != -1) {
            if (output.size() + size > 512 * 1024) throw IOException("Lyrics file exceeds the size limit")
            output.write(buffer, 0, size)
            size = input.read(buffer)
        }
        output.toByteArray()
    } ?: throw IOException("Lyrics file is unavailable")
    val text = try {
        Charsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(bytes)).toString()
    } catch (_: CharacterCodingException) {
        bytes.toString(charset("windows-1251"))
    }
    return parseLyrics(text)
}
