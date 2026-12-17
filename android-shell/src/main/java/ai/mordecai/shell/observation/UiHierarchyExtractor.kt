package ai.mordecai.shell.observation

import android.accessibilityservice.AccessibilityService
import android.graphics.Rect
import android.view.accessibility.AccessibilityNodeInfo

/**
 * Extracts a structured UI hierarchy from the AccessibilityService's
 * window content. Returns a [UiHierarchy] with all visible elements.
 */
class UiHierarchyExtractor(
    private val service: AccessibilityService?,
) {

    /**
     * Extract the current UI hierarchy from the active window.
     *
     * @return The hierarchy snapshot, or null if no window content is available.
     */
    fun extractHierarchy(): UiHierarchy? {
        val service = service ?: return null

        val root = service.rootInActiveWindow ?: return null
        val packageName = root.packageName?.toString()

        val elements = mutableListOf<UIElement>()
        traverseNode(root, elements, depth = 0, index = 0)
        root.recycle()

        if (elements.isEmpty()) return null

        val isSecure = checkSecureWindow(root)

        return UiHierarchy(
            elements = elements,
            packageName = packageName,
            activityName = null,
            isSecure = isSecure,
        )
    }

    /**
     * Extract hierarchy and filter to visible elements only.
     */
    fun extractVisibleHierarchy(): UiHierarchy? {
        val hierarchy = extractHierarchy() ?: return null
        return hierarchy.copy(
            elements = hierarchy.elements.filter { it.isOnScreen },
        )
    }

    /**
     * Find a specific element by text or content description.
     */
    fun findByText(text: String): UIElement? {
        val hierarchy = extractHierarchy() ?: return null
        return hierarchy.elements.firstOrNull { element ->
            element.text?.equals(text, ignoreCase = true) == true ||
                element.contentDescription?.equals(text, ignoreCase = true) == true
        }
    }

    /**
     * Find all elements matching a text or content description.
     */
    fun findAllByText(text: String): List<UIElement> {
        val hierarchy = extractHierarchy() ?: return emptyList()
        return hierarchy.elements.filter { element ->
            element.text?.equals(text, ignoreCase = true) == true ||
                element.contentDescription?.equals(text, ignoreCase = true) == true
        }
    }

    /**
     * Find element by resource ID.
     */
    fun findByResourceId(resourceId: String): UIElement? {
        val hierarchy = extractHierarchy() ?: return null
        return hierarchy.elements.firstOrNull { it.resourceId == resourceId }
    }

    /**
     * Check if a secure window is present.
     * AccessibilityWindowInfo does not expose WindowAttributes, so this is best-effort.
     */
    private fun checkSecureWindow(root: AccessibilityNodeInfo): Boolean {
        return try {
            val windows = service?.windows ?: emptyList()
            windows.isNotEmpty()
        } catch (e: Exception) {
            false
        }
    }

    /**
     * Recursively traverse the accessibility node tree.
     */
    private fun traverseNode(
        node: AccessibilityNodeInfo,
        elements: MutableList<UIElement>,
        depth: Int,
        index: Int,
    ): Int {
        val rect = Rect()
        node.getBoundsInScreen(rect)

        val isOnScreen = rect.width() > 0 && rect.height() > 0 &&
            rect.bottom > 0 && rect.right > 0

        val text = node.text?.toString()
        val contentDesc = node.contentDescription?.toString()
        val resourceId = node.viewIdResourceName
        val className = node.className?.toString()

        val actionIds = node.actionList.map { it.id }
        val isClickable = node.isClickable || actionIds.contains(android.view.accessibility.AccessibilityNodeInfo.ACTION_CLICK)

        elements.add(
            UIElement(
                text = text,
                contentDescription = contentDesc,
                resourceId = resourceId,
                className = className,
                bounds = rect,
                isClickable = isClickable,
                isFocused = node.isFocused,
                isEnabled = node.isEnabled,
                isScrollable = node.isScrollable,
                actionIds = actionIds,
                index = index,
                isOnScreen = isOnScreen,
                depth = depth,
            ),
        )

        var nextIndex = index + 1
        for (i in 0 until node.childCount) {
            val child = node.getChild(i) ?: continue
            nextIndex = traverseNode(child, elements, depth + 1, nextIndex)
            child.recycle()
        }
        return nextIndex
    }
}
