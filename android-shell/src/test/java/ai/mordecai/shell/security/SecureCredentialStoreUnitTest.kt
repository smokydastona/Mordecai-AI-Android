package ai.mordecai.shell.security

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey

@RunWith(RobolectricTestRunner::class)
class SecureCredentialStoreUnitTest {
    private fun testStore(): SecureCredentialStore {
        val key = KeyGenerator.getInstance("AES").apply { init(256) }.generateKey()
        return SecureCredentialStore(RuntimeEnvironment.getApplication()) { key }
    }

    @Test
    fun encryptDecryptAndRemoveCredential() {
        val store = testStore()
        store.putSecret("provider-key", "rotation-value")
        assertEquals("rotation-value", store.getSecret("provider-key"))
        store.removeSecret("provider-key")
        assertNull(store.getSecret("provider-key"))
    }

    @Test
    fun emptyCredentialRemovesExistingValue() {
        val store = testStore()
        store.putSecret("provider-key", "old-value")
        store.putSecret("provider-key", "")
        assertNull(store.getSecret("provider-key"))
    }
}
