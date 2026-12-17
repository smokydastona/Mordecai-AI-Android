package ai.mordecai.shell.input

import android.graphics.PointF
import android.view.KeyEvent
import java.util.UUID

/**
 * The shared action model for all input backends.
 *
 * Every input operation is expressed as an [InputAction] and every backend
 * must be able to execute it (or report that it cannot). The orchestrator
 * never depends on a particular backend; it works through [InputBackend].
 */
sealed class InputAction {

    /** Unique identifier for this action instance. */
    val actionId: String = UUID.randomUUID().toString()

    /** Human-readable description of what this action attempts to do. */
    abstract val description: String

    /** Maximum time in milliseconds to wait for this action to complete. */
    open val timeoutMs: Long = 10_000L

    /** Whether this action is destructive (install, uninstall, delete, write settings). */
    open val isDestructive: Boolean = false
}

/** A tap at a specific screen coordinate. */
data class TapAction(
    val x: Float,
    val y: Float,
    override val description: String = "Tap at ($x, $y)",
    override val timeoutMs: Long = 5_000L,
) : InputAction()

/** A long press at a specific screen coordinate. */
data class LongPressAction(
    val x: Float,
    val y: Float,
    val durationMs: Long = 1_000L,
    override val description: String = "Long press at ($x, $y) for ${durationMs}ms",
    override val timeoutMs: Long = 10_000L,
) : InputAction()

/** A swipe from one point to another. */
data class SwipeAction(
    val fromX: Float,
    val fromY: Float,
    val toX: Float,
    val toY: Float,
    val durationMs: Long = 500L,
    override val description: String = "Swipe from ($fromX, $fromY) to ($toX, $toY)",
    override val timeoutMs: Long = 10_000L,
) : InputAction()

/** A drag operation: press at one point, move to another, release. */
data class DragAction(
    val fromX: Float,
    val fromY: Float,
    val toX: Float,
    val toY: Float,
    val durationMs: Long = 1_000L,
    override val description: String = "Drag from ($fromX, $fromY) to ($toX, $toY)",
    override val timeoutMs: Long = 10_000L,
) : InputAction()

/** A scroll gesture at a specific point. */
data class ScrollAction(
    val x: Float,
    val y: Float,
    val horizontal: Float = 0f,
    val vertical: Float = 0f,
    override val description: String = "Scroll at ($x, $y) h=$horizontal v=$vertical",
    override val timeoutMs: Long = 5_000L,
) : InputAction()

/** A global system action (Back, Home, Recents, etc.). */
sealed class GlobalAction : InputAction() {
    override val isDestructive: Boolean = false
}

object BackAction : GlobalAction() {
    override val description: String = "Global Back"
}

object HomeAction : GlobalAction() {
    override val description: String = "Global Home"
}

object RecentsAction : GlobalAction() {
    override val description: String = "Global Recents"
}

/** Activate an accessibility node by its semantic identifiers. */
data class ActivateNodeAction(
    val elementId: String,
    val matchBy: MatchBy,
    override val description: String = "Activate element: $elementId ($matchBy)",
    override val timeoutMs: Long = 5_000L,
) : InputAction()

/** Enter text into a focused or targeted field. */
data class TextEntryAction(
    val text: String,
    val elementId: String? = null,
    val matchBy: MatchBy? = null,
    override val description: String = "Enter text: ${if (text.length > 50) text.substring(0, 50) + "..." else text}",
    override val timeoutMs: Long = 10_000L,
) : InputAction()

/** Delete characters (backspace). */
data class BackspaceAction(
    val count: Int = 1,
    override val description: String = "Backspace x$count",
    override val timeoutMs: Long = 5_000L,
) : InputAction()

/** Press the Enter key. */
object EnterAction : InputAction() {
    override val description: String = "Enter key"
}

/** Press the Tab key. */
object TabAction : InputAction() {
    override val description: String = "Tab key"
}

/** Press the Escape key where supported. */
object EscapeAction : InputAction() {
    override val description: String = "Escape key"
}

/** Directional navigation. */
sealed class Direction {
    object Up : Direction()
    object Down : Direction()
    object Left : Direction()
    object Right : Direction()
}

/** Navigate in a direction via arrow keys or d-pad. */
data class NavigateAction(
    val direction: Direction,
    override val description: String = "Navigate ${direction}",
    override val timeoutMs: Long = 5_000L,
) : InputAction()

/** How to match a UI element for semantic actions. */
sealed class MatchBy {
    object Text : MatchBy()
    object ContentDescription : MatchBy()
    object ResourceId : MatchBy()
    object ClassName : MatchBy()
    object Any : MatchBy()
}

/** Normalized screen coordinate (0.0-1.0) for density-independent targeting. */
data class NormalizedPoint(
    val x: Float,
    val y: Float,
) {
    fun toPixel(displayWidth: Int, displayHeight: Int): PointF =
        PointF(x * displayWidth, y * displayHeight)
}
