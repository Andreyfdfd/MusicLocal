package io.github.andreyfdfd.musiclocal.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.size
import androidx.compose.material3.IconButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp

internal enum class Glyph {
    Search, Refresh, Sort, Back, Forward, Add, Close, More, Note, Album, Artist, Genre,
    Heart, Playlist, Play, Pause, Previous, Next, Expand, Shuffle, Repeat,
}

@Composable
internal fun GlyphButton(
    glyph: Glyph,
    label: String,
    onClick: () -> Unit,
    enabled: Boolean = true,
    ink: Color = LunarFlow.foreground,
    filled: Boolean = false,
) {
    IconButton(
        onClick = onClick,
        enabled = enabled,
        modifier = Modifier.semantics { contentDescription = label },
    ) {
        LunarGlyph(glyph, if (enabled) ink else LunarFlow.dim, filled = filled)
    }
}

@Composable
internal fun LunarGlyph(
    glyph: Glyph,
    ink: Color,
    modifier: Modifier = Modifier,
    filled: Boolean = false,
) {
    Canvas(modifier.size(24.dp)) {
        scale(size.width / 24f, size.height / 24f, pivot = Offset.Zero) {
            val stroke = Stroke(width = 1.65f, cap = StrokeCap.Round, join = StrokeJoin.Round)
            fun line(vararg points: Float) {
                val path = Path().apply {
                    moveTo(points[0], points[1])
                    for (i in 2 until points.size step 2) lineTo(points[i], points[i + 1])
                }
                drawPath(path, ink, style = stroke)
            }
            fun triangle(left: Float, tip: Float) {
                val path = Path().apply {
                    moveTo(left, 5f)
                    lineTo(tip, 12f)
                    lineTo(left, 19f)
                    close()
                }
                drawPath(path, ink)
            }
            when (glyph) {
                Glyph.Search -> {
                    drawCircle(ink, 5.5f, Offset(10.5f, 10.5f), style = stroke)
                    line(15f, 15f, 20f, 20f)
                }
                Glyph.Refresh -> {
                    drawArc(ink, -25f, 295f, false, Offset(4.5f, 4.5f), Size(15f, 15f), style = stroke)
                    line(14.5f, 7.5f, 19.8f, 8.7f, 20f, 3.5f)
                }
                Glyph.Sort -> {
                    line(4f, 6f, 20f, 6f)
                    line(4f, 12f, 15f, 12f)
                    line(4f, 18f, 10f, 18f)
                }
                Glyph.Back -> line(15.5f, 5f, 8.5f, 12f, 15.5f, 19f)
                Glyph.Forward -> line(9f, 5f, 16f, 12f, 9f, 19f)
                Glyph.Add -> {
                    line(12f, 5f, 12f, 19f)
                    line(5f, 12f, 19f, 12f)
                }
                Glyph.Close -> {
                    line(6f, 6f, 18f, 18f)
                    line(18f, 6f, 6f, 18f)
                }
                Glyph.More -> for (x in listOf(5f, 12f, 19f)) drawCircle(ink, 1.45f, Offset(x, 12f))
                Glyph.Note -> {
                    line(10f, 17f, 10f, 5f, 19f, 3.5f, 19f, 15f)
                    drawOval(ink, Offset(4f, 15f), Size(6f, 4.5f), style = stroke)
                    drawOval(ink, Offset(13f, 13f), Size(6f, 4.5f), style = stroke)
                }
                Glyph.Album -> {
                    drawCircle(ink, 8.5f, Offset(12f, 12f), style = stroke)
                    drawCircle(ink, 2f, Offset(12f, 12f), style = stroke)
                    drawArc(ink, 201f, 72f, false, Offset(6.5f, 6.5f), Size(11f, 11f), style = stroke)
                }
                Glyph.Artist -> {
                    drawCircle(ink, 3.6f, Offset(12f, 7.5f), style = stroke)
                    drawArc(ink, 180f, 180f, false, Offset(4f, 13.5f), Size(16f, 12f), style = stroke)
                }
                Glyph.Genre -> {
                    line(5f, 9f, 5f, 15f)
                    line(9.5f, 6f, 9.5f, 18f)
                    line(14f, 3f, 14f, 21f)
                    line(18.5f, 8f, 18.5f, 16f)
                }
                Glyph.Heart -> {
                    val path = Path().apply {
                        moveTo(12f, 20f)
                        cubicTo(8f, 17f, 3.5f, 13f, 3.5f, 8.7f)
                        cubicTo(3.5f, 4f, 9.1f, 3f, 12f, 7.2f)
                        cubicTo(14.9f, 3f, 20.5f, 4f, 20.5f, 8.7f)
                        cubicTo(20.5f, 13f, 16f, 17f, 12f, 20f)
                        close()
                    }
                    if (filled) drawPath(path, ink)
                    drawPath(path, ink, style = stroke)
                }
                Glyph.Playlist -> {
                    line(3.5f, 6f, 19f, 6f)
                    line(3.5f, 11f, 13f, 11f)
                    line(3.5f, 16f, 10f, 16f)
                    line(17f, 18.2f, 17f, 11f, 21f, 12.5f)
                    drawOval(ink, Offset(13f, 17f), Size(4f, 3f), style = stroke)
                }
                Glyph.Play -> triangle(7f, 19f)
                Glyph.Pause -> {
                    drawRoundRect(ink, Offset(6f, 5f), Size(4f, 14f), androidx.compose.ui.geometry.CornerRadius(1f))
                    drawRoundRect(ink, Offset(14f, 5f), Size(4f, 14f), androidx.compose.ui.geometry.CornerRadius(1f))
                }
                Glyph.Previous -> {
                    triangle(18.5f, 7f)
                    line(5f, 5f, 5f, 19f)
                }
                Glyph.Next -> {
                    triangle(5f, 17f)
                    line(19f, 5f, 19f, 19f)
                }
                Glyph.Expand -> line(5f, 15f, 12f, 8f, 19f, 15f)
                Glyph.Shuffle -> {
                    line(3f, 6f, 7f, 6f, 17f, 18f, 21f, 18f)
                    line(3f, 18f, 7f, 18f, 9f, 15.6f)
                    line(14.5f, 8.8f, 17f, 6f, 21f, 6f)
                    line(18f, 3f, 21f, 6f, 18f, 9f)
                    line(18f, 15f, 21f, 18f, 18f, 21f)
                }
                Glyph.Repeat -> {
                    line(4f, 11f, 4f, 6f, 20f, 6f)
                    line(17f, 3f, 20f, 6f, 17f, 9f)
                    line(20f, 13f, 20f, 18f, 4f, 18f)
                    line(7f, 15f, 4f, 18f, 7f, 21f)
                }
            }
        }
    }
}
