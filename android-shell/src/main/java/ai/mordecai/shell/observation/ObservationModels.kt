package ai.mordecai.shell.observation

import android.graphics.Bitmap

/**
 * Data model for screenshot captures.
 */
data class Screenshot(
    /** Bitmap image data. */
    val bitmap: Bitmap,

    /** Timestamp in milliseconds since epoch. */
    val timestampMs: Long = System.currentTimeMillis(),

    /** Display width in pixels. */
    val widthPx: Int,

    /** Display height in pixels. */
    val heightPx: Int,

    /** Display density. */
    val density: Float,

    /** Rotation state. */
    val rotation: Int,

    /** Optional test/action identifier. */
    val associatedId: String? = null,

    /** Human-readable label. */
    val label: String? = null,

    /** True if the screen is secure (FLAG_SECURE) and capture was blocked. */
    val isSecure: Boolean = false,
) {
    /** Bitmap dimensions as a string. */
    val dimensions: String get() = "${widthPx}x${heightPx} @ ${density}dpi"
}

/**
 * Structured representation of a UI element from the accessibility hierarchy.
 */
data class UIElement(
    /** Human-readable text or content description. */
    val text: String?,

    /** Content description if available. */
    val contentDescription: String?,

    /** Resource ID (fully qualified). */
    val resourceId: String?,

    /** Class name (e.g., android.widget.Button). */
    val className: String?,

    /** Element bounds on screen. */
    val bounds: android.graphics.Rect,

    /** Whether the element is clickable. */
    val isClickable: Boolean,

    /** Whether the element is focused. */
    val isFocused: Boolean,

    /** Whether the element is enabled. */
    val isEnabled: Boolean,

    /** Whether the element is scrollable. */
    val isScrollable: Boolean,

    /** Accessibility actions supported by the element. */
    val actionIds: List<Int>,

    /** Index of this element in the hierarchy traversal order. */
    val index: Int,

    /** Whether this element is on-screen (within visible bounds). */
    val isOnScreen: Boolean,

    /** Depth in the hierarchy. */
    val depth: Int,
)

/**
 * Complete UI hierarchy snapshot.
 */
data class UiHierarchy(
    /** All elements in the hierarchy. */
    val elements: List<UIElement>,

    /** Package name of the foreground app. */
    val packageName: String?,

    /** Current activity name. */
    val activityName: String?,

    /** Timestamp of capture. */
    val timestampMs: Long = System.currentTimeMillis(),

    /** True if the root window is secure. */
    val isSecure: Boolean = false,

    /** Whether the hierarchy was captured successfully. */
    val captured: Boolean = true,
)

/**
 * Configuration for screenshot comparison.
 */
data class ComparisonConfig(
    /** Pixel difference threshold (0-255 per channel, averaged). */
    val pixelDifferenceThreshold: Int = 30,

    /** Maximum number of pixels that may differ before flagging a difference. */
    val maxDifferentPixels: Int = 100,

    /** Percentage threshold: if more than this % of pixels differ, flag it. */
    val maxDifferencePercentage: Float = 1.0f,

    /** Ignore differences in these regions (e.g., clock area). */
    val ignoreRegions: List<android.graphics.Rect> = emptyList(),

    /** Blur/smoothing radius for comparison (0 = no blur). */
    val blurRadius: Int = 0,

    /** Whether to include an annotated diff image. */
    val generateDiffImage: Boolean = true,
)

/**
 * Result of comparing two screenshots.
 */
data class ComparisonResult(
    /** Whether the images are considered identical within thresholds. */
    val areIdentical: Boolean,

    /** Percentage of pixels that differ. */
    val differencePercentage: Float,

    /** Number of pixels that differ. */
    val differentPixelCount: Int,

    /** Total pixel count. */
    val totalPixelCount: Int,

    /** Average pixel difference value (0-255). */
    val averageDifference: Float,

    /** Optional diff image bitmap. */
    val diffImage: android.graphics.Bitmap? = null,

    /** Description of what changed (if any). */
    val changeDescription: String? = null,

    /** Timestamp of comparison. */
    val timestampMs: Long = System.currentTimeMillis(),
)

/**
 * Screen state classification.
 */
enum class ScreenState {
    LAUNCHING,
    LOADING,
    IDLE,
    DIALOG,
    ERROR,
    PERMISSION_PROMPT,
    KEYBOARD_VISIBLE,
    HOME,
    OTHER,
}

/**
 * Result of screen state identification.
 */
data class ScreenStateResult(
    val state: ScreenState,

    /** Current foreground app package. */
    val foregroundPackage: String?,

    /** Current activity name. */
    val activityName: String?,

    /** Whether a keyboard is visible. */
    val keyboardVisible: Boolean,

    /** Whether a dialog is present. */
    val hasDialog: Boolean,

    /** Whether an error message is present. */
    val hasError: Boolean,

    /** Whether a permission prompt is present. */
    val hasPermissionPrompt: Boolean,

    /** Human-readable summary. */
    val summary: String,

    /** Timestamp. */
    val timestampMs: Long = System.currentTimeMillis(),
)

/**
 * Capabilities of the observation system.
 */
data class ObservationCapabilities(
    val screenshotCaptureAvailable: Boolean,
    val uiHierarchyExtractionAvailable: Boolean,
    val visualComparisonAvailable: Boolean,
    val screenStateIdentificationAvailable: Boolean,
    val limitations: List<String>,
)
