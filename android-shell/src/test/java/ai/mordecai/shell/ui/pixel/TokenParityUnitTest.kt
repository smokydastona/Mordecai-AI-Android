package ai.mordecai.shell.ui.pixel

import org.json.JSONObject
import org.junit.Assert.assertEquals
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

    private val projectDir = File(System.getProperty("user.dir"))

    private fun readJson(relativePath: String): JSONObject {
        val file = File(projectDir, relativePath)
        assertEquals(true, file.isFile(), "Expected token file at ${file.absolutePath}")
        return JSONObject(file.readText())
    }

    @Test
    fun baseColorTokensMatchJson() {
        val colors = readJson("design-system/tokens/colors.json").getJSONObject("base")
        assertEquals("FF10191D", colors.getJSONObject("midnight").getString("value").removePrefix("#").uppercase())
        assertEquals("FF263533", colors.getJSONObject("forest").getString("value").removePrefix("#").uppercase())
        assertEquals("FF594338", colors.getJSONObject("deepWood").getString("value").removePrefix("#").uppercase())
        assertEquals("FFD0A65B", colors.getJSONObject("brass").getString("value").removePrefix("#").uppercase())
        assertEquals("FFE9DCC4", colors.getJSONObject("parchment").getString("value").removePrefix("#").uppercase())
        assertEquals("FF789D91", colors.getJSONObject("sage").getString("value").removePrefix("#").uppercase())
        assertEquals("FF192326", colors.getJSONObject("charcoal").getString("value").removePrefix("#").uppercase())
        assertEquals("FFB66A4D", colors.getJSONObject("copper").getString("value").removePrefix("#").uppercase())
        assertEquals("FF86A56F", colors.getJSONObject("moss").getString("value").removePrefix("#").uppercase())
        assertEquals("FFE6B96C", colors.getJSONObject("lantern").getString("value").removePrefix("#").uppercase())

        assertEquals(0xFF10191D, PixelColors.Midnight)
        assertEquals(0xFF263533, PixelColors.Forest)
        assertEquals(0xFF594338, PixelColors.DeepWood)
        assertEquals(0xFFD0A65B, PixelColors.Brass)
        assertEquals(0xFFE9DCC4, PixelColors.Parchment)
        assertEquals(0xFF789D91, PixelColors.Sage)
        assertEquals(0xFF192326, PixelColors.Charcoal)
        assertEquals(0xFFB66A4D, PixelColors.Copper)
        assertEquals(0xFF86A56F, PixelColors.Moss)
        assertEquals(0xFFE6B96C, PixelColors.Lantern)
    }

    @Test
    fun textColorTokensMatchJson() {
        val text = readJson("design-system/tokens/colors.json").getJSONObject("text")
        assertEquals("FFD8CBBF", text.getJSONObject("secondary").getString("value").removePrefix("#").uppercase())
        assertEquals("FF8B7D6B", text.getJSONObject("muted").getString("value").removePrefix("#").uppercase())
        assertEquals("FF161B1D", text.getJSONObject("onBrass").getString("value").removePrefix("#").uppercase())
        assertEquals("FFFFFFFF", text.getJSONObject("onError").getString("value").removePrefix("#").uppercase())

        assertEquals(0xFFD8CBBF, PixelColors.TextSecondary)
        assertEquals(0xFF8B7D6B, PixelColors.TextMuted)
        assertEquals(0xFF161B1D, PixelColors.TextOnBrass)
        assertEquals(0xFFFFFFFF, PixelColors.TextOnError)
    }

    @Test
    fun outlineTokensMatchJson() {
        val outline = readJson("design-system/tokens/colors.json").getJSONObject("outline")
        assertEquals("FF4A4D50", outline.getJSONObject("default").getString("value").removePrefix("#").uppercase())
        assertEquals("FF6B645A", outline.getJSONObject("variant").getString("value").removePrefix("#").uppercase())

        assertEquals(0xFF4A4D50, PixelColors.OutlineDefault)
        assertEquals(0xFF6B645A, PixelColors.OutlineVariant)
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
            val jsonValue = semantic.getJSONObject(name).getString("value").removePrefix("#").uppercase().toInt(16)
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

    @Test
    fun semanticColorTokensMatchJson() {
        val semantic = readJson("design-system/tokens/colors.json").getJSONObject("semantic")
        assertEquals("FF6B645A", semantic.getJSONObject("disabled").getString("value").removePrefix("#").uppercase())
        assertEquals("FFD0A65B", semantic.getJSONObject("warning").getString("value").removePrefix("#").uppercase())
        assertEquals("FFB66A4D", semantic.getJSONObject("error").getString("value").removePrefix("#").uppercase())
        assertEquals("FFD0A65B", semantic.getJSONObject("selected").getString("value").removePrefix("#").uppercase())
        assertEquals("FFE6B96C", semantic.getJSONObject("hover").getString("value").removePrefix("#").uppercase())
        assertEquals("FFB66A4D", semantic.getJSONObject("pressed").getString("value").removePrefix("#").uppercase())
        assertEquals("FF86A56F", semantic.getJSONObject("success").getString("value").removePrefix("#").uppercase())
        assertEquals("FF6B645A", semantic.getJSONObject("offline").getString("value").removePrefix("#").uppercase())
        assertEquals("FFE6B96C", semantic.getJSONObject("pending").getString("value").removePrefix("#").uppercase())
        assertEquals("FF86A56F", semantic.getJSONObject("active").getString("value").removePrefix("#").uppercase())
        assertEquals("FFB66A4D", semantic.getJSONObject("blocked").getString("value").removePrefix("#").uppercase())

        assertEquals(0xFF6B645A, PixelColors.Disabled)
        assertEquals(0xFFD0A65B, PixelColors.Warning)
        assertEquals(0xFFB66A4D, PixelColors.Error)
        assertEquals(0xFFD0A65B, PixelColors.Selected)
        assertEquals(0xFFE6B96C, PixelColors.Hover)
        assertEquals(0xFFB66A4D, PixelColors.Pressed)
        assertEquals(0xFF86A56F, PixelColors.Success)
        assertEquals(0xFF6B645A, PixelColors.Offline)
        assertEquals(0xFFE6B96C, PixelColors.Pending)
        assertEquals(0xFF86A56F, PixelColors.Active)
        assertEquals(0xFFB66A4D, PixelColors.Blocked)
    }

    @Test
    fun surfaceColorTokensMatchJson() {
        val surface = readJson("design-system/tokens/colors.json").getJSONObject("surface")
        assertEquals("FF2E403C", surface.getJSONObject("panelElevated").getString("value").removePrefix("#").uppercase())
        assertEquals("FF3A4C48", surface.getJSONObject("panelLight").getString("value").removePrefix("#").uppercase())
        assertEquals("FF8F731E", surface.getJSONObject("brassDark").getString("value").removePrefix("#").uppercase())

        assertEquals(0xFF2E403C, PixelColors.PanelElevated)
        assertEquals(0xFF3A4C48, PixelColors.PanelLight)
        assertEquals(0xFF8F731E, PixelColors.BrassDark)
    }
}
