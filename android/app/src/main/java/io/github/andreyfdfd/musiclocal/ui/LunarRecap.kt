package io.github.andreyfdfd.musiclocal.ui

import androidx.compose.animation.Crossfade
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.FilterChip
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.BlendMode
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.repeatOnLifecycle
import io.github.andreyfdfd.musiclocal.LunarToggle
import io.github.andreyfdfd.musiclocal.MotionMode
import io.github.andreyfdfd.musiclocal.R
import io.github.andreyfdfd.musiclocal.library.LibraryViewModel
import io.github.andreyfdfd.musiclocal.recap.RecapRank
import io.github.andreyfdfd.musiclocal.recap.RecapResult
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.delay
import java.time.LocalDate
import java.time.format.DateTimeFormatter

private val scenes = listOf(
    R.string.recap_intro, R.string.recap_time, R.string.recap_universe,
    R.string.recap_top_track, R.string.recap_top_tracks, R.string.recap_top_artist,
    R.string.recap_top_artists, R.string.recap_top_albums, R.string.genres,
    R.string.recap_activity, R.string.recap_discoveries, R.string.recap_portrait, R.string.recap_final,
)

@Composable
internal fun LunarRecap(model: LibraryViewModel, motion: MotionMode?, onClose: () -> Unit) {
    val currentYear = LocalDate.now().year
    var year by rememberSaveable { mutableIntStateOf(currentYear) }
    var scene by rememberSaveable { mutableIntStateOf(0) }
    val options by model.preferences.options.collectAsStateWithLifecycle()
    val auto = options?.get(LunarToggle.RecapAuto) == true
    var replay by rememberSaveable { mutableIntStateOf(0) }
    val earliest by produceState(currentYear, model) {
        try {
            value = model.firstRecapYear()?.coerceAtMost(currentYear) ?: currentYear
        } catch (error: CancellationException) {
            throw error
        } catch (_: Exception) {
            value = currentYear
        }
    }

    key(year) {
        val result by produceState<Result<RecapResult>?>(null, model) {
            value = try {
                Result.success(model.recap(year))
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                Result.failure(error)
            }
        }
        val stats = result?.getOrNull()
        val lifecycle = LocalLifecycleOwner.current.lifecycle
        LaunchedEffect(lifecycle, scene, auto, stats, replay) {
            if (auto && stats != null && stats.milliseconds > 0 && scene < scenes.lastIndex) {
                lifecycle.repeatOnLifecycle(Lifecycle.State.STARTED) {
                    delay(6_000)
                    scene++
                }
            }
        }
        Dialog(onDismissRequest = onClose, properties = DialogProperties(usePlatformDefaultWidth = false, decorFitsSystemWindows = false)) {
            Surface(color = LunarFlow.deepBackground, modifier = Modifier.fillMaxSize()) {
                Column(Modifier.fillMaxSize().safeDrawingPadding().padding(16.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(
                            stringResource(R.string.recap), style = MaterialTheme.typography.titleLarge,
                            modifier = Modifier.weight(1f),
                        )
                        GlyphButton(Glyph.Close, stringResource(R.string.back), onClose)
                    }
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        GlyphButton(Glyph.Back, stringResource(R.string.recap_previous_year), {
                            year--; scene = 0
                        }, enabled = year > earliest)
                        Text(year.toString(), style = MaterialTheme.typography.titleLarge)
                        GlyphButton(Glyph.Forward, stringResource(R.string.recap_next_year), {
                            year++; scene = 0
                        }, enabled = year < currentYear)
                    }
                    when {
                        result == null -> LinearProgressIndicator(Modifier.fillMaxWidth())
                        stats == null -> Text(stringResource(R.string.library_error))
                        stats.milliseconds == 0L -> {
                            LunarCat()
                            Text(stringResource(R.string.recap_empty))
                        }
                        else -> {
                            Box(Modifier.weight(1f).fillMaxWidth()) {
                                LunarBackground(options, Modifier.matchParentSize())
                                BoxWithConstraints(Modifier.matchParentSize()) {
                                    Image(
                                        painterResource(R.drawable.local_music_moon), null,
                                        Modifier.align(Alignment.BottomEnd)
                                            .size(minOf(maxWidth * 0.78f, maxHeight * 0.7f, 340.dp))
                                            .graphicsLayer { blendMode = BlendMode.Screen; alpha = 0.26f },
                                    )
                                }
                                Crossfade(
                                    targetState = scene,
                                    modifier = Modifier.fillMaxSize(),
                                    animationSpec = tween(if (motion == MotionMode.Full) 300 else 0),
                                    label = "Recap scene",
                                ) { index ->
                                    key(index, replay) {
                                        Column(
                                            Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).padding(vertical = 12.dp),
                                            verticalArrangement = Arrangement.spacedBy(12.dp),
                                        ) {
                                            Text(stringResource(scenes[index]), style = MaterialTheme.typography.headlineLarge)
                                            RecapScene(index, stats)
                                        }
                                    }
                                }
                            }
                            LinearProgressIndicator(progress = { (scene + 1f) / scenes.size }, modifier = Modifier.fillMaxWidth())
                            FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                TextButton(onClick = { scene-- }, enabled = scene > 0) { Text(stringResource(R.string.back)) }
                                TextButton(onClick = { scene++ }, enabled = scene < scenes.lastIndex) { Text(stringResource(R.string.recap_next)) }
                                TextButton(onClick = { replay++ }) { Text(stringResource(R.string.recap_replay)) }
                                FilterChip(selected = auto, onClick = { model.preferences.set(LunarToggle.RecapAuto, !auto) }, label = { Text(stringResource(R.string.recap_auto)) })
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun RecapScene(scene: Int, stats: RecapResult) {
    when (scene) {
        0 -> { LunarCat(); Text(stringResource(R.string.recap_intro_body)) }
        1 -> Text(duration(stats.milliseconds), style = MaterialTheme.typography.headlineLarge, color = LunarFlow.accent)
        2 -> Text(stringResource(R.string.recap_universe_body, stats.tracks.size, stats.artists.count { it.title.isNotBlank() }, stats.albums.count { it.title.isNotBlank() }))
        3 -> RecapRanks(stats.tracks.take(1))
        4 -> RecapRanks(stats.tracks.take(5))
        5 -> RecapRanks(stats.artists.take(1))
        6 -> RecapRanks(stats.artists.take(5))
        7 -> RecapRanks(stats.albums.take(5), unknown = R.string.unknown_album)
        8 -> RecapRanks(stats.genres.take(5), genres = true)
        9 -> {
            Text(stringResource(R.string.recap_days, stats.activeDays))
            val locale = LocalConfiguration.current.locales[0]
            stats.peakMonth?.let {
                Text(stringResource(R.string.recap_peak_month, it.format(DateTimeFormatter.ofPattern("LLLL", locale))))
            }
        }
        10 -> Text(stringResource(R.string.recap_discovery_body, stats.newTracks, stats.newArtists))
        11 -> {
            val portrait = portraitStrings(stats.portrait)
            LunarCat()
            Text(stringResource(portrait.first), style = MaterialTheme.typography.titleLarge, color = LunarFlow.accent)
            Text(stringResource(portrait.second))
        }
        12 -> { LunarCat(); Text(stringResource(R.string.recap_final_body)) }
    }
}

@Composable
private fun duration(millis: Long): String {
    val seconds = millis / 1000
    return stringResource(R.string.recap_duration, seconds / 3600, seconds / 60 % 60, seconds % 60)
}

@Composable
private fun RecapRanks(ranks: List<RecapRank>, genres: Boolean = false, unknown: Int = R.string.unknown_artist) {
    for (entry in ranks) {
        val title = if (genres) mixGenreLabel(entry.title) else entry.title.ifBlank { stringResource(unknown) }
        Text(title, style = MaterialTheme.typography.titleMedium, color = LunarFlow.accent)
        Text(duration(entry.milliseconds))
    }
}

private fun portraitStrings(key: String) = when (key) {
    "argonov" -> R.string.portrait_argonov_title to R.string.portrait_argonov_body
    "classical" -> R.string.portrait_classical_title to R.string.portrait_classical_body
    "electronic" -> R.string.portrait_electronic_title to R.string.portrait_electronic_body
    "folk" -> R.string.portrait_folk_title to R.string.portrait_folk_body
    "hiphop" -> R.string.portrait_hiphop_title to R.string.portrait_hiphop_body
    "jazz" -> R.string.portrait_jazz_title to R.string.portrait_jazz_body
    "letov" -> R.string.portrait_letov_title to R.string.portrait_letov_body
    "metal" -> R.string.portrait_metal_title to R.string.portrait_metal_body
    "orgiya" -> R.string.portrait_orgiya_title to R.string.portrait_orgiya_body
    "pop" -> R.string.portrait_pop_title to R.string.portrait_pop_body
    "punk" -> R.string.portrait_punk_title to R.string.portrait_punk_body
    "repeat" -> R.string.portrait_repeat_title to R.string.portrait_repeat_body
    "rock" -> R.string.portrait_rock_title to R.string.portrait_rock_body
    "small_history" -> R.string.portrait_small_history_title to R.string.portrait_small_history_body
    "soundtracks" -> R.string.portrait_soundtracks_title to R.string.portrait_soundtracks_body
    "svidetelstvo" -> R.string.portrait_svidetelstvo_title to R.string.portrait_svidetelstvo_body
    "variety" -> R.string.portrait_variety_title to R.string.portrait_variety_body
    "vasily_k" -> R.string.portrait_vasily_k_title to R.string.portrait_vasily_k_body
    else -> R.string.portrait_other_title to R.string.portrait_other_body
}
