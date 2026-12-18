package ai.mordecai.shell.runtime

import android.content.Context
import java.util.concurrent.Executors
import java.util.concurrent.ScheduledExecutorService
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean

class RuntimeHealthMonitor(
    private val context: Context,
    private val supervisor: RuntimeSupervisor,
    private val storage: RuntimeStorage,
    private val intervalSeconds: Int = 30,
    private val failureThreshold: Int = 3,
) {
    data class HealthReport(
        val timestamp: Long,
        val reachable: Boolean,
        val statusCode: Int?,
        val detail: String,
        val consecutiveFailures: Int,
    )

    interface Listener {
        fun onHealthChanged(report: HealthReport)
    }

    private val executor: ScheduledExecutorService = Executors.newSingleThreadScheduledExecutor { runnable ->
        Thread(runnable, "mordecai-runtime-health-monitor").apply { isDaemon = true }
    }

    private var scheduled: java.util.concurrent.ScheduledFuture<?>? = null
    private val listeners = java.util.concurrent.CopyOnWriteArrayList<Listener>()
    private val monitoring = AtomicBoolean(false)
    private var consecutiveFailures = 0
    private var lastReport: HealthReport? = null

    fun addListener(listener: Listener) {
        listeners.add(listener)
    }

    fun start() {
        if (!monitoring.compareAndSet(false, true)) return
        scheduled = executor.scheduleAtFixedRate({
            try {
                val health = supervisor.checkHealth()
                consecutiveFailures = if (health.reachable) 0 else consecutiveFailures + 1
                val report = HealthReport(
                    timestamp = System.currentTimeMillis(),
                    reachable = health.reachable,
                    statusCode = health.statusCode,
                    detail = health.detail,
                    consecutiveFailures = consecutiveFailures,
                )
                lastReport = report
                storage.recordDiagnostics("health: ${report.detail} (failures=${report.consecutiveFailures})")
                for (listener in listeners) {
                    try { listener.onHealthChanged(report) } catch (_: Exception) {}
                }
                if (consecutiveFailures >= failureThreshold) {
                    storage.recordDiagnostics("health threshold reached; requesting recovery")
                }
            } catch (_: Exception) {}
        }, 0, intervalSeconds.toLong(), TimeUnit.SECONDS)
    }

    fun stop() {
        monitoring.set(false)
        scheduled?.cancel(false)
        scheduled = null
    }

    fun currentHealth(): HealthReport? = lastReport

    fun isMonitoring(): Boolean = monitoring.get()

    fun shutdown() {
        stop()
        executor.shutdown()
        try {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow()
            }
        } catch (_: InterruptedException) {
            executor.shutdownNow()
            Thread.currentThread().interrupt()
        }
    }

    companion object {
        fun create(context: Context, supervisor: RuntimeSupervisor, storage: RuntimeStorage): RuntimeHealthMonitor =
            RuntimeHealthMonitor(context, supervisor, storage)
    }
}
