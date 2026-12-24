package ai.mordecai.shell.ui

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

// Micro-animations — simplified to use only basic, well-supported APIs

/**
 * Returns true if reduced motion is enabled (animation scale <= 0f).
 */
fun ReducedMotionEnabled(animationScale: Float): Boolean =
    animationScale <= 0f

/**
 * Coerces a transition duration based on animation scale.
 */
fun MordecaiTransitionMs(animationScale: Float, defaultMs: Long): Long =
    if (animationScale <= 0f) 0L else defaultMs

/**
 * Success pulse — a brief "all good" animation.
 */
@Composable
fun MordecaiSuccessPulse(
    active: Boolean,
    content: @Composable () -> Unit,
    modifier: Modifier = Modifier,
) {
    AnimatedVisibility(
        visible = active,
        enter = fadeIn(tween(200)),
        exit = fadeOut(tween(200)),
        modifier = modifier,
    ) {
        content()
    }
}

/**
 * Standard composition-local animation scale reader.
 */
fun MordecaiAnimationScale(context: android.content.Context): Float =
    android.provider.Settings.Global.getFloat(
        context.contentResolver,
        android.provider.Settings.Global.ANIMATOR_DURATION_SCALE,
        1f,
    ).coerceIn(0f, 1f)
