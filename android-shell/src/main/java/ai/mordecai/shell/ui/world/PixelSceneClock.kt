package ai.mordecai.shell.ui.world

import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.platform.LocalLifecycleOwner
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.rememberCoroutineScope
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.ProcessLifecycleOwner
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withFrameNanos

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// Shared scene clock.
// Every animation in a scene (particles, creatures, parallax) reads from the
// same clock so motion stays temporally coherent. The clock can be paused when
// the scene is invisible or backgrounded so no CPU/GPU time is wasted.
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class PixelSceneClock {
    var currentTimeMillis: Long by mutableStateOf(System.currentTimeMillis())
    var isPaused: Boolean by mutableStateOf(false)
    private var lastFrameNanos: Long = 0

    fun tick(frameTimeNanos: Long) {
        if (isPaused) {
            lastFrameNanos = frameTimeNanos
            return
        }
        val deltaMillis = (frameTimeNanos - lastFrameNanos) / 1_000_000
        lastFrameNanos = frameTimeNanos
        if (deltaMillis > 0) {
            currentTimeMillis += deltaMillis.coerceAtMost(100) // cap spiral on resume
        }
    }

    fun pause() { isPaused = true }
    fun resume() { isPaused = false; lastFrameNanos = 0 }

    val elapsedMillis: Long
        get() = currentTimeMillis
}

@Composable
fun rememberPixelSceneClock(): PixelSceneClock = remember {
    PixelSceneClock()
}

/**
 * Drives the clock with Compose frames. The clock pauses when the process
 * lifecycle is stopped (app backgrounded) and resumes when started again.
 */
@Composable
fun PixelSceneClockDriver(clock: PixelSceneClock, enabled: Boolean = true) {
    val scope = rememberCoroutineScope()
    val lifecycle = LocalLifecycleOwner.current.lifecycle.currentState
    DisposableEffect(clock, enabled, lifecycle) {
        var job = kotlinx.coroutines.Job()
        if (enabled) {
            job = scope.launch(CoroutineStart.LAZY) {
                while (isActive) {
                    withFrameNanos { frameTimeNanos ->
                        clock.tick(frameTimeNanos)
                    }
                }
            }
            job.start()
        }
        // Pause when the app is backgrounded.
        val observer = LifecycleEventObserver { _, event ->
            if (event == androidx.lifecycle.Event.ON_STOP) clock.pause()
            if (event == androidx.lifecycle.Event.ON_START) clock.resume()
        }
        ProcessLifecycleOwner.get().lifecycle.addObserver(observer)
        onDispose {
            job.cancel()
            ProcessLifecycleOwner.get().lifecycle.removeObserver(observer)
        }
    }
}
