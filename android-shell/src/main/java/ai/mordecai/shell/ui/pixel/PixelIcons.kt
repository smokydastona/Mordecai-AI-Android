package ai.mordecai.shell.ui.pixel

import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.graphics.vector.PathBuilder
import androidx.compose.ui.graphics.vector.path
import androidx.compose.ui.unit.dp

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// Unified pixel-art icon catalog
// Replaces repeated generic Material icons. Entries record destination, source,
// license, tint behavior, and accessibility label per design-system/tokens/icon-map.json.
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

data class PixelIcon(
    val id: String,
    val vector: ImageVector?,
    val bitmap: androidx.compose.ui.graphics.ImageBitmap?,
    val source: String, // "pixelarticons-free" | "custom"
    val license: String, // "MIT" | "project"
    val tintable: Boolean = true,
    val accessibilityLabel: String
)

object PixelIconCatalog {
    private fun pixelVector(pathBuilder: PathBuilder.() -> Unit): ImageVector =
        ImageVector.Builder(
            defaultWidth = 24.dp,
            defaultHeight = 24.dp,
            viewportWidth = 24f,
            viewportHeight = 24f,
        ).apply {
            path(pathBuilder = pathBuilder)
        }.build()

    // Home — workshop or cottage (MIT)
    val Home = PixelIcon(
        id = "home",
        vector = pixelVector {
            moveTo(2f, 12f)
            horizontalLineTo(4f)
            verticalLineTo(16f)
            horizontalLineTo(6f)
            verticalLineTo(12f)
            horizontalLineTo(16f)
            verticalLineTo(20f)
            horizontalLineTo(18f)
            verticalLineTo(12f)
            lineTo(12f, 6f)
            lineTo(6f, 12f)
            close()
        },
        bitmap = null,
        source = "pixelarticons-free",
        license = "MIT",
        accessibilityLabel = "Home workshop"
    )

    // Chat — dialogue bubble (MIT)
    val Chat = PixelIcon(
        id = "chat",
        vector = pixelVector {
            moveTo(4f, 2f)
            horizontalLineTo(2f)
            verticalLineTo(20f)
            lineTo(4f, 18f)
            horizontalLineTo(20f)
            verticalLineTo(4f)
            lineTo(4f, 2f)
            close()
            moveTo(14f, 8f)
            lineTo(18f, 4f)
            lineTo(18f, 8f)
            close()
        },
        bitmap = null,
        source = "pixelarticons-free",
        license = "MIT",
        accessibilityLabel = "Assistant chat"
    )

    // Code — pixel brackets (custom/project)
    val Code = PixelIcon(
        id = "code",
        vector = pixelVector {
            moveTo(6f, 4f)
            lineTo(10f, 8f)
            lineTo(6f, 12f)
            moveTo(18f, 4f)
            lineTo(14f, 8f)
            lineTo(18f, 12f)
            moveTo(10f, 8f)
            horizontalLineTo(14f)
            verticalLineTo(16f)
            horizontalLineTo(10f)
            close()
        },
        bitmap = null,
        source = "custom",
        license = "project",
        accessibilityLabel = "Coding workspace"
    )

    // Terminal — command prompt (MIT)
    val Terminal = PixelIcon(
        id = "terminal",
        vector = pixelVector {
            moveTo(4f, 4f)
            horizontalLineTo(20f)
            verticalLineTo(20f)
            horizontalLineTo(4f)
            close()
            moveTo(6f, 8f)
            horizontalLineTo(8f)
            verticalLineTo(10f)
            horizontalLineTo(6f)
            close()
            moveTo(6f, 12f)
            horizontalLineTo(8f)
            verticalLineTo(14f)
            horizontalLineTo(6f)
            close()
            moveTo(6f, 16f)
            horizontalLineTo(8f)
            verticalLineTo(18f)
            horizontalLineTo(6f)
            close()
        },
        bitmap = null,
        source = "pixelarticons-free",
        license = "MIT",
        accessibilityLabel = "Command console"
    )

    // Projects — toolbox (custom/project)
    val Projects = PixelIcon(
        id = "projects",
        vector = pixelVector {
            moveTo(4f, 6f)
            horizontalLineTo(20f)
            verticalLineTo(20f)
            horizontalLineTo(4f)
            close()
            moveTo(6f, 10f)
            horizontalLineTo(10f)
            verticalLineTo(12f)
            horizontalLineTo(6f)
            close()
            moveTo(12f, 10f)
            horizontalLineTo(16f)
            verticalLineTo(12f)
            horizontalLineTo(12f)
            close()
            moveTo(6f, 14f)
            horizontalLineTo(10f)
            verticalLineTo(16f)
            horizontalLineTo(6f)
            close()
            moveTo(12f, 14f)
            horizontalLineTo(16f)
            verticalLineTo(16f)
            horizontalLineTo(12f)
            close()
        },
        bitmap = null,
        source = "custom",
        license = "project",
        accessibilityLabel = "Projects"
    )

