package ai.mordecai.shell.ui.world.scenes

import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import ai.mordecai.shell.ui.world.PixelEnvironment
import ai.mordecai.shell.ui.world.PixelEnvironments
import ai.mordecai.shell.ui.world.PixelScene
import ai.mordecai.shell.ui.world.PixelSceneClock
import ai.mordecai.shell.ui.world.PixelWorldLifecycle

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// WorkshopScene — the Home / assistant environment.
// A cozy workshop with active lanterns, dust, fireflies, and a small creature.
// The interface (avatar, chat, controls) is rendered in the interface layer so
// it stays readable above the world. Particles render above chrome.
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun WorkshopScene(
    clock: PixelSceneClock,
    environment: PixelEnvironment = PixelEnvironments.Workshop,
    interfaceContent: @Composable () -> Unit = {},
    modifier: Modifier = Modifier,
) {
    PixelWorldLifecycle(clock)
    PixelScene(
        environment = environment,
        clock = clock,
        background = {
            PixelWorkshopBackground(clock)
        },
        content = interfaceContent,
        foreground = {
            PixelWorkshopForeground()
        },
        modifier = modifier,
    )
}
