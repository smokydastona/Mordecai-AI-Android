package ai.mordecai.shell.input

import android.accessibilityservice.AccessibilityService
import android.view.accessibility.AccessibilityNodeInfo
import kotlinx.coroutines.withContext

/**
 * Semantic input backend.
 *
 * Finds UI elements through accessibility labels, content descriptions,
 * visible text, resource identifiers, UI hierarchy, element class, supported
 * actions, and screen location. Resolves ambiguity safely by reporting all
 * matches rather than clicking an arbitrary element when multiple matches
 * exist.
 *
 * This backend does not dispatch gestures directly; it locates elements and
 * returns target information. The caller (orchestrator) can then use the
 * returned coordinates with a coordinate-based backend to activate the
 * element, or request this backend to activate a found node.
 */
class SemanticInputBackend(
    private val serviceHolder: AccessibilityInputBackend.AccessibilityServiceHolder,
) : InputBackend {

    override val backendType: BackendType = BackendType.SEMANTIC

    override val isAvailable: Boolean
        get() = serviceHolder.service != null && serviceHolder.isServiceConnected()

    override val description: String
        get() = "Semantic input backend (element finding by text, description, resource ID, class, hierarchy)"

    override fun supports(action: InputAction): Boolean {
        if (!isAvailable) return false
        return action is ActivateNodeAction
    }

    override suspend fun execute(action: InputAction): InputResult {
        if (!(action is ActivateNodeAction)) {
            return InputResult.failure(action, backendType, "Semantic backend only supports ActivateNodeAction")
        }

        val service = serviceHolder.service ?: return InputResult.failure(
            action, backendType, "AccessibilityService not connected"
        )

        val matches = findAllMatches(service, action.elementId, action.matchBy)

        return when (matches.size) {
            0 -> InputResult.failure(action, backendType,
                "No element found matching: ${action.elementId} (${action.matchBy})")
            1 -> {
                val node = matches[0]
                val activated = activateNode(node)
                node.recycle()
                if (activated) {
                    InputResult.success(action, backendType,
                        target = TargetInfo(
                            type = TargetType.ELEMENT,
                            identifier = action.elementId,
                            label = nodeText(node),
                            point = nodeCenterPoint(node),
                            bounds = nodeBounds(node),
                        ),
                        verified = false)
                } else {
                    InputResult.failure(action, backendType, "Element found but activation failed")
                }
            }
            else -> {
                // Multiple matches: resolve ambiguity safely, do not click arbitrary element
                val matchDescriptions = matches.mapIndexed { index, node ->
                    val bounds = android.graphics.Rect()
                    node.getBoundsInScreen(bounds)
                    val desc = buildString {
                        append("Match $index: ")
                        append("text=").append(nodeText(node) ?: "null")
                        append(", desc=").append(node.contentDescription ?: "null")
                        append(", id=").append(node.viewIdResourceName ?: "null")
                        append(", class=").append(node.className ?: "null")
                        append(", bounds=").append(bounds.flattenToString())
                    }
                    node.recycle()
                    desc
                }
                InputResult.failure(action, backendType,
                    "Ambiguous: ${matches.size} elements match '${action.elementId}'. " +
                    "Specify more specific criteria. Matches: ${matchDescriptions.joinToString("; ")}")
            }
        }
    }

    /**
     * Find all accessibility nodes matching the given criteria.
     * Caller is responsible for recycling returned nodes.
     */
    private fun findAllMatches(
        service: AccessibilityService,
        identifier: String,
        matchBy: MatchBy,
    ): List<AccessibilityNodeInfo> {
        val root = service.rootInActiveWindow
        if (root == null) return emptyList()

        val results = mutableListOf<AccessibilityNodeInfo>()
        findMatchesRecursive(root, identifier, matchBy, results)
        root.recycle()
        return results
    }

    private fun findMatchesRecursive(
        node: AccessibilityNodeInfo,
        identifier: String,
        matchBy: MatchBy,
        results: MutableList<AccessibilityNodeInfo>,
    ) {
        if (matches(node, identifier, matchBy)) {
            results.add(node)
        }
        for (i in 0 until node.childCount) {
            val child = node.getChild(i) ?: continue
            findMatchesRecursive(child, identifier, matchBy, results)
            child.recycle()
        }
    }

    /**
     * Check whether a node matches the given criteria. Public for use by other backends.
     */
    fun matchesNode(node: AccessibilityNodeInfo, identifier: String, matchBy: MatchBy): Boolean {
        return matchesNodeStatic(node, identifier, matchBy)
    }

    private fun matches(node: AccessibilityNodeInfo, identifier: String, matchBy: MatchBy): Boolean {
        return matchesNodeStatic(node, identifier, matchBy)
    }

    companion object {
        /**
         * Check whether a node matches the given criteria. Static access for other backends.
         */
        fun matchesNodeStatic(node: AccessibilityNodeInfo, identifier: String, matchBy: MatchBy): Boolean {
            val text = node.text?.toString().orEmpty()
            val desc = node.contentDescription?.toString().orEmpty()
            val id = node.viewIdResourceName ?: ""
            val className = node.className ?: ""

            return when (matchBy) {
                MatchBy.Text -> {
                    text.equals(identifier, ignoreCase = true) ||
                        desc.equals(identifier, ignoreCase = true) ||
                        text.lowercase().contains(identifier.lowercase())
                }
                MatchBy.ContentDescription -> {
                    desc.equals(identifier, ignoreCase = true)
                }
                MatchBy.ResourceId -> {
                    id == identifier
                }
                MatchBy.ClassName -> {
                    className == identifier
                }
                MatchBy.Any -> {
                    text.lowercase().contains(identifier.lowercase()) ||
                        desc.lowercase().contains(identifier.lowercase()) ||
                        id.lowercase().contains(identifier.lowercase())
                }
            }
        }

        /**
         * Extract all visible text from the accessibility hierarchy.
         * Useful for debugging and screen-state identification.
         */
        fun extractVisibleText(service: AccessibilityService): List<String> {
            val root = service.rootInActiveWindow
            if (root == null) return emptyList()
            val texts = mutableListOf<String>()
            collectVisibleText(root, texts)
            root.recycle()
            return texts
        }

        private fun collectVisibleText(node: AccessibilityNodeInfo, texts: MutableList<String>) {
            val text = node.text?.toString()
            if (text != null && text.isNotEmpty()) {
                texts.add(text)
            }
            for (i in 0 until node.childCount) {
                val child = node.getChild(i) ?: continue
                collectVisibleText(child, texts)
                child.recycle()
            }
        }
    }

    /**
     * Activate an accessibility node by performing ACTION_CLICK.
     * Returns true if the action was dispatched successfully.
     */
    private fun activateNode(node: AccessibilityNodeInfo): Boolean {
        val actions = node.actionList
        val clickable = actions.any { it.id == AccessibilityNodeInfo.ACTION_CLICK }
        if (!clickable && !node.isClickable) {
            return false
        }
        return node.performAction(AccessibilityNodeInfo.ACTION_CLICK)
    }

    private fun nodeText(node: AccessibilityNodeInfo): String? {
        val text = node.text?.toString()
        if (text?.isNotEmpty() == true) return text
        val desc = node.contentDescription?.toString()
        return desc?.takeIf { it.isNotEmpty() }
    }

    private fun nodeCenterPoint(node: AccessibilityNodeInfo): android.graphics.PointF? {
        val bounds = android.graphics.Rect()
        node.getBoundsInScreen(bounds)
        if (bounds.isEmpty) return null
        return android.graphics.PointF(
            (bounds.left + bounds.right) / 2f,
            (bounds.top + bounds.bottom) / 2f
        )
    }

    private fun nodeBounds(node: AccessibilityNodeInfo): android.graphics.Rect? {
        val bounds = android.graphics.Rect()
        node.getBoundsInScreen(bounds)
        return if (bounds.isEmpty) null else bounds
    }

    override suspend fun emergencyStop() {
        // No in-flight operations to stop
    }

    override suspend fun close() {
        // No resources to release
    }
}
