package ai.mordecai.shell.ui

import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Chat
import androidx.compose.material.icons.automirrored.filled.List
import androidx.compose.material.icons.filled.Build
import androidx.compose.material.icons.filled.Code
import androidx.compose.material.icons.filled.Extension
import androidx.compose.material.icons.filled.History
import androidx.compose.material.icons.filled.Home
import androidx.compose.material.icons.filled.Memory
import androidx.compose.material.icons.filled.Settings
import androidx.compose.ui.graphics.vector.ImageVector

data class AppDestination(
    val route: String,
    val label: String,
    val icon: ImageVector,
)

object AppDestinations {
    val Home = AppDestination("home", "Home", Icons.Filled.Home)
    val Chat = AppDestination("chat", "Chat", Icons.AutoMirrored.Filled.Chat)
    val Code = AppDestination("code", "Coding Workspace", Icons.Filled.Code)
    val Terminal = AppDestination("terminal", "Terminal", Icons.Filled.Build)
    val Projects = AppDestination("projects", "Projects", Icons.Filled.Memory)
    val Files = AppDestination("files", "Files", Icons.Filled.Extension)
    val Git = AppDestination("git", "Git", Icons.Filled.Build)
    val Models = AppDestination("models", "Models", Icons.Filled.Memory)
    val Providers = AppDestination("providers", "Providers", Icons.Filled.Memory)
    val Agents = AppDestination("agents", "Agents", Icons.Filled.Build)
    val Devices = AppDestination("devices", "Devices", Icons.Filled.Home)
    val Tools = AppDestination("tools", "Tools", Icons.Filled.Build)
    val Plugins = AppDestination("plugins", "Plugins", Icons.Filled.Extension)
    val Tasks = AppDestination("tasks", "Tasks", Icons.Filled.Build)
    val History = AppDestination("history", "History", Icons.Filled.History)
    val Diagnostics = AppDestination("diagnostics", "Diagnostics", Icons.Filled.Build)
    val Settings = AppDestination("settings", "Settings", Icons.Filled.Settings)

    val all = listOf(Home, Chat, Code, Terminal, Projects, Files, Git, Models, Providers, Agents, Devices, Tools, Plugins, Tasks, History, Diagnostics, Settings)

    fun fromRoute(route: String?): AppDestination? = all.firstOrNull { it.route == route }

    fun isValidRoute(route: String?): Boolean = route != null && fromRoute(route) != null
}
