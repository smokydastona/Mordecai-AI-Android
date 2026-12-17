package ai.mordecai.shell.input

/**
 * The result of executing an [InputAction] through a specific [InputBackend].
 *
 * Every input operation must return an [InputResult]. The orchestrator uses
 * the [verified] flag to determine whether the action's outcome was confirmed
 * through observation (screenshot, hierarchy change, event) rather than simply
 * assuming success because the backend returned without error.
 */
data class InputResult(
    /** The action that was executed. */
    val action: InputAction,

    /** Unique identifier matching [InputAction.actionId]. */
    val actionId: String,

    /** The backend that executed this action. */
    val backend: BackendType,

    /** Whether execution succeeded at the transport level. */
    val success: Boolean,

    /** Human-readable status message. */
    val status: String,

    /** Execution timestamp in milliseconds since epoch. */
    val timestampMs: Long = System.currentTimeMillis(),

    /** Information about the target of the action (element, coordinates, etc.). */
    val target: TargetInfo? = null,

    /** Failure reason if [success] is false. */
    val failureReason: String? = null,

    /**
     * Whether the outcome was independently verified.
     *
     * An action may succeed at the transport level (e.g. a gesture was
     * dispatched) but still fail to produce the intended UI change. This flag
     * must only be true when the orchestrator has observed evidence that the
     * intended effect occurred.
     */
    val verified: Boolean = false,

    /** Verification evidence (screenshot path, hierarchy snapshot, event data). */
    val verificationEvidence: Map<String, String>? = null,
) {

    /** True if the action succeeded AND was verified. */
    val isConfirmed: Boolean get() = success && verified

    companion object {
        fun success(
            action: InputAction,
            backend: BackendType,
            target: TargetInfo? = null,
            verified: Boolean = false,
            evidence: Map<String, String>? = null,
        ): InputResult = InputResult(
            action = action,
            actionId = action.actionId,
            backend = backend,
            success = true,
            status = "completed",
            target = target,
            verified = verified,
            verificationEvidence = evidence,
        )

        fun failure(
            action: InputAction,
            backend: BackendType,
            reason: String,
            target: TargetInfo? = null,
        ): InputResult = InputResult(
            action = action,
            actionId = action.actionId,
            backend = backend,
            success = false,
            status = "failed",
            target = target,
            failureReason = reason,
            verified = false,
        )
    }
}

/** The type of backend that executed (or would execute) an action. */
enum class BackendType {
    ACCESSIBILITY,
    COORDINATE,
    SEMANTIC,
    KEYBOARD,
    UNSUPPORTED,
}

/** Information about the target of an input action. */
data class TargetInfo(
    /** The type of target. */
    val type: TargetType,

    /** Identifier (resource ID, content description, text, etc.). */
    val identifier: String? = null,

    /** Screen coordinates if applicable. */
    val point: android.graphics.PointF? = null,

    /** Element bounds if applicable. */
    val bounds: android.graphics.Rect? = null,

    /** Human-readable label. */
    val label: String? = null,
)

enum class TargetType {
    COORDINATE,
    ELEMENT,
    GLOBAL,
    TEXT_FIELD,
}
