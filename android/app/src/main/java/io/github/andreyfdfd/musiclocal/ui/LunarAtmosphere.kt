package io.github.andreyfdfd.musiclocal.ui

import androidx.compose.foundation.Canvas
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.remember
import android.os.SystemClock
import kotlinx.coroutines.delay
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.clipRect
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LocalLifecycleOwner
import io.github.andreyfdfd.musiclocal.LunarOptions
import io.github.andreyfdfd.musiclocal.LunarToggle
import io.github.andreyfdfd.musiclocal.MotionMode
import kotlin.math.sin
import kotlin.random.Random

@Composable
internal fun lunarSeconds(running: Boolean): androidx.compose.runtime.FloatState {
    val lifecycle = LocalLifecycleOwner.current.lifecycle
    val state by lifecycle.currentStateFlow.collectAsState()
    val seconds = remember { mutableFloatStateOf(0f) }
    LaunchedEffect(running, state) {
        if (!running || !state.isAtLeast(Lifecycle.State.STARTED)) return@LaunchedEffect
        val initial = seconds.floatValue
        val start = SystemClock.elapsedRealtime()
        while (true) {
            delay(33)
            seconds.floatValue = initial + (SystemClock.elapsedRealtime() - start) / 1000f
        }
    }
    return seconds
}

private data class Dust(val x: Float, val y: Float, val radius: Float, val drift: Float, val alpha: Float)
private val particles = Random(1703).let { rng ->
    List(48) { i ->
        Dust((i % 8 + rng.nextFloat()) / 8, (i / 8 + rng.nextFloat()) / 6,
            0.48f + rng.nextFloat() * 0.7f, 4f + rng.nextFloat() * 6f, 0.13f + rng.nextFloat() * 0.20f)
    }
}

@Composable
internal fun LunarBackground(options: LunarOptions?, modifier: Modifier) {
    val wave = options?.get(LunarToggle.Wave) ?: true
    val dust = options?.get(LunarToggle.Stardust) ?: true
    if (!wave && !dust) return
    val motion = options?.motion ?: MotionMode.Off
    val seconds = lunarSeconds(motion != MotionMode.Off)
    val wavePath = remember { Path() }

    Canvas(modifier) {
        val time = if (motion == MotionMode.Off) 0f else seconds.floatValue
        val speed = if (motion == MotionMode.Reduced) 0.12f else 1f
        val scale = density
        val margin = 12f * scale
        val width = size.width + 2 * margin
        val height = size.height + 2 * margin
        clipRect {
            if (dust) for (spark in particles) {
                val drift = time * speed * spark.drift * scale
                val x = ((spark.x * width - drift * 0.65f) % width + width) % width - margin
                val y = (spark.y * height + drift) % height - margin
                val center = Offset(x, y)
                if (spark.radius > 0.95f) {
                    drawLine(LunarFlow.accent.copy(alpha = spark.alpha * 0.21f),
                        center + Offset(2f, -3f) * scale, center, strokeWidth = scale * 0.48f)
                }
                drawCircle(LunarFlow.accent.copy(alpha = spark.alpha), spark.radius * scale, center)
            }
            if (wave) for (line in 0..4) {
                wavePath.reset()
                for (step in 0..48) {
                    val x = step / 48f
                    val swell = sin(x * 3.1415927f)
                    val pulse = sin(x * 9f + time * speed * 0.42f + line * 0.21f)
                    val y = size.height * (0.73f + line * 0.025f + pulse * swell * (0.05f + x * 0.08f))
                    if (step == 0) wavePath.moveTo(x * size.width, y) else wavePath.lineTo(x * size.width, y)
                }
                drawPath(wavePath, LunarFlow.accent.copy(alpha = 0.085f + line * 0.016f), style = Stroke(scale))
            }
        }
    }
}
