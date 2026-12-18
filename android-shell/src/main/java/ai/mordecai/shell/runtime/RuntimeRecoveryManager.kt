package ai.mordecai.shell.runtime

import android.content.Context
import java.util.concurrent.CopyOnWriteArrayList

class RuntimeRecoveryManager(
    private val storage: RuntimeStorage,
    private val supervisor: RuntimeSupervisor,
    private val healthMonitor: RuntimeHealthMonitor?,
) {
    data class RecoveryResult(
        val success: Boolean,
        val action: String,
        val detail: String,
        val rolledBackTo: String?,
    )

    interface Listener {
        fun onRecoveryStarted(reason: String)
        fun onRecoveryCompleted(result: RecoveryResult)
    }

    private val listeners = CopyOnWriteArrayList<Listener>()

    fun addListener(listener: Listener) {
        listeners.add(listener)
    }

    fun recoverFromFailure(reason: String, startBackend: () -> Boolean): RecoveryResult {
        for (listener in listeners) {
            try { listener.onRecoveryStarted(reason) } catch (_: Exception) {}
        }
        storage.recordDiagnostics("recovery initiated: $reason")

        val healthBefore = supervisor.checkHealth()
        if (healthBefore.reachable) {
            val result = RecoveryResult(true, "already-healthy", "backend already reachable", storage.activeVersion())
            for (listener in listeners) {
                try { listener.onRecoveryCompleted(result) } catch (_: Exception) {}
            }
            return result
        }

        val recoveryOk = supervisor.recover(startAction = startBackend, stopAction = {})

        val healthAfter = supervisor.checkHealth()
        val rolledBack = if (!recoveryOk || !healthAfter.reachable) {
            storage.recordDiagnostics("direct recovery failed; attempting rollback")
            storage.rollbackActive()
        } else {
            false
        }

        val finalHealth = if (rolledBack) supervisor.checkHealth() else healthAfter
        val success = finalHealth.reachable

        val result = RecoveryResult(
            success = success,
            action = if (rolledBack) "rollback-and-restart" else "restart",
            detail = if (success) "backend recovered successfully" else "recovery failed; backend unreachable",
            rolledBackTo = if (rolledBack) storage.activeVersion() else null,
        )

        storage.recordDiagnostics("recovery completed: success=${result.success} action=${result.action} rolledBack=${result.rolledBackTo ?: "none"}")

        for (listener in listeners) {
            try { listener.onRecoveryCompleted(result) } catch (_: Exception) {}
        }
        return result
    }

    fun rollbackToPrevious(): Boolean {
        storage.recordDiagnostics("manual rollback requested")
        val ok = storage.rollbackActive()
        storage.recordDiagnostics("manual rollback: ${if (ok) "succeeded" else "failed"} -> ${storage.activeVersion() ?: "none"}")
        return ok
    }

    fun lastDiagnostics(): String {
        return storage.diagnostics.listFiles()
            ?.filter { it.isFile }
            ?.maxByOrNull { it.lastModified() }
            ?.readText()
            ?: "no diagnostics available"
    }

    companion object {
        fun create(context: Context, storage: RuntimeStorage, supervisor: RuntimeSupervisor, healthMonitor: RuntimeHealthMonitor?): RuntimeRecoveryManager =
            RuntimeRecoveryManager(storage, supervisor, healthMonitor)
    }
}
