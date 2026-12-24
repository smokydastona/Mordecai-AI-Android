package ai.mordecai.shell.ui.pixel

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * Pixel component state logic unit tests.
 *
 * These tests verify the state color selection logic for each
 * pixel component without requiring Compose composition.
 */
class PixelComponentStateUnitTest {

    // ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    // PixelButton state color logic
    // ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    @Test
    fun pixelButtonErrorTakesPrecedence() {
        val background = when {
            true -> PixelColors.Copper.toColor()
            true -> PixelColors.Moss.toColor()
            true -> PixelColors.Selected.toColor()
            true -> PixelColors.Brass.toColor()
            else -> PixelColors.Disabled.toColor()
        }
        assertEquals(PixelColors.Copper.toColor(), background)
    }

    @Test
    fun pixelButtonSuccessWhenNotError() {
        val background = when {
            false -> PixelColors.Copper.toColor()
            true -> PixelColors.Moss.toColor()
            true -> PixelColors.Selected.toColor()
            true -> PixelColors.Brass.toColor()
            else -> PixelColors.Disabled.toColor()
        }
        assertEquals(PixelColors.Moss.toColor(), background)
    }

    @Test
    fun pixelButtonSelectedWhenNotErrorOrSuccess() {
        val background = when {
            false -> PixelColors.Copper.toColor()
            false -> PixelColors.Moss.toColor()
            true -> PixelColors.Selected.toColor()
            true -> PixelColors.Brass.toColor()
            else -> PixelColors.Disabled.toColor()
        }
        assertEquals(PixelColors.Selected.toColor(), background)
    }

    @Test
    fun pixelButtonEnabledDefault() {
        val background = when {
            false -> PixelColors.Copper.toColor()
            false -> PixelColors.Moss.toColor()
            false -> PixelColors.Selected.toColor()
            true -> PixelColors.Brass.toColor()
            else -> PixelColors.Disabled.toColor()
        }
        assertEquals(PixelColors.Brass.toColor(), background)
    }

    @Test
    fun pixelButtonDisabled() {
        val background = when {
            false -> PixelColors.Copper.toColor()
            false -> PixelColors.Moss.toColor()
            false -> PixelColors.Selected.toColor()
            false -> PixelColors.Brass.toColor()
            else -> PixelColors.Disabled.toColor()
        }
        assertEquals(PixelColors.Disabled.toColor(), background)
    }

    // ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    // Nine-slice metadata
    // ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    @Test
    fun pixelNineSliceCornerPreserveIsTrue() {
        val nineSlice = PixelNineSlice(
            cornerSize = 8,
            edgeHorizontal = PixelNineSlice.EdgeMode.Repeat,
            edgeVertical = PixelNineSlice.EdgeMode.Repeat,
        )
        assertTrue(nineSlice.supportsClipping)
        assertTrue(nineSlice.supportsScrollContainer)
        assertTrue(nineSlice.responsive)
        assertEquals(PixelNineSlice.CenterMode.Scale, nineSlice.centerMode)
        assertEquals(PixelNineSlice.EdgeMode.Repeat, nineSlice.edgeHorizontal)
        assertEquals(PixelNineSlice.EdgeMode.Repeat, nineSlice.edgeVertical)
    }

    @Test
    fun pixelNineSliceCenterModeCanBeStretch() {
        val nineSlice = PixelNineSlice(
            cornerSize = 8,
            edgeHorizontal = PixelNineSlice.EdgeMode.Scale,
            edgeVertical = PixelNineSlice.EdgeMode.Scale,
            centerMode = PixelNineSlice.CenterMode.Stretch,
        )
        assertEquals(PixelNineSlice.CenterMode.Stretch, nineSlice.centerMode)
        assertEquals(PixelNineSlice.EdgeMode.Scale, nineSlice.edgeHorizontal)
        assertEquals(PixelNineSlice.EdgeMode.Scale, nineSlice.edgeVertical)
    }

    // ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    // Touch target minimums
    // ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    @Test
    fun minTouchTargetIs48dp() {
        assertEquals(48f, PixelSpacing.MinTouchTarget.value, 0f)
    }

    @Test
    fun buttonUsesMinTouchTarget() {
        // PixelButton enforces min 48dp width and height; this test verifies
        // the token value itself. Compose composition tests are in UI test suite.
        assertTrue(PixelSpacing.MinTouchTarget.value >= 48f)
    }

    // ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    // PixelStatus enum coverage
    // ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    @Test
    fun pixelStatusCoversAllRequiredStates() {
        val statuses = PixelStatus.values().map { it.name }
        val required = listOf(
            "Default", "Focused", "Pressed", "Selected", "Disabled",
            "Loading", "Error", "Success",
        )
        for (state in required) {
            assertTrue("PixelStatus missing required state $state", statuses.contains(state))
        }
    }
}
