package io.github.andreyfdfd.musiclocal.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.withFrameNanos
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.BlendMode
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.repeatOnLifecycle
import io.github.andreyfdfd.musiclocal.MotionMode
import io.github.andreyfdfd.musiclocal.R
import kotlinx.coroutines.isActive
import kotlin.math.sin
import io.github.andreyfdfd.musiclocal.library.LibraryViewModel
import io.github.andreyfdfd.musiclocal.mix.ALL_MUSIC
import io.github.andreyfdfd.musiclocal.mix.MixOption

@Composable
internal fun LunarMixCard(model: LibraryViewModel, enabled: Boolean, motion: MotionMode?) {
    val catalog by model.mixes.collectAsStateWithLifecycle()
    val playback by model.mixPlayback.collectAsStateWithLifecycle()
    val options = catalog?.options ?: emptyList()
    val category = playback.category ?: ALL_MUSIC
    val count = if (enabled) options.firstOrNull { it.id == category }?.count ?: 0 else 0
    val canPlay = enabled && playback.ready
    val canToggle = canPlay && (count > 0 || playback.category != null)
    val shape = RoundedCornerShape(LunarFlow.heroRadius)
    val action = stringResource(when {
        playback.playing -> R.string.mix_pause
        playback.category != null -> R.string.mix_resume
        else -> R.string.mix_play
    })

    Column(
        Modifier.fillMaxWidth().clip(shape).background(LunarFlow.deepBackground).border(1.dp, LunarFlow.border, shape),
    ) {
        BoxWithConstraints(Modifier.fillMaxWidth().heightIn(min = 160.dp)) {
            LunarWave(motion, Modifier.matchParentSize())
            Image(
                painterResource(R.drawable.local_music_moon), null,
                Modifier.align(Alignment.CenterEnd).padding(end = LunarFlow.small)
                    .size(minOf(maxWidth * 0.43f, 176.dp)).graphicsLayer { blendMode = BlendMode.Screen },
            )
            Column(
                Modifier.align(Alignment.CenterStart).fillMaxWidth(0.65f).padding(LunarFlow.medium),
                verticalArrangement = Arrangement.spacedBy(LunarFlow.small),
            ) {
                Text(stringResource(R.string.lunar_mix), style = MaterialTheme.typography.headlineLarge,
                    modifier = Modifier.semantics { heading() })
                Text(stringResource(R.string.mix_tracks, count), color = LunarFlow.muted)
                Button(
                    onClick = { model.playMix(category) },
                    enabled = canToggle,
                    modifier = Modifier.heightIn(min = 52.dp),
                ) {
                    LunarGlyph(
                        if (playback.playing) Glyph.Pause else Glyph.Play,
                        ink = if (canToggle) LunarFlow.deepBackground else LunarFlow.dim,
                        modifier = Modifier.size(20.dp),
                        filled = true,
                    )
                    Text(action, modifier = Modifier.padding(start = LunarFlow.small))
                }
            }
        }
        Row(
            Modifier.fillMaxWidth().horizontalScroll(rememberScrollState())
                .padding(start = LunarFlow.medium, end = LunarFlow.medium, bottom = LunarFlow.small),
            horizontalArrangement = Arrangement.spacedBy(LunarFlow.small),
        ) {
            val fallback = MixOption(category, stringResource(R.string.mix_all), 0)
            for (option in if (enabled) options.ifEmpty { listOf(fallback) } else listOf(fallback)) {
                FilterChip(
                    selected = option.id == category,
                    onClick = { if (option.id != playback.category) model.playMix(option.id) },
                    enabled = canPlay && option.count > 0,
                    label = { Text(mixGenreLabel(option.id, option.label)) },
                )
            }
        }
    }
}


@Composable
internal fun mixGenreLabel(id: String, fallback: String = id): String {
    val label = when (id) {
        ALL_MUSIC -> R.string.mix_all
        "soundtracks" -> R.string.mix_soundtracks
        "punk" -> R.string.mix_punk
        "metal" -> R.string.mix_metal
        "hiphop" -> R.string.mix_hiphop
        "classical" -> R.string.mix_classical
        "jazz" -> R.string.mix_jazz
        "rock" -> R.string.mix_rock
        "electronic" -> R.string.mix_electronic
        "pop" -> R.string.mix_pop
        "folk" -> R.string.mix_folk
        "other" -> R.string.mix_other
        else -> null
    }
    return if (label == null) fallback else stringResource(label)
}

@Composable
private fun LunarWave(motion: MotionMode?, modifier: Modifier) {
    val phase = remember { mutableFloatStateOf(0f) }
    val lifecycle = LocalLifecycleOwner.current.lifecycle
    LaunchedEffect(lifecycle, motion) {
        phase.floatValue = 0f
        if (motion != MotionMode.Full) return@LaunchedEffect
        lifecycle.repeatOnLifecycle(Lifecycle.State.STARTED) {
            val start = withFrameNanos { it }
            while (isActive) {
                withFrameNanos { phase.floatValue = ((it - start) % 12_000_000_000L) / 12_000_000_000f * 6.2831855f }
            }
        }
    }

    Canvas(modifier) {
        for (line in 0..4) {
            val path = Path()
            for (step in 0..48) {
                val x = step / 48f
                val wave = sin(x * 9f + phase.floatValue + line * 0.21f)
                val swell = sin(x * 3.1415927f)
                val y = size.height * (0.73f + line * 0.025f + wave * swell * (0.05f + x * 0.08f))
                if (step == 0) path.moveTo(x * size.width, y) else path.lineTo(x * size.width, y)
            }
            drawPath(path, LunarFlow.accent.copy(alpha = 0.12f + line * 0.026f), style = Stroke(1.dp.toPx()))
        }
    }
}
