package ai.mordecai.shell.ui.world

import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.ui.platform.LocalLifecycleOwner
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelWorldLifecycle — ties a scene clock to the Android process lifecycle.
// When the app is backgrounded (ON_STOP) all scene clocks pause so invisible
// worlds do not animate; they resume on ON_START. No permanent wake locks are
// acquired and no animation runs when the user cannot see it.
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelWorldLifecycle(clock: PixelSceneClock, enabled: Boolean = true) {
    val clockRef = rememberUpdatedState(clock)

    val lifecycle = LocalLifecycleOwner.current.lifecycle
    DisposableEffect(enabled, lifecycle) {
        val observer = LifecycleEventObserver { _, event ->
            val c = clockRef.value
            when (event) {
                Lifecycle.Event.ON_STOP -> c.pause()
                Lifecycle.Event.ON_START -> if (enabled) c.resume()
                else -> Unit
            }
        }
        lifecycle.addObserver(observer)
        onDispose {
            lifecycle.removeObserver(observer)
        }
    }
}
