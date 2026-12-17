package ai.mordecai.shell.ui

import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.ColorScheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// Warm indie-game design system — Mordecai AI
// Inspired by handcrafted indie games: warm wood, aged brass, parchment,
// deep forest greens, amber lighting, muted cream text.
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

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
private val MordecaiAmberSoft = Color(0xFF5C3A1E)  // Soft amber shadow
private val MordecaiForest = Color(0xFF2C3E2E)     // Deep forest green — success
private val MordecaiBotanical = Color(0xFF6B8E5E)  // Muted botanical — secondary accents
private val MordecaiCopper = Color(0xFFB45F3E)     // Warm copper — error
private val MordecaiSage = Color(0xFF9CA88F)       // Sage green — surface variant
private val MordecaiOutline = Color(0xFF5A635B)    // Outline variant — subtle borders

// Light colours for text-on-colour contrast
private val MordecaiOnInk = Color(0xFFE8DCC8)      // Parchment on ink
private val MordecaiOnPanel = Color(0xFFE8DCC8)    // Parchment on panel
private val MordecaiOnBrass = Color(0xFF161B1D)    // Ink on brass
private val MordecaiOnForest = Color(0xFFE8DCC8)   // Parchment on forest green
private val MordecaiOnCopper = Color(0xFFFFFFFF)   // White on copper error

// Typography scales
// ────────────────────────────────────────────────────────────────────────────

// Display typography — large, characterful headings
val MordecaiTypeDisplay = TextStyle(
    fontSize = 32.sp,
    fontWeight = FontWeight.Bold,
    letterSpacing = (-0.25).sp,
)

// Screen headings
val MordecaiTypeHeadline = TextStyle(
    fontSize = 24.sp,
    fontWeight = FontWeight.SemiBold,
    letterSpacing = (-0.15).sp,
)

// Section headings
val MordecaiTypeSection = TextStyle(
    fontSize = 18.sp,
    fontWeight = FontWeight.Medium,
    letterSpacing = 0.sp,
)

// Body text
val MordecaiTypeBody = TextStyle(
    fontSize = 16.sp,
    fontWeight = FontWeight.Normal,
    letterSpacing = 0.sp,
)

// Supporting / small text
val MordecaiTypeSupporting = TextStyle(
    fontSize = 13.sp,
    fontWeight = FontWeight.Normal,
    letterSpacing = 0.1.sp,
)

// Technical / monospace typography — for code, logs, terminal output
val MordecaiTypeMono = TextStyle(
    fontSize = 14.sp,
    fontWeight = FontWeight.Normal,
    letterSpacing = 0.1.sp,
    fontFamily = FontFamily.Monospace,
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
    onError = MordecaiOnCopper,
    errorContainer = Color(0xFF3E2A23),
    onErrorContainer = Color(0xFFFFE5D8),
)

@Composable
fun MordecaiTheme(
    content: @Composable () -> Unit,
) {
    MaterialTheme(
        colorScheme = MordecaiDarkColors,
        typography = Typography(
            displayLarge = MordecaiTypeDisplay,
            headlineMedium = MordecaiTypeHeadline,
            titleLarge = MordecaiTypeSection,
            titleMedium = MordecaiTypeSection.copy(fontSize = 16.sp, fontWeight = FontWeight.Medium),
            bodyLarge = MordecaiTypeBody,
            bodyMedium = MordecaiTypeBody.copy(fontSize = 15.sp),
            bodySmall = MordecaiTypeSupporting,
            labelLarge = MordecaiTypeSection.copy(fontSize = 14.sp),
            labelMedium = MordecaiTypeSupporting.copy(fontSize = 13.sp),
            labelSmall = MordecaiTypeSupporting.copy(fontSize = 11.sp),
        ),
        shapes = Shapes(
            small = MordecaiShapeSmall,
            medium = MordecaiShapeMedium,
            large = MordecaiShapeLarge,
        ),
        content = content,
    )
}

// Convenience accessors
val MordecaiColors: ColorScheme
    @Composable
    get() = MaterialTheme.colorScheme

val MordecaiTypography: Typography
    @Composable
    get() = MaterialTheme.typography
