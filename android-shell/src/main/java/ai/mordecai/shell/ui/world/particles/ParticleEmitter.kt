package ai.mordecai.shell.ui.world.particles

import androidx.compose.ui.graphics.Color
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Fill
import kotlin.math.cos
import kotlin.math.sin

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// Particle emitter.
// Owns a particle pool for one preset, spawns particles over time, advances
// physics each tick, and draws active particles into a DrawScope. All motion is
// frame-rate independent (pixels per second) and driven by the shared scene
// clock delta so multiple emitters stay temporally coherent.
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class ParticleEmitter(
    private val preset: ParticlePreset,
    private val pool: ParticlePool,
    private val rng: java.util.Random = java.util.Random(preset.id.hashCode().toLong()),
) {
    private var spawnAccumulatorSeconds = 0f
    private var width: Float = 0f
    private var height: Float = 0f
    private var windX: Float = 0f // external wind, pixels per second

    fun setBounds(width: Float, height: Float) {
        this.width = width
        this.height = height
    }

    fun setWind(windX: Float) { this.windX = windX }

    /** Spawn rate in particles per second, scaled by density (0..1). */
    private fun spawnRate(density: Float): Float = when (preset.id) {
        "rain" -> 40f * density
        "dust" -> 6f * density
        "firefly" -> 2.5f * density
        "ember", "lantern_spark" -> 5f * density
        "leaf" -> 1.2f * density
        "pollen" -> 8f * density
        "mist" -> 1.5f * density
        "magic_mote" -> 3f * density
        "ash" -> 3f * density
        "shooting_star" -> 0.08f * density // rare
        else -> 4f * density
    }

    fun update(deltaSeconds: Float, density: Float) {
        spawnAccumulatorSeconds += deltaSeconds
        val rate = spawnRate(density)
        val interval = if (rate > 0f) 1f / rate else Float.POSITIVE_INFINITY
        while (spawnAccumulatorSeconds >= interval && pool.activeCount() < pool.size()) {
            spawn()
            spawnAccumulatorSeconds -= interval
        }

        val active = pool.allActive().toMutableList()
        for (p in active) {
            val life = p.preset.lifespanSeconds.coerceAtLeast(0.001f)
            p.age += deltaSeconds
            if (p.age >= life) {
                pool.checkin(p)
                continue
            }
            val t = p.age / life

            // Physics (pixels per second, frame-rate independent).
            p.vx += (p.preset.ax + windX) * deltaSeconds
            p.vy += p.preset.ay * deltaSeconds
            p.x += p.vx * deltaSeconds
            p.y += p.vy * deltaSeconds

            // Wrap horizontally so effects never leave a hard edge.
            if (width > 0f) {
                when {
                    p.x < -p.preset.sizePx -> p.x += width + 2 * p.preset.sizePx
                    p.x > width + p.preset.sizePx -> p.x -= width + 2 * p.preset.sizePx
                }
            }

            // Opacity curve: fade in, sustain, fade out, with optional pulse.
            val fadeIn = p.preset.fadeInSeconds
            val fadeOut = p.preset.fadeOutSeconds
            var opacity = 1f
            if (t < fadeIn / life) opacity = t / (fadeIn / life).coerceAtLeast(0.001f)
            else if (t > 1f - fadeOut / life) opacity = (1f - t) / (fadeOut / life).coerceAtLeast(0.001f)
            if (p.preset.oscillateOpacity) {
                opacity *= 0.6f + 0.4f * cos(t * 6.2831853f * 2f).coerceAtLeast(0f)
            }
            p.opacity = opacity.coerceIn(0f, 1f)

            // Frame animation.
            if (p.preset.frameCount > 1) {
                p.frame = (t / p.preset.frameDurationSeconds * p.preset.frameCount)
                    .toInt()
                    .coerceIn(0, p.preset.frameCount - 1)
            }

            // Optional scale pulse.
            if (p.preset.oscillateScale) {
                p.scale = 0.85f + 0.3f * sin(t * 6.2831853f).coerceAtLeast(-1f).coerceAtMost(1f)
            }
        }
    }

    fun draw(drawScope: DrawScope, alpha: Float = 1f) {
        if (width <= 0f || height <= 0f) return
        for (p in pool.allActive()) {
            val color = with(p.preset.color) {
                Color(
                    red = red,
                    green = green,
                    blue = blue,
                    alpha = (alpha * p.opacity * this.alpha).coerceIn(0f, 1f),
                )
            }
            val half = p.preset.sizePx * p.scale / 2f
            val cx = p.x
            val cy = p.y
            when (preset.id) {
                "rain" -> drawScope.drawLine(
                    color = color,
                    start = Offset(cx, cy - half * 3f),
                    end = Offset(cx, cy + half * 3f),
                    strokeWidth = half.coerceAtLeast(0.5f),
                )
                else -> drawScope.drawCircle(
                    color = color,
                    center = Offset(cx, cy),
                    radius = half,
                    style = Fill,
                )
            }
        }
    }

    private fun spawn() {
        val p = pool.checkout(preset) ?: return
        p.x = preset.spawnXRange.random(rng)
        p.y = preset.spawnYRange.random(rng)
        p.vx = preset.vxRange.random(rng)
        p.vy = preset.vyRange.random(rng)
        p.age = 0f
        p.scale = 1f
        p.frame = 0
        p.active = true
    }
}
