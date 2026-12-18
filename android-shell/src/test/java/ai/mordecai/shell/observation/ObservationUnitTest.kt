package ai.mordecai.shell.observation

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner

private fun mockBitmap(): android.graphics.Bitmap =
    android.graphics.Bitmap.createBitmap(1, 1, android.graphics.Bitmap.Config.ARGB_8888)

@RunWith(RobolectricTestRunner::class)
class ObservationUnitTest {

    // ---------- Screenshot tests ----------

    @Test
    fun screenshot_hasDimensions() {
        val screenshot = Screenshot(
            bitmap = mockBitmap(),
            widthPx = 1080,
            heightPx = 1920,
            density = 3.0f,
            rotation = 0,
        )
        assertEquals("1080x1920 @ 3.0dpi", screenshot.dimensions)
    }

    @Test
    fun screenshot_secure_flag() {
        val screenshot = Screenshot(
            bitmap = mockBitmap(),
            widthPx = 1080,
            heightPx = 1920,
            density = 3.0f,
            rotation = 0,
            isSecure = true,
        )
        assertTrue(screenshot.isSecure)
    }

    // ---------- ComparisonConfig tests ----------

    @Test
    fun comparisonConfig_defaults() {
        val config = ComparisonConfig()
        assertEquals(30, config.pixelDifferenceThreshold)
        assertEquals(100, config.maxDifferentPixels)
        assertEquals(1.0f, config.maxDifferencePercentage, 0.01f)
        assertTrue(config.generateDiffImage)
        assertTrue(config.ignoreRegions.isEmpty())
        assertEquals(0, config.blurRadius)
    }

    @Test
    fun comparisonConfig_customValues() {
        val config = ComparisonConfig(
            pixelDifferenceThreshold = 10,
            maxDifferentPixels = 50,
            maxDifferencePercentage = 0.5f,
        )
        assertEquals(10, config.pixelDifferenceThreshold)
        assertEquals(50, config.maxDifferentPixels)
        assertEquals(0.5f, config.maxDifferencePercentage, 0.01f)
    }

    // ---------- ComparisonResult tests ----------

    @Test
    fun comparisonResult_identical() {
        val result = ComparisonResult(
            areIdentical = true,
            differencePercentage = 0f,
            differentPixelCount = 0,
            totalPixelCount = 1000,
            averageDifference = 0f,
        )
        assertTrue(result.areIdentical)
        assertEquals(0f, result.differencePercentage, 0.01f)
    }

    @Test
    fun comparisonResult_different() {
        val result = ComparisonResult(
            areIdentical = false,
            differencePercentage = 5.5f,
            differentPixelCount = 55,
            totalPixelCount = 1000,
            averageDifference = 42f,
        )
        assertFalse(result.areIdentical)
        assertEquals(5.5f, result.differencePercentage, 0.01f)
    }

    // ---------- ScreenState tests ----------

    @Test
    fun screenState_values() {
        val values = ScreenState.values()
        assertEquals(9, values.size)
        assertEquals("LAUNCHING", ScreenState.LAUNCHING.name)
        assertEquals("LOADING", ScreenState.LOADING.name)
        assertEquals("IDLE", ScreenState.IDLE.name)
        assertEquals("DIALOG", ScreenState.DIALOG.name)
        assertEquals("ERROR", ScreenState.ERROR.name)
        assertEquals("PERMISSION_PROMPT", ScreenState.PERMISSION_PROMPT.name)
        assertEquals("KEYBOARD_VISIBLE", ScreenState.KEYBOARD_VISIBLE.name)
        assertEquals("HOME", ScreenState.HOME.name)
        assertEquals("OTHER", ScreenState.OTHER.name)
    }

    // ---------- ScreenStateResult tests ----------

    @Test
    fun screenStateResult_withAllIndicators() {
        val result = ScreenStateResult(
            state = ScreenState.DIALOG,
            foregroundPackage = "com.example.app",
            activityName = "com.example.app.DialogActivity",
            keyboardVisible = false,
            hasDialog = true,
            hasError = false,
            hasPermissionPrompt = false,
            summary = "State: DIALOG, App: com.example.app",
        )
        assertEquals(ScreenState.DIALOG, result.state)
        assertEquals("com.example.app", result.foregroundPackage)
        assertTrue(result.hasDialog)
        assertFalse(result.keyboardVisible)
        assertFalse(result.hasError)
        assertFalse(result.hasPermissionPrompt)
        assertTrue(result.summary.contains("DIALOG"))
    }

