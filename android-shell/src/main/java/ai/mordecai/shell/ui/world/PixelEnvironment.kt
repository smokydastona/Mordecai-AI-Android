package ai.mordecai.shell.ui.world

import androidx.compose.ui.graphics.Color
import ai.mordecai.shell.ui.pixel.PixelColors
import ai.mordecai.shell.ui.pixel.PixelQualityPreset
import ai.mordecai.shell.ui.pixel.toColor

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// Environment configuration for a scene.
// Drives ambient color, particle/creature density, parallax strength and the
// active quality preset. One instance per scene keeps decoration decoupled
// from business logic.
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

data class PixelEnvironment(
    val name: String,
    val ambientColor: Color = PixelColors.Midnight.toColor(),
    val glowColor: Color = PixelColors.Lantern.toColor(),
    val particleDensity: Float = 1f,        // 0.0 (none) to 1.0 (full)
    val creatureDensity: Float = 1f,        // 0.0 (none) to 1.0 (full)
    val parallaxStrength: Float = 0.05f,    // 0.0 (static) to 0.3 (strong)
    val cinematicTransitions: Boolean = false,
    val qualityPreset: PixelQualityPreset = PixelQualityPreset.Balanced,
) {
    fun scaledParticleCount(max: Int): Int = (max * particleDensity).toInt().coerceIn(0, max)
    fun scaledCreatureCount(max: Int): Int = (max * creatureDensity).toInt().coerceIn(0, max)
}

object PixelEnvironments {
    val Workshop = PixelEnvironment(
        name = "workshop",
        ambientColor = PixelColors.Midnight.toColor(),
        glowColor = PixelColors.Lantern.toColor(),
        particleDensity = 1f,
        creatureDensity = 1f,
        parallaxStrength = 0.04f,
        cinematicTransitions = true,
    )
    val Chat = PixelEnvironment(
        name = "chat",
        ambientColor = PixelColors.Charcoal.toColor(),
        glowColor = PixelColors.Brass.toColor(),
        particleDensity = 0.6f,
        creatureDensity = 0.5f,
        parallaxStrength = 0.03f,
        cinematicTransitions = true,
    )
    val Coding = PixelEnvironment(
        name = "coding",
        ambientColor = PixelColors.Charcoal.toColor(),
        glowColor = PixelColors.Sage.toColor(),
        particleDensity = 0.3f,
        creatureDensity = 0.2f,
        parallaxStrength = 0.02f,
        cinematicTransitions = false,
    )
    val Terminal = PixelEnvironment(
        name = "terminal",
        ambientColor = PixelColors.Midnight.toColor(),
        glowColor = PixelColors.Sage.toColor(),
        particleDensity = 0.1f,
        creatureDensity = 0f,
        parallaxStrength = 0f,
        cinematicTransitions = false,
    )
    val Devices = PixelEnvironment(
        name = "devices",
        ambientColor = PixelColors.Forest.toColor(),
        glowColor = PixelColors.Brass.toColor(),
        particleDensity = 0.5f,
        creatureDensity = 0.4f,
        parallaxStrength = 0.03f,
        cinematicTransitions = true,
    )
    val Automation = PixelEnvironment(
        name = "automation",
        ambientColor = PixelColors.DeepWood.toColor(),
        glowColor = PixelColors.Lantern.toColor(),
        particleDensity = 0.6f,
        creatureDensity = 0.3f,
        parallaxStrength = 0.02f,
        cinematicTransitions = true,
    )
    val Models = PixelEnvironment(
        name = "models",
        ambientColor = PixelColors.Charcoal.toColor(),
        glowColor = PixelColors.Magic.toColor(),
        particleDensity = 0.4f,
        creatureDensity = 0.3f,
        parallaxStrength = 0.02f,
        cinematicTransitions = false,
    )
    val Settings = PixelEnvironment(
        name = "settings",
        ambientColor = PixelColors.Forest.toColor(),
        glowColor = PixelColors.Parchment.toColor(),
        particleDensity = 0.2f,
        creatureDensity = 0f,
        parallaxStrength = 0.01f,
        cinematicTransitions = false,
    )
}
