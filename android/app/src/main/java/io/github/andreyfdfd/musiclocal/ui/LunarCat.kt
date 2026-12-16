package io.github.andreyfdfd.musiclocal.ui

import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.size
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.rotate
import androidx.compose.ui.graphics.drawscope.withTransform
import androidx.compose.ui.graphics.vector.PathParser
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import io.github.andreyfdfd.musiclocal.MotionMode
import io.github.andreyfdfd.musiclocal.R
import kotlinx.coroutines.delay
import kotlin.math.sin

internal enum class CatVariant { About, Search, Heart, Music, Album, History, Gift }

private val gold = Color(0xFFD4B52C)
private val bright = Color(0xFFFFDF00)
private val dark = Color(0xFF0C0C0F)

@Composable
internal fun LunarCat(
    modifier: Modifier = Modifier,
    variant: CatVariant = CatVariant.About,
    motion: MotionMode? = null,
    react: Boolean = false,
) {
    val tap = remember { mutableIntStateOf(0) }
    val responds = react && motion != null && motion != MotionMode.Off
    LaunchedEffect(tap.intValue, responds) {
        if (tap.intValue > 0) {
            delay(if (responds) 540 else 0)
            tap.intValue = 0
        }
    }
    val reaction = animateFloatAsState(if (responds && tap.intValue > 0) 1f else 0f,
        tween(if (responds) 180 else 0), label = "Lunar Cat glance")
    val time = lunarSeconds(motion != null && motion != MotionMode.Off)
    val crescent = remember {
        PathParser().parsePathString("M 261.4205,163.9755 A 94,94 0 1,1 168.4731,23.7094 A 84.5,84.5 0 0,0 261.4205,163.9755 Z").toPath()
    }
    val muzzle = remember {
        PathParser().parsePathString("M180 146 L187 146 L183.5 150 Z M175 153 Q179 158 183.5 150 Q188 158 192 153 M151 146 L136 143 M151 153 L136 150 M216 146 L231 143 M216 153 L231 150").toPath()
    }
    val action = if (responds) Modifier.clickable(
        interactionSource = null, indication = null,
        onClickLabel = stringResource(R.string.cat_tap), onClick = { tap.intValue++ },
    ) else Modifier
    val body = remember { Path() }
    val tail = remember { Path() }
    val eyes = remember { Path() }
    Box(modifier.fillMaxWidth(), contentAlignment = Alignment.Center) {
        Canvas(Modifier.size(176.dp, 122.dp).then(action)) {
            val t = if (motion == MotionMode.Off || motion == null) 0f else time.floatValue
            val strength = if (motion == MotionMode.Full) 1f else 0.25f
            val glance = if (responds) reaction.value else 0f
            val breath = sin(t * 0.8f) * 2f * strength
            val ear = sin(t * 2.2f) * strength + glance * 4f
            val sway = sin(t * 1.6f) * 8f * strength + glance * 7f
            val zoom = minOf(size.width / 360f, size.height / 250f)
            withTransform({
                translate((size.width - 360 * zoom) / 2, (size.height - 250 * zoom) / 2)
                scale(zoom, zoom, pivot = Offset.Zero)
            }) {
                drawCircle(gold.copy(alpha = 0.086f), 112f, Offset(180f, 119f), style = Stroke(1f))
                drawCircle(gold.copy(alpha = 0.165f), 103f, Offset(180f, 119f), style = Stroke(1f))
                drawPath(crescent, gold)
                withTransform({
                    translate(0f, breath)
                    rotate(glance * 4f + sin(t * 0.64f) * strength, Offset(184f, 185f))
                }) {
                    tail.reset()
                    tail.moveTo(205f, 185f)
                    tail.cubicTo(248f, 213f, 276f + sway, 173f, 252f + sway, 160f)
                    tail.quadraticTo(239f + sway, 154f, 243f + sway, 169f)
                    drawPath(tail, gold, style = Stroke(5f, cap = StrokeCap.Round))
                    body.reset()
                    body.moveTo(143f, 191f)
                    body.cubicTo(126f, 166f, 139f, 137f, 148f, 127f)
                    body.lineTo(145f - ear, 96f + ear)
                    body.lineTo(166f, 111f)
                    body.quadraticTo(183f, 104f, 199f, 112f)
                    body.lineTo(222f + ear, 95f + ear * 0.4f)
                    body.lineTo(219f, 128f)
                    body.cubicTo(235f, 153f, 222f, 176f, 205f, 179f)
                    body.lineTo(210f, 191f)
                    body.close()
                    drawPath(body, dark)
                    drawPath(body, gold, style = Stroke(1.6f))
                    drawPath(muzzle, bright, style = Stroke(1.4f))
                    val blink = t % 5.5f > 5.26f
                    eyes.reset()
                    for (x in listOf(165f, 202f)) {
                        if (!blink && (variant == CatVariant.Search || glance > 0.3f)) {
                            drawOval(bright, Offset(x - 3f + glance * 4f, 131f), Size(6f, 8f))
                        } else {
                            eyes.moveTo(x - 5f, 137f)
                            eyes.quadraticTo(x, if (blink) 138f else 130f, x + 5f, 137f)
                        }
                    }
                    drawPath(eyes, bright, style = Stroke(1.8f, cap = StrokeCap.Round))
                    accessory(variant)
                }
            }
        }
    }
}

