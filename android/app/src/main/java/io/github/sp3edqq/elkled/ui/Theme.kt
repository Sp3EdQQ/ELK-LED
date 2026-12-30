package io.github.sp3edqq.elkled.ui

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

// UI jest szare jak w wersji na Windows, żeby jedynym kolorem na ekranie był kolor świateł.
private val Dark = darkColorScheme(
    primary = Color(0xFFEBEBEB), onPrimary = Color(0xFF161616),
    primaryContainer = Color(0xFF404040), onPrimaryContainer = Color(0xFFF2F2F2),
    secondary = Color(0xFFD2D2D2), onSecondary = Color(0xFF161616),
    secondaryContainer = Color(0xFF404040), onSecondaryContainer = Color(0xFFF2F2F2),
    tertiary = Color(0xFFD2D2D2), onTertiary = Color(0xFF161616),
    tertiaryContainer = Color(0xFF404040), onTertiaryContainer = Color(0xFFF2F2F2),
    background = Color(0xFF121212), onBackground = Color(0xFFF2F2F2),
    surface = Color(0xFF121212), onSurface = Color(0xFFF2F2F2),
    surfaceVariant = Color(0xFF2A2A2A), onSurfaceVariant = Color(0xFFA6A6A6),
    surfaceContainerLowest = Color(0xFF0E0E0E), surfaceContainerLow = Color(0xFF1E1E1E),
    surfaceContainer = Color(0xFF181818), surfaceContainerHigh = Color(0xFF242424), surfaceContainerHighest = Color(0xFF2A2A2A),
    surfaceTint = Color(0xFF1E1E1E), outline = Color(0xFF7A7A7A), outlineVariant = Color(0xFF3A3A3A),
    error = Color(0xFFFF8A8D), onError = Color(0xFF161616),
    inverseSurface = Color(0xFFEBEBEB), inverseOnSurface = Color(0xFF161616), inversePrimary = Color(0xFF262626),
)
private val Light = lightColorScheme(
    primary = Color(0xFF262626), onPrimary = Color.White,
    primaryContainer = Color(0xFFD0D0D0), onPrimaryContainer = Color(0xFF1A1A1A),
    secondary = Color(0xFF404040), onSecondary = Color.White,
    secondaryContainer = Color(0xFFD0D0D0), onSecondaryContainer = Color(0xFF1A1A1A),
    tertiary = Color(0xFF404040), onTertiary = Color.White,
    tertiaryContainer = Color(0xFFD0D0D0), onTertiaryContainer = Color(0xFF1A1A1A),
    background = Color(0xFFF2F2F2), onBackground = Color(0xFF1A1A1A),
    surface = Color(0xFFF2F2F2), onSurface = Color(0xFF1A1A1A),
    surfaceVariant = Color(0xFFE9E9E9), onSurfaceVariant = Color(0xFF606060),
    surfaceContainerLowest = Color.White, surfaceContainerLow = Color.White,
    surfaceContainer = Color(0xFFE8E8E8), surfaceContainerHigh = Color(0xFFF7F7F7), surfaceContainerHighest = Color(0xFFE9E9E9),
    surfaceTint = Color.White, outline = Color(0xFF8A8A8A), outlineVariant = Color(0xFFD6D6D6),
    error = Color(0xFFB3262B), onError = Color.White,
    inverseSurface = Color(0xFF262626), inverseOnSurface = Color.White, inversePrimary = Color(0xFFEBEBEB),
)

val Online = Color(0xFF2FBF71)
val Waiting = Color(0xFFF0A43A)
val Offline = Color(0xFF7D7D7D)

@Composable
fun ElkTheme(content: @Composable () -> Unit) =
    MaterialTheme(colorScheme = if (isSystemInDarkTheme()) Dark else Light, content = content)
