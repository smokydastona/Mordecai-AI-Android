package ai.mordecai.shell.ui

import androidx.compose.material3.ColorScheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

private val MordecaiInk = Color(0xFF0D0F13)
private val MordecaiPanel = Color(0xFF1C1F26)
private val MordecaiPaper = Color(0xFFF3EEE3)
private val MordecaiMuted = Color(0xFFB7AD96)
private val MordecaiGold = Color(0xFFC59A49)
private val MordecaiGoldDark = Color(0xFF8F713B)
private val MordecaiTeal = Color(0xFF66B2A5)
private val MordecaiRed = Color(0xFFD85D63)

val MordecaiDarkColors: ColorScheme = darkColorScheme(
    primary = MordecaiGold,
    onPrimary = MordecaiInk,
    primaryContainer = MordecaiGoldDark,
    onPrimaryContainer = MordecaiPaper,
    secondary = MordecaiTeal,
    onSecondary = MordecaiInk,
    background = MordecaiInk,
    onBackground = MordecaiPaper,
    surface = MordecaiInk,
    onSurface = MordecaiPaper,
    surfaceVariant = MordecaiPanel,
    onSurfaceVariant = MordecaiMuted,
    outline = MordecaiMuted,
    outlineVariant = Color(0xFF4A4D50),
    error = MordecaiRed,
    onError = MordecaiInk,
)

@Composable
fun MordecaiTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = MordecaiDarkColors,
        content = content,
    )
}