    @Test
    fun screenStateResult_permissionPrompt() {
        val result = ScreenStateResult(
            state = ScreenState.PERMISSION_PROMPT,
            foregroundPackage = "com.example.app",
            activityName = null,
            keyboardVisible = false,
            hasDialog = false,
            hasError = false,
            hasPermissionPrompt = true,
            summary = "Permission prompt",
        )
        assertEquals(ScreenState.PERMISSION_PROMPT, result.state)
        assertTrue(result.hasPermissionPrompt)
    }

    // ---------- UIElement tests ----------

    @Test
    fun uiElement_hasRequiredFields() {
        val element = UIElement(
            text = "Submit",
            contentDescription = null,
            resourceId = "com.example:id/submit",
            className = "android.widget.Button",
            bounds = android.graphics.Rect(0, 0, 100, 100),
            isClickable = true,
            isFocused = false,
            isEnabled = true,
            isScrollable = false,
            actionIds = listOf(android.view.accessibility.AccessibilityNodeInfo.ACTION_CLICK),
            index = 0,
            isOnScreen = true,
            depth = 0,
        )
        assertEquals("Submit", element.text)
        assertEquals("android.widget.Button", element.className)
        assertTrue(element.isClickable)
        assertTrue(element.isEnabled)
        assertTrue(element.isOnScreen)
        assertEquals(0, element.index)
        assertEquals(0, element.depth)
    }

    @Test
    fun uiElement_notOnScreen() {
        val element = UIElement(
            text = "Hidden",
            contentDescription = null,
            resourceId = null,
            className = null,
            bounds = android.graphics.Rect(-100, -100, 100, 100),
            isClickable = false,
            isFocused = false,
            isEnabled = false,
            isScrollable = false,
            actionIds = emptyList(),
            index = 5,
            isOnScreen = false,
            depth = 2,
        )
        assertFalse(element.isOnScreen)
        assertEquals(5, element.index)
        assertEquals(2, element.depth)
    }

    // ---------- UiHierarchy tests ----------

    @Test
    fun uiHierarchy_withElements() {
        val hierarchy = UiHierarchy(
            elements = listOf(
                UIElement(
                    text = "Button1",
                    contentDescription = null,
                    resourceId = null,
                    className = "android.widget.Button",
                    bounds = android.graphics.Rect(0, 0, 50, 50),
                    isClickable = true,
                    isFocused = false,
                    isEnabled = true,
                    isScrollable = false,
                    actionIds = listOf(android.view.accessibility.AccessibilityNodeInfo.ACTION_CLICK),
                    index = 0,
                    isOnScreen = true,
                    depth = 0,
                ),
                UIElement(
                    text = "Button2",
                    contentDescription = null,
                    resourceId = null,
                    className = "android.widget.Button",
                    bounds = android.graphics.Rect(50, 0, 100, 50),
                    isClickable = true,
                    isFocused = false,
                    isEnabled = true,
                    isScrollable = false,
                    actionIds = listOf(android.view.accessibility.AccessibilityNodeInfo.ACTION_CLICK),
                    index = 1,
                    isOnScreen = true,
                    depth = 0,
                ),
            ),
            packageName = "com.example.app",
            activityName = "com.example.app.MainActivity",
            captured = true,
        )
        assertEquals(2, hierarchy.elements.size)
        assertEquals("com.example.app", hierarchy.packageName)
        assertTrue(hierarchy.captured)
        assertFalse(hierarchy.isSecure)
    }

    @Test
    fun uiHierarchy_emptyCapturedFalse() {
        val hierarchy = UiHierarchy(
            elements = emptyList(),
            packageName = null,
            activityName = null,
            captured = false,
        )
        assertTrue(hierarchy.elements.isEmpty())
        assertFalse(hierarchy.captured)
    }

    // ---------- ObservationCapabilities tests ----------

    @Test
    fun observationCapabilities_withAllTrue() {
        val capabilities = ObservationCapabilities(
            screenshotCaptureAvailable = true,
            uiHierarchyExtractionAvailable = true,
            visualComparisonAvailable = true,
            screenStateIdentificationAvailable = true,
            limitations = emptyList(),
        )
        assertTrue(capabilities.screenshotCaptureAvailable)
        assertTrue(capabilities.uiHierarchyExtractionAvailable)
        assertTrue(capabilities.visualComparisonAvailable)
        assertTrue(capabilities.screenStateIdentificationAvailable)
        assertTrue(capabilities.limitations.isEmpty())
    }

