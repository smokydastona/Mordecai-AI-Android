package ai.mordecai.shell.ui

import org.junit.Assert.assertEquals
import org.junit.Test

class AvatarProfileUnitTest {
    @Test
    fun morticia_profile_uses_morticia_asset_root() {
        assertEquals(
            "avatar/morticia/neutral.png",
            AvatarAssetResolver.expressionPath("morticia", "neutral"),
        )
    }

    @Test
    fun unknown_profile_falls_back_to_mordecai() {
        assertEquals(
            "avatar/mordecai/neutral.png",
            AvatarAssetResolver.expressionPath("unknown", "neutral"),
        )
    }

    @Test
    fun unknown_expression_falls_back_to_neutral() {
        assertEquals(
            "avatar/morticia/neutral.png",
            AvatarAssetResolver.expressionPath("morticia", "invented"),
        )
    }

    @Test
    fun all_supported_expressions_resolve() {
        listOf(
            "neutral", "happy", "thinking", "focus", "concerned",
            "intrigued", "surprised", "laughing", "proud", "sleep",
            "unimpressed", "wise-smirk",
        ).forEach { expression ->
            assertEquals(
                "avatar/morticia/$expression.png",
                AvatarAssetResolver.expressionPath("morticia", expression),
            )
        }
    }
}