    // Files — scroll or folder (MIT)
    val Files = PixelIcon(
        id = "files",
        vector = pixelVector {
            moveTo(4f, 4f)
            horizontalLineTo(10f)
            verticalLineTo(8f)
            horizontalLineTo(4f)
            close()
            moveTo(4f, 6f)
            verticalLineTo(20f)
            lineTo(20f, 16f)
            verticalLineTo(8f)
            lineTo(4f, 6f)
            close()
        },
        bitmap = null,
        source = "pixelarticons-free",
        license = "MIT",
        accessibilityLabel = "Files"
    )

    // Git — branching node (custom/project)
    val Git = PixelIcon(
        id = "git",
        vector = pixelVector {
            moveTo(12f, 2f)
            lineTo(8f, 6f)
            lineTo(12f, 10f)
            lineTo(16f, 6f)
            lineTo(12f, 2f)
            close()
            moveTo(12f, 12f)
            lineTo(10f, 14f)
            lineTo(12f, 18f)
            lineTo(14f, 14f)
            lineTo(12f, 12f)
            close()
            moveTo(6f, 16f)
            lineTo(4f, 18f)
            lineTo(6f, 20f)
            lineTo(8f, 16f)
            lineTo(6f, 16f)
            close()
            moveTo(18f, 14f)
            lineTo(16f, 16f)
            lineTo(18f, 20f)
            lineTo(20f, 16f)
            lineTo(18f, 14f)
            close()
        },
        bitmap = null,
        source = "custom",
        license = "project",
        accessibilityLabel = "Git branching tree"
    )

    // Models — crystal or core (custom/project)
    val Models = PixelIcon(
        id = "models",
        vector = pixelVector {
            moveTo(12f, 2f)
            lineTo(8f, 6f)
            lineTo(12f, 10f)
            lineTo(16f, 6f)
            lineTo(12f, 2f)
            close()
            moveTo(8f, 12f)
            lineTo(12f, 16f)
            lineTo(16f, 12f)
            lineTo(12f, 8f)
            lineTo(8f, 12f)
            close()
            moveTo(12f, 18f)
            lineTo(8f, 22f)
            lineTo(12f, 22f)
            lineTo(16f, 18f)
            lineTo(12f, 18f)
            close()
        },
        bitmap = null,
        source = "custom",
        license = "project",
        accessibilityLabel = "Model library"
    )

    // Providers — network gateway (MIT)
    val Providers = PixelIcon(
        id = "providers",
        vector = pixelVector {
            moveTo(4f, 10f)
            horizontalLineTo(20f)
            verticalLineTo(14f)
            horizontalLineTo(4f)
            close()
            moveTo(8f, 6f)
            horizontalLineTo(10f)
            verticalLineTo(10f)
            horizontalLineTo(8f)
            close()
            moveTo(14f, 6f)
            horizontalLineTo(16f)
            verticalLineTo(10f)
            horizontalLineTo(14f)
            close()
            moveTo(4f, 16f)
            horizontalLineTo(20f)
            verticalLineTo(18f)
            horizontalLineTo(4f)
            close()
        },
        bitmap = null,
        source = "pixelarticons-free",
        license = "MIT",
        accessibilityLabel = "Providers"
    )

    // Agents — small character group (custom/project)
    val Agents = PixelIcon(
        id = "agents",
        vector = pixelVector {
            moveTo(8f, 12f)
            lineTo(6f, 14f)
            lineTo(6f, 16f)
            lineTo(8f, 14f)
            lineTo(8f, 12f)
            close()
            moveTo(8f, 10f)
            lineTo(6f, 8f)
            lineTo(8f, 6f)
            lineTo(10f, 8f)
            lineTo(8f, 10f)
            close()
            moveTo(12f, 12f)
            lineTo(10f, 14f)
            lineTo(10f, 16f)
            lineTo(12f, 14f)
            lineTo(12f, 12f)
            close()
            moveTo(12f, 10f)
            lineTo(10f, 8f)
            lineTo(12f, 6f)
            lineTo(14f, 8f)
            lineTo(12f, 10f)
            close()
            moveTo(16f, 12f)
            lineTo(14f, 14f)
            lineTo(14f, 16f)
            lineTo(16f, 14f)
            lineTo(16f, 12f)
            close()
            moveTo(16f, 10f)
            lineTo(14f, 8f)
            lineTo(16f, 6f)
            lineTo(18f, 8f)
            lineTo(16f, 10f)
            close()
        },
        bitmap = null,
        source = "custom",
        license = "project",
        accessibilityLabel = "Agents"
    )

    // Devices — connected machines (MIT)
    val Devices = PixelIcon(
        id = "devices",
        vector = pixelVector {
            moveTo(6f, 6f)
            horizontalLineTo(10f)
            verticalLineTo(12f)
            horizontalLineTo(6f)
            close()
            moveTo(14f, 6f)
            horizontalLineTo(18f)
            verticalLineTo(12f)
            horizontalLineTo(14f)
            close()
            moveTo(4f, 14f)
            horizontalLineTo(8f)
            verticalLineTo(20f)
            horizontalLineTo(4f)
            close()
            moveTo(14f, 14f)
            horizontalLineTo(18f)
            verticalLineTo(20f)
            horizontalLineTo(14f)
            close()
        },
        bitmap = null,
        source = "pixelarticons-free",
        license = "MIT",
        accessibilityLabel = "Devices and hive"
    )

