package ai.mordecai.shell.ui.world.particles

import androidx.compose.ui.graphics.Color
import ai.mordecai.shell.ui.pixel.PixelColors
import ai.mordecai.shell.ui.pixel.toColor

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// Particle presets — original pixel-art effect definitions.
// Each preset defines spawn physics and visual progression so every effect has
// an understandable purpose. All values are in scene-local pixels and seconds.
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

object ParticlePresets {

    // Floating dust — slow, lazy drift in shafts of light. Settles on surfaces.
    fun dust() = ParticlePreset(
        id = "dust",
        color = PixelColors.Ash.toColor(),
        sizePx = 2f,
        lifespanSeconds = 6f,
        spawnXRange = FloatRange(-40f, 40f),
        spawnYRange = FloatRange(-20f, 20f),
        vxRange = FloatRange(-12f, 12f),
        vyRange = FloatRange(-8f, 4f),
        ax = 0f,
        ay = 0.6f, // gentle downward drift
        frameCount = 1,
        fadeInSeconds = 0.8f,
        fadeOutSeconds = 1.2f,
        oscillateOpacity = true,
    )

    // Fireflies — gentle bioluminescent drift with a soft glow pulse. Drawn to
    // lanterns; they pause near light sources.
    fun firefly() = ParticlePreset(
        id = "firefly",
        color = PixelColors.Firefly.toColor(),
        sizePx = 3f,
        lifespanSeconds = 9f,
        spawnXRange = FloatRange(-60f, 60f),
        spawnYRange = FloatRange(-40f, 10f),
        vxRange = FloatRange(-20f, 20f),
        vyRange = FloatRange(-16f, 4f),
        ax = 0f,
        ay = 0.2f,
        frameCount = 2,
        frameDurationSeconds = 0.5f,
        fadeInSeconds = 0.6f,
        fadeOutSeconds = 0.8f,
        oscillateOpacity = true,
    )

    // Embers — rising warm sparks from a hearth or lantern. Short lifespan.
    fun ember() = ParticlePreset(
        id = "ember",
        color = PixelColors.Ember.toColor(),
        sizePx = 2.5f,
        lifespanSeconds = 2.2f,
        spawnXRange = FloatRange(-8f, 8f),
        spawnYRange = FloatRange(2f, 6f),
        vxRange = FloatRange(-6f, 6f),
        vyRange = FloatRange(-28f, -14f),
        ax = 0f,
        ay = -1.5f, // buoyant upward
        frameCount = 3,
        frameDurationSeconds = 0.12f,
        fadeInSeconds = 0.1f,
        fadeOutSeconds = 0.5f,
    )

    // Falling leaves — slow rotation as they drift downward.
    fun leaf() = ParticlePreset(
        id = "leaf",
        color = PixelColors.Moss.toColor(),
        sizePx = 5f,
        lifespanSeconds = 5f,
        spawnXRange = FloatRange(-50f, 50f),
        spawnYRange = FloatRange(-30f, 0f),
        vxRange = FloatRange(-10f, 10f),
        vyRange = FloatRange(-18f, -6f),
        ax = 0f,
        ay = 0.4f,
        frameCount = 4,
        frameDurationSeconds = 0.3f,
        fadeInSeconds = 0.4f,
        fadeOutSeconds = 0.8f,
        oscillateScale = true,
    )

    // Drifting pollen — tiny motes in a sunbeam, nearly static with gentle sway.
    fun pollen() = ParticlePreset(
        id = "pollen",
        color = PixelColors.Parchment.toColor().copy(alpha = 0.5f),
        sizePx = 1.5f,
        lifespanSeconds = 8f,
        spawnXRange = FloatRange(-30f, 30f),
        spawnYRange = FloatRange(-15f, 15f),
        vxRange = FloatRange(-6f, 6f),
        vyRange = FloatRange(-3f, 1f),
        ax = 0f,
        ay = 0.2f,
        frameCount = 1,
        fadeInSeconds = 1f,
        fadeOutSeconds = 1f,
        oscillateOpacity = true,
    )

