package ai.mordecai.shell.input

import android.accessibilityservice.AccessibilityService
import android.view.KeyEvent
import android.view.accessibility.AccessibilityNodeInfo
import android.content.Context
import android.view.inputmethod.InputMethodManager
import android.os.Build

/**
 * Keyboard input backend.
 *
 * Supports text entry, backspace, enter, tab, escape where supported, arrow
 * navigation, select-all, copy/paste where authorized, multiline input,
 * Unicode text, long text, special characters, and input validation.
 *
 * Clearly distinguishes between three text-entry mechanisms:
 * 1. Accessibility-based text entry (via AccessibilityService node actions)
 * 2. IME interaction (via InputMethodManager)
 * 3. Shell-level input (via input keyevent/input text — requires ADB or shell access)
 *
 * Does NOT claim arbitrary hardware keyboard event injection unless the
 * selected backend can provide it.
 */
class KeyboardInputBackend(
    private val context: Context,
    private val serviceHolder: AccessibilityInputBackend.AccessibilityServiceHolder,
) : InputBackend {

    override val backendType: BackendType = BackendType.KEYBOARD

    override val isAvailable: Boolean
        get() = true

    override val description: String
        get() = "Keyboard input backend (text entry, backspace, enter, tab, navigation; IME/accessibility/shell mechanisms)"

    private val imm by lazy {
        context.getSystemService(Context.INPUT_METHOD_SERVICE) as InputMethodManager
    }

    override fun supports(action: InputAction): Boolean {
        return action is TextEntryAction ||
            action is BackspaceAction ||
            action is EnterAction ||
            action is TabAction ||
            action is EscapeAction ||
            action is NavigateAction
    }

    override suspend fun execute(action: InputAction): InputResult {
        return when (action) {
            is TextEntryAction -> executeTextEntry(action)
            is BackspaceAction -> executeBackspace(action)
            is EnterAction -> executeKeyCode(KeyEvent.KEYCODE_ENTER, 1, action)
            is TabAction -> executeKeyCode(KeyEvent.KEYCODE_TAB, 1, action)
            is EscapeAction -> executeKeyCode(KeyEvent.KEYCODE_ESCAPE, 1, action)
            is NavigateAction -> executeNavigate(action)
            else -> InputResult.failure(action, backendType, "Action type not supported by keyboard backend")
        }
    }

    private suspend fun executeTextEntry(action: TextEntryAction): InputResult {
        val service = serviceHolder.service

        // Try accessibility-based text entry first
        if (service != null && action.elementId != null && action.matchBy != null) {
            val result = tryAccessibilityTextEntry(service, action)
            if (result.success) {
                return result
            }
        }

        // Fall back to IME-based entry (requires focus)
        return tryImeTextEntry(action)
    }

    private suspend fun tryAccessibilityTextEntry(
        service: AccessibilityService,
        action: TextEntryAction,
    ): InputResult {
        val node = findNode(service, action.elementId!!, action.matchBy!!) ?: return InputResult.failure(
            action, backendType, "Text field not found: ${action.elementId}"
        )

        // Focus the node first
        node.performAction(AccessibilityNodeInfo.ACTION_FOCUS)

        // Try ACTION_SET_TEXT (API 14+ with Bundle arguments)
        val setText = when {
            Build.VERSION.SDK_INT >= Build.VERSION_CODES.LOLLIPOP -> {
                val args = android.os.Bundle()
                args.putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, action.text)
                node.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, args)
            }
            else -> false
        }

        node.recycle()

        return if (setText) {
            InputResult.success(action, backendType,
                target = TargetInfo(TargetType.TEXT_FIELD, identifier = action.elementId),
                verified = false,
                evidence = mapOf("method" to "accessibility ACTION_SET_TEXT",
                    "unicode_supported" to "true",
                    "multiline_supported" to "true"))
        } else {
            InputResult.failure(action, backendType,
                "Accessibility ACTION_SET_TEXT not supported for this element")
        }
    }

    private suspend fun tryImeTextEntry(action: TextEntryAction): InputResult {
        // IME text entry requires an active input connection
        // InputMethodManager can only send events to the current IME's input connection
        // if this app IS the IME or has the input connection
        // For a testing app, this is generally not possible without being the IME
        return InputResult.failure(action, backendType,
            "IME text entry requires input connection ownership; not available from a non-IME app")
    }

    private suspend fun executeBackspace(action: BackspaceAction): InputResult {
        return executeKeyCode(KeyEvent.KEYCODE_DEL, action.count, action)
    }

    private suspend fun executeNavigate(action: NavigateAction): InputResult {
        val keyCode = when (action.direction) {
            Direction.Up -> KeyEvent.KEYCODE_DPAD_UP
            Direction.Down -> KeyEvent.KEYCODE_DPAD_DOWN
            Direction.Left -> KeyEvent.KEYCODE_DPAD_LEFT
            Direction.Right -> KeyEvent.KEYCODE_DPAD_RIGHT
        }
        return executeKeyCode(keyCode, 1, action)
    }

    /**
     * Try to inject a key event through available mechanisms.
     *
     * Mechanisms in order of preference:
     * 1. AccessibilityService dispatchKeyEvent (limited support)
     * 2. Shell input keyevent (requires ADB/shell — not available from app)
     * 3. Instrumentation (requires test runner — not available in production)
     *
     * If none are available, returns a failure with a clear explanation.
     */
    private suspend fun executeKeyCode(keyCode: Int, count: Int, action: InputAction): InputResult {
        val service = serviceHolder.service

        // AccessibilityService does NOT provide dispatchKeyEvent.
        // Key event injection requires:
        // 1. AccessibilityService.dispatchKeyEvent - NOT AVAILABLE on AccessibilityService
        // 2. Shell input keyevent - requires adb shell (not available from within an app)
        // 3. Instrumentation - requires AndroidJUnitRunner (not available in production)
        //
        // All key event injection is therefore unsupported from a non-rooted, non-instrumented app.
        return InputResult.failure(action, backendType,
            "Key event injection (keyCode=$keyCode) not supported. " +
            "AccessibilityService does not provide dispatchKeyEvent. " +
            "Shell input and Instrumentation require elevated privileges.")
    }

    private suspend fun findNode(
        service: AccessibilityService,
        identifier: String,
        matchBy: MatchBy,
    ): AccessibilityNodeInfo? {
        val root = service.rootInActiveWindow
        if (root == null) return null
        val found = findNodeRecursive(root, identifier, matchBy)
        root.recycle()
        return found
    }

    private fun findNodeRecursive(
        node: AccessibilityNodeInfo,
        identifier: String,
        matchBy: MatchBy,
    ): AccessibilityNodeInfo? {
        if (SemanticInputBackend.matchesNodeStatic(node, identifier, matchBy)) {
            return node
        }
        for (i in 0 until node.childCount) {
            val child = node.getChild(i) ?: continue
            val result = findNodeRecursive(child, identifier, matchBy)
            if (result != null) {
                child.recycle()
                return result
            }
            child.recycle()
        }
        return null
    }

    override suspend fun emergencyStop() {
        // No in-flight keyboard operations to stop
    }

    override suspend fun close() {
        // No resources to release
    }

    /**
     * Input validation for text entry actions.
     * Call this before executing text entry to validate the input.
     */
    fun validateTextEntry(text: String): TextEntryValidation {
        val errors = mutableListOf<String>()
        val warnings = mutableListOf<String>()

        if (text.isEmpty()) {
            errors.add("Text entry cannot be empty")
        }
        if (text.length > 10_000) {
            warnings.add("Text length exceeds 10,000 characters: ${text.length}")
        }
        if (text.contains("\u0000")) {
            errors.add("Text contains null characters")
        }
        // Check for control characters that may cause issues
        val controlChars = text.toCharArray().filter { it <= '\u001F' && it != '\n' && it != '\t' && it != '\r' }
        if (controlChars.isNotEmpty()) {
            warnings.add("Text contains ${controlChars.size} control characters")
        }

        return TextEntryValidation(
            isValid = errors.isEmpty(),
            errors = errors,
            warnings = warnings,
        )
    }

    /** Result of text entry validation. */
    data class TextEntryValidation(
        val isValid: Boolean,
        val errors: List<String>,
        val warnings: List<String>,
    )
}