    @Test
    fun observationCapabilities_withLimitations() {
        val capabilities = ObservationCapabilities(
            screenshotCaptureAvailable = false,
            uiHierarchyExtractionAvailable = false,
            visualComparisonAvailable = true,
            screenStateIdentificationAvailable = false,
            limitations = listOf("AccessibilityService not connected"),
        )
        assertFalse(capabilities.screenshotCaptureAvailable)
        assertFalse(capabilities.uiHierarchyExtractionAvailable)
        assertTrue(capabilities.visualComparisonAvailable)
        assertFalse(capabilities.screenStateIdentificationAvailable)
        assertEquals(1, capabilities.limitations.size)
    }

    // ---------- VisualComparator tests ----------

    @Test
    fun visualComparator_compareIdenticalImages() {
        val bitmap1 = android.graphics.Bitmap.createBitmap(100, 100, android.graphics.Bitmap.Config.ARGB_8888)
        val bitmap2 = android.graphics.Bitmap.createBitmap(100, 100, android.graphics.Bitmap.Config.ARGB_8888)
        // Fill both with same color using eraseColor (drawColor via Canvas is unreliable under Robolectric)
        bitmap1.eraseColor(android.graphics.Color.BLUE)
        bitmap2.eraseColor(android.graphics.Color.BLUE)

        val comparator = VisualComparator()
        val result = comparator.compare(bitmap1, bitmap2)
        assertTrue(result.areIdentical)
        assertEquals(0f, result.differencePercentage, 0.01f)
        assertEquals(0, result.differentPixelCount)
    }

    @Test
    fun visualComparator_compareDifferentDimensions() {
        val bitmap1 = android.graphics.Bitmap.createBitmap(100, 100, android.graphics.Bitmap.Config.ARGB_8888)
        val bitmap2 = android.graphics.Bitmap.createBitmap(200, 200, android.graphics.Bitmap.Config.ARGB_8888)

        val comparator = VisualComparator()
        val result = comparator.compare(bitmap1, bitmap2)
        assertFalse(result.areIdentical)
        assertEquals(100f, result.differencePercentage, 0.01f)
        assertTrue(result.changeDescription!!.contains("Dimensions differ"))
    }

    @Test
    fun visualComparator_compareDifferentContent() {
        val bitmap1 = android.graphics.Bitmap.createBitmap(100, 100, android.graphics.Bitmap.Config.ARGB_8888)
        val bitmap2 = android.graphics.Bitmap.createBitmap(100, 100, android.graphics.Bitmap.Config.ARGB_8888)
        bitmap1.eraseColor(android.graphics.Color.BLUE)
        bitmap2.eraseColor(android.graphics.Color.RED)

        val comparator = VisualComparator()
        val result = comparator.compare(bitmap1, bitmap2)
        assertFalse(result.areIdentical)
        assertTrue(result.differentPixelCount > 0)
        assertTrue(result.differencePercentage > 0f)
    }

    @Test
    fun visualComparator_generateReport() {
        val bitmap1 = android.graphics.Bitmap.createBitmap(50, 50, android.graphics.Bitmap.Config.ARGB_8888)
        val bitmap2 = android.graphics.Bitmap.createBitmap(50, 50, android.graphics.Bitmap.Config.ARGB_8888)
        bitmap1.eraseColor(android.graphics.Color.BLACK)
        bitmap2.eraseColor(android.graphics.Color.WHITE)

        val comparator = VisualComparator()
        val report = comparator.generateReport(bitmap1, bitmap2)
        assertTrue(report.contains("Visual Comparison Report"))
        assertTrue(report.contains("Different pixels"))
    }

    @Test
    fun visualComparator_compareWithIgnoreRegions() {
        val bitmap1 = android.graphics.Bitmap.createBitmap(100, 100, android.graphics.Bitmap.Config.ARGB_8888)
        val bitmap2 = android.graphics.Bitmap.createBitmap(100, 100, android.graphics.Bitmap.Config.ARGB_8888)
        bitmap1.eraseColor(android.graphics.Color.BLACK)
        bitmap2.eraseColor(android.graphics.Color.BLACK)
        // Make the top-left region different using setPixel (Canvas.drawRect is unreliable under Robolectric)
        for (x in 0 until 20) {
            for (y in 0 until 20) {
                bitmap2.setPixel(x, y, android.graphics.Color.WHITE)
            }
        }

        val comparator = VisualComparator()
        // Without ignore region: should differ (400/10000 = 4% > 1% threshold)
        val result1 = comparator.compare(bitmap1, bitmap2)
        assertFalse(result1.areIdentical)

        // With ignore region covering the difference: should be identical
        val config = ComparisonConfig(
            ignoreRegions = listOf(android.graphics.Rect(0, 0, 20, 20)),
        )
        val result2 = comparator.compare(bitmap1, bitmap2, config)
        assertTrue(result2.areIdentical)
    }
}
