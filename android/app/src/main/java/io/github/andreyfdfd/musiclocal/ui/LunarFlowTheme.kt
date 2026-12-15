package io.github.andreyfdfd.musiclocal.ui

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp

internal object LunarFlow {
    val background = Color(0xFF111114)
    val deepBackground = Color(0xFF0C0C0F)
    val surface = Color(0xFF19191D)
    val selectedSurface = Color(0xFF25252A)
    val pressedSurface = Color(0xFF303035)
    val accentSurface = Color(0xFF332B16)
    val border = Color(0xFF303036)
    val foreground = Color.White
    val muted = Color(0xFFB8B8C0)
    val dim = Color(0xFF8C8C96)
    val accent = Color(0xFFFFDF00)
    val danger = Color(0xFFFF6666)

    val small = 8.dp
    val medium = 16.dp
    val controlRadius = 10.dp
    val cardRadius = 16.dp
    val heroRadius = 22.dp
}

private val palette = darkColorScheme(
    primary = LunarFlow.accent,
    onPrimary = LunarFlow.deepBackground,
    primaryContainer = LunarFlow.accentSurface,
    onPrimaryContainer = LunarFlow.accent,
    secondary = LunarFlow.accent,
    onSecondary = LunarFlow.deepBackground,
    secondaryContainer = LunarFlow.accentSurface,
    onSecondaryContainer = LunarFlow.accent,
    background = LunarFlow.background,
    onBackground = LunarFlow.foreground,
    surface = LunarFlow.surface,
    surfaceVariant = LunarFlow.selectedSurface,
    surfaceTint = LunarFlow.accent,
    surfaceContainerLowest = LunarFlow.deepBackground,
    surfaceContainerLow = LunarFlow.background,
    surfaceContainer = LunarFlow.surface,
    surfaceContainerHigh = LunarFlow.selectedSurface,
    surfaceContainerHighest = LunarFlow.pressedSurface,
    onSurface = LunarFlow.foreground,
    onSurfaceVariant = LunarFlow.muted,
    outline = LunarFlow.border,
    error = LunarFlow.danger,
)

@Composable
internal fun LunarFlowTheme(content: @Composable () -> Unit) {
    MaterialTheme(colorScheme = palette, content = content)
}
