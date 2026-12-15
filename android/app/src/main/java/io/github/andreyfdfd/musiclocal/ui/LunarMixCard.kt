package io.github.andreyfdfd.musiclocal.ui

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
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.BlendMode
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import io.github.andreyfdfd.musiclocal.R
import io.github.andreyfdfd.musiclocal.library.LibraryViewModel
import io.github.andreyfdfd.musiclocal.mix.ALL_MUSIC
import io.github.andreyfdfd.musiclocal.mix.MixOption

@Composable
internal fun LunarMixCard(model: LibraryViewModel, enabled: Boolean) {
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
                    label = { Text(option.label) },
                )
            }
        }
    }
}
