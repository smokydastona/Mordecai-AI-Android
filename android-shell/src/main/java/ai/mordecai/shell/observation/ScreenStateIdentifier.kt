package ai.mordecai.shell.observation

import android.accessibilityservice.AccessibilityService
import android.app.ActivityManager
import android.content.Context
import android.os.Build
import android.view.accessibility.AccessibilityNodeInfo

/**
 * Identifies the current screen state: foreground app, activity, loading
 * states, dialogs, error screens, permission prompts, and keyboard visibility.
 *
 * Combines visual and accessibility evidence rather than trusting a single
 * detection method.
 */
class ScreenStateIdentifier(
    private val context: Context,
    private val service: AccessibilityService?,
) {

    /**
     * Identify the current screen state.
     *
     * @return ScreenStateResult with state, foreground app, and indicators.
     */
    fun identifyScreenState(): ScreenStateResult {
        val foregroundPackage = getForegroundPackage()
        val activityName = getActivityName()
        val keyboardVisible = isKeyboardVisible()
        val hasDialog = hasDialog()
        val hasError = hasError()
        val hasPermissionPrompt = hasPermissionPrompt()

        val state = classifyState(
            foregroundPackage = foregroundPackage,
            hasDialog = hasDialog,
            hasError = hasError,
            hasPermissionPrompt = hasPermissionPrompt,
            keyboardVisible = keyboardVisible,
        )

        val summary = buildString {
            append("State: $state")
            append(", App: ${foregroundPackage ?: "unknown"}")
            if (activityName != null) append(", Activity: $activityName")
            if (keyboardVisible) append(", Keyboard: visible")
            if (hasDialog) append(", Dialog: present")
            if (hasError) append(", Error: detected")
            if (hasPermissionPrompt) append(", Permission: prompt")
        }

        return ScreenStateResult(
            state = state,
            foregroundPackage = foregroundPackage,
            activityName = activityName,
            keyboardVisible = keyboardVisible,
            hasDialog = hasDialog,
            hasError = hasError,
            hasPermissionPrompt = hasPermissionPrompt,
            summary = summary,
        )
    }

    /**
     * Classify the screen state based on available evidence.
     */
    private fun classifyState(
        foregroundPackage: String?,
        hasDialog: Boolean,
        hasError: Boolean,
        hasPermissionPrompt: Boolean,
        keyboardVisible: Boolean,
    ): ScreenState {
        if (hasPermissionPrompt) return ScreenState.PERMISSION_PROMPT
        if (hasError) return ScreenState.ERROR
        if (hasDialog) return ScreenState.DIALOG
        if (keyboardVisible) return ScreenState.KEYBOARD_VISIBLE

        // Check for loading/error states via text content
        val root = service?.rootInActiveWindow
        if (root != null) {
            val texts = extractAllText(root)
            root.recycle()

            val loadingKeywords = listOf("loading", "loading...", "please wait", "loading data", "connecting")
            if (loadingKeywords.any { keyword ->
                texts.any { it.lowercase().contains(keyword) }
            }) {
                return ScreenState.LOADING
            }

            val errorKeywords = listOf("error", "failed", "exception", "could not", "unable to")
            if (errorKeywords.any { keyword ->
                texts.any { it.lowercase().contains(keyword) }
            }) {
                return ScreenState.ERROR
            }
        }

        return ScreenState.IDLE
    }

    /**
     * Get the foreground application package.
     */
    fun getForegroundPackage(): String? {
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
            val am = context.getSystemService(Context.ACTIVITY_SERVICE) as ActivityManager
            val tasks = am.getAppTasks()
            if (tasks.isNotEmpty()) {
                tasks[0].taskInfo.topActivity?.packageName
            } else null
        } else {
            val am = context.getSystemService(Context.ACTIVITY_SERVICE) as ActivityManager
            val processes = am.runningAppProcesses
            if (processes != null && processes.isNotEmpty()) {
                processes[0].processName
            } else null
        }
    }

    /**
     * Get the current activity name.
     */
    private fun getActivityName(): String? {
        val root = service?.rootInActiveWindow
        val packageName = root?.packageName?.toString()
        root?.recycle()
        return packageName
    }

    /**
     * Check if a keyboard is currently visible.
     *
     * Uses the accessibility service's window content to detect an IME window.
     */
    private fun isKeyboardVisible(): Boolean {
        val root = service?.rootInActiveWindow ?: return false
        val hasIme = try {
            if (root.childCount > 0) {
                val child = root.getChild(0)
                val isIme = child?.className?.toString()?.contains("InputMethod") == true
                child?.recycle()
                isIme
            } else false
        } catch (e: Exception) {
            false
        }
        root.recycle()
        return hasIme
    }

    /**
     * Check if a dialog is present.
     *
     * A dialog typically has a distinct window with focusable elements.
     */
    private fun hasDialog(): Boolean {
        val root = service?.rootInActiveWindow ?: return false
        val hasDialog = try {
            val dialogNodes = mutableListOf<AccessibilityNodeInfo>()
            findDialogNodes(root, dialogNodes)
            root.recycle()
            dialogNodes.isNotEmpty()
        } catch (e: Exception) {
            root.recycle()
            false
        }
        return hasDialog
    }

    private fun findDialogNodes(
        node: AccessibilityNodeInfo,
        dialogNodes: MutableList<AccessibilityNodeInfo>,
    ) {
        // Dialog nodes often have class "android.widget.Dialog" or are root-level
        if (node.className?.toString()?.contains("Dialog") == true) {
            dialogNodes.add(node)
        }
        for (i in 0 until node.childCount) {
            val child = node.getChild(i) ?: continue
            findDialogNodes(child, dialogNodes)
            child.recycle()
        }
    }

    /**
     * Check if an error message is present.
     */
    private fun hasError(): Boolean {
        val root = service?.rootInActiveWindow ?: return false
        val texts = extractAllText(root)
        root.recycle()
        val errorKeywords = listOf("error", "failed", "exception", "could not", "unable to", "error code")
        return texts.any { text ->
            errorKeywords.any { keyword -> text.lowercase().contains(keyword) }
        }
    }

    /**
     * Check if a permission prompt is present.
     */
    private fun hasPermissionPrompt(): Boolean {
        val root = service?.rootInActiveWindow ?: return false
        val texts = extractAllText(root)
        root.recycle()
        val permissionKeywords = listOf("allow", "permission", "grant", "deny", "ok")
        return texts.any { text ->
            permissionKeywords.any { keyword -> text.lowercase().contains(keyword) }
        }
    }

    /**
     * Extract all text from the accessibility hierarchy.
     */
    private fun extractAllText(root: AccessibilityNodeInfo): List<String> {
        val texts = mutableListOf<String>()
        collectTextRecursive(root, texts)
        root.recycle()
        return texts
    }

    private fun collectTextRecursive(node: AccessibilityNodeInfo, texts: MutableList<String>) {
        val text = node.text?.toString()
        if (text != null && text.isNotEmpty()) {
            texts.add(text)
        }
        for (i in 0 until node.childCount) {
            val child = node.getChild(i) ?: continue
            collectTextRecursive(child, texts)
            child.recycle()
        }
    }

    /**
     * Get the current foreground app as a string for logging.
     */
    fun getForegroundAppString(): String {
        return getForegroundPackage() ?: "unknown"
    }

    companion object {
        /**
         * Create a ScreenStateIdentifier from an AccessibilityService.
         */
        fun create(context: Context, service: AccessibilityService?): ScreenStateIdentifier {
            return ScreenStateIdentifier(context, service)
        }
    }
}
