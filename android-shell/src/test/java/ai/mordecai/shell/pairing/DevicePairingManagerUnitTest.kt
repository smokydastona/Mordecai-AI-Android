package ai.mordecai.shell.pairing

import android.app.Application
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment

@RunWith(RobolectricTestRunner::class)
class DevicePairingManagerUnitTest {
    @Test
    fun loopbackAndHttpsUrlsAreAcceptedButCredentialsAndExternalPlainHttpAreRejected() {
        val manager = DevicePairingManager(RuntimeEnvironment.getApplication())
        assertEquals("http://127.0.0.1:8000", manager.validateBaseUrl("http://127.0.0.1:8000/"))
        assertEquals("https://mordecai.example", manager.validateBaseUrl("https://mordecai.example/"))

        var rejectedExternal = false
        try {
            manager.validateBaseUrl("http://192.168.1.20:8000")
        } catch (_: SecurityException) {
            rejectedExternal = true
        }
        assertTrue(rejectedExternal)

        var rejectedCredential = false
        try {
            manager.validateBaseUrl("https://user:secret@mordecai.example")
        } catch (_: SecurityException) {
            rejectedCredential = true
        }
        assertTrue(rejectedCredential)
    }

    @Test
    fun challengeResponseIsStableAndPairingCanBeRevoked() {
        val manager = DevicePairingManager(RuntimeEnvironment.getApplication())
        val response = manager.challengeResponse("phone-a", "challenge-one", "pairing-secret")
        assertEquals(response, manager.challengeResponse("phone-a", "challenge-one", "pairing-secret"))
        assertFalse(response.isBlank())

        val prefs = RuntimeEnvironment.getApplication().getSharedPreferences("mordecai-paired-devices", 0)
        prefs.edit().putString("host_url", "https://mordecai.example").putString("paired_token", "token").apply()
        assertEquals("https://mordecai.example", manager.pairedHost())
        assertEquals("token", manager.pairedToken())

        manager.revokeLocalPairing()
        assertEquals(null, manager.pairedHost())
        assertEquals(null, manager.pairedToken())
    }
}
