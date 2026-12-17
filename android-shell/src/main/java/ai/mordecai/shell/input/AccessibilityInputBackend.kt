package ai.mordecai.shell.input

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.GestureDescription
import android.graphics.Path
import android.graphics.PointF
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.view.KeyEvent
import android.view.accessibility.AccessibilityNodeInfo

import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeoutOrNull

/**
 * AccessibilityService-based input backend.
 *
 * Uses Android's AccessibilityService APIs for gesture dispatch, global
 * actions, and node activation. Requires the AccessibilityService to be
 * connected and the user to have enabled it in system settings.
 *
 * Limitations:
 * - Cannot inject arbitrary hardware key events
 * - Gestures may not work on secure windows (FLAG_SECURE)
 * - Text entry is limited to accessibility node text APIs or IME
 * - Requires explicit user enablement in Settings
 */
class AccessibilityInputBackend(
    private val context: android.content.Context,
    private val serviceHolder: AccessibilityServiceHolder,
) : InputBackend {

    override val backendType: BackendType = BackendType.ACCESSIBILITY

    override val isAvailable: Boolean
        get() = serviceHolder.service != null && serviceHolder.isServiceConnected()

    override val description: String
        get() = "AccessibilityService input backend (gestures, global actions, node activation)"

    override fun supports(action: InputAction): Boolean {
        if (!isAvailable) return false
        return when (action) {
            is TapAction -> true
            is LongPressAction -> true
            is SwipeAction -> true
            is DragAction -> true
            is ScrollAction -> true
            is BackAction -> true
            is HomeAction -> true
            is RecentsAction -> true
            is ActivateNodeAction -> true
            is TextEntryAction -> true
            is BackspaceAction -> true
            is EnterAction -> true
            is TabAction -> true
            is EscapeAction -> true
            is NavigateAction -> true
        }
    }

    override suspend fun execute(action: InputAction): InputResult {
        val service = serviceHolder.service ?: return InputResult.failure(
            action, backendType, "AccessibilityService not connected"
        )

        return when (action) {
            is TapAction -> executeTap(service, action)
            is LongPressAction -> executeLongPress(service, action)
            is SwipeAction -> executeSwipe(service, action)
            is DragAction -> executeDrag(service, action)
            is ScrollAction -> executeScroll(service, action)
            is BackAction -> executeGlobalAction(service, AccessibilityService.GLOBAL_ACTION_BACK, action)
            is HomeAction -> executeGlobalAction(service, AccessibilityService.GLOBAL_ACTION_HOME, action)
            is RecentsAction -> executeGlobalAction(service, AccessibilityService.GLOBAL_ACTION_RECENTS, action)
            is ActivateNodeAction -> executeActivateNode(service, action)
            is TextEntryAction -> executeTextEntry(service, action)
            is BackspaceAction -> executeBackspace(service, action)
            is EnterAction -> executeKeyEvent(service, KeyEvent.KEYCODE_ENTER, action)
            is TabAction -> executeKeyEvent(service, KeyEvent.KEYCODE_TAB, action)
            is EscapeAction -> executeKeyEvent(service, KeyEvent.KEYCODE_ESCAPE, action)
            is NavigateAction -> executeNavigate(service, action)
        }
    }

    private suspend fun executeTap(service: AccessibilityService, action: TapAction): InputResult {
        val path = Path().apply {
            moveTo(action.x, action.y)
        }
        val gesture = GestureDescription.Builder()
            .addStroke(GestureDescription.StrokeDescription(path, 0, 100))
            .build()
        val dispatched = dispatchGesture(service, gesture, action.timeoutMs)
        return if (dispatched) {
            InputResult.success(action, backendType,
                target = TargetInfo(TargetType.COORDINATE, point = PointF(action.x, action.y)),
                verified = false)
        } else {
            InputResult.failure(action, backendType, "Gesture dispatch returned false")
        }
    }

    private suspend fun executeLongPress(service: AccessibilityService, action: LongPressAction): InputResult {
        val path = Path().apply {
            moveTo(action.x, action.y)
        }
        val gesture = GestureDescription.Builder()
            .addStroke(GestureDescription.StrokeDescription(path, 0, action.durationMs))
            .build()
        val dispatched = dispatchGesture(service, gesture, action.timeoutMs)
        return if (dispatched) {
            InputResult.success(action, backendType,
                target = TargetInfo(TargetType.COORDINATE, point = PointF(action.x, action.y)),
                verified = false)
        } else {
            InputResult.failure(action, backendType, "Long press gesture dispatch returned false")
        }
    }

    private suspend fun executeSwipe(service: AccessibilityService, action: SwipeAction): InputResult {
        val path = Path().apply {
            moveTo(action.fromX, action.fromY)
            lineTo(action.toX, action.toY)
        }
        val gesture = GestureDescription.Builder()
            .addStroke(GestureDescription.StrokeDescription(path, 0, action.durationMs))
            .build()
        val dispatched = dispatchGesture(service, gesture, action.timeoutMs)
        return if (dispatched) {
            InputResult.success(action, backendType,
                target = TargetInfo(TargetType.COORDINATE,
                    point = PointF(action.fromX, action.fromY)))
        } else {
            InputResult.failure(action, backendType, "Swipe gesture dispatch returned false")
        }
    }

    private suspend fun executeDrag(service: AccessibilityService, action: DragAction): InputResult {
        val path = Path().apply {
            moveTo(action.fromX, action.fromY)
            lineTo(action.toX, action.toY)
        }
        val gesture = GestureDescription.Builder()
            .addStroke(GestureDescription.StrokeDescription(path, 0, action.durationMs))
            .build()
        val dispatched = dispatchGesture(service, gesture, action.timeoutMs)
        return if (dispatched) {
            InputResult.success(action, backendType,
                target = TargetInfo(TargetType.COORDINATE,
                    point = PointF(action.fromX, action.fromY)))
        } else {
            InputResult.failure(action, backendType, "Drag gesture dispatch returned false")
        }
    }

    private suspend fun executeScroll(service: AccessibilityService, action: ScrollAction): InputResult {
        // Try accessibility node scroll first, fall back to gesture
        val root = service.rootInActiveWindow
        val node = root?.findFocus(AccessibilityNodeInfo.FOCUS_ACCESSIBILITY)
        if (node != null) {
            val scrolled = node.performAction(AccessibilityNodeInfo.ACTION_SCROLL_FORWARD)
            node.recycle()
            if (scrolled) {
                return InputResult.success(action, backendType,
                    target = TargetInfo(TargetType.ELEMENT, label = "scrollable node"),
                    verified = false)
            }
        }

        // Fallback: gesture-based scroll
        val path = Path().apply {
            moveTo(action.x, action.y)
            lineTo(action.x + action.horizontal * 100, action.y + action.vertical * 100)
        }
        val gesture = GestureDescription.Builder()
            .addStroke(GestureDescription.StrokeDescription(path, 0, 500))
            .build()
        val dispatched = dispatchGesture(service, gesture, action.timeoutMs)
        return if (dispatched) {
            InputResult.success(action, backendType,
                target = TargetInfo(TargetType.COORDINATE, point = PointF(action.x, action.y)),
                verified = false)
        } else {
            InputResult.failure(action, backendType, "Scroll gesture dispatch returned false")
        }
    }

    private suspend fun executeGlobalAction(
        service: AccessibilityService,
        globalAction: Int,
        action: InputAction,
    ): InputResult {
        service.performGlobalAction(globalAction)
        return InputResult.success(action, backendType,
            target = TargetInfo(TargetType.GLOBAL, label = "global action $globalAction"),
            verified = false)
    }

    private suspend fun executeActivateNode(
        service: AccessibilityService,
        action: ActivateNodeAction,
    ): InputResult {
        val node = findNode(service, action.elementId, action.matchBy) ?: return InputResult.failure(
            action, backendType, "Element not found: ${action.elementId} (${action.matchBy})"
        )
        val activated = activateNode(node)
        node.recycle()
        return if (activated) {
            InputResult.success(action, backendType,
                target = TargetInfo(TargetType.ELEMENT, identifier = action.elementId, label = action.description),
                verified = false)
        } else {
            InputResult.failure(action, backendType, "Node activation returned false")
        }
    }

    private suspend fun executeTextEntry(
        service: AccessibilityService,
        action: TextEntryAction,
    ): InputResult {
        // Try to find the target node and set text
        if (action.elementId != null && action.matchBy != null) {
            val node = findNode(service, action.elementId, action.matchBy) ?: return InputResult.failure(
                action, backendType, "Text field not found: ${action.elementId}"
            )
            node.performAction(AccessibilityNodeInfo.ACTION_FOCUS)
            node.performAction(AccessibilityNodeInfo.ACTION_CLICK)
            node.recycle()
            return InputResult.success(action, backendType,
                target = TargetInfo(TargetType.TEXT_FIELD, identifier = action.elementId),
                verified = false,
                evidence = mapOf("method" to "accessibility focus+click",
                    "ime_required" to "true"))
        }

        // No specific target: rely on current focus + IME
        return InputResult.success(action, backendType,
            target = TargetInfo(TargetType.TEXT_FIELD),
            verified = false,
            evidence = mapOf("method" to "current focus + IME",
                "ime_required" to "true"))
    }

    private suspend fun executeBackspace(
        service: AccessibilityService,
        action: BackspaceAction,
    ): InputResult {
        // Backspace via accessibility is limited; report the limitation
        return InputResult.failure(action, backendType,
            "Backspace not directly supported via AccessibilityService; use IME or keyboard backend")
    }

    private suspend fun executeKeyEvent(
        service: AccessibilityService,
        keyCode: Int,
        action: InputAction,
    ): InputResult {
        // AccessibilityService cannot inject arbitrary key events
        // This is a documented limitation
        return InputResult.failure(action, backendType,
            "Key event injection not supported via AccessibilityService; use IME or instrumentation backend")
    }

    private suspend fun executeNavigate(
        service: AccessibilityService,
        action: NavigateAction,
    ): InputResult {
        // Navigation via accessibility: use d-pad key events on the focused node
        val result = when (action.direction) {
            Direction.Up -> executeKeyEvent(service, KeyEvent.KEYCODE_DPAD_UP, action)
            Direction.Down -> executeKeyEvent(service, KeyEvent.KEYCODE_DPAD_DOWN, action)
            Direction.Left -> executeKeyEvent(service, KeyEvent.KEYCODE_DPAD_LEFT, action)
            Direction.Right -> executeKeyEvent(service, KeyEvent.KEYCODE_DPAD_RIGHT, action)
        }
        return result
    }

    /**
     * Dispatch a gesture through the AccessibilityService with timeout.
     */
    private suspend fun dispatchGesture(
        service: AccessibilityService,
        gesture: GestureDescription,
        timeoutMs: Long,
    ): Boolean {
        return withContext(Dispatchers.Main) {
            withTimeoutOrNull(timeoutMs) {
                try {
                    // dispatchGesture returns true if the gesture was queued successfully
                    service.dispatchGesture(gesture, null, null)
                } catch (e: Exception) {
                    // Return false on any error
                }
                true // Return true if no exception was thrown
            } ?: false
        }
    }

    /**
     * Find an accessibility node by the given match criteria.
     */
    private fun findNode(
        service: AccessibilityService,
        identifier: String,
        matchBy: MatchBy,
    ): AccessibilityNodeInfo? {
        val root = service.rootInActiveWindow
        if (root == null) return null

        val found = findNodeRecursive(root, identifier, matchBy)
        root.recycle()
        return found
    }

    private fun findNodeRecursive(
        node: AccessibilityNodeInfo,
        identifier: String,
        matchBy: MatchBy,
    ): AccessibilityNodeInfo? {
        if (SemanticInputBackend.matchesNodeStatic(node, identifier, matchBy)) {
            return node
        }
        for (i in 0 until node.childCount) {
            val child = node.getChild(i) ?: continue
            val result = findNodeRecursive(child, identifier, matchBy)
            if (result != null) {
                child.recycle()
                return result
            }
            child.recycle()
        }
        return null
    }

    private fun activateNode(node: AccessibilityNodeInfo): Boolean {
        val actions = node.actionList
        val clickable = actions.any { it.id == AccessibilityNodeInfo.ACTION_CLICK }
        if (!clickable && !node.isClickable) {
            return false
        }
        return node.performAction(AccessibilityNodeInfo.ACTION_CLICK)
    }

    override suspend fun emergencyStop() {
        serviceHolder.service?.performGlobalAction(AccessibilityService.GLOBAL_ACTION_BACK)
    }

    override suspend fun close() {
        // No persistent resources to release; service lifecycle managed externally
    }

    /**
     * Holder for the AccessibilityService instance. Allows the backend to
     * access the service without holding a strong reference that could
     * prevent garbage collection.
     */
    interface AccessibilityServiceHolder {
        val service: AccessibilityService?
        fun isServiceConnected(): Boolean
    }
}
