package ai.mordecai.shell.ui.world

import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.ui.platform.LocalLifecycleOwner
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.ProcessLifecycleOwner

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PixelWorldLifecycle — ties a scene clock to the Android process lifecycle.
// When the app is backgrounded (ON_STOP) all scene clocks pause so invisible
// worlds do not animate; they resume on ON_START. No permanent wake locks are
// acquired and no animation runs when the user cannot see it.
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@Composable
fun PixelWorldLifecycle(clock: PixelSceneClock, enabled: Boolean = true) {
    val clockRef = rememberUpdatedState(clock)

    DisposableEffect(enabled) {
        val observer = LifecycleEventObserver { _, event ->
            val c = clockRef.value
            when (event) {
                androidx.lifecycle.Event.ON_STOP -> c.pause()
                androidx.lifecycle.Event.ON_START -> if (enabled) c.resume()
                else -> Unit
            }
        }
        ProcessLifecycleOwner.get().lifecycle.addObserver(observer)
        onDispose {
            ProcessLifecycleOwner.get().lifecycle.removeObserver(observer)
        }
    }
}
