package ai.mordecai.shell.ui.world.creatures

import ai.mordecai.shell.ui.pixel.PixelQualityPreset

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// CreatureRegistry — original creature definitions.
// Each entry pairs a sprite animation with a documented behavior state machine.
// Sprites are project-authored pixel art; no existing game characters are copied.
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

data class CreatureDefinition(
    val id: String,
    val name: String,
    val animation: CreatureAnimation,
    val displaySizePx: Float,
    val initialState: CreatureState,
    val transitions: List<CreatureTransition>,
    val zIndex: Float = 0f,
)

object CreatureRegistry {
    private val creatures = mutableMapOf<String, CreatureDefinition>()

    fun register(definition: CreatureDefinition) {
        creatures[definition.id] = definition
    }

    fun get(id: String): CreatureDefinition? = creatures[id]

    val all: List<CreatureDefinition> get() = creatures.values.toList()

    // Base animation paths — backend and Android copies must agree (SHA-256
    // verified by scripts/animation/validate_all.py).
    private fun sheet(profile: String, motion: String): String = "creatures/$profile/$motion.png"

    fun baseAnimations(): List<CreatureAnimation> = listOf(
        CreatureAnimation(
            id = "creature/firefly/drift",
            name = "Firefly drift",
            spriteSheet = sheet("firefly", "drift"),
            androidSheet = "creatures/firefly/drift.png",
            backendSheet = "creatures/firefly/drift.png",
            frameCount = 4,
            frameWidthPx = 8,
            frameHeightPx = 8,
            sheetWidthPx = 32,
            sheetHeightPx = 8,
            durationMs = 900,
            loop = true,
            reducedMotionFallback = "static firefly glow",
        ),
        CreatureAnimation(
            id = "creature/moth/flutter",
            name = "Moth flutter",
            spriteSheet = sheet("moth", "flutter"),
            androidSheet = "creatures/moth/flutter.png",
            backendSheet = "creatures/moth/flutter.png",
            frameCount = 4,
            frameWidthPx = 16,
            frameHeightPx = 16,
            sheetWidthPx = 64,
            sheetHeightPx = 16,
            durationMs = 700,
            loop = true,
            reducedMotionFallback = "static moth",
        ),
        CreatureAnimation(
            id = "creature/beetle/walk",
            name = "Beetle walk",
            spriteSheet = sheet("beetle", "walk"),
            androidSheet = "creatures/beetle/walk.png",
            backendSheet = "creatures/beetle/walk.png",
            frameCount = 4,
            frameWidthPx = 16,
            frameHeightPx = 16,
            sheetWidthPx = 64,
            sheetHeightPx = 16,
            durationMs = 600,
            loop = true,
            reducedMotionFallback = "static beetle",
        ),
    )
}
