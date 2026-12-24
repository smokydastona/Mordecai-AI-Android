package ai.mordecai.shell.ui.pixel

import org.junit.Assert.assertEquals
import org.junit.Test

class PixelTokensUnitTest {

    @Test
    fun baseColorTokensHaveExpectedValues() {
        assertEquals(0xFF10191D.toInt(), PixelColors.Midnight)
        assertEquals(0xFF263533.toInt(), PixelColors.Forest)
        assertEquals(0xFF594338.toInt(), PixelColors.DeepWood)
        assertEquals(0xFFD0A65B.toInt(), PixelColors.Brass)
        assertEquals(0xFFE9DCC4.toInt(), PixelColors.Parchment)
        assertEquals(0xFF789D91.toInt(), PixelColors.Sage)
        assertEquals(0xFF192326.toInt(), PixelColors.Charcoal)
        assertEquals(0xFF9E583E.toInt(), PixelColors.Copper)
        assertEquals(0xFF86A56F.toInt(), PixelColors.Moss)
        assertEquals(0xFFE6B96C.toInt(), PixelColors.Lantern)
    }

    @Test
    fun semanticColorTokensAreDefined() {
        assertEquals(0xFF6B645A.toInt(), PixelColors.Disabled)
        assertEquals(PixelColors.Warning, PixelColors.Brass)
        assertEquals(PixelColors.Error, PixelColors.Copper)
        assertEquals(PixelColors.Selected, PixelColors.Brass)
        assertEquals(PixelColors.Hover, PixelColors.Lantern)
        assertEquals(PixelColors.Pressed, PixelColors.Copper)
        assertEquals(PixelColors.Success, PixelColors.Moss)
        assertEquals(PixelColors.Offline, PixelColors.Disabled)
        assertEquals(PixelColors.Pending, PixelColors.Lantern)
        assertEquals(PixelColors.Active, PixelColors.Moss)
        assertEquals(PixelColors.Blocked, PixelColors.Copper)
    }

    @Test
    fun spacingTokensUse4dpGrid() {
        assertEquals(4f, PixelSpacing.Base.value, 0f)
        assertEquals(4f, PixelSpacing.Xs.value, 0f)
        assertEquals(8f, PixelSpacing.Sm.value, 0f)
        assertEquals(16f, PixelSpacing.Md.value, 0f)
        assertEquals(24f, PixelSpacing.Lg.value, 0f)
        assertEquals(32f, PixelSpacing.Xl.value, 0f)
        assertEquals(48f, PixelSpacing.MinTouchTarget.value, 0f)
    }

    @Test
    fun radiiArePixelStepped() {
        assertEquals(0f, PixelRadii.None.value, 0f)
        assertEquals(4f, PixelRadii.Xs.value, 0f)
        assertEquals(8f, PixelRadii.Sm.value, 0f)
        assertEquals(12f, PixelRadii.Md.value, 0f)
        assertEquals(16f, PixelRadii.Lg.value, 0f)
    }

    @Test
    fun animationDurationsArePositiveExceptInstant() {
        assertEquals(0L, PixelAnimation.Instant)
        assertEquals(120L, PixelAnimation.Fast)
        assertEquals(200L, PixelAnimation.Standard)
        assertEquals(300L, PixelAnimation.Slow)
    }

    @Test
    fun pixelStatusEnumCoversRequiredStates() {
        val statuses = PixelStatus.values().map { it.name }
        assertEquals(12, statuses.size)
        assert(statuses.contains("Default"))
        assert(statuses.contains("Focused"))
        assert(statuses.contains("Pressed"))
        assert(statuses.contains("Selected"))
        assert(statuses.contains("Disabled"))
        assert(statuses.contains("Loading"))
        assert(statuses.contains("Error"))
        assert(statuses.contains("Success"))
        assert(statuses.contains("Active"))
        assert(statuses.contains("Pending"))
        assert(statuses.contains("Offline"))
        assert(statuses.contains("Blocked"))
    }
}
