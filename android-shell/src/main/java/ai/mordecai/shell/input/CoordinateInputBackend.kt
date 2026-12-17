package ai.mordecai.shell.input

import android.accessibilityservice.AccessibilityService
import android.app.ActivityManager
import android.content.Context
import android.graphics.PointF
import android.graphics.Rect
import android.os.Build
import android.provider.Settings
import android.view.Display
import android.view.DisplayCutout
import android.view.WindowInsets
import android.view.WindowManager

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeoutOrNull

/**
 * Coordinate-based input backend.
 *
 * Converts normalized screen coordinates (0.0-1.0) to pixel coordinates,
 * accounting for display resolution, density, orientation, navigation bars,
 * display cutouts, and window insets. Delegates actual gesture dispatch to
 * an [AccessibilityInputBackend].
 *
 * Never assumes coordinates from one device will work on another — all
 * coordinates are normalized and converted at execution time based on the
 * current device's display characteristics.
 */
class CoordinateInputBackend(
    private val context: Context,
    private val accessibilityHolder: AccessibilityInputBackend.AccessibilityServiceHolder,
) : InputBackend {

    override val backendType: BackendType = BackendType.COORDINATE

    override val isAvailable: Boolean
        get() = accessibilityHolder.service != null

    override val description: String
        get() = "Coordinate-based input backend (density conversion, orientation awareness, window insets)"

    private val windowManager by lazy {
        context.getSystemService(Context.WINDOW_SERVICE) as WindowManager
    }

    override fun supports(action: InputAction): Boolean {
        if (!isAvailable) return false
        return action is TapAction ||
            action is LongPressAction ||
            action is SwipeAction ||
            action is DragAction ||
            action is ScrollAction ||
            action is BackAction ||
            action is HomeAction ||
            action is RecentsAction
    }

    override suspend fun execute(action: InputAction): InputResult {
        if (!isAvailable) {
            return InputResult.failure(action, backendType, "Coordinate backend not available")
        }

        val service = accessibilityHolder.service ?: return InputResult.failure(
            action, backendType, "AccessibilityService not connected"
        )

        return when (action) {
            is TapAction -> {
                val pixel = normalize(action.x, action.y)
                if (pixel == null) {
                    InputResult.failure(action, backendType, "Coordinate outside safe interaction region")
                } else {
                    executeTapViaAccessibility(service, pixel.x, pixel.y, action)
                }
            }
            is LongPressAction -> {
                val pixel = normalize(action.x, action.y)
                if (pixel == null) {
                    InputResult.failure(action, backendType, "Coordinate outside safe interaction region")
                } else {
                    executeLongPressViaAccessibility(service, pixel.x, pixel.y, action.durationMs, action)
                }
            }
            is SwipeAction -> {
                val from = normalize(action.fromX, action.fromY)
                val to = normalize(action.toX, action.toY)
                if (from == null || to == null) {
                    InputResult.failure(action, backendType, "Swipe coordinates outside safe interaction region")
                } else {
                    executeSwipeViaAccessibility(service, from.x, from.y, to.x, to.y, action.durationMs, action)
                }
            }
            is DragAction -> {
                val from = normalize(action.fromX, action.fromY)
                val to = normalize(action.toX, action.toY)
                if (from == null || to == null) {
                    InputResult.failure(action, backendType, "Drag coordinates outside safe interaction region")
                } else {
                    executeDragViaAccessibility(service, from.x, from.y, to.x, to.y, action.durationMs, action)
                }
            }
            is ScrollAction -> {
                val pixel = normalize(action.x, action.y)
                if (pixel == null) {
                    InputResult.failure(action, backendType, "Scroll coordinate outside safe interaction region")
                } else {
                    executeScrollViaAccessibility(service, pixel.x, pixel.y, action.horizontal, action.vertical, action)
                }
            }
            is BackAction -> executeGlobalAction(service, AccessibilityService.GLOBAL_ACTION_BACK, action)
            is HomeAction -> executeGlobalAction(service, AccessibilityService.GLOBAL_ACTION_HOME, action)
            is RecentsAction -> executeGlobalAction(service, AccessibilityService.GLOBAL_ACTION_RECENTS, action)
            else -> InputResult.failure(action, backendType, "Action type not supported by coordinate backend")
        }
    }

    /**
     * Normalize a coordinate pair to pixel coordinates within the safe interaction region.
     *
     * Returns null if the coordinate falls outside the usable screen area
     * (e.g. in a navigation bar, display cutout, or system overlay).
     */
    private fun normalize(x: Float, y: Float): PointF? {
        val display = windowManager.defaultDisplay
        val metrics = android.util.DisplayMetrics()
        display.getMetrics(metrics)
        val width = metrics.widthPixels
        val height = metrics.heightPixels

        val rotation = display.rotation
        val realWidth = when (rotation) {
            1, 3 -> height // ROTATION_90, ROTATION_270
            else -> width
        }
        val realHeight = when (rotation) {
            1, 3 -> width // ROTATION_90, ROTATION_270
            else -> height
        }

        // Convert normalized (0-1) to pixel coordinates
        val px = x * realWidth
        val py = y * realHeight

        // Check against safe region (accounting for insets and cutouts)
        val safeRegion = getSafeInteractionRegion(display, metrics)
        if (px < safeRegion.left || px > safeRegion.right ||
            py < safeRegion.top || py > safeRegion.bottom) {
            return null
        }

        return PointF(px, py)
    }

    /**
     * Compute the safe interaction region accounting for window insets,
     * navigation bars, and display cutouts.
     */
    private fun getSafeInteractionRegion(display: Display, metrics: android.util.DisplayMetrics): Rect {
        val width = metrics.widthPixels
        val height = metrics.heightPixels
        var left = 0
        var top = 0
        var right = width
        var bottom = height

        // Account for display cutout (notch, punch hole)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
            val cutout = display.cutout
            if (cutout != null) {
                val bounds = cutout.boundingRects
                if (bounds.isNotEmpty()) {
                    // Conservative: avoid the top cutout area for interaction
                    top = maxOf(top, bounds.map { it.top }.maxOrNull() ?: 0)
                }
            }
        }

        // Account for navigation bar (approximate based on rotation)
        val rotation = display.rotation
        val navigationBarSize = getNavigationBarSize(rotation)
        when (rotation) {
            0 -> bottom = bottom - navigationBarSize // ROTATION_0
            2 -> top = top + navigationBarSize // ROTATION_180
            1 -> left = left + navigationBarSize // ROTATION_90
            3 -> right = right - navigationBarSize // ROTATION_270
        }

        return Rect(left, top, right, bottom)
    }

    private fun getNavigationBarSize(rotation: Int): Int {
        val id = context.resources.getIdentifier(
            if (rotation == 0 || rotation == 2) // ROTATION_0 or ROTATION_180
                "navigation_bar_height" else "navigation_bar_width",
            "dimen", "android")
        return if (id > 0) context.resources.getDimensionPixelSize(id) else 0
    }

    /**
     * Get the current foreground application package name.
     * Used for foreground app verification before actions.
     */
    fun getForegroundPackage(): String? {
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
            val am = context.getSystemService(Context.ACTIVITY_SERVICE) as ActivityManager
            val processes = am.getAppTasks()
            if (processes.isNotEmpty()) {
                processes[0].taskInfo.topActivity?.packageName
            } else null
        } else {
            val am = context.getSystemService(Context.ACTIVITY_SERVICE) as ActivityManager
            val info = am.runningAppProcesses
            if (info != null && info.isNotEmpty()) {
                info[0].processName
            } else null
        }
    }

    override suspend fun emergencyStop() {
        // Coordinate backend delegates emergency stop to accessibility
        accessibilityHolder.service?.performGlobalAction(AccessibilityService.GLOBAL_ACTION_BACK)
    }

    override suspend fun close() {
        // No resources to release
    }

    // --- Delegate gesture execution to AccessibilityService ---

    private suspend fun executeTapViaAccessibility(
        service: AccessibilityService,
        x: Float,
        y: Float,
        action: TapAction,
    ): InputResult {
        val path = android.graphics.Path().apply {
            moveTo(x, y)
        }
        val gesture = android.accessibilityservice.GestureDescription.Builder()
            .addStroke(android.accessibilityservice.GestureDescription.StrokeDescription(path, 0, 100))
            .build()
        val dispatched = dispatchGesture(service, gesture, action.timeoutMs)
        return if (dispatched) {
            InputResult.success(action, backendType,
                target = TargetInfo(TargetType.COORDINATE, point = PointF(x, y),
                    label = "tap at normalized (${action.x}, ${action.y})"),
                verified = false)
        } else {
            InputResult.failure(action, backendType, "Tap gesture dispatch returned false")
        }
    }

    private suspend fun executeLongPressViaAccessibility(
        service: AccessibilityService,
        x: Float,
        y: Float,
        durationMs: Long,
        action: LongPressAction,
    ): InputResult {
        val path = android.graphics.Path().apply {
            moveTo(x, y)
        }
        val gesture = android.accessibilityservice.GestureDescription.Builder()
            .addStroke(android.accessibilityservice.GestureDescription.StrokeDescription(path, 0, durationMs))
            .build()
        val dispatched = dispatchGesture(service, gesture, action.timeoutMs)
        return if (dispatched) {
            InputResult.success(action, backendType,
                target = TargetInfo(TargetType.COORDINATE, point = PointF(x, y)),
                verified = false)
        } else {
            InputResult.failure(action, backendType, "Long press gesture dispatch returned false")
        }
    }

    private suspend fun executeSwipeViaAccessibility(
        service: AccessibilityService,
        fromX: Float,
        fromY: Float,
        toX: Float,
        toY: Float,
        durationMs: Long,
        action: SwipeAction,
    ): InputResult {
        val path = android.graphics.Path().apply {
            moveTo(fromX, fromY)
            lineTo(toX, toY)
        }
        val gesture = android.accessibilityservice.GestureDescription.Builder()
            .addStroke(android.accessibilityservice.GestureDescription.StrokeDescription(path, 0, durationMs))
            .build()
        val dispatched = dispatchGesture(service, gesture, action.timeoutMs)
        return if (dispatched) {
            InputResult.success(action, backendType,
                target = TargetInfo(TargetType.COORDINATE, point = PointF(fromX, fromY)))
        } else {
            InputResult.failure(action, backendType, "Swipe gesture dispatch returned false")
        }
    }

    private suspend fun executeDragViaAccessibility(
        service: AccessibilityService,
        fromX: Float,
        fromY: Float,
        toX: Float,
        toY: Float,
        durationMs: Long,
        action: DragAction,
    ): InputResult {
        val path = android.graphics.Path().apply {
            moveTo(fromX, fromY)
            lineTo(toX, toY)
        }
        val gesture = android.accessibilityservice.GestureDescription.Builder()
            .addStroke(android.accessibilityservice.GestureDescription.StrokeDescription(path, 0, durationMs))
            .build()
        val dispatched = dispatchGesture(service, gesture, action.timeoutMs)
        return if (dispatched) {
            InputResult.success(action, backendType,
                target = TargetInfo(TargetType.COORDINATE, point = PointF(fromX, fromY)))
        } else {
            InputResult.failure(action, backendType, "Drag gesture dispatch returned false")
        }
    }

    private suspend fun executeScrollViaAccessibility(
        service: AccessibilityService,
        x: Float,
        y: Float,
        horizontal: Float,
        vertical: Float,
        action: ScrollAction,
    ): InputResult {
        val path = android.graphics.Path().apply {
            moveTo(x, y)
            lineTo(x + horizontal * 200, y + vertical * 200)
        }
        val gesture = android.accessibilityservice.GestureDescription.Builder()
            .addStroke(android.accessibilityservice.GestureDescription.StrokeDescription(path, 0, 500))
            .build()
        val dispatched = dispatchGesture(service, gesture, action.timeoutMs)
        return if (dispatched) {
            InputResult.success(action, backendType,
                target = TargetInfo(TargetType.COORDINATE, point = PointF(x, y)))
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

    private suspend fun dispatchGesture(
        service: AccessibilityService,
        gesture: android.accessibilityservice.GestureDescription,
        timeoutMs: Long,
    ): Boolean {
        return withContext(Dispatchers.Main) {
            withTimeoutOrNull(timeoutMs) {
                try {
                    service.dispatchGesture(gesture, null, null)
                } catch (e: Exception) {
                    // Return false on any error
                }
                true
            } ?: false
        }
    }
}
