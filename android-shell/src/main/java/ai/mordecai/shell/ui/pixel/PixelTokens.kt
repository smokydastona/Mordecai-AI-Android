package ai.mordecai.shell.ui.pixel

import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp

/** Converts an ARGB token integer into the Compose color type. */
fun Int.toColor(): Color = Color(this)

import androidx.compose.ui.unit.sp

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// Lantern & Iron design tokens — Compose adapter
// Source of truth: design-system/tokens/*.json
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

// Base colors (hex from design-system/tokens/colors.json)
object PixelColors {
    val Midnight = 0xFF10191D.toInt()   // Main background
    val Forest = 0xFF263533.toInt()     // Main panel surface
    val DeepWood = 0xFF594338.toInt()   // Wood accents
    val Brass = 0xFFD0A65B.toInt()      // Focus and primary accents
    val Parchment = 0xFFE9DCC4.toInt()  // Primary text
    val Sage = 0xFF789D91.toInt()       // Secondary accents
    val Charcoal = 0xFF192326.toInt()   // Editor and terminal surfaces
    val Copper = 0xFF9E583E.toInt()     // Error
    val Moss = 0xFF86A56F.toInt()       // Success
    val Lantern = 0xFFE6B96C.toInt()    // Highlights and progress

    // Atmosphere accents
    val Firefly = 0xFFB8E986.toInt()    // Firefly glow and light particles
    val Ember = 0xFFE67E53.toInt()      // Ember and ash particles
    val Moonlight = 0xFFC7CEEA.toInt()  // Moonlight and night atmosphere
    val Rain = 0xFF7EA8C4.toInt()       // Rain and mist particles
    val Magic = 0xFFC39BD3.toInt()      // Magical motes and spell effects
    val Ash = 0xFF5A5A5A.toInt()        // Floating ash and dust
    val Spark = 0xFFF4E285.toInt()      // Lantern sparks
    val ShootingStar = 0xFFE8F4FD.toInt() // Distant shooting stars

    // Semantic states
    val Disabled = 0xFF6B645A.toInt()
    val Warning = Brass
    val Error = Copper
    val Selected = Brass
    val Hover = Lantern
    val Pressed = Copper
    val Success = Moss
    val Offline = Disabled
    val Pending = Lantern
    val Active = Moss
    val Blocked = Copper

    // Assistant activity states
    val AssistantIdle = Sage.toInt()
    val AssistantWorking = Lantern.toInt()
    val AssistantError = Copper.toInt()

    // Surface elevations
    val PanelElevated = 0xFF2E403C.toInt()
    val PanelLight = 0xFF3A4C48.toInt()
    val BrassDark = 0xFF8F731E.toInt()

    // Text
    val TextSecondary = 0xFFD8CBBF.toInt()
    val TextMuted = 0xFF8B7D6B.toInt()
    val TextOnBrass = 0xFF161B1D.toInt()
    val TextOnError = 0xFFFFFFFF.toInt()

    // Outlines
    val OutlineDefault = 0xFF4A4D50.toInt()
    val OutlineVariant = 0xFF6B645A.toInt()
    val OutlineFocus = Brass
    val OutlineError = Copper
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// Spacing — 4dp base grid
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

object PixelSpacing {
    val Base = 4.dp
    val Xs = 4.dp
    val Sm = 8.dp
    val Md = 16.dp
    val Lg = 24.dp
    val Xl = 32.dp

    // Minimum touch target for primary interactive controls
    val MinTouchTarget = 48.dp

    // Icon sizes aligned to the 4dp grid
    val IconSmall = 20.dp
    val IconMedium = 24.dp
    val IconLarge = 32.dp
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// Radii — pixel-stepped, no conventional rounded Material corners
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

object PixelRadii {
    val None = 0.dp
    val Xs = 4.dp
    val Sm = 8.dp
    val Md = 12.dp
    val Lg = 16.dp
    val Full = 9999.dp // avatar frames and circular badges only
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// Typography scale
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

object PixelType {
    const val PixelDisplay = "Press Start 2P"
    const val Body = "Inter"
    const val Code = "JetBrains Mono"

    object Size {
        val Display = 24.sp
        val Heading = 20.sp
        val Section = 16.sp
        val Body = 14.sp
        val Label = 12.sp
        val Caption = 11.sp
        val Code = 13.sp
        val Terminal = 13.sp
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// Animation durations
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

object PixelAnimation {
    val Instant = 0L
    val Fast = 120L
    val Standard = 200L
    val Slow = 300L
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// Animation quality presets
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

enum class PixelQualityPreset {
    Off, Low, Balanced, Cinematic
}

object PixelQuality {
    val Default = PixelQualityPreset.Balanced

    fun particleMaxCount(preset: PixelQualityPreset): Int = when (preset) {
        PixelQualityPreset.Off -> 0
        PixelQualityPreset.Low -> 12
        PixelQualityPreset.Balanced -> 36
        PixelQualityPreset.Cinematic -> 72
    }

    fun creatureMaxCount(preset: PixelQualityPreset): Int = when (preset) {
        PixelQualityPreset.Off -> 0
        PixelQualityPreset.Low -> 1
        PixelQualityPreset.Balanced -> 3
        PixelQualityPreset.Cinematic -> 6
    }

    fun parallaxEnabled(preset: PixelQualityPreset): Boolean = preset != PixelQualityPreset.Off && preset != PixelQualityPreset.Low

    fun cinematicTransitionsEnabled(preset: PixelQualityPreset): Boolean = preset in setOf(PixelQualityPreset.Balanced, PixelQualityPreset.Cinematic)
}