    // Light rain — vertical streaks, faster than dust.
    fun rain() = ParticlePreset(
        id = "rain",
        color = PixelColors.Rain.toColor(),
        sizePx = 1f,
        lifespanSeconds = 1.5f,
        spawnXRange = FloatRange(-40f, 40f),
        spawnYRange = FloatRange(-25f, 0f),
        vxRange = FloatRange(-2f, 2f),
        vyRange = FloatRange(-90f, -50f),
        ax = 0f,
        ay = 0f,
        frameCount = 1,
        fadeInSeconds = 0.05f,
        fadeOutSeconds = 0.05f,
    )

    // Mist — slow, low-lying, diffuse bands.
    fun mist() = ParticlePreset(
        id = "mist",
        color = PixelColors.Moonlight.toColor().copy(alpha = 0.35f),
        sizePx = 8f,
        lifespanSeconds = 12f,
        spawnXRange = FloatRange(-60f, 60f),
        spawnYRange = FloatRange(-8f, 4f),
        vxRange = FloatRange(-10f, 10f),
        vyRange = FloatRange(-2f, 1f),
        ax = 0f,
        ay = 0.1f,
        frameCount = 1,
        fadeInSeconds = 1.5f,
        fadeOutSeconds = 1.5f,
        oscillateOpacity = true,
    )

    // Magical motes — tiny sparkling points that drift and pulse.
    fun magicMote() = ParticlePreset(
        id = "magic_mote",
        color = PixelColors.Magic.toColor(),
        sizePx = 2f,
        lifespanSeconds = 4f,
        spawnXRange = FloatRange(-25f, 25f),
        spawnYRange = FloatRange(-20f, 5f),
        vxRange = FloatRange(-14f, 14f),
        vyRange = FloatRange(-18f, 2f),
        ax = 0f,
        ay = 0.1f,
        frameCount = 3,
        frameDurationSeconds = 0.15f,
        fadeInSeconds = 0.3f,
        fadeOutSeconds = 0.5f,
        oscillateOpacity = true,
    )

    // Floating ash — dark grey, slow fall from a fire.
    fun ash() = ParticlePreset(
        id = "ash",
        color = PixelColors.Ash.toColor(),
        sizePx = 2f,
        lifespanSeconds = 4.5f,
        spawnXRange = FloatRange(-12f, 12f),
        spawnYRange = FloatRange(2f, 6f),
        vxRange = FloatRange(-8f, 8f),
        vyRange = FloatRange(-14f, -4f),
        ax = 0f,
        ay = -0.8f,
        frameCount = 1,
        fadeInSeconds = 0.2f,
        fadeOutSeconds = 0.8f,
    )

    // Lantern sparks — bright brief upward flashes.
    fun lanternSpark() = ParticlePreset(
        id = "lantern_spark",
        color = PixelColors.Spark.toColor(),
        sizePx = 2f,
        lifespanSeconds = 1.1f,
        spawnXRange = FloatRange(-6f, 6f),
        spawnYRange = FloatRange(1f, 4f),
        vxRange = FloatRange(-10f, 10f),
        vyRange = FloatRange(-40f, -20f),
        ax = 0f,
        ay = -2f,
        frameCount = 2,
        frameDurationSeconds = 0.08f,
        fadeInSeconds = 0.05f,
        fadeOutSeconds = 0.3f,
    )

    // Distant shooting star — rare, fast diagonal streak.
    fun shootingStar() = ParticlePreset(
        id = "shooting_star",
        color = PixelColors.ShootingStar.toColor(),
        sizePx = 1.5f,
        lifespanSeconds = 0.9f,
        spawnXRange = FloatRange(-80f, -60f),
        spawnYRange = FloatRange(-40f, -10f),
        vxRange = FloatRange(110f, 150f),
        vyRange = FloatRange(-150f, -110f),
        ax = 0f,
        ay = 0f,
        frameCount = 1,
        fadeInSeconds = 0.05f,
        fadeOutSeconds = 0.05f,
    )
}
