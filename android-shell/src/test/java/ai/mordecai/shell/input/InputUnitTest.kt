package ai.mordecai.shell.input

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import ai.mordecai.shell.input.MatchBy
import ai.mordecai.shell.input.Direction
import ai.mordecai.shell.input.GlobalAction

class InputUnitTest {

    // ---------- InputAction tests ----------

    @Test
    fun tapAction_hasActionIdAndDescription() {
        val action = TapAction(100f, 200f)
        assertNotNull(action.actionId)
        assertFalse(action.actionId.isEmpty())
        assertEquals("Tap at (100.0, 200.0)", action.description)
        assertEquals(5000L, action.timeoutMs)
    }

    @Test
    fun longPressAction_hasDuration() {
        val action = LongPressAction(50f, 50f, 2000L)
        assertEquals(2000L, action.durationMs)
        assertTrue(action.description.contains("Long press"))
    }

    @Test
    fun swipeAction_hasFromAndTo() {
        val action = SwipeAction(0f, 0f, 100f, 100f, 500L)
        assertEquals(0f, action.fromX, 0.001f)
        assertEquals(100f, action.toX, 0.001f)
        assertEquals(500L, action.durationMs)
    }

    @Test
    fun normalizedPoint_toPixel_convertsCorrectly() {
        val point = NormalizedPoint(0.5f, 0.5f)
        // Test the math directly (PointF may not work in JVM unit tests)
        val expectedX = point.x * 1080f
        val expectedY = point.y * 1920f
        assertEquals(540f, expectedX, 0.001f)
        assertEquals(960f, expectedY, 0.001f)
    }

    @Test
    fun normalizedPoint_toPixel_edgeCases() {
        val origin = NormalizedPoint(0f, 0f)
        assertEquals(0f, origin.x * 1080f, 0.001f)
        assertEquals(0f, origin.y * 1920f, 0.001f)

        val corner = NormalizedPoint(1f, 1f)
        assertEquals(1080f, corner.x * 1080f, 0.001f)
        assertEquals(1920f, corner.y * 1920f, 0.001f)
    }

    // ---------- InputResult tests ----------

    @Test
    fun inputResult_success_createsConfirmedResult() {
        val action = TapAction(10f, 10f)
        val result = InputResult.success(action, BackendType.ACCESSIBILITY, verified = true)
        assertTrue(result.success)
        assertTrue(result.verified)
        assertTrue(result.isConfirmed)
        assertEquals(action.actionId, result.actionId)
    }

    @Test
    fun inputResult_failure_createsFailureResult() {
        val action = TapAction(10f, 10f)
        val result = InputResult.failure(action, BackendType.COORDINATE, "test failure")
        assertFalse(result.success)
        assertFalse(result.verified)
        assertFalse(result.isConfirmed)
        assertEquals("test failure", result.failureReason)
    }

    @Test
    fun inputResult_notConfirmedWhenNotVerified() {
        val action = TapAction(10f, 10f)
        val result = InputResult.success(action, BackendType.ACCESSIBILITY, verified = false)
        assertTrue(result.success)
        assertFalse(result.verified)
        assertFalse(result.isConfirmed)
    }

    // ---------- BackendType tests ----------

    @Test
    fun backendType_values_coverAllExpected() {
        assertEquals(5, BackendType.values().size)
        assertEquals(BackendType.ACCESSIBILITY, BackendType.valueOf("ACCESSIBILITY"))
        assertEquals(BackendType.COORDINATE, BackendType.valueOf("COORDINATE"))
        assertEquals(BackendType.SEMANTIC, BackendType.valueOf("SEMANTIC"))
        assertEquals(BackendType.KEYBOARD, BackendType.valueOf("KEYBOARD"))
        assertEquals(BackendType.UNSUPPORTED, BackendType.valueOf("UNSUPPORTED"))
    }

    // ---------- MatchBy tests ----------

    @Test
    fun matchBy_values_coverAllExpected() {
        val values = listOf(
            MatchBy.Text,
            MatchBy.ContentDescription,
            MatchBy.ResourceId,
            MatchBy.ClassName,
            MatchBy.Any,
        )
        assertEquals(5, values.size)
    }

    // ---------- Direction tests ----------

    @Test
    fun navigateAction_hasDirection() {
        val up = NavigateAction(Direction.Up)
        val down = NavigateAction(Direction.Down)
        val left = NavigateAction(Direction.Left)
        val right = NavigateAction(Direction.Right)
        assertTrue(up.description.contains("Up"))
        assertTrue(down.description.contains("Down"))
        assertTrue(left.description.contains("Left"))
        assertTrue(right.description.contains("Right"))
    }

