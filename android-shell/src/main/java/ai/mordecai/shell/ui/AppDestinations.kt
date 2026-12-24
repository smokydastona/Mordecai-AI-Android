package ai.mordecai.shell.ui

import ai.mordecai.shell.ui.pixel.PixelIconCatalog
import androidx.compose.ui.graphics.vector.ImageVector

data class AppDestination(
    val route: String,
    val label: String,
    val icon: ImageVector,
)

object AppDestinations {
    val Home = AppDestination("home", "Home", PixelIconCatalog.Home.vector ?: throw IllegalStateException("missing home icon"))
    val Chat = AppDestination("chat", "Chat", PixelIconCatalog.Chat.vector ?: throw IllegalStateException("missing chat icon"))
    val Code = AppDestination("code", "Coding Workspace", PixelIconCatalog.Code.vector ?: throw IllegalStateException("missing code icon"))
    val Terminal = AppDestination("terminal", "Terminal", PixelIconCatalog.Terminal.vector ?: throw IllegalStateException("missing terminal icon"))
    val Projects = AppDestination("projects", "Projects", PixelIconCatalog.Projects.vector ?: throw IllegalStateException("missing projects icon"))
    val Files = AppDestination("files", "Files", PixelIconCatalog.Files.vector ?: throw IllegalStateException("missing files icon"))
    val Git = AppDestination("git", "Git", PixelIconCatalog.Git.vector ?: throw IllegalStateException("missing git icon"))
    val Models = AppDestination("models", "Models", PixelIconCatalog.Models.vector ?: throw IllegalStateException("missing models icon"))
    val Providers = AppDestination("providers", "Providers", PixelIconCatalog.Providers.vector ?: throw IllegalStateException("missing providers icon"))
    val Agents = AppDestination("agents", "Agents", PixelIconCatalog.Agents.vector ?: throw IllegalStateException("missing agents icon"))
    val Devices = AppDestination("devices", "Devices", PixelIconCatalog.Devices.vector ?: throw IllegalStateException("missing devices icon"))
    val Tools = AppDestination("tools", "Tools", PixelIconCatalog.Tools.vector ?: throw IllegalStateException("missing tools icon"))
    val Plugins = AppDestination("plugins", "Plugins", PixelIconCatalog.Plugins.vector ?: throw IllegalStateException("missing plugins icon"))
    val Tasks = AppDestination("tasks", "Tasks", PixelIconCatalog.Tasks.vector ?: throw IllegalStateException("missing tasks icon"))
    val History = AppDestination("history", "History", PixelIconCatalog.History.vector ?: throw IllegalStateException("missing history icon"))
    val Diagnostics = AppDestination("diagnostics", "Diagnostics", PixelIconCatalog.Diagnostics.vector ?: throw IllegalStateException("missing diagnostics icon"))
    val Settings = AppDestination("settings", "Settings", PixelIconCatalog.Settings.vector ?: throw IllegalStateException("missing settings icon"))

    val all = listOf(Home, Chat, Code, Terminal, Projects, Files, Git, Models, Providers, Agents, Devices, Tools, Plugins, Tasks, History, Diagnostics, Settings)

    fun fromRoute(route: String?): AppDestination? = all.firstOrNull { it.route == route }

    fun isValidRoute(route: String?): Boolean = route != null && fromRoute(route) != null
}
