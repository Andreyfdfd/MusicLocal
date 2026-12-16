package io.github.andreyfdfd.musiclocal.ui

import androidx.compose.animation.Crossfade
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.runtime.remember
import androidx.compose.runtime.mutableStateOf
import io.github.andreyfdfd.musiclocal.LunarOptions
import kotlin.math.cos
import kotlin.math.sin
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
    var skip by rememberSaveable { mutableStateOf(false) }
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
        LaunchedEffect(lifecycle, scene, auto, stats, replay, motion) {
            if (auto && motion != MotionMode.Off && stats != null && stats.milliseconds > 0 && scene < scenes.lastIndex) {
                lifecycle.repeatOnLifecycle(Lifecycle.State.STARTED) {
                    delay(6_000)
                    skip = false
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
                                    animationSpec = tween(if (!skip && motion == MotionMode.Full) 360 else 0),
                                    label = "Recap scene",
                                ) { index ->
                                    key(index, replay) {
                                        val reveal = remember(index, replay, motion) {
                                            Animatable(if (motion == MotionMode.Off || motion == null || skip) 1f else 0f)
                                        }
                                        LaunchedEffect(lifecycle, skip, motion, reveal) {
                                            if (skip || motion == MotionMode.Off) reveal.snapTo(1f)
                                            else lifecycle.repeatOnLifecycle(Lifecycle.State.STARTED) {
                                                reveal.animateTo(1f, tween(if (motion == MotionMode.Full) 660 else 180))
                                            }
                                        }
                                        Column(
                                            Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).padding(vertical = 12.dp)
                                                .graphicsLayer {
                                                    alpha = 0.3f + reveal.value * 0.7f
                                                    translationY = if (motion == MotionMode.Full) (1f - reveal.value) * 14.dp.toPx() else 0f
                                                },
                                            verticalArrangement = Arrangement.spacedBy(12.dp),
                                        ) {
                                            Text(stringResource(scenes[index]), style = MaterialTheme.typography.headlineLarge)
                                            RecapScene(index, stats, options)
                                        }
                                    }
                                }
                            }
                            LinearProgressIndicator(progress = { (scene + 1f) / scenes.size }, modifier = Modifier.fillMaxWidth())
                            FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                TextButton(onClick = { skip = false; scene-- }, enabled = scene > 0) { Text(stringResource(R.string.back)) }
                                TextButton(onClick = { skip = false; scene++ }, enabled = scene < scenes.lastIndex) { Text(stringResource(R.string.recap_next)) }
                                TextButton(onClick = { skip = false; replay++ }) { Text(stringResource(R.string.recap_replay)) }
                                if (motion != MotionMode.Off) {
                                    TextButton(onClick = { skip = true }) { Text(stringResource(R.string.recap_skip_animation)) }
                                }
                                FilterChip(selected = motion == MotionMode.Off, onClick = {
                                    model.preferences.setMotion(if (motion == MotionMode.Off) MotionMode.Reduced else MotionMode.Off)
                                }, label = { Text(stringResource(R.string.motion_off)) })
                                FilterChip(selected = auto, enabled = motion != MotionMode.Off, onClick = { model.preferences.set(LunarToggle.RecapAuto, !auto) }, label = { Text(stringResource(R.string.recap_auto)) })
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun RecapScene(scene: Int, stats: RecapResult, options: LunarOptions?) {
    @Composable fun cat(variant: CatVariant) {
        LunarCat(variant = variant, motion = options?.motion, react = options?.get(LunarToggle.CatReaction) == true)
    }
    when (scene) {
        0 -> { RecapOrbits(); Text(stringResource(R.string.recap_intro_body)) }
        1 -> {
            Box(Modifier.fillMaxWidth().height(220.dp), contentAlignment = Alignment.Center) {
                RecapOrbits(showMoon = false)
                Text(duration(stats.milliseconds), style = MaterialTheme.typography.displaySmall, color = LunarFlow.accent)
            }
        }
        2 -> {
            RecapOrbits()
            Text(stringResource(R.string.recap_universe_body, stats.tracks.size, stats.artists.count { it.title.isNotBlank() }, stats.albums.count { it.title.isNotBlank() }))
        }
        3 -> stats.tracks.firstOrNull()?.let { track ->
            Box(Modifier.fillMaxWidth().height(234.dp), contentAlignment = Alignment.Center) {
                Canvas(Modifier.size(218.dp)) {
                    drawCircle(LunarFlow.deepBackground)
                    for (ring in 3..10) drawCircle(LunarFlow.border, size.minDimension * ring / 21f, style = Stroke(1.dp.toPx()))
                }
                RecapArt(track, stats, Modifier.size(100.dp), circular = true)
            }
            RecapRanks(listOf(track))
        }
        4 -> RecapGallery(stats.tracks.take(5), stats)
        5 -> {
            cat(CatVariant.Music)
            RecapRanks(stats.artists.take(1))
        }
        6 -> RecapGallery(stats.artists.take(5), stats)
        7 -> RecapGallery(stats.albums.take(5), stats, R.string.unknown_album)
        8 -> {
            val max = stats.genres.firstOrNull()?.milliseconds?.coerceAtLeast(1L) ?: 1L
            for (entry in stats.genres.take(5)) {
                Text(mixGenreLabel(entry.title), style = MaterialTheme.typography.titleMedium)
                LinearProgressIndicator(progress = { (entry.milliseconds.toDouble() / max).toFloat() }, modifier = Modifier.fillMaxWidth())
                Text(duration(entry.milliseconds))
            }
        }
        9 -> {
            val months = stats.monthlyMs
            Canvas(Modifier.fillMaxWidth().height(136.dp)) {
                val max = months.maxOrNull()?.coerceAtLeast(1L) ?: 1L
                val width = size.width / 12
                months.forEachIndexed { index, value ->
                    val x = width * (index + 0.5f)
                    drawLine(LunarFlow.border, Offset(x, size.height), Offset(x, 0f), width * 0.5f)
                    if (value > 0) drawLine(LunarFlow.accent, Offset(x, size.height),
                        Offset(x, size.height * (1f - (value.toDouble() / max).toFloat())), width * 0.5f)
                }
            }
            Text(stringResource(R.string.recap_days, stats.activeDays))
            val locale = LocalConfiguration.current.locales[0]
            stats.peakMonth?.let {
                Text(stringResource(R.string.recap_peak_month, it.format(DateTimeFormatter.ofPattern("LLLL", locale))))
            }
        }
        10 -> {
            cat(CatVariant.Search)
            Text(stringResource(R.string.recap_discovery_body, stats.newTracks, stats.newArtists), style = MaterialTheme.typography.headlineSmall)
        }
        11 -> {
            val portrait = portraitStrings(stats.portrait)
            Box(Modifier.fillMaxWidth().height(180.dp), contentAlignment = Alignment.Center) {
                RecapOrbits(showMoon = false, rays = stats.portrait in setOf("argonov", "letov", "metal", "rock"))
                cat(when (stats.portrait) {
                    "repeat", "electronic", "argonov" -> CatVariant.Album
                    "small_history", "svidetelstvo" -> CatVariant.History
                    "letov", "punk" -> CatVariant.Search
                    "orgiya", "classical", "jazz" -> CatVariant.Music
                    else -> CatVariant.Heart
                })
            }
            Text(stringResource(portrait.first), style = MaterialTheme.typography.headlineMedium, color = LunarFlow.accent)
            Text(stringResource(portrait.second))
        }
        12 -> { cat(CatVariant.Heart); Text(stringResource(R.string.recap_final_body), style = MaterialTheme.typography.titleLarge) }
    }
}

