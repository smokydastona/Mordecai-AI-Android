package ai.mordecai.shell.ui.world.particles

import androidx.compose.ui.graphics.Color

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// A single animated particle.
// Particles are pooled and reused; fields are mutated in place during update so
// no allocations occur per frame.
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

data class Particle(
    // Preset this particle was spawned from (drives visual style and physics).
    var preset: ParticlePreset,
    // Current position in scene-local pixels.
    var x: Float = 0f,
    var y: Float = 0f,
    // Velocity in pixels per second.
    var vx: Float = 0f,
    var vy: Float = 0f,
    // Acceleration in pixels per second squared.
    var ax: Float = 0f,
    var ay: Float = 0f,
    // Normalized age 0.0 (just spawned) to 1.0 (expired).
    var age: Float = 0f,
    // Current opacity 0.0 to 1.0.
    var opacity: Float = 1f,
    // Current scale multiplier.
    var scale: Float = 1f,
    // Current animation frame index within the preset's frame sheet.
    var frame: Int = 0,
    // Whether this particle is currently active in the pool.
    var active: Boolean = false,
) {
    fun reset() {
        active = false
        age = 0f
        opacity = 1f
        scale = 1f
        frame = 0
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// Declaration of a particle effect. Each preset defines spawn physics and the
// visual progression over the particle's lifetime.
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

data class ParticlePreset(
    val id: String,
    val color: Color,
    val sizePx: Float,
    val lifespanSeconds: Float,
    val spawnXRange: FloatRange = FloatRange(0f, 0f),
    val spawnYRange: FloatRange = FloatRange(0f, 0f),
    val vxRange: FloatRange = FloatRange(0f, 0f),
    val vyRange: FloatRange = FloatRange(0f, 0f),
    val ax: Float = 0f,
    val ay: Float = 0f,
    val frameCount: Int = 1,
    val frameDurationSeconds: Float = 0.1f,
    val fadeInSeconds: Float = 0.05f,
    val fadeOutSeconds: Float = 0.1f,
    val oscillateOpacity: Boolean = false,
    val oscillateScale: Boolean = false,
)

data class FloatRange(val start: Float, val end: Float) {
    fun random(rng: java.util.Random): Float = start + rng.nextFloat() * (end - start)
}
