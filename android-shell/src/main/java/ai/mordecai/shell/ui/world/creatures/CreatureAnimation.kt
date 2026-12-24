package ai.mordecai.shell.ui.world.creatures

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import ai.mordecai.shell.ui.world.PixelQualityPreset

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// CreatureAnimation — the authored motion for one creature behavior.
// Holds the sprite sheet, frame metadata, and playback timing. Frame count is
// documented per motion rather than blindly fixed at 16, and every authored
// frame must pass the global animation quality gate (no duplicates, meaningful
// motion, continuous loop).
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

data class CreatureAnimation(
    val id: String,
    val name: String,
    val spriteSheet: String,              // asset path
    val androidSheet: String,             // deployed Android asset path
    val backendSheet: String,             // deployed backend asset path
    val frameCount: Int,
    val frameWidthPx: Int,
    val frameHeightPx: Int,
    val sheetWidthPx: Int,
    val sheetHeightPx: Int,
    val durationMs: Int,                  // total loop duration
    val loop: Boolean = true,
    val qualityPreset: PixelQualityPreset = PixelQualityPreset.Balanced,
    val reducedMotionFallback: String = "static creature pose",
) {
    val sheetSize: Int get() = sheetWidthPx
    val frameSize: Int get() = frameWidthPx.coerceAtLeast(frameHeightPx)
}

/**
 * Runtime playback head for a creature animation. Advances frames based on
 * elapsed milliseconds and reports the current frame index.
 */
class CreatureAnimationPlayer(private val animation: CreatureAnimation) {
    var currentFrame: Int by mutableStateOf(0)
        private set

    private var lastUpdateMillis: Long = System.currentTimeMillis()
    var isPaused: Boolean = false
        private set

    fun pause() { isPaused = true }
    fun resume() {
        isPaused = false
        lastUpdateMillis = System.currentTimeMillis()
    }

    fun update(nowMillis: Long) {
        if (isPaused || animation.frameCount <= 1) return
        val elapsed = nowMillis - lastUpdateMillis
        lastUpdateMillis = nowMillis
        if (elapsed <= 0) return
        val msPerFrame = animation.durationMs / animation.frameCount.coerceAtLeast(1)
        val advance = (elapsed / msPerFrame.coerceAtLeast(1)).toInt()
        if (advance > 0) {
            currentFrame = if (animation.loop) {
                (currentFrame + advance) % animation.frameCount
            } else {
                (currentFrame + advance).coerceAtMost(animation.frameCount - 1)
            }
        }
    }

    fun reset() {
        currentFrame = 0
        lastUpdateMillis = System.currentTimeMillis()
    }
}
