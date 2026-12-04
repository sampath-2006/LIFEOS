package com.lifeos.ui.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

object LifeOsColors {
    val BackgroundDeep = Color(0xFF090E1A)
    val BackgroundMid = Color(0xFF0E172A)
    val SurfaceGlass = Color(0xCC162138)
    val SurfaceElevated = Color(0xFF1B2944)
    val BorderGlass = Color(0xFF2B3D5E)
    val AccentOrange = Color(0xFFFF7A18)
    val AccentTeal = Color(0xFF29C7AC)
    val AccentTealMuted = Color(0x3329C7AC)
    val TextPrimary = Color(0xFFF8FAFC)
    val TextSecondary = Color(0xFF94A3B8)
    val ErrorRed = Color(0xFFF87171)
}

private val LifeOsDarkColorScheme = darkColorScheme(
    primary = LifeOsColors.AccentTeal,
    onPrimary = LifeOsColors.BackgroundDeep,
    primaryContainer = LifeOsColors.SurfaceElevated,
    onPrimaryContainer = LifeOsColors.TextPrimary,
    secondary = LifeOsColors.AccentOrange,
    onSecondary = LifeOsColors.BackgroundDeep,
    secondaryContainer = Color(0xFF1F2D47),
    onSecondaryContainer = LifeOsColors.TextPrimary,
    background = LifeOsColors.BackgroundDeep,
    onBackground = LifeOsColors.TextPrimary,
    surface = LifeOsColors.SurfaceGlass,
    onSurface = LifeOsColors.TextPrimary,
    surfaceVariant = LifeOsColors.SurfaceElevated,
    onSurfaceVariant = LifeOsColors.TextSecondary,
    outline = LifeOsColors.BorderGlass,
    error = LifeOsColors.ErrorRed,
    onError = LifeOsColors.BackgroundDeep
)

@Composable
fun LifeOsTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = LifeOsDarkColorScheme,
        content = content
    )
}
