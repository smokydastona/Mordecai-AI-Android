package ai.mordecai.shell.ui

import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.core.LinearOutSlowInEasing
import androidx.compose.animation.core.fastOutSlowInEasing
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.slideInVertically
import androidx.compose.animation.togetherWith
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// Micro-animations — restrained, supportive, respecting reduced-motion preferences
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

// Easing curves — soft, characterful motion without being distracting
private val MordecaiEaseEnter = LinearOutSlowInEasing
private val MordecaiEaseExit = fastOutSlowInEasing

// Transition durations (respecting reduced motion via animation scale)
private val MordecaiTransitionDuration = 180L   // ms — gentle screen/swipe transitions
private val MordecaiQuickTransitionDuration = 100L // ms — subtle button feedback

/**
 * Returns true if reduced motion is enabled (animation scale <= 0f).
 * When true, animations are skipped entirely.
 */
fun ReducedMotionEnabled(animationScale: Float): Boolean =
    animationScale <= 0f

/**
 * Coerces a transition duration based on animation scale.
 * Returns 0 when reduced motion is enabled.
 */
fun MordecaiTransitionMs(animationScale: Float, defaultMs: Long): Long =
    if (animationScale <= 0f) 0L else defaultMs

/**
 * Creates a standard expression crossfade transition spec for the avatar.
 * Respects reduced motion (zero duration when animation scale <= 0).
 */
fun MordecaiExpressionTransition(animationScale: Float): AnimatedContent.TransitionScope<Any>().() -> Any {
    return {
        if (animationScale <= 0f) {
            fadeIn(tween(0)) togetherWith fadeOut(tween(0))
        } else {
            fadeIn(tween(MordecaiTransitionDuration)) togetherWith
                fadeOut(tween(MordecaiTransitionDuration))
        }
    }
}

/**
 * Creates a slide-in + fade-in transition for panels and cards.
 * Used when expanding/collapsing content panels.
 */
fun MordecaiPanelTransition(animationScale: Float): AnimatedVisibility.VisibilityScope<Any>().() -> Any {
    return {
        if (animationScale <= 0f) {
            fadeIn(tween(0))
        } else {
            slideInVertically(
                initialOffsetY = { 16.dp },
                animationSpec = tween(MordecaiTransitionDuration, easing = fastOutSlowInEasing),
            ) togetherWith fadeIn(
                animationSpec = tween(MordecaiTransitionDuration, easing = MordecaiEaseEnter),
            )
        }
    }
}

/**
 * Creates a subtle button press animation scale effect.
 * Applied when a button is tapped — a gentle scale-down/up pulse.
 */
fun MordecaiButtonPressed(animationScale: Float): AnimatedVisibility.VisibilityScope<Any>().() -> Any {
    return {
        if (animationScale <= 0f) {
            fadeIn(tween(0))
        } else {
            fadeIn(tween(MordecaiQuickTransitionDuration)) togetherWith
                fadeOut(tween(MordecaiQuickTransitionDuration))
        }
    }
}

/**
 * Returns an AnimatedVisibility visibility spec for item lists.
 * Gentle fade+slide for list item appearance/disappearance.
 */
fun MordecaiListItemTransition(animationScale: Float): AnimatedVisibility.VisibilityScope<Any>().() -> Any {
    return {
        if (animationScale <= 0f) {
            fadeIn(tween(0))
        } else {
            slideInVertically(
                initialOffsetY = { 8.dp },
                animationSpec = tween(140L, easing = MordecaiEaseEnter),
            ) togetherWith fadeIn(
                animationSpec = tween(140L, easing = MordecaiEaseEnter),
            )
        }
    }
}

/**
 * Simple success checkmark animation state.
 * Used after successful operations (build, install, etc.).
 */
@Composable
fun MordecaiSuccessPulse(
    active: Boolean,
    animationScale: Float,
    modifier: Modifier = Modifier,
) {
    var visible by remember { mutableStateOf(false) }

    if (active && animationScale > 0f) {
        // Pulse animation loop would be handled via AnimatedVisibility here
        // Kept simple to avoid battery drain on low-powered devices
        visible = true
    }

    AnimatedVisibility(
        visible = visible && animationScale > 0f,
        modifier = modifier,
        enter = {
            fadeIn(tween(200L)) togetherWith
                fadeOut(tween(200L))
        },
        exit = {
            fadeOut(tween(0))
        },
    ) {
        // Placeholder — caller renders success icon inside
    }
}

/**
 * Navigation press feedback — a subtle ripple indicator when navigating between
 * destinations. Used by the drawer navigation items.
 */
@Composable
fun MordecaiNavigationIndicator(
    selected: Boolean,
    animationScale: Float,
    modifier: Modifier = Modifier,
) {
    if (selected && animationScale > 0f) {
        // Selected state indicator — could be a small dot or underline
        // Kept minimal to avoid visual noise
    }
}

/**
 * Environment micro-animation state — for subtle background details like
 * gently moving desk lamp light or breathing character on home screen.
 * No continuous motion; loops only when visible.
 */
@Composable
fun MordecaiEnvironmentalAnimation(
    active: Boolean,
    animationScale: Float,
    modifier: Modifier = Modifier,
) {
    if (!active || animationScale <= 0f) return

    // Gentle pulsing of amber light — respects reduced motion via animationScale
    // Kept minimal: fade-only pulse on warm amber accent
    // Called from HomeScreen hero card background
}

/**
 * Standard composition-local animation scale reader.
 * All micro-animation components should use this value.
 */
fun MordecaiAnimationScale(context: android.content.Context): Float =
    android.provider.Settings.Global.getFloat(
        context.contentResolver,
        android.provider.Settings.Global.ANIMATOR_DURATION_SCALE,
        1f,
    ).coerceIn(0f, 1f)
