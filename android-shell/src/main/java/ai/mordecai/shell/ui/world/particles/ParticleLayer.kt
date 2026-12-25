package ai.mordecai.shell.ui.world.particles

import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.foundation.layout.Box
import androidx.compose.runtime.withFrameNanos
import ai.mordecai.shell.ui.pixel.PixelQualityPreset
import ai.mordecai.shell.ui.world.PixelEnvironment
import ai.mordecai.shell.ui.world.PixelSceneClock

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// ParticleLayer — Compose-facing particle system.
// One layer per scene owns a pool + emitter per enabled preset. A single shared
// clock loop advances all emitters and draws into one Canvas so recomposition
// stays localized to this layer and no per-frame allocations occur.
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun ParticleLayer(
    environment: PixelEnvironment,
    clock: PixelSceneClock,
    modifier: Modifier = Modifier,
    windX: Float = 0f,
    enabled: Boolean = true,
) {
    val actualMax = when (environment.qualityPreset) {
        PixelQualityPreset.Off -> 0
        PixelQualityPreset.Low -> 12
        PixelQualityPreset.Balanced -> 36
        PixelQualityPreset.Cinematic -> 72
    }

    val pool = remember { ParticlePool(actualMax) }
    val emitters = remember(environment) {
        enabledPresets(environment).map { preset ->
            ParticleEmitter(preset, pool)
        }
    }
    val bounds = remember { mutableStateOf(0f to 0f) }

    val drawUpdate = rememberUpdatedState {
        drawScope: DrawScope, alpha: Float ->
        val w = drawScope.size.width
        val h = drawScope.size.height
        if (w != bounds.value.first || h != bounds.value.second) {
            bounds.value = w to h
            emitters.forEach { it.setBounds(w, h) }
        }
        emitters.forEach { it.setWind(windX) }
        emitters.forEach { it.draw(drawScope, alpha) }
    }

    Box(
        modifier = modifier
            .fillMaxSize()
            .drawBehind { drawUpdate.value(this, 1f) },
    )

    // Advance the clock and emitters each frame. Recomposition stays localized
    // to this layer; no per-frame allocations occur because particles are pooled.
    LaunchedEffect(Unit, enabled, clock) {
        if (!enabled) return@LaunchedEffect
        var lastNanos = 0L
        while (true) {
            withFrameNanos { frameTimeNanos ->
                if (lastNanos == 0L) lastNanos = frameTimeNanos
                val deltaSeconds = (frameTimeNanos - lastNanos) / 1_000_000_000f
                lastNanos = frameTimeNanos
                clock.tick(frameTimeNanos)
                if (!clock.isPaused && deltaSeconds > 0f) {
                    emitters.forEach { it.update(deltaSeconds.coerceIn(0f, 0.05f), environment.particleDensity) }
                }
            }
        }
    }
}

private fun enabledPresets(env: PixelEnvironment): List<ParticlePreset> {
    if (env.particleDensity <= 0f) return emptyList()
    val density = env.particleDensity
    return buildList {
        add(ParticlePresets.dust())
        if (density > 0.3f) add(ParticlePresets.pollen())
        if (density > 0.5f) {
            add(ParticlePresets.firefly())
            add(ParticlePresets.ember())
        }
        if (density > 0.8f) {
            add(ParticlePresets.magicMote())
            add(ParticlePresets.leaf())
        }
    }
}
