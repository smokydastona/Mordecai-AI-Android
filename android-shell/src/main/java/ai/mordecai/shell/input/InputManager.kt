package ai.mordecai.shell.input

import android.accessibilityservice.AccessibilityService
import android.content.Context
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeoutOrNull

/**
 * Central input manager.
 *
 * Coordinates between multiple [InputBackend] implementations, selects the
 * appropriate backend for each action, enforces safety policies, and returns
 * [InputResult] with verification status.
 *
 * The orchestrator depends on [InputManager], not on any specific backend.
 */
class InputManager(
    private val context: Context,
    private val safety: InputSafety = InputSafety.create(),
) {

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Default)
    private val backends = mutableListOf<InputBackend>()
    private var accessibilityService: AccessibilityService? = null

    /** Register the AccessibilityService instance for backends that need it. */
    fun setAccessibilityService(service: AccessibilityService) {
        accessibilityService = service
        rebuildBackends()
    }

    /** Clear the AccessibilityService reference (e.g. on service disconnect). */
    fun clearAccessibilityService() {
        accessibilityService = null
        rebuildBackends()
    }

    private fun rebuildBackends() {
        backends.clear()
        val holder = object : AccessibilityInputBackend.AccessibilityServiceHolder {
            override val service: AccessibilityService? get() = accessibilityService
            override fun isServiceConnected(): Boolean = accessibilityService != null
        }

        // Register backends in priority order
        backends.add(AccessibilityInputBackend(context, holder))
        backends.add(CoordinateInputBackend(context, holder))
        backends.add(SemanticInputBackend(holder))
        backends.add(KeyboardInputBackend(context, holder))
    }

    /** All registered backends. */
    val allBackends: List<InputBackend> get() = backends.toList()

    /** Backends that are currently available. */
    val availableBackends: List<InputBackend> get() = backends.filter { it.isAvailable }

    /** Get a backend by type. */
    fun backendFor(type: BackendType): InputBackend? = backends.firstOrNull { it.backendType == type }

    /**
     * Execute an action using the best available backend.
     *
     * Selection logic:
     * 1. If the action has a preferred backend (via type matching), use it.
     * 2. Otherwise, try backends in priority order: ACCESSIBILITY → COORDINATE → SEMANTIC → KEYBOARD
     * 3. If no backend supports the action, return a failure result.
     *
     * Returns the [InputResult] from the first backend that successfully executes
     * and verifies the action, or from the last backend attempted.
     */
    suspend fun execute(action: InputAction): InputResult {
        safety.checkNotStopped()

        if (!safety.checkRateLimit()) {
            return InputResult.failure(action, BackendType.UNSUPPORTED,
                "Input rate limit exceeded")
        }

        // Find backends that support this action
        val supportingBackends = availableBackends.filter { it.supports(action) }

        if (supportingBackends.isEmpty()) {
            return InputResult.failure(action, BackendType.UNSUPPORTED,
                "No available backend supports action: ${action.description}")
        }

        // Try each supporting backend in order
        var lastResult: InputResult? = null
        for (backend in supportingBackends) {
            safety.checkNotStopped()

            val result = withTimeoutOrNull(action.timeoutMs) {
                backend.execute(action)
            } ?: InputResult.failure(action, backend.backendType, "Action timed out after ${action.timeoutMs}ms")

            lastResult = result

            // If the action succeeded and was verified, we're done
            if (result.isConfirmed) {
                return result
            }

            // If the action succeeded but wasn't verified, we could try another backend
            // For now, return the first successful result (even if unverified)
            if (result.success) {
                return result
            }
        }

        return lastResult ?: InputResult.failure(action, BackendType.UNSUPPORTED,
            "No backend produced a result")
    }

    /**
     * Execute an action with a preferred backend type.
     * Falls back to other backends if the preferred one is unavailable or fails.
     */
    suspend fun executeWithPreference(
        action: InputAction,
        preferred: BackendType,
    ): InputResult {
        safety.checkNotStopped()

        val preferredBackend = backends.firstOrNull { it.backendType == preferred && it.isAvailable && it.supports(action) }
        if (preferredBackend != null) {
            val result = withTimeoutOrNull(action.timeoutMs) {
                preferredBackend.execute(action)
            } ?: InputResult.failure(action, preferred, "Action timed out")
            if (result.success) return result
        }

        // Fall back to any available backend
        return execute(action)
    }

    /** Request an emergency stop across all backends. */
    suspend fun emergencyStop() {
        safety.requestEmergencyStop()
        val jobs = backends.map { backend ->
            scope.async { backend.emergencyStop() }
        }
        try {
            awaitAll(*jobs.toTypedArray())
        } catch (e: Exception) {
            // Partial failures during emergency stop are acceptable
        }
    }

    /** Clear the emergency stop flag. */
    fun clearEmergencyStop() {
        safety.clearEmergencyStop()
    }

    /** Check if emergency stop is active. */
    val isStopped: Boolean get() = safety.isStopped

    /** Get safety configuration. */
    val safetyConfig: InputSafety get() = safety

    /** Release all backend resources. */
    suspend fun close() {
        val jobs = backends.map { backend ->
            scope.async { backend.close() }
        }
        try {
            awaitAll(*jobs.toTypedArray())
        } catch (e: Exception) {
            // Ignore close errors
        }
        backends.clear()
        scope.coroutineContext[Job]?.cancel()
    }

    companion object {
        @Volatile
        private var instance: InputManager? = null

        fun get(context: Context): InputManager {
            return instance ?: synchronized(this) {
                instance ?: InputManager(context.applicationContext).also { instance = it }
            }
        }
    }
}
