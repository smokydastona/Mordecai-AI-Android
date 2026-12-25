package ai.mordecai.shell.ui.world

import ai.mordecai.shell.ui.pixel.PixelQuality
import ai.mordecai.shell.ui.pixel.PixelQualityPreset
import ai.mordecai.shell.ui.world.creatures.CreatureAnimation
import ai.mordecai.shell.ui.world.creatures.CreatureAnimationPlayer
import ai.mordecai.shell.ui.world.creatures.CreatureBehavior
import ai.mordecai.shell.ui.world.creatures.CreatureState
import ai.mordecai.shell.ui.world.creatures.CreatureTransition
import ai.mordecai.shell.ui.world.particles.ParticlePool
import ai.mordecai.shell.ui.world.particles.ParticlePreset
import ai.mordecai.shell.ui.world.particles.FloatRange
import androidx.compose.ui.graphics.Color
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test

class PixelWorldUnitTest {
    @Test
    fun qualityPresetChangesParticleBudget() {
        assertEquals(0, PixelQuality.particleMaxCount(PixelQualityPreset.Off))
        assertEquals(12, PixelQuality.particleMaxCount(PixelQualityPreset.Low))
        assertEquals(36, PixelQuality.particleMaxCount(PixelQualityPreset.Balanced))
        assertEquals(72, PixelQuality.particleMaxCount(PixelQualityPreset.Cinematic))
    }

    @Test
    fun particlePoolReusesCapacityWithoutOverflow() {
        val preset = ParticlePreset("test", Color.White, 2f, 1f, FloatRange(0f, 1f))
        val pool = ParticlePool(2)
        assertNotNull(pool.checkout(preset))
        assertNotNull(pool.checkout(preset))
        assertEquals(null, pool.checkout(preset))
        val active = pool.allActive().first()
        pool.checkin(active)
        assertNotNull(pool.checkout(preset))
        assertEquals(2, pool.activeCount())
    }

    @Test
    fun creaturePlayerAdvancesAndLoopsFrames() {
        val animation = CreatureAnimation(
            id = "test", name = "test", spriteSheet = "", androidSheet = "", backendSheet = "",
            frameCount = 4, frameWidthPx = 8, frameHeightPx = 8,
            sheetWidthPx = 32, sheetHeightPx = 8, durationMs = 400,
        )
        val player = CreatureAnimationPlayer(animation)
        player.update(System.currentTimeMillis() + 100)
        assertEquals(1, player.currentFrame)
        player.update(System.currentTimeMillis() + 500)
        assertTrue(player.currentFrame in 0..3)
    }

    @Test
    fun creatureBehaviorTransitionsOnlyAfterDelay() {
        val behavior = CreatureBehavior(
            initialState = CreatureState.Idle,
            transitions = listOf(
                CreatureTransition(CreatureState.Idle::class.java, CreatureState.LookAround, 0f, 0f),
            ),
            rng = java.util.Random(1),
        )
        behavior.update(System.currentTimeMillis() - 1)
        assertTrue(behavior.currentState is CreatureState.Idle)
        behavior.update(System.currentTimeMillis() + 3000)
        assertTrue(behavior.currentState is CreatureState.LookAround)
    }
}
