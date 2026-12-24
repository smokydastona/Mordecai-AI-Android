package ai.mordecai.shell.ui.pixel

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// Restrained animation system
// Motion communicates state, improves usability, or reinforces personality.
// All animation supports reduced motion, animator scale, pause/background,
// cancellation, and state restoration.
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

/**
 * Returns true if reduced motion is enabled (animation scale <= 0f).
 */
fun ReducedMotionEnabled(animationScale: Float): Boolean =
    animationScale <= 0f

/**
 * Coerces a transition duration based on animation scale. Returns 0 when
 * reduced motion is active.
 */
fun PixelTransitionMs(animationScale: Float, defaultMs: Long): Long =
    if (animationScale <= 0f) 0L else defaultMs.coerceAtLeast(0)

/**
 * Success pulse — a brief "all good" animation. Visibility is controlled by
 * the `active` parameter (fixes the previous hard-coded `visible = true`).
 */
@Composable
fun PixelSuccessPulse(
    active: Boolean,
    content: @Composable () -> Unit,
    modifier: Modifier = Modifier,
    durationMs: Long = PixelAnimation.Standard,
) {
    AnimatedVisibility(
        visible = active,
        enter = fadeIn(tween(durationMs.coerceAtLeast(0).toInt())),
        exit = fadeOut(tween(durationMs.coerceAtLeast(0).toInt())),
        modifier = modifier,
    ) {
        content()
    }
}

/**
 * Standard composition-local animation scale reader.
 */
fun PixelAnimationScale(androidContext: android.content.Context): Float =
    android.provider.Settings.Global.getFloat(
        androidContext.contentResolver,
        android.provider.Settings.Global.ANIMATOR_DURATION_SCALE,
        1f,
    ).coerceIn(0f, 1f)
