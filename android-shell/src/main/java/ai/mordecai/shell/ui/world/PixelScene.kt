package ai.mordecai.shell.ui.world

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import ai.mordecai.shell.ui.world.particles.ParticleLayer

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelScene — a living environment scene composed of ordered render layers.
// Layers draw bottom-to-top so the interactive interface stays on top of the
// world while particles render above chrome without hiding input. The scene
// owns a shared clock so every animated layer stays temporally coherent.
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelScene(
    environment: PixelEnvironment,
    clock: PixelSceneClock,
    background: @Composable () -> Unit = {},
    midground: @Composable () -> Unit = {},
    content: @Composable () -> Unit = {},
    foreground: @Composable () -> Unit = {},
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
) {
    Box(modifier = modifier.fillMaxSize()) {
        // Layer 0: distant atmospheric background.
        Box(modifier = Modifier.fillMaxSize()) {
            Box(modifier = Modifier.fillMaxSize().background(environment.ambientColor))
            background()
        }

        // Layer 1: environmental silhouettes (static shapes, no input).
        Box(modifier = Modifier.fillMaxSize()) {
            midground()
        }

        // Layer 2: interactive interface — controls, panels, conversation bubbles.
        Box(modifier = Modifier.fillMaxSize()) {
            content()
        }

        // Layer 3: foreground decorations.
        Box(modifier = Modifier.fillMaxSize()) {
            foreground()
        }

        // Layer 4: contextual particles above everything.
        if (enabled && environment.particleDensity > 0f) {
            ParticleLayer(
                environment = environment,
                clock = clock,
                modifier = Modifier.fillMaxSize(),
                enabled = true,
            )
        }
    }
}
