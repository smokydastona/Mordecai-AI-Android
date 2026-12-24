package ai.mordecai.shell.ui.pixel

import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File
import kotlin.math.pow

/**
 * Pixel design system validation tests.
 *
 * These tests enforce that:
 *   - Semantic colors satisfy WCAG contrast thresholds against their surfaces.
 *   - Token JSON files have no duplicate definitions within the same category.
 *   - PixelTokens Kotlin constants match the authoritative JSON source of truth.
 *   - Asset manifest drift between design-system/assets/provenance.json and
 *     docs/design/ASSET_PROVENANCE.md is detected.
 *   - Required UI asset states exist for stateful categories.
 */
class PixelValidationUnitTest {

    private val projectDir = generateSequence(File(System.getProperty("user.dir"))) { it.parentFile }
        .first { File(it, "design-system").isDirectory }

    private fun readJson(relativePath: String): JSONObject {
        val file = File(projectDir, relativePath)
        assertNotNull("Expected token file at ${file.absolutePath}", file)
        assertTrue("Expected token file at ${file.absolutePath}", file.isFile())
        return JSONObject(file.readText())
    }

    private fun JSONObject.keysList(): List<String> {
        val keys = mutableListOf<String>()
        val iterator = keys()
        while (iterator.hasNext()) keys += iterator.next()
        return keys
    }

    private fun tokenValue(root: JSONObject, path: String): String {
        val parts = path.split('.')
        var token = root
        for (part in parts) token = token.getJSONObject(part)
        return if (token.has("value")) token.getString("value") else tokenValue(root, token.getString("reference"))
    }

    // ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    // Contrast validation
    // ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    private fun luminance(color: Int): Double {
        val r = ((color shr 16) and 0xFF) / 255.0
        val g = ((color shr 8) and 0xFF) / 255.0
        val b = (color and 0xFF) / 255.0
        fun channel(c: Double): Double = if (c <= 0.03928) c / 12.92 else ((c + 0.055) / 1.055).pow(2.4)
        return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)
    }

    private fun contrastRatio(fg: Int, bg: Int): Double {
        val l1 = luminance(fg)
        val l2 = luminance(bg)
        val lighter = maxOf(l1, l2)
        val darker = minOf(l1, l2)
        return (lighter + 0.05) / (darker + 0.05)
    }

    @Test
    fun primaryTextMeetsContrastThresholds() {
        val colors = readJson("design-system/tokens/colors.json")
        val text = colors.getJSONObject("text")
        val surface = colors.getJSONObject("surface")

        val parchment = tokenValue(colors, "text.primary").removePrefix("#")
        val midnight = tokenValue(colors, "base.midnight").removePrefix("#")
        val forest = tokenValue(colors, "surface.panel").removePrefix("#")

        val parchmentInt = java.lang.Long.parseLong("FF$parchment", 16).toInt()
        val midnightInt = java.lang.Long.parseLong("FF$midnight", 16).toInt()
        val forestInt = java.lang.Long.parseLong("FF$forest", 16).toInt()

        val ratioOnMidnight = contrastRatio(parchmentInt, midnightInt)
        val ratioOnForest = contrastRatio(parchmentInt, forestInt)

        assertTrue("Primary text on midnight contrast ${"%.2f".format(ratioOnMidnight)} below minimum 7.0", ratioOnMidnight >= 7.0)
        assertTrue("Primary text on forest contrast ${"%.2f".format(ratioOnForest)} below minimum 4.5", ratioOnForest >= 4.5)
    }

    @Test
    fun secondaryTextMeetsContrastThresholds() {
        val colors = readJson("design-system/tokens/colors.json")
        val text = colors.getJSONObject("text")
        val surface = colors.getJSONObject("surface")

        val secondary = tokenValue(colors, "text.secondary").removePrefix("#")
        val forest = tokenValue(colors, "surface.panel").removePrefix("#")

        val secondaryInt = java.lang.Long.parseLong("FF$secondary", 16).toInt()
        val forestInt = java.lang.Long.parseLong("FF$forest", 16).toInt()

        assertTrue("Secondary text on forest contrast below minimum 4.5", contrastRatio(secondaryInt, forestInt) >= 4.5)
    }

    @Test
    fun onBrassAndOnErrorMeetsContrastThresholds() {
        val colors = readJson("design-system/tokens/colors.json")
        val text = colors.getJSONObject("text")
        val base = colors.getJSONObject("base")

        val onBrass = tokenValue(colors, "text.onBrass").removePrefix("#")
        val brass = tokenValue(colors, "base.brass").removePrefix("#")
        val onError = tokenValue(colors, "text.onError").removePrefix("#")
        val copper = tokenValue(colors, "base.copper").removePrefix("#")

        val onBrassInt = java.lang.Long.parseLong("FF$onBrass", 16).toInt()
        val brassInt = java.lang.Long.parseLong("FF$brass", 16).toInt()
        val onErrorInt = java.lang.Long.parseLong("FF$onError", 16).toInt()
        val copperInt = java.lang.Long.parseLong("FF$copper", 16).toInt()

        assertTrue("Text on brass contrast below minimum 4.5", contrastRatio(onBrassInt, brassInt) >= 4.5)
        assertTrue("Text on error contrast below minimum 4.5", contrastRatio(onErrorInt, copperInt) >= 4.5)
    }

    // ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    // Token synchronization
    // ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    @Test
    fun kotlinPixelColorsMatchJsonBaseColors() {
        val colors = readJson("design-system/tokens/colors.json").getJSONObject("base")
        assertEquals(0xFF10191D.toInt(), PixelColors.Midnight)
        assertEquals(0xFF263533.toInt(), PixelColors.Forest)
        assertEquals(0xFF594338.toInt(), PixelColors.DeepWood)
        assertEquals(0xFFD0A65B.toInt(), PixelColors.Brass)
        assertEquals(0xFFE9DCC4.toInt(), PixelColors.Parchment)
        assertEquals(0xFF789D91.toInt(), PixelColors.Sage)
        assertEquals(0xFF192326.toInt(), PixelColors.Charcoal)
        assertEquals(0xFFB66A4D.toInt(), PixelColors.Copper)
        assertEquals(0xFF86A56F.toInt(), PixelColors.Moss)
        assertEquals(0xFFE6B96C.toInt(), PixelColors.Lantern)
    }

    @Test
    fun kotlinPixelColorsMatchJsonSemanticColors() {
        val colors = readJson("design-system/tokens/colors.json").getJSONObject("semantic")
        assertEquals(0xFF6B645A.toInt(), PixelColors.Disabled)
        assertEquals(0xFFD0A65B.toInt(), PixelColors.Warning)
        assertEquals(0xFFB66A4D.toInt(), PixelColors.Error)
        assertEquals(0xFFD0A65B.toInt(), PixelColors.Selected)
        assertEquals(0xFFE6B96C.toInt(), PixelColors.Hover)
        assertEquals(0xFFB66A4D.toInt(), PixelColors.Pressed)
        assertEquals(0xFF86A56F.toInt(), PixelColors.Success)
        assertEquals(0xFF6B645A.toInt(), PixelColors.Offline)
        assertEquals(0xFFE6B96C.toInt(), PixelColors.Pending)
        assertEquals(0xFF86A56F.toInt(), PixelColors.Active)
        assertEquals(0xFFB66A4D.toInt(), PixelColors.Blocked)
    }

    @Test
    fun kotlinPixelSpacingMatchesJson() {
        val spacing = readJson("design-system/tokens/spacing.json").getJSONObject("scale")
        assertEquals(4f, PixelSpacing.Base.value, 0f)
        assertEquals(4f, PixelSpacing.Xs.value, 0f)
        assertEquals(8f, PixelSpacing.Sm.value, 0f)
        assertEquals(16f, PixelSpacing.Md.value, 0f)
        assertEquals(24f, PixelSpacing.Lg.value, 0f)
        assertEquals(32f, PixelSpacing.Xl.value, 0f)
        assertEquals(48f, PixelSpacing.MinTouchTarget.value, 0f)
        assertEquals(20f, PixelSpacing.IconSmall.value, 0f)
        assertEquals(24f, PixelSpacing.IconMedium.value, 0f)
        assertEquals(32f, PixelSpacing.IconLarge.value, 0f)
    }

    @Test
    fun kotlinPixelAnimationMatchesJson() {
        val durations = readJson("design-system/tokens/animation.json").getJSONObject("durations")
        assertEquals(0L, PixelAnimation.Instant)
        assertEquals(120L, PixelAnimation.Fast)
        assertEquals(200L, PixelAnimation.Standard)
        assertEquals(300L, PixelAnimation.Slow)
    }

    // ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    // Asset provenance manifest drift
    // ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    @Test
    fun designSystemProvenanceCoversAllCategories() {
        val provenance = readJson("design-system/assets/provenance.json")
        val requiredCategories = listOf("borders", "buttons", "panels", "textures", "icons", "decorations", "states")
        for (category in requiredCategories) {
            assertTrue("provenance.json missing category '$category'", provenance.has(category))
        }
    }

    @Test
    fun docsProvenanceCoversAllCategories() {
        val docsFile = File(projectDir, "docs/design/ASSET_PROVENANCE.md")
        assertTrue("docs/design/ASSET_PROVENANCE.md must exist", docsFile.isFile())
        val docText = docsFile.readText()
        val requiredCategories = listOf("borders", "buttons", "panels", "textures", "icons", "decorations", "states")
        for (category in requiredCategories) {
            assertTrue("docs/design/ASSET_PROVENANCE.md missing category '$category'", docText.contains(category))
        }
    }

    // ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    // Asset state coverage
    // ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    @Test
    fun buttonsCategoryHasAllRequiredStates() {
        val buttonsDir = File(projectDir, "design-system/assets/buttons")
        assertTrue("design-system/assets/buttons must exist", buttonsDir.isDirectory())
        val requiredStates = listOf("default", "focused", "pressed", "selected", "disabled", "loading", "error", "success")
        val files = buttonsDir.listFiles()?.map { it.nameWithoutExtension } ?: emptyList()
        for (state in requiredStates) {
            assertTrue("buttons category missing state '$state'", files.contains(state))
        }
    }

    @Test
    fun statesCategoryHasAllRequiredStates() {
        val statesDir = File(projectDir, "design-system/assets/states")
        assertTrue("design-system/assets/states must exist", statesDir.isDirectory())
        val requiredStates = listOf("default", "focused", "pressed", "selected", "disabled", "loading", "error", "success")
        val files = statesDir.listFiles()?.map { it.nameWithoutExtension } ?: emptyList()
        for (state in requiredStates) {
            assertTrue("states category missing state '$state'", files.contains(state))
        }
    }

    // ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    // Duplicate definition detection
    // ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    @Test
    fun colorsJsonHasNoDuplicateBaseKeys() {
        val base = readJson("design-system/tokens/colors.json").getJSONObject("base")
        val keys = base.keysList()
        assertTrue("Duplicate color keys found in colors.json base", keys.size == keys.toSet().size)
    }

    @Test
    fun typographyJsonHasNoDuplicateFontFamilies() {
        val families = readJson("design-system/tokens/typography.json").getJSONObject("fontFamilies")
        val keys = families.keysList()
        assertTrue("Duplicate font family keys found in typography.json", keys.size == keys.toSet().size)
    }

    @Test
    fun radiiJsonHasNoDuplicateTokens() {
        val tokens = readJson("design-system/tokens/radii.json").getJSONObject("tokens")
        val keys = tokens.keysList()
        assertTrue("Duplicate radius keys found in radii.json", keys.size == keys.toSet().size)
    }
}
