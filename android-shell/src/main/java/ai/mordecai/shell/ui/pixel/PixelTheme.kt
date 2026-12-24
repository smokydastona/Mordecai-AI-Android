package ai.mordecai.shell.ui.pixel

import androidx.compose.foundation.shape.CornerBasedShape
import androidx.compose.material3.ColorScheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelTheme — Lantern & Iron design system
// Replaces conventional rounded Material geometry with pixel-stepped borders
// and corners. Consumes design-system/tokens as source of truth.
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

// Pixel-stepped corner shape: no conventional fully-rounded Material corners.
object PixelShape {
    object Factory {
        val None = RoundedCornerShape(0.dp)
        val Xs = RoundedCornerShape(4.dp)
        val Sm = RoundedCornerShape(8.dp)
        val Md = RoundedCornerShape(12.dp)
        val Lg = RoundedCornerShape(16.dp)
        val Ornamental = RoundedCornerShape(16.dp)
        val Full = RoundedCornerShape(50)
    }
}

// Lantern & Iron color scheme
val PixelDarkColors: ColorScheme = darkColorScheme(
    primary = PixelColors.Brass.toColor(),
    onPrimary = PixelColors.TextOnBrass.toColor(),
    primaryContainer = PixelColors.BrassDark.toColor(),
    onPrimaryContainer = PixelColors.Parchment.toColor(),
    secondary = PixelColors.Sage.toColor(),
    onSecondary = PixelColors.Midnight.toColor(),
    secondaryContainer = PixelColors.Forest.toColor(),
    onSecondaryContainer = PixelColors.Midnight.toColor(),
    background = PixelColors.Midnight.toColor(),
    onBackground = PixelColors.Parchment.toColor(),
    surface = PixelColors.Forest.toColor(),
    onSurface = PixelColors.Parchment.toColor(),
    surfaceVariant = PixelColors.PanelLight.toColor(),
    onSurfaceVariant = PixelColors.TextSecondary.toColor(),
    outline = PixelColors.OutlineDefault.toColor(),
    outlineVariant = PixelColors.OutlineVariant.toColor(),
    error = PixelColors.Copper.toColor(),
    onError = PixelColors.TextOnError.toColor(),
    errorContainer = 0xFF3E2A23.toInt().toColor(),
    onErrorContainer = 0xFFFFE5D8.toInt().toColor()
)

@Composable
fun PixelTheme(
    content: @Composable () -> Unit,
) {
    MaterialTheme(
        colorScheme = PixelDarkColors,
        shapes = Shapes(
            small = PixelShape.Factory.Xs,
            medium = PixelShape.Factory.Md,
            large = PixelShape.Factory.Lg
        ),
        typography = androidx.compose.material3.Typography(
            displayLarge = PixelTypeStyles.Display,
            displayMedium = PixelTypeStyles.Heading,
            titleLarge = PixelTypeStyles.Section,
            bodyLarge = PixelTypeStyles.Body,
            bodyMedium = PixelTypeStyles.Body,
            labelLarge = PixelTypeStyles.Label,
        ),
        content = content
    )
}

// Convenience accessors
val PixelTypography: androidx.compose.material3.Typography
    @Composable
    get() = MaterialTheme.typography

val PixelColorScheme: ColorScheme
    @Composable
    get() = MaterialTheme.colorScheme