@Composable
private fun RecapOrbits(showMoon: Boolean = true, rays: Boolean = false) {
    Box(Modifier.fillMaxWidth().height(196.dp), contentAlignment = Alignment.Center) {
        Canvas(Modifier.size(196.dp)) {
            for (ring in 2..4) {
                drawCircle(LunarFlow.accent.copy(alpha = 0.12f), size.minDimension * ring / 9f, style = Stroke(1.dp.toPx()))
            }
            for (i in 0..7) {
                val angle = i * 0.7854f
                val point = center + Offset(cos(angle), sin(angle)) * (size.minDimension * (0.23f + i % 3 * 0.11f))
                if (rays) drawLine(LunarFlow.accent.copy(alpha = 0.16f), center, point, 1.dp.toPx())
                drawCircle(LunarFlow.accent.copy(alpha = 0.55f), (1 + i % 2).dp.toPx(), point)
            }
        }
        if (showMoon) Image(painterResource(R.drawable.local_music_moon), null,
            Modifier.size(106.dp).graphicsLayer { blendMode = BlendMode.Screen })
    }
}

@Composable
private fun RecapArt(entry: RecapRank, stats: RecapResult, modifier: Modifier, circular: Boolean = false) {
    val uri = stats.artwork[entry.artworkIdentity]
    val shape = if (circular) CircleShape else RoundedCornerShape(10.dp)
    TrackArtwork(uri, entry.artworkIdentity, modifier.clip(shape), 224) {
        Box(modifier.clip(shape).background(LunarFlow.surface), contentAlignment = Alignment.Center) {
            Image(painterResource(R.drawable.local_music_moon), null,
                Modifier.fillMaxSize(0.65f).graphicsLayer { blendMode = BlendMode.Screen })
        }
    }
}

@Composable
private fun RecapGallery(entries: List<RecapRank>, stats: RecapResult, unknown: Int = R.string.unknown_artist) {
    entries.forEachIndexed { index, entry ->
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            RecapArt(entry, stats, Modifier.size(if (index == 0) 84.dp else 54.dp))
            Column { RecapRanks(listOf(entry), unknown = unknown) }
        }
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
