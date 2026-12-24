package ai.mordecai.shell.ui.world.scenes

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import ai.mordecai.shell.ui.pixel.PixelColors
import ai.mordecai.shell.ui.world.PixelEnvironment
import ai.mordecai.shell.ui.world.PixelScene
import ai.mordecai.shell.ui.world.PixelSceneClock
import ai.mordecai.shell.ui.world.PixelWorld
import ai.mordecai.shell.ui.world.PixelWorldLifecycle
import ai.mordecai.shell.ui.world.creatures.CreatureAnimationPlayer
import ai.mordecai.shell.ui.world.creatures.CreatureBehavior
import ai.mordecai.shell.ui.world.creatures.CreatureDefinition
import ai.mordecai.shell.ui.world.creatures.CreatureRegistry
import ai.mordecai.shell.ui.world.creatures.CreatureState
import ai.mordecai.shell.ui.world.creatures.PixelCreature
import ai.mordecai.shell.ui.world.particles.ParticleLayer
import ai.mordecai.shell.ui.world.particles.ParticlePresets

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// WorkshopScene — the Home / assistant environment.
// A cozy workshop with active lanterns, dust, fireflies, and a small creature.
// The interface (avatar, chat, controls) is rendered in the interface layer so
// it stays readable above the world. Particles render above chrome.
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun WorkshopScene(
    clock: PixelSceneClock,
    environment: PixelEnvironment = PixelEnvironment.Workshop,
    interfaceContent: @Composable () -> Unit = {},
    modifier: Modifier = Modifier,
) {
    PixelWorldLifecycle(clock)
    PixelScene(
        environment = environment,
        clock = clock,
        background = {
            // Distant warm glow — placeholder silhouette (original art).
            Box(modifier = Modifier.fillMaxSize()) { }
        },
        midground = {
            // Midground furniture / workshop silhouettes.
            Box(modifier = Modifier.fillMaxSize()) { }
        },
        content = interfaceContent,
        foreground = {
            // Foreground decorations (lanterns, small objects).
            Box(modifier = Modifier.fillMaxSize()) { }
        },
        modifier = modifier,
    )
}
