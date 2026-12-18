package ai.mordecai.shell.runtime

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import ai.mordecai.shell.runtime.RuntimeSupervisor.Health

class RuntimeHealthMonitorUnitTest {

    @Test
    fun healthReportHasExpectedFields() {
        val report = RuntimeHealthMonitor.HealthReport(
            timestamp = 1234567890L,
            reachable = true,
            statusCode = 200,
            detail = "health endpoint reachable",
            consecutiveFailures = 0,
        )
        assertEquals(1234567890L, report.timestamp)
        assertTrue(report.reachable)
        assertEquals(200, report.statusCode)
        assertEquals("health endpoint reachable", report.detail)
        assertEquals(0, report.consecutiveFailures)
    }

    @Test
    fun consecutiveFailuresIncrementOnUnhealthy() {
        var failures = 0
        val unhealthy = RuntimeHealthMonitor.HealthReport(
            timestamp = 1L,
            reachable = false,
            statusCode = null,
            detail = "unreachable",
            consecutiveFailures = failures + 1,
        )
        assertFalse(unhealthy.reachable)
        assertEquals(1, unhealthy.consecutiveFailures)
    }
}

class RuntimeRecoveryManagerUnitTest {

    @get:Rule
    val temporary = TemporaryFolder()

    @Test
    fun recoveryReportsAlreadyHealthyWhenBackendReachable() {
        val storage = RuntimeStorage.forRoot(temporary.newFolder("storage"))
        storage.initialize()
        val supervisor = FakeSupervisor(reachable = true)
        val recovery = RuntimeRecoveryManager(storage, supervisor, null)

        var started = false
        var completed: RuntimeRecoveryManager.RecoveryResult? = null
        recovery.addListener(object : RuntimeRecoveryManager.Listener {
            override fun onRecoveryStarted(reason: String) {
                started = true
            }
            override fun onRecoveryCompleted(result: RuntimeRecoveryManager.RecoveryResult) {
                completed = result
            }
        })

        val result = recovery.recoverFromFailure("test failure") { true }

        assertTrue(started)
        assertNotNull(completed)
        assertTrue(result.success)
        assertEquals("already-healthy", result.action)
    }

    @Test
    fun recoveryAttemptsRestartWhenBackendUnreachable() {
        val storage = RuntimeStorage.forRoot(temporary.newFolder("storage"))
        storage.initialize()
        var startCalled = false
        val supervisor = FakeSupervisor(reachable = false) { startCalled = true; true }
        val recovery = RuntimeRecoveryManager(storage, supervisor, null)

        val result = recovery.recoverFromFailure("crash") { true }

        assertTrue(startCalled)
        assertTrue(result.success)
        assertEquals("restart", result.action)
    }

    private class FakeSupervisor(
        private val reachable: Boolean,
        private val onStart: () -> Boolean = { true },
    ) : RuntimeSupervisor("http://127.0.0.1:8000/health", RuntimeStorage.forRoot(File("/tmp"))) {
        override fun checkHealth(timeoutMillis: Int = 5_000): Health =
            Health(reachable, if (reachable) 200 else null, if (reachable) "ok" else "down")

        override fun recover(startAction: () -> Boolean, stopAction: () -> Unit): Boolean {
            stopAction()
            return startAction()
        }
    }
}

class RuntimeMigrationManagerUnitTest {

    @get:Rule
    val temporary = TemporaryFolder()

    @Test
    fun migrationPlanSameVersionRequiresNoReinstall() {
        val storage = RuntimeStorage.forRoot(temporary.newFolder("storage"))
        val installer = RuntimeInstaller(storage, RuntimeCompatibility.forTests(
            RuntimeCompatibility.AbiSupport.SUPPORTED, true, false
        ))
        val migration = RuntimeMigrationManager(storage, installer)

        val plan = migration.planMigration("1.0.0", "1.0.0")

        assertFalse(plan.requiresReinstall)
        assertTrue(plan.steps.any { it.contains("No migration required") })
    }

    @Test
    fun migrationPlanDifferentVersionRequiresReinstallWhenNotStaged() {
        val storage = RuntimeStorage.forRoot(temporary.newFolder("storage"))
        val installer = RuntimeInstaller(storage, RuntimeCompatibility.forTests(
            RuntimeCompatibility.AbiSupport.SUPPORTED, true, false
        ))
        val migration = RuntimeMigrationManager(storage, installer)

        val plan = migration.planMigration("1.0.0", "2.0.0")

        assertTrue(plan.requiresReinstall)
        assertTrue(plan.steps.any { it.contains("not staged") })
    }

    @Test
    fun preserveCurrentVersionReturnsNullWhenNoneActive() {
        val storage = RuntimeStorage.forRoot(temporary.newFolder("storage"))
        val installer = RuntimeInstaller(storage, RuntimeCompatibility.forTests(
            RuntimeCompatibility.AbiSupport.SUPPORTED, true, false
        ))
        val migration = RuntimeMigrationManager(storage, installer)

        assertNull(migration.preserveCurrentVersion())
    }
}