private fun DrawScope.accessory(variant: CatVariant) {
    when (variant) {
        CatVariant.Search -> rotate(-24f, Offset(208f, 142f)) {
            drawRoundRect(gold, Offset(209f, 134f), Size(62f, 14f), CornerRadius(3f))
            drawRoundRect(bright, Offset(259f, 130f), Size(16f, 22f), CornerRadius(3f))
        }
        CatVariant.Heart -> {
            drawPath(heart, bright)
            drawOval(dark, Offset(146f, 177f), Size(16f, 12f))
            drawOval(dark, Offset(206f, 177f), Size(16f, 12f))
        }
        CatVariant.Music -> {
            drawArc(bright, 180f, 180f, false, Offset(137f, 101f), Size(92f, 86f), style = Stroke(4f))
            drawRoundRect(bright, Offset(132f, 133f), Size(14f, 29f), CornerRadius(5f))
            drawRoundRect(bright, Offset(220f, 133f), Size(14f, 29f), CornerRadius(5f))
        }
        CatVariant.Album -> {
            val center = Offset(184f, 184f)
            drawCircle(dark, 33f, center)
            for (r in 14..32 step 6) drawCircle(gold.copy(alpha = 0.42f), r.toFloat(), center, style = Stroke(1f))
            drawCircle(bright, 9f, center)
            drawCircle(dark, 2f, center)
        }
        CatVariant.History -> for (i in 0..4) {
            val x = 70f + 21f * i
            val y = 222f - i % 2 * 12f
            drawOval(gold, Offset(x - 4f, y - 3f), Size(8f, 6f))
            for (toe in -1..1) drawCircle(gold, 1.7f, Offset(x + toe * 4f, y - 6f))
        }
        CatVariant.Gift -> {
            drawRoundRect(gold, Offset(155f, 164f), Size(58f, 43f), CornerRadius(4f))
            drawRoundRect(bright, Offset(151f, 158f), Size(66f, 12f), CornerRadius(3f))
            drawRect(bright, Offset(181f, 159f), Size(7f, 48f))
            drawOval(gold, Offset(166f, 144f), Size(18f, 14f), style = Stroke(1.8f))
            drawOval(gold, Offset(184f, 144f), Size(18f, 14f), style = Stroke(1.8f))
        }
        CatVariant.About -> Unit
    }
}

private val heart = PathParser().parsePathString(
    "M184 207 C143 180 145 153 165 157 Q178 157 184 170 Q190 157 203 157 C223 153 225 180 184 207 Z"
).toPath()
