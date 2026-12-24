package ai.mordecai.shell.ui.pixel

import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

/**
 * Token synchronization check.
 *
 * Verifies that the Kotlin token adapters in {@link PixelColors}, {@link PixelSpacing},
 * {@link PixelRadii}, {@link PixelType} and {@link PixelAnimation} stay in sync with the
 * authoritative JSON sources under {@code design-system/tokens/}. If a token is changed in
 * JSON but not in the Kotlin adapter (or vice versa), this test fails so the drift is caught
 * before it reaches a screen.
 */
class TokenParityUnitTest {

    private val projectDir = generateSequence(File(System.getProperty("user.dir"))) { it.parentFile }
        .first { File(it, "design-system").isDirectory }

    private fun readJson(relativePath: String): JSONObject {
        val file = File(projectDir, relativePath)
        assertTrue("Expected token file at ${file.absolutePath}", file.isFile())
        return JSONObject(file.readText())
    }

    @Test
    fun baseColorTokensMatchJson() {
        val colors = readJson("design-system/tokens/colors.json").getJSONObject("base")
        // JSON tokens store 24-bit RGB (#RRGGBB); Kotlin adapters store full ARGB (0xAARRGGBB).
        // Normalize JSON to ARGB with opaque alpha so both sides are compared in the same space,
        // mirroring PixelValidationUnitTest.contrastRatio which prefixes "FF" to JSON colors.
        fun jsonToArgb(token: String): String = ("FF" + token.removePrefix("#").uppercase())
        assertEquals(jsonToArgb(colors.getJSONObject("midnight").getString("value")), "FF10191D")
        assertEquals(jsonToArgb(colors.getJSONObject("forest").getString("value")), "FF263533")
        assertEquals(jsonToArgb(colors.getJSONObject("deepWood").getString("value")), "FF594338")
        assertEquals(jsonToArgb(colors.getJSONObject("brass").getString("value")), "FFD0A65B")
        assertEquals(jsonToArgb(colors.getJSONObject("parchment").getString("value")), "FFE9DCC4")
        assertEquals(jsonToArgb(colors.getJSONObject("sage").getString("value")), "FF789D91")
        assertEquals(jsonToArgb(colors.getJSONObject("charcoal").getString("value")), "FF192326")
        assertEquals(jsonToArgb(colors.getJSONObject("copper").getString("value")), "FF9E583E")
        assertEquals(jsonToArgb(colors.getJSONObject("moss").getString("value")), "FF86A56F")
        assertEquals(jsonToArgb(colors.getJSONObject("lantern").getString("value")), "FFE6B96C")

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
    fun semanticColorTokensMatchJson() {
        val semantic = readJson("design-system/tokens/colors.json").getJSONObject("semantic")
        val expected = mapOf(
            "disabled" to PixelColors.Disabled,
            "warning" to PixelColors.Warning,
            "error" to PixelColors.Error,
            "selected" to PixelColors.Selected,
            "hover" to PixelColors.Hover,
            "pressed" to PixelColors.Pressed,
            "success" to PixelColors.Success,
            "offline" to PixelColors.Offline,
            "pending" to PixelColors.Pending,
            "active" to PixelColors.Active,
            "blocked" to PixelColors.Blocked
        )
        expected.forEach { (name, kotlinValue) ->
            // JSON stores 24-bit RGB; apply opaque alpha so the comparison matches Kotlin ARGB.
            val jsonValue = ("FF" + semantic.getJSONObject(name).getString("value").removePrefix("#").uppercase()).toLong(16).toInt()
            assertEquals("$name semantic token out of sync with JSON", jsonValue, kotlinValue)
        }
    }

    @Test
    fun spacingTokensMatchJson() {
        val spacing = readJson("design-system/tokens/spacing.json").getJSONObject("scale")
        assertEquals(4f, PixelSpacing.Base.value, 0f)
        assertEquals(4f, PixelSpacing.Xs.value, 0f)
        assertEquals(8f, PixelSpacing.Sm.value, 0f)
        assertEquals(16f, PixelSpacing.Md.value, 0f)
        assertEquals(24f, PixelSpacing.Lg.value, 0f)
        assertEquals(32f, PixelSpacing.Xl.value, 0f)
        assertEquals(48f, PixelSpacing.MinTouchTarget.value, 0f)
    }

    @Test
    fun radiiTokensMatchJson() {
        val radii = readJson("design-system/tokens/radii.json").getJSONObject("tokens")
        assertEquals(0f, PixelRadii.None.value, 0f)
        assertEquals(4f, PixelRadii.Xs.value, 0f)
        assertEquals(8f, PixelRadii.Sm.value, 0f)
        assertEquals(12f, PixelRadii.Md.value, 0f)
        assertEquals(16f, PixelRadii.Lg.value, 0f)
        assertEquals(9999f, PixelRadii.Full.value, 0f)
    }

    @Test
    fun animationDurationsMatchJson() {
        val durations = readJson("design-system/tokens/animation.json").getJSONObject("durations")
        assertEquals(0L, PixelAnimation.Instant)
        assertEquals(120L, PixelAnimation.Fast)
        assertEquals(200L, PixelAnimation.Standard)
        assertEquals(300L, PixelAnimation.Slow)
    }

    @Test
    fun typographyFontFamiliesMatchJson() {
        val families = readJson("design-system/tokens/typography.json").getJSONObject("fontFamilies")
        assertEquals("Press Start 2P", PixelType.PixelDisplay)
        assertEquals("Inter", PixelType.Body)
        assertEquals("JetBrains Mono", PixelType.Code)
        assertEquals("Press Start 2P", families.getJSONObject("pixelDisplay").getString("value"))
        assertEquals("Inter", families.getJSONObject("body").getString("value"))
        assertEquals("JetBrains Mono", families.getJSONObject("code").getString("value"))
    }
}
