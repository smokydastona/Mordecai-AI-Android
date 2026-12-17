package ai.mordecai.shell.ui

import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.ColorScheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.Typography as ComposeTypography
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

// Warm indie-game design system — Mordecai AI
// Inspired by handcrafted indie games: warm wood, aged brass, parchment,
// deep forest greens, amber lighting, muted cream text.

// Colors
// ────────────────────────────────────────────────────────────────────────────

private val MordecaiInk = Color(0xFF161B1D)        // Deep forest ink — near-black background
private val MordecaiPanel = Color(0xFF2A3330)      // Weathered wood panel — elevated surfaces
private val MordecaiPanelLight = Color(0xFF35403C) // Lighter wood panel — cards, inputs
private val MordecaiParchment = Color(0xFFE8DCC8)  // Aged parchment — primary text / paper
private val MordecaiCream = Color(0xFFD8CBBF)      // Muted cream — secondary text
private val MordecaiMuted = Color(0xFF8B7D6B)      // Dusty sage — muted supporting text
private val MordecaiBrass = Color(0xFFC9A227)      // Aged brass — primary accent
private val MordecaiBrassDark = Color(0xFF8F731E)  // Darker brass — primary container
private val MordecaiAmber = Color(0xFFE6B85C)      // Warm amber — lighting accents
private val MordecaiForest = Color(0xFF2C3E2E)     // Deep forest green — success
private val MordecaiBotanical = Color(0xFF6B8E5E)  // Muted botanical — secondary accents
private val MordecaiCopper = Color(0xFFB45F3E)     // Warm copper — error
private val MordecaiSage = Color(0xFF9CA88F)       // Sage green — surface variant
private val MordecaiOutline = Color(0xFF5A635B)    // Outline variant — subtle borders

// Light colours for text-on-colour contrast
private val MordecaiOnBrass = Color(0xFF161B1D)    // Ink on brass

// Typography scales (simple TextStyle definitions; no FontWeight/fontFamily to avoid dependency issues)
// ────────────────────────────────────────────────────────────────────────────

val MordecaiTypeDisplay = TextStyle(
    fontSize = 32.sp,
)

val MordecaiTypeHeadline = TextStyle(
    fontSize = 24.sp,
)

val MordecaiTypeSection = TextStyle(
    fontSize = 18.sp,
)

val MordecaiTypeBody = TextStyle(
    fontSize = 16.sp,
)

val MordecaiTypeSupporting = TextStyle(
    fontSize = 13.sp,
)

val MordecaiTypeMono = TextStyle(
    fontSize = 14.sp,
)

// Shape tokens — handcrafted, slightly rounded corners
val MordecaiShapeSmall = RoundedCornerShape(4.dp)
val MordecaiShapeMedium = RoundedCornerShape(8.dp)
val MordecaiShapeLarge = RoundedCornerShape(12.dp)
val MordecaiShapeFull = RoundedCornerShape(20.dp)

// Colour scheme — warm indie-game palette
val MordecaiDarkColors: ColorScheme = darkColorScheme(
    primary = MordecaiBrass,
    onPrimary = MordecaiOnBrass,
    primaryContainer = MordecaiBrassDark,
    onPrimaryContainer = MordecaiParchment,
    secondary = MordecaiBotanical,
    onSecondary = MordecaiInk,
    secondaryContainer = MordecaiSage,
    onSecondaryContainer = MordecaiInk,
    background = MordecaiInk,
    onBackground = MordecaiParchment,
    surface = MordecaiPanel,
    onSurface = MordecaiParchment,
    surfaceVariant = MordecaiPanelLight,
    onSurfaceVariant = MordecaiCream,
    outline = MordecaiOutline,
    outlineVariant = MordecaiMuted,
    error = MordecaiCopper,
    onError = Color(0xFFFFFFFF),
    errorContainer = Color(0xFF3E2A23),
    onErrorContainer = Color(0xFFFFE5D8),
)

@Composable
fun MordecaiTheme(
    content: @Composable () -> Unit,
) {
    MaterialTheme(
        colorScheme = MordecaiDarkColors,
        shapes = Shapes(
            small = MordecaiShapeSmall,
            medium = MordecaiShapeMedium,
            large = MordecaiShapeLarge,
        ),
        content = content,
    )
}

// Convenience accessor for the MaterialTheme typography
val MordecaiTypography: ComposeTypography
    @Composable
    get() = MaterialTheme.typography

// Convenience color scheme accessor
val MordecaiColors: ColorScheme
    @Composable
    get() = MaterialTheme.colorScheme
