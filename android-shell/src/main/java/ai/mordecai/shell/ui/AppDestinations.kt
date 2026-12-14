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
    val Code = AppDestination("code", "Code", Icons.Filled.Code)
    val Models = AppDestination("models", "Models", Icons.Filled.Memory)
    val Tools = AppDestination("tools", "Tools", Icons.Filled.Build)
    val Plugins = AppDestination("plugins", "Plugins", Icons.Filled.Extension)
    val History = AppDestination("history", "History", Icons.Filled.History)
    val Settings = AppDestination("settings", "Settings", Icons.Filled.Settings)

    val all = listOf(Home, Chat, Code, Models, Tools, Plugins, History, Settings)

    fun fromRoute(route: String?): AppDestination? = all.firstOrNull { it.route == route }

    fun isValidRoute(route: String?): Boolean = route != null && fromRoute(route) != null
}
