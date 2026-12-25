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
        CreatureAnimation("creature/mouse/peek", "Mouse peek", sheet("mouse", "peek"), "creatures/mouse/peek.png", "creatures/mouse/peek.png", 4, 16, 16, 64, 16, 650, reducedMotionFallback = "static mouse"),
        CreatureAnimation("creature/cat/sleep", "Cat sleep", sheet("cat", "sleep"), "creatures/cat/sleep.png", "creatures/cat/sleep.png", 4, 24, 24, 96, 24, 1200, reducedMotionFallback = "static sleeping cat"),
        CreatureAnimation("creature/frog/hop", "Frog hop", sheet("frog", "hop"), "creatures/frog/hop.png", "creatures/frog/hop.png", 4, 20, 20, 80, 20, 800, reducedMotionFallback = "static frog"),
        CreatureAnimation("creature/bird/fly", "Bird fly", sheet("bird", "fly"), "creatures/bird/fly.png", "creatures/bird/fly.png", 4, 16, 16, 64, 16, 700, reducedMotionFallback = "static perched bird"),
        CreatureAnimation("creature/mushroom/sway", "Mushroom sway", sheet("mushroom", "sway"), "creatures/mushroom/sway.png", "creatures/mushroom/sway.png", 4, 24, 24, 96, 24, 1000, reducedMotionFallback = "static mushroom"),
        CreatureAnimation("creature/spider/climb", "Spider climb", sheet("spider", "climb"), "creatures/spider/climb.png", "creatures/spider/climb.png", 4, 12, 12, 48, 12, 750, reducedMotionFallback = "static spider"),
        CreatureAnimation("creature/automaton/tick", "Automaton tick", sheet("automaton", "tick"), "creatures/automaton/tick.png", "creatures/automaton/tick.png", 4, 24, 24, 96, 24, 900, reducedMotionFallback = "static automaton"),
    )

    /** State-machine metadata used by the world renderer; decorative behavior is non-blocking. */
    fun baseDefinitions(): List<CreatureDefinition> = baseAnimations().map { animation ->
        val isSleeper = animation.id == "creature/cat/sleep"
        val isFlyer = animation.id == "creature/bird/fly" || animation.id == "creature/moth/flutter" || animation.id == "creature/firefly/drift"
        val idle = CreatureTransition(CreatureState.Idle::class.java, if (isSleeper) CreatureState.Sleep else if (isFlyer) CreatureState.Fly(0f, 0f, 4f) else CreatureState.LookAround, 2f, 5f)
        val returnToIdle = CreatureTransition(if (isSleeper) CreatureState.Sleep::class.java else CreatureState.LookAround::class.java, CreatureState.Idle, 1f, 3f)
        CreatureDefinition(
            id = animation.id,
            name = animation.name,
            animation = animation,
            displaySizePx = animation.frameWidthPx.toFloat(),
            initialState = if (isSleeper) CreatureState.Sleep else CreatureState.Idle,
            transitions = listOf(idle, returnToIdle),
            zIndex = if (isFlyer) 2f else 1f,
        )
    }
}
