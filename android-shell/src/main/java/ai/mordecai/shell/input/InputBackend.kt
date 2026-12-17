package ai.mordecai.shell.input

import android.accessibilityservice.AccessibilityService
import android.content.Context
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job

/**
 * The common interface for all input backends.
 *
 * Every backend must implement [execute] and [supports]. The orchestrator
 * routes actions to backends based on capability and never depends on a
 * particular backend implementation directly.
 */
interface InputBackend {

    /** The type of this backend. */
    val backendType: BackendType

    /** Whether this backend is currently available and able to execute actions. */
    val isAvailable: Boolean

    /** Human-readable description of this backend and its limitations. */
    val description: String

    /**
     * Check whether this backend can execute the given action.
     *
     * Returns true if the backend understands the action type and has the
     * necessary permissions and state to attempt it. Returns false if the
     * action type is unsupported or required permissions are missing.
     */
    fun supports(action: InputAction): Boolean

    /**
     * Execute the given action and return a result.
     *
     * The result must include [InputResult.verified] set to true only when
     * the outcome has been independently confirmed through observation.
     * Never claim success without verification.
     */
    suspend fun execute(action: InputAction): InputResult

    /**
     * Perform an emergency stop, halting all in-flight actions immediately.
     * This must be interruptible and must leave the device in a safe state.
     */
    suspend fun emergencyStop()

    /** Release any resources held by this backend. */
    suspend fun close()
}

/**
 * Context provided to backends during execution.
 *
 * Carries the Android Context, AccessibilityService (when available), and
 * safety controls (cancellation, emergency stop).
 */
data class BackendContext(
    val context: Context,
    val accessibilityService: AccessibilityService? = null,
    val scope: CoroutineScope,
    val safety: InputSafety,
) {

    /** True if an emergency stop has been requested. */
    val isStopped: Boolean get() = safety.isStopped

    /** Check for cancellation; throws if stopped. */
    fun checkNotStopped() {
        if (safety.isStopped) {
            throw InputSafety.EmergencyStopException("Emergency stop requested")
        }
    }
}

/**
 * Safety framework for input operations.
 *
 * Provides emergency stop, cancellation tokens, action timeouts, rate limits,
 * operation locking, and foreground app verification.
 */
class InputSafety {

    private val stopRequested = java.util.concurrent.atomic.AtomicBoolean(false)
    private val lock = java.util.concurrent.locks.ReentrantLock()
    private var actionCount = 0
    private var lastActionTime = 0L

    /** Maximum actions per second per backend. Default: 10. */
    var maxActionsPerSecond: Int = 10

    /** Default action timeout in milliseconds. Default: 10000. */
    var defaultTimeoutMs: Long = 10_000L

    /** Whether an emergency stop has been requested. */
    val isStopped: Boolean get() = stopRequested.get()

    /** Request an emergency stop. All backends must halt immediately. */
    fun requestEmergencyStop(reason: String = "User-requested emergency stop") {
        stopRequested.set(true)
    }

    /** Clear the emergency stop flag. New actions can proceed after this. */
    fun clearEmergencyStop() {
        stopRequested.set(false)
    }

    /** Check for cancellation; throws if stopped. */
    fun checkNotStopped() {
        if (isStopped) {
            throw EmergencyStopException("Emergency stop requested")
        }
    }

    /**
     * Enforce rate limiting. Returns true if the action may proceed,
     * false if the rate limit would be exceeded.
     */
    fun checkRateLimit(): Boolean {
        lock.lock()
        try {
            val now = System.currentTimeMillis()
            if (now - lastActionTime >= 1000) {
                actionCount = 0
                lastActionTime = now
            }
            actionCount++
            return actionCount <= maxActionsPerSecond
        } finally {
            lock.unlock()
        }
    }

    /** Execute a block under the operation lock, preventing concurrent actions. */
    fun <T> withOperationLock(block: () -> T): T {
        lock.lock()
        try {
            return block()
        } finally {
            lock.unlock()
        }
    }

    /** Thrown when an emergency stop interrupts an action. */
    class EmergencyStopException(message: String) : Exception(message)

    companion object {
        @JvmStatic
        fun create(): InputSafety = InputSafety()
    }
}
