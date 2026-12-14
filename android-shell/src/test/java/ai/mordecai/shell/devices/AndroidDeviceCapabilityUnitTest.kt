package ai.mordecai.shell.devices

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment

@RunWith(RobolectricTestRunner::class)
class AndroidDeviceCapabilityUnitTest {
    @Test
    fun catalogIncludesTermuxApiParityReadAndControlCapabilities() {
        val service = AndroidDeviceCapabilityService(RuntimeEnvironment.getApplication())
        val ids = service.catalog().map { it.id }.toSet()
        assertTrue(ids.contains("battery.status"))
        assertTrue(ids.contains("network.status"))
        assertTrue(ids.contains("sensors.list"))
        assertTrue(ids.contains("audio.status"))
        assertTrue(ids.contains("clipboard.read"))
        assertTrue(ids.contains("clipboard.write"))
        assertTrue(ids.contains("tts.speak"))
        assertTrue(ids.contains("notification.post"))
        assertTrue(ids.contains("storage.open_document"))
        assertTrue(ids.contains("storage.create_document"))
        assertTrue(ids.contains("vibrate"))
    }

    @Test
    fun controlOperationsRequireApproval() {
        val service = AndroidDeviceCapabilityService(RuntimeEnvironment.getApplication())
        val vibrate = service.control("vibrate", approved = false, arguments = mapOf("duration_ms" to 100))
        assertEquals("approval_required", vibrate.status)
        assertFalse(vibrate.ok)

        val clipboardWrite = service.control("clipboard.write", approved = false, arguments = mapOf("text" to "secret"))
        assertEquals("approval_required", clipboardWrite.status)
        assertFalse(clipboardWrite.ok)
    }

    @Test
    fun clipboardReadReturnsPresenceWithoutSecretValue() {
        val service = AndroidDeviceCapabilityService(RuntimeEnvironment.getApplication())
        val result = service.control("clipboard.read", approved = true)
        assertTrue(result.status in setOf("verified", "blocked", "approval_required"))
        assertTrue(result.data.keys.none { it == "text" || it == "value" || it == "content" })
        if (result.data.containsKey("text_present")) assertTrue(result.data["text_present"] is Boolean)
    }

    @Test
    fun unknownCapabilityIsFailClosed() {
        val service = AndroidDeviceCapabilityService(RuntimeEnvironment.getApplication())
        val result = service.control("sms.send", approved = true, arguments = mapOf("to" to "123", "body" to "secret"))
        assertFalse(result.ok)
        assertEquals("blocked", result.status)
    }
}