    // Tools — hammer and wrench (MIT)
    val Tools = PixelIcon(
        id = "tools",
        vector = pixelVector {
            moveTo(4f, 20f)
            horizontalLineTo(10f)
            verticalLineTo(16f)
            horizontalLineTo(4f)
            close()
            moveTo(20f, 4f)
            horizontalLineTo(14f)
            verticalLineTo(10f)
            horizontalLineTo(20f)
            close()
            moveTo(10f, 10f)
            lineTo(14f, 6f)
            lineTo(14f, 10f)
            lineTo(10f, 10f)
            close()
        },
        bitmap = null,
        source = "pixelarticons-free",
        license = "MIT",
        accessibilityLabel = "Workshop tools"
    )

    // Plugins — puzzle piece (MIT)
    val Plugins = PixelIcon(
        id = "plugins",
        vector = pixelVector {
            moveTo(12f, 2f)
            lineTo(8f, 6f)
            lineTo(12f, 10f)
            lineTo(16f, 6f)
            lineTo(12f, 2f)
            close()
            moveTo(12f, 12f)
            lineTo(10f, 14f)
            lineTo(12f, 18f)
            lineTo(14f, 14f)
            lineTo(12f, 12f)
            close()
            moveTo(6f, 10f)
            lineTo(4f, 12f)
            lineTo(6f, 14f)
            lineTo(8f, 12f)
            lineTo(6f, 10f)
            close()
            moveTo(18f, 14f)
            lineTo(20f, 12f)
            lineTo(18f, 10f)
            lineTo(16f, 14f)
            lineTo(18f, 14f)
            close()
        },
        bitmap = null,
        source = "pixelarticons-free",
        license = "MIT",
        accessibilityLabel = "Plugins"
    )

    // Tasks — quest scroll (custom/project)
    val Tasks = PixelIcon(
        id = "tasks",
        vector = pixelVector {
            moveTo(4f, 8f)
            horizontalLineTo(20f)
            verticalLineTo(16f)
            horizontalLineTo(4f)
            close()
            moveTo(6f, 12f)
            horizontalLineTo(8f)
            verticalLineTo(14f)
            horizontalLineTo(6f)
            close()
            moveTo(12f, 12f)
            horizontalLineTo(14f)
            verticalLineTo(14f)
            horizontalLineTo(12f)
            close()
            moveTo(6f, 16f)
            horizontalLineTo(8f)
            verticalLineTo(18f)
            horizontalLineTo(6f)
            close()
            moveTo(12f, 16f)
            horizontalLineTo(14f)
            verticalLineTo(18f)
            horizontalLineTo(12f)
            close()
        },
        bitmap = null,
        source = "custom",
        license = "project",
        accessibilityLabel = "Tasks"
    )

    // History — hourglass (MIT)
    val History = PixelIcon(
        id = "history",
        vector = pixelVector {
            moveTo(20f, 12f)
            horizontalLineTo(12f)
            lineTo(16f, 8f)
            horizontalLineTo(12f)
            lineTo(4f, 12f)
            lineTo(10f, 16f)
            lineTo(12f, 12f)
            horizontalLineTo(20f)
            close()
        },
        bitmap = null,
        source = "pixelarticons-free",
        license = "MIT",
        accessibilityLabel = "History journal"
    )

    // Diagnostics — magnifying glass (MIT)
    val Diagnostics = PixelIcon(
        id = "diagnostics",
        vector = pixelVector {
            moveTo(15.5f, 14f)
            horizontalLineTo(14.71f)
            lineTo(14.43f, 13.73f)
            lineTo(16f, 9.5f)
            lineTo(9.5f, 16f)
            lineTo(15.5f, 20.99f)
            lineTo(20.49f, 19f)
            lineTo(15.5f, 14f)
            close()
            moveTo(5f, 5f)
            lineTo(9f, 9f)
            lineTo(13f, 5f)
            lineTo(9f, 5f)
            lineTo(5f, 5f)
            close()
        },
        bitmap = null,
        source = "pixelarticons-free",
        license = "MIT",
        accessibilityLabel = "Diagnostics"
    )

    // Settings — mechanical gear (MIT)
    val Settings = PixelIcon(
        id = "settings",
        vector = pixelVector {
            moveTo(12f, 2f)
            lineTo(10f, 4f)
            lineTo(10f, 6f)
            lineTo(12f, 8f)
            lineTo(10f, 10f)
            lineTo(10f, 12f)
            lineTo(12f, 14f)
            lineTo(10f, 16f)
            lineTo(10f, 18f)
            lineTo(12f, 20f)
            lineTo(14f, 20f)
            lineTo(14f, 18f)
            lineTo(16f, 16f)
            lineTo(14f, 14f)
            lineTo(16f, 12f)
            lineTo(14f, 10f)
            lineTo(16f, 8f)
            lineTo(14f, 6f)
            lineTo(14f, 4f)
            lineTo(12f, 2f)
            close()
        },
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
