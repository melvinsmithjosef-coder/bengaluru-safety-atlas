package app.safetyatlas

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

// Plain paper-and-ink palette; the only saturated colours are the four zone colours.
object Zone {
    val red = Color(0xFFB5483E); val yellow = Color(0xFFD1A23A)
    val green = Color(0xFF5E8C61); val grey = Color(0xFF8A8F96)
    fun color(z: String) = when (z) { "red" -> red; "yellow" -> yellow; "green" -> green; else -> grey }
    fun label(z: String) = when (z) { "red" -> "Red"; "yellow" -> "Yellow"; "green" -> "Green"; else -> "Unknown" }
}

private val Light = lightColorScheme(
    primary = Color(0xFF2F4B6E), onPrimary = Color.White,
    background = Color(0xFFF6F4EF), onBackground = Color(0xFF1F2933),
    surface = Color.White, onSurface = Color(0xFF1F2933),
    surfaceVariant = Color(0xFFEDEAE2), onSurfaceVariant = Color(0xFF5B6470),
    outline = Color(0xFFD9D5CC), secondaryContainer = Color(0xFFE3E8EF), onSecondaryContainer = Color(0xFF1F2933),
)
private val Dark = darkColorScheme(
    primary = Color(0xFF9DB6D6), onPrimary = Color(0xFF14202F),
    background = Color(0xFF181A1D), onBackground = Color(0xFFE8E6E1),
    surface = Color(0xFF212429), onSurface = Color(0xFFE8E6E1),
    surfaceVariant = Color(0xFF2A2E34), onSurfaceVariant = Color(0xFFA7ADB6),
    outline = Color(0xFF3A3F47), secondaryContainer = Color(0xFF2E3846), onSecondaryContainer = Color(0xFFE8E6E1),
)

@Composable
fun AtlasTheme(content: @Composable () -> Unit) =
    MaterialTheme(colorScheme = if (isSystemInDarkTheme()) Dark else Light, content = content)
