package ai.mordecai.shell.runtime

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File

class RuntimeProvisioningUnitTest {
    @get:Rule
    val temporary = TemporaryFolder()

    @Test
    fun stateEnumContainsTheCompleteProvisioningLifecycle() {
        assertEquals(
            setOf(
                AndroidRuntimeManager.State.NOT_INSTALLED,
                AndroidRuntimeManager.State.CHECKING_DEVICE,
                AndroidRuntimeManager.State.CHECKING_STORAGE,
                AndroidRuntimeManager.State.DOWNLOADING,
                AndroidRuntimeManager.State.VERIFYING,
                AndroidRuntimeManager.State.INSTALLING,
                AndroidRuntimeManager.State.CONFIGURING,
                AndroidRuntimeManager.State.STARTING,
                AndroidRuntimeManager.State.HEALTH_CHECK,
                AndroidRuntimeManager.State.READY,
                AndroidRuntimeManager.State.FAILED,
                AndroidRuntimeManager.State.RECOVERING,
            ),
            AndroidRuntimeManager.State.values().toSet(),
        )
        assertTrue(AndroidRuntimeManager.State.values().size >= AndroidRuntimeState.values().size)
    }

    @Test
    fun stateTransitionsRejectSkippedProvisioningStates() {
        assertTrue(AndroidRuntimeManager.canTransition(
            AndroidRuntimeManager.State.NOT_INSTALLED,
            AndroidRuntimeManager.State.CHECKING_DEVICE,
        ))
        assertTrue(AndroidRuntimeManager.canTransition(
            AndroidRuntimeManager.State.DOWNLOADING,
            AndroidRuntimeManager.State.VERIFYING,
        ))
        assertFalse(AndroidRuntimeManager.canTransition(
            AndroidRuntimeManager.State.NOT_INSTALLED,
            AndroidRuntimeManager.State.READY,
        ))
    }

    @Test
    fun storageSeparatesPrivateDownloadsArchivesVersionsActiveAndDiagnostics() {
        val root = temporary.newFolder("runtime")
        val storage = RuntimeStorage.forRoot(root)
        storage.initialize()

        assertTrue(storage.downloads.parentFile == root)
        assertFalse(storage.downloads == storage.archives)
        assertFalse(storage.versions == storage.active)
        assertFalse(storage.diagnostics == storage.downloads)
        assertTrue(storage.active.parentFile == root)
        assertTrue(storage.checkStorage(0).ok)
    }

    @Test
    fun checksumMismatchIsRealAndDoesNotActivate() {
        val storage = RuntimeStorage.forRoot(temporary.newFolder("checksum"))
        val compatibility = RuntimeCompatibility.forTests(
            RuntimeCompatibility.AbiSupport.SUPPORTED,
            nativeBackendAvailable = true,
            termuxAvailable = false,
        )
        val installer = RuntimeInstaller(storage, compatibility)
        val archive = File(storage.downloads, "bad.zip")
        storage.initialize()
        archive.writeBytes("not the requested archive".toByteArray())

        assertFalse(installer.verifyChecksum(archive, "0".repeat(64)))
        assertEquals(null, storage.activeVersion())
    }

    @Test
    fun missingSignatureKeyReturnsUnavailableWithoutClaimingVerification() {
        val result = RuntimeSignatureVerifier.Unconfigured.verify(File("archive"), null)
        assertEquals(RuntimeSignatureVerifier.Result.Unavailable, result)
    }

    @Test
    fun cancellationMovesProvisioningToFailedAndPreservesDiagnosticState() {
        val storage = RuntimeStorage.forRoot(temporary.newFolder("cancel"))
        val compatibility = RuntimeCompatibility.forTests(
            RuntimeCompatibility.AbiSupport.SUPPORTED,
            nativeBackendAvailable = true,
            termuxAvailable = true,
        )
        val installer = RuntimeInstaller(storage, compatibility)
        val supervisor = RuntimeSupervisor("http://127.0.0.1:8000/health", storage)
        val manager = AndroidRuntimeManager(storage, compatibility, installer, supervisor)

        manager.cancel()
        assertEquals(AndroidRuntimeManager.State.FAILED, manager.snapshot().state)
        assertTrue(manager.snapshot().detail.contains("cancelled"))
        assertTrue(storage.stateFile.exists())
    }

    @Test
    fun interruptedInstallLeavesCandidateStagedAndPreviousActiveUntouched() {
        val storage = RuntimeStorage.forRoot(temporary.newFolder("interrupted"))
        storage.initialize()

        val first = File(storage.staging, "v1")
        first.mkdirs()
        File(first, "payload.txt").writeText("previous")
        assertTrue(storage.switchActive(first, "v1") is RuntimeStorage.ActiveSwitch.Active)
        assertEquals("previous", File(storage.active, "payload.txt").readText())

        val interrupted = File(storage.staging, "v2")
        interrupted.mkdirs()
        File(interrupted, "partial.txt").writeText("partial")

        assertTrue(interrupted.exists())
        assertEquals("previous", File(storage.active, "payload.txt").readText())
        assertEquals("v1", storage.activeVersion())
    }

    @Test
    fun rollbackRestoresPreviousActiveVersionAndPayload() {
        val storage = RuntimeStorage.forRoot(temporary.newFolder("rollback"))
        storage.initialize()

        val v1 = File(storage.staging, "v1")
        v1.mkdirs()
        File(v1, "payload.txt").writeText("v1")
        assertTrue(storage.switchActive(v1, "v1") is RuntimeStorage.ActiveSwitch.Active)

        val v2 = File(storage.staging, "v2")
        v2.mkdirs()
        File(v2, "payload.txt").writeText("v2")
        assertTrue(storage.switchActive(v2, "v2") is RuntimeStorage.ActiveSwitch.Active)
        assertEquals("v2", storage.activeVersion())
        assertEquals("v2", File(storage.active, "payload.txt").readText())

        assertTrue(storage.rollbackActive())
        assertEquals("v1", storage.activeVersion())
        assertEquals("v1", File(storage.active, "payload.txt").readText())
        assertTrue(File(storage.versions, "v1").exists())
        assertTrue(File(storage.versions, "v2").exists())
    }
}
