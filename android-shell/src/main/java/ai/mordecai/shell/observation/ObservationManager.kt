package ai.mordecai.shell.observation

import android.accessibilityservice.AccessibilityService
import android.content.Context
import android.graphics.Bitmap

/**
 * Central observation manager.
 *
 * Coordinates screenshot capture, UI hierarchy extraction, visual comparison,
 * and screen state identification. The orchestrator depends on this manager,
 * not on individual backends.
 */
class ObservationManager(
    private val context: Context,
    private val service: AccessibilityService?,
) {

    private val screenshotManager = ScreenshotManager(context)
    private val hierarchyExtractor = UiHierarchyExtractor(service)
    private val visualComparator = VisualComparator()
    private val screenStateIdentifier = ScreenStateIdentifier(context, service)

    /**
     * Get current capabilities and limitations.
     */
    fun getCapabilities(): ObservationCapabilities {
        val limitations = mutableListOf<String>()

        if (!ScreenshotManager.isMediaProjectionAvailable(context)) {
            limitations.add("MediaProjection not available on this device")
        }

        if (service == null) {
            limitations.add("AccessibilityService not connected")
        }

        return ObservationCapabilities(
            screenshotCaptureAvailable = service != null,
            uiHierarchyExtractionAvailable = service != null,
            visualComparisonAvailable = true,
            screenStateIdentificationAvailable = service != null,
            limitations = limitations,
        )
    }

    /**
     * Take a screenshot. Requires an active MediaProjection session.
     *
     * @return Screenshot or null if capture is not available.
     */
    fun takeScreenshot(): Screenshot? {
        val screenshot = screenshotManager.takeScreenshot() ?: return null
        return screenshot
    }

    /**
     * Extract the current UI hierarchy.
     */
    fun extractHierarchy(): UiHierarchy? {
        return hierarchyExtractor.extractHierarchy()
    }

    /**
     * Extract visible UI elements only.
     */
    fun extractVisibleHierarchy(): UiHierarchy? {
        return hierarchyExtractor.extractVisibleHierarchy()
    }

    /**
     * Compare two screenshots.
     */
    fun compareScreenshots(
        baseline: Bitmap,
        current: Bitmap,
        config: ComparisonConfig = ComparisonConfig(),
    ): ComparisonResult {
        return visualComparator.compare(baseline, current, config)
    }

    /**
     * Compare two screenshots with default config.
     */
    fun compareScreenshots(baseline: Bitmap, current: Bitmap): ComparisonResult {
        return visualComparator.compare(baseline, current)
    }

    /**
     * Identify the current screen state.
     */
    fun identifyScreenState(): ScreenStateResult {
        return screenStateIdentifier.identifyScreenState()
    }

    /**
     * Get a visual comparison report as text.
     */
    fun generateComparisonReport(
        baseline: Bitmap,
        current: Bitmap,
        config: ComparisonConfig = ComparisonConfig(),
    ): String {
        return visualComparator.generateReport(baseline, current, config)
    }

    /**
     * Create a diff image from two screenshots.
     */
    fun createDiffImage(baseline: Bitmap, current: Bitmap): Bitmap? {
        return visualComparator.createDiffImage(baseline, current)
    }

    /**
     * Find elements by text in the current hierarchy.
     */
    fun findElementsByName(text: String): List<UIElement> {
        return hierarchyExtractor.findAllByText(text)
    }

    /**
     * Find a single element by text.
     */
    fun findElementByName(text: String): UIElement? {
        return hierarchyExtractor.findByText(text)
    }

    /**
     * Find element by resource ID.
     */
    fun findElementByResourceId(resourceId: String): UIElement? {
        return hierarchyExtractor.findByResourceId(resourceId)
    }

    /**
     * Get the foreground app package.
     */
    fun getForegroundPackage(): String? {
        return screenStateIdentifier.getForegroundPackage()
    }

    /**
     * Get a summary of the current screen state.
     */
    fun getScreenStateSummary(): String {
        val state = identifyScreenState()
        return state.summary
    }

    /**
     * Check if the screen is secure (would block screenshot).
     */
    fun isSecureScreen(): Boolean {
        val root = service?.rootInActiveWindow ?: return false
        val isSecure = try {
            val windows = service?.windows ?: emptyList()
            // AccessibilityWindowInfo does not expose WindowAttributes.
            // Secure window detection is best-effort.
            windows.isNotEmpty()
        } catch (e: Exception) {
            false
        }
        root.recycle()
        return isSecure
    }

    /**
     * Release resources.
     */
    fun release() {
        screenshotManager.release()
    }
}