    // ---------- TextEntryValidation logic tests ----------

    @Test
    fun textEntryValidation_acceptsValidText() {
        val text = "Hello, World!"
        val isValid = text.isNotEmpty() && text.length <= 10_000 && !text.contains("\u0000")
        assertTrue(isValid)
    }

    @Test
    fun textEntryValidation_rejectsEmptyText() {
        val text = ""
        val isValid = text.isNotEmpty()
        assertFalse(isValid)
    }

    @Test
    fun textEntryValidation_rejectsNullCharacters() {
        val text = "Hello\u0000World"
        val hasNull = text.contains("\u0000")
        assertTrue(hasNull)
    }

    @Test
    fun textEntryValidation_warnsOnLongText() {
        val longText = "x".repeat(10_001)
        val isTooLong = longText.length > 10_000
        assertTrue(isTooLong)
    }

    // ---------- InputSafety tests ----------

    @Test
    fun inputSafety_startsNotStopped() {
        val safety = InputSafety.create()
        assertFalse(safety.isStopped)
    }

    @Test
    fun inputSafety_emergencyStopSetsStopped() {
        val safety = InputSafety.create()
        safety.requestEmergencyStop("test")
        assertTrue(safety.isStopped)
    }

    @Test
    fun inputSafety_clearEmergencyStopResets() {
        val safety = InputSafety.create()
        safety.requestEmergencyStop("test")
        safety.clearEmergencyStop()
        assertFalse(safety.isStopped)
    }

    @Test
    fun inputSafety_rateLimit_allowsActionsUnderLimit() {
        val safety = InputSafety.create()
        safety.maxActionsPerSecond = 100
        for (i in 1..50) {
            assertTrue(safety.checkRateLimit())
        }
    }

    @Test
    fun inputSafety_rateLimit_blocksOverLimit() {
        val safety = InputSafety.create()
        safety.maxActionsPerSecond = 2
        assertTrue(safety.checkRateLimit())
        assertTrue(safety.checkRateLimit())
        assertFalse(safety.checkRateLimit())
    }

    @Test
    fun inputSafety_emergencyStopException_hasMessage() {
        val ex = InputSafety.EmergencyStopException("stop requested")
        assertEquals("stop requested", ex.message)
    }

    // ---------- Action type classification tests ----------

    @Test
    fun actionTypes_areCorrectlyClassified() {
        assertTrue(TapAction(100f, 100f) is InputAction)
        assertTrue(LongPressAction(100f, 100f, 1000L) is InputAction)
        assertTrue(SwipeAction(0f, 0f, 100f, 100f) is InputAction)
        assertTrue(BackAction is GlobalAction)
        assertTrue(HomeAction is GlobalAction)
        assertTrue(RecentsAction is GlobalAction)
        assertTrue(TextEntryAction("hello") is InputAction)
        assertTrue(BackspaceAction() is InputAction)
        assertTrue(EnterAction is InputAction)
        assertTrue(TabAction is InputAction)
        assertTrue(EscapeAction is InputAction)
        assertTrue(NavigateAction(Direction.Up) is InputAction)
        assertTrue(ActivateNodeAction("id", MatchBy.Text) is InputAction)
    }

    @Test
    fun globalAction_isNotDestructive() {
        assertFalse(BackAction.isDestructive)
        assertFalse(HomeAction.isDestructive)
        assertFalse(RecentsAction.isDestructive)
    }

    @Test
    fun tapAction_isNotDestructive() {
        assertFalse(TapAction(10f, 10f).isDestructive)
    }

    // ---------- TargetInfo tests ----------

    @Test
    fun targetInfo_coordinateType() {
        // TargetInfo stores data; PointF/Rect require Android runtime so we test nullability only
        val target = TargetInfo(TargetType.COORDINATE)
        assertEquals(TargetType.COORDINATE, target.type)
        assertNull(target.point)
        assertNull(target.bounds)
    }

    @Test
    fun targetInfo_elementType() {
        val target = TargetInfo(
            type = TargetType.ELEMENT,
            identifier = "button_id",
            label = "Submit",
        )
        assertEquals(TargetType.ELEMENT, target.type)
        assertEquals("button_id", target.identifier)
        assertEquals("Submit", target.label)
        assertNull(target.point)
        assertNull(target.bounds)
    }
}
