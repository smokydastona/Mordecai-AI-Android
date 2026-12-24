package ai.mordecai.shell.ui.pixel

import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.graphics.vector.ImageBitmap
import androidx.compose.ui.graphics.ImageBitmap

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// Unified pixel-art icon catalog
// Replaces repeated generic Material icons. Entries record destination, source,
// license, tint behavior, and accessibility label per design-system/tokens/icon-map.json.
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

data class PixelIcon(
    val id: String,
    val vector: ImageVector?,
    val bitmap: ImageBitmap?,
    val source: String, // "pixelarticons-free" | "custom"
    val license: String, // "MIT" | "project"
    val tintable: Boolean = true,
    val accessibilityLabel: String
)

object PixelIconCatalog {
    // Home — workshop or cottage
    val Home = PixelIcon(
        id = "home",
        vector = null,
        bitmap = null,
        source = "pixelarticons-free",
        license = "MIT",
        accessibilityLabel = "Home workshop"
    )

    // Chat — dialogue bubble
    val Chat = PixelIcon(
        id = "chat",
        vector = null,
        bitmap = null,
        source = "pixelarticons-free",
        license = "MIT",
        accessibilityLabel = "Assistant chat"
    )

    // Code — pixel brackets
    val Code = PixelIcon(
        id = "code",
        vector = null,
        bitmap = null,
        source = "custom",
        license = "project",
        accessibilityLabel = "Coding workspace"
    )

    // Terminal — command prompt
    val Terminal = PixelIcon(
        id = "terminal",
        vector = null,
        bitmap = null,
        source = "pixelarticons-free",
        license = "MIT",
        accessibilityLabel = "Command console"
    )

    // Projects — toolbox
    val Projects = PixelIcon(
        id = "projects",
        vector = null,
        bitmap = null,
        source = "custom",
        license = "project",
        accessibilityLabel = "Projects"
    )

    // Files — scroll or folder
    val Files = PixelIcon(
        id = "files",
        vector = null,
        bitmap = null,
        source = "pixelarticons-free",
        license = "MIT",
        accessibilityLabel = "Files"
    )

    // Git — branching node
    val Git = PixelIcon(
        id = "git",
        vector = null,
        bitmap = null,
        source = "custom",
        license = "project",
        accessibilityLabel = "Git branching tree"
    )

    // Models — crystal or core
    val Models = PixelIcon(
        id = "models",
        vector = null,
        bitmap = null,
        source = "custom",
        license = "project",
        accessibilityLabel = "Model library"
    )

    // Providers — network gateway
    val Providers = PixelIcon(
        id = "providers",
        vector = null,
        bitmap = null,
        source = "pixelarticons-free",
        license = "MIT",
        accessibilityLabel = "Providers"
    )

    // Agents — small character group
    val Agents = PixelIcon(
        id = "agents",
        vector = null,
        bitmap = null,
        source = "custom",
        license = "project",
        accessibilityLabel = "Agents"
    )

    // Devices — connected machines
    val Devices = PixelIcon(
        id = "devices",
        vector = null,
        bitmap = null,
        source = "pixelarticons-free",
        license = "MIT",
        accessibilityLabel = "Devices and hive"
    )

    // Tools — hammer and wrench
    val Tools = PixelIcon(
        id = "tools",
        vector = null,
        bitmap = null,
        source = "pixelarticons-free",
        license = "MIT",
        accessibilityLabel = "Workshop tools"
    )

    // Plugins — puzzle piece
    val Plugins = PixelIcon(
        id = "plugins",
        vector = null,
        bitmap = null,
        source = "pixelarticons-free",
        license = "MIT",
        accessibilityLabel = "Plugins"
    )

    // Tasks — quest scroll
    val Tasks = PixelIcon(
        id = "tasks",
        vector = null,
        bitmap = null,
        source = "custom",
        license = "project",
        accessibilityLabel = "Tasks"
    )

    // History — hourglass
    val History = PixelIcon(
        id = "history",
        vector = null,
        bitmap = null,
        source = "pixelarticons-free",
        license = "MIT",
        accessibilityLabel = "History journal"
    )

    // Diagnostics — magnifying glass
    val Diagnostics = PixelIcon(
        id = "diagnostics",
        vector = null,
        bitmap = null,
        source = "pixelarticons-free",
        license = "MIT",
        accessibilityLabel = "Diagnostics"
    )

    // Settings — mechanical gear
    val Settings = PixelIcon(
        id = "settings",
        vector = null,
        bitmap = null,
        source = "pixelarticons-free",
        license = "MIT",
        accessibilityLabel = "Settings"
    )

    /** All catalog entries, for validation and parity checks. */
    val all = listOf(
        Home, Chat, Code, Terminal, Projects, Files, Git, Models, Providers,
        Agents, Devices, Tools, Plugins, Tasks, History, Diagnostics, Settings
    )

    fun findById(id: String): PixelIcon? = all.firstOrNull { it.id == id }
}

/**
 * Resolve a destination route to its pixel icon.
 */
fun pixelIconForRoute(route: String): PixelIcon? = when (route) {
    "home" -> PixelIconCatalog.Home
    "chat" -> PixelIconCatalog.Chat
    "code" -> PixelIconCatalog.Code
    "terminal" -> PixelIconCatalog.Terminal
    "projects" -> PixelIconCatalog.Projects
    "files" -> PixelIconCatalog.Files
    "git" -> PixelIconCatalog.Git
    "models" -> PixelIconCatalog.Models
    "providers" -> PixelIconCatalog.Providers
    "agents" -> PixelIconCatalog.Agents
    "devices" -> PixelIconCatalog.Devices
    "tools" -> PixelIconCatalog.Tools
    "plugins" -> PixelIconCatalog.Plugins
    "tasks" -> PixelIconCatalog.Tasks
    "history" -> PixelIconCatalog.History
    "diagnostics" -> PixelIconCatalog.Diagnostics
    "settings" -> PixelIconCatalog.Settings
    else -> null
}
