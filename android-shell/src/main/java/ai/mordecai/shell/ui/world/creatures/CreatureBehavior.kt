package ai.mordecai.shell.ui.world.creatures

import kotlin.math.abs

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// CreatureBehavior — state-driven, contextual creature AI.
// Every creature is a small state machine. Transitions are time- and
// context-driven, never random noise, so behavior is readable and debuggable.
// Core application functionality never depends on creature behavior.
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

sealed interface CreatureState {
    object Idle : CreatureState
    object LookAround : CreatureState
    object Blink : CreatureState
    data class Walk(val targetX: Float, val targetY: Float, val speedPxPerSec: Float) : CreatureState
    data class Hop(val targetX: Float, val targetY: Float) : CreatureState
    data class Fly(val targetX: Float, val targetY: Float, val speedPxPerSec: Float) : CreatureState
    object Land : CreatureState
    object Sleep : CreatureState
    object Wake : CreatureState
    data class ReactToTouch(val reaction: String) : CreatureState
    object Exit : CreatureState
    object Reenter : CreatureState
}

data class CreatureReaction(
    val animation: String,
    val speechBubble: String? = null,
    val sound: String? = null,
    val durationMs: Long = 800,
)

data class CreatureTransition(
    val from: Class<out CreatureState>,
    val to: CreatureState,
    val minDelaySeconds: Float,
    val maxDelaySeconds: Float,
    val condition: () -> Boolean = { true },
)

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// CreatureBehavior runs the state machine. update() is called each tick with
// the current time; it advances timers and returns the next state when a
// transition fires.
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class CreatureBehavior(
    private val initialState: CreatureState,
    private val transitions: List<CreatureTransition>,
    private val rng: java.util.Random = java.util.Random(),
) {
    var currentState: CreatureState = initialState
    private var stateEnteredMillis: Long = System.currentTimeMillis()
    private var nextTransitionMillis: Long = System.currentTimeMillis() + 2000

    fun update(nowMillis: Long) {
        if (nowMillis < nextTransitionMillis) return
        val candidates = transitions.filter { t -> t.from.isInstance(currentState) && t.condition() }
        if (candidates.isEmpty()) {
            nextTransitionMillis = nowMillis + 2000
            return
        }
        val chosen = candidates[rng.nextInt(candidates.size)]
        currentState = chosen.to
        stateEnteredMillis = nowMillis
        nextTransitionMillis = nowMillis + delayMillis(chosen)
    }

    fun timeInStateMillis(): Long = System.currentTimeMillis() - stateEnteredMillis

    private fun delayMillis(t: CreatureTransition): Long {
        val span = (t.maxDelaySeconds - t.minDelaySeconds).coerceAtLeast(0f)
        return ((t.minDelaySeconds + rng.nextFloat() * span) * 1000).toLong()
    }
}
