package ai.mordecai.shell.ui.pixel

import androidx.compose.foundation.shape.CornerBasedShape
import androidx.compose.foundation.shape.GenericShape
import androidx.compose.material3.ColorScheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.DrawScope
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawIntoCanvas
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.foundation.BorderStroke as ComposeBorderStroke

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelTheme — Lantern & Iron design system
// Pixel-stepped corners and borders. Consumes design-system/tokens as source of truth.
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

// Pixel-stepped corner shapes: no conventional fully-rounded Material corners.
// All values align to the 4dp base grid.
object PixelShape {
    object Factory {
        val None = CornerBasedShape(topLeft = 0.dp, topRight = 0.dp, bottomLeft = 0.dp, bottomRight = 0.dp)
        val Xs = CornerBasedShape(topLeft = 4.dp, topRight = 4.dp, bottomLeft = 4.dp, bottomRight = 4.dp)
        val Sm = CornerBasedShape(topLeft = 8.dp, topRight = 8.dp, bottomLeft = 8.dp, bottomRight = 8.dp)
        val Md = CornerBasedShape(topLeft = 12.dp, topRight = 12.dp, bottomLeft = 12.dp, bottomRight = 12.dp)
        val Lg = CornerBasedShape(topLeft = 16.dp, topRight = 16.dp, bottomLeft = 16.dp, bottomRight = 16.dp)
        val Ornamental = CornerBasedShape(topLeft = 16.dp, topRight = 16.dp, bottomLeft = 16.dp, bottomRight = 16.dp)
        // Full is used for avatar frames and badges only; never for panels or controls.
        val Full = CornerBasedShape(topLeft = 9999.dp, topRight = 9999.dp, bottomLeft = 9999.dp, bottomRight = 9999.dp)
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

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// Pixel-stepped shape drawing helper
// Renders crisp pixel geometry without anti-aliased blur. Intended for
// pixel-art panels, buttons, and frames where edges must remain sharp.
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

/**
 * Draws a pixel-stepped rounded rectangle with crisp corners.
 * [cornerSize] is in dp and is converted to pixels using [density].
 */
fun DrawScope.drawPixelSteppedRect(
    cornerSize: Dp,
    color: Color,
    border: ComposeBorderStroke? = null,
) = drawIntoCanvas {
    val cornerPx = cornerSize.toPx()
    val path = Path().apply {
        addRoundRect(
            size.toRect(),
            cornerPx,
            cornerPx,
            Path.Direction.CW
        )
    }
    drawPath(
        brush = androidx.compose.ui.graphics.Brush.solidColor(color),
        path = path
    )
    border?.let { stroke ->
        drawPath(
            color = stroke.color,
            style = androidx.compose.ui.graphics.DrawStyle(stroke.width),
            path = path
        )
    }
}
