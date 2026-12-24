package ai.mordecai.shell.ui.world

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import ai.mordecai.shell.ui.pixel.PixelQualityPreset

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelWorld — top-level living-world container.
// Creates and owns a shared scene clock, exposes the active quality preset,
// and pauses the clock when the composition leaves the composition so no
// CPU/GPU time is spent animating invisible scenes.
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelWorld(
    environment: PixelEnvironment,
    qualityPreset: PixelQualityPreset = PixelQualityPreset.Balanced,
    content: @Composable (PixelSceneClock) -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
) {
    val clock = rememberPixelSceneClock(environment, qualityPreset)

    Box(modifier = modifier.fillMaxSize()) {
        content(clock)
    }

    // Pause the scene clock when this world is disabled so invisible scenes do
    // not animate. Resumed when re-enabled.
    LaunchedEffect(Unit, enabled) {
        if (!enabled) {
            clock.pause()
        } else {
            clock.resume()
        }
    }
}

/**
 * Creates a clock configured for the quality preset. Lower presets run fewer
 * animated layers (handled by each layer) but the clock always advances so
 * state stays coherent across pause/resume.
 */
@Composable
private fun rememberPixelSceneClock(
    environment: PixelEnvironment,
    qualityPreset: PixelQualityPreset,
): PixelSceneClock {
    return remember(environment, qualityPreset) {
        PixelSceneClock()
    }
}
