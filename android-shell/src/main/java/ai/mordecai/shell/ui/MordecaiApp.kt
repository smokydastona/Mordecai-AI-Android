package ai.mordecai.shell.ui

import android.content.Context
import android.content.Intent
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.Image
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.systemBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DrawerValue
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.TextFieldDefaults
import androidx.compose.material3.ModalDrawerSheet
import androidx.compose.material3.ModalNavigationDrawer
import androidx.compose.material3.NavigationDrawerItem
import androidx.compose.material3.rememberDrawerState
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.ModalDrawerSheet
import androidx.compose.material3.ModalNavigationDrawer
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.Color as MaterialColor
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.navigation.NavGraphBuilder
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import ai.mordecai.shell.MordecaiShellService
import ai.mordecai.shell.SettingsActivity
import ai.mordecai.shell.state.ShellState
import ai.mordecai.shell.editor.MordecaiEditor
import ai.mordecai.shell.terminal.MordecaiTerminal
import ai.mordecai.shell.terminal.TerminalSessionManager
import ai.mordecai.shell.pairing.DevicePairingManager
import ai.mordecai.shell.devices.AndroidDeviceCapabilityService
import java.io.File
import java.io.IOException
import java.nio.file.InvalidPathException
import kotlinx.coroutines.launch
import org.json.JSONArray
import org.json.JSONObject
import androidx.compose.ui.graphics.Color
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Home
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material.icons.filled.Terminal
import androidx.compose.material.icons.filled.Person
import androidx.compose.material.icons.filled.Chat
import androidx.compose.material.icons.filled.Code
import androidx.compose.material.icons.filled.DeviceHub

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun MordecaiApp(viewModel: AppViewModel) {
    val context = LocalContext.current
    val prefs = remember { context.getSharedPreferences("mordecai-shell-prefs", android.content.Context.MODE_PRIVATE) }
    var onboardingComplete by remember { mutableStateOf(prefs.getBoolean("welcome_completed", false)) }
    if (!onboardingComplete) {
        MordecaiBackground {
            OnboardingScreen(onComplete = { mode, runAssessment ->
                prefs.edit()
                    .putBoolean("welcome_completed", true)
                    .putString("installation_mode", mode)
                    .apply()
                if (runAssessment) viewModel.runRootAssessment()
                onboardingComplete = true
            })
        }
        return
    }

    val ui by viewModel.state.collectAsStateWithLifecycle()
    val shell by viewModel.shellState.collectAsStateWithLifecycle()
    val navController = rememberNavController()
    val drawerState = rememberDrawerState(DrawerValue.Closed)
    val scope = rememberCoroutineScope()
    val snackbarHostState = remember { SnackbarHostState() }

    MordecaiBackground {
        ModalNavigationDrawer(
            drawerState = drawerState,
            drawerContent = {
                WarmDrawerSheet {
                    Text(
                        text = "Mordecai",
                        style = MordecaiTypography.displayLarge,
                        modifier = Modifier.padding(20.dp),
                    )
                    Spacer(modifier = Modifier.height(12.dp))
                    val backStackEntry by navController.currentBackStackEntryAsState()
                    val currentRoute = backStackEntry?.destination?.route
                    LazyColumn(
                        modifier = Modifier.fillMaxSize(),
                        contentPadding = PaddingValues(bottom = 16.dp),
                    ) {
                        items(AppDestinations.all) { destination ->
                            WarmNavigationItem(
                                label = destination.label,
                                route = destination.route,
                                selected = currentRoute == destination.route,
                                onClick = {
                                    if (AppDestinations.isValidRoute(destination.route)) {
                                        navController.navigate(destination.route) {
                                            launchSingleTop = true
                                            popUpTo(AppDestinations.Home.route) { saveState = true }
                                            restoreState = true
                                        }
                                    }
                                    scope.launch { drawerState.close() }
                                },
                            )
                        }
                    }
                }
            },
        ) {
            WarmScaffold(
                topBar = {
                    val title = AppDestinations.fromRoute(navController.currentBackStackEntryAsState().value?.destination?.route)?.label ?: "Mordecai"
                    WarmTopAppBar(
                        title = { Text(title, style = MordecaiTypeSection) },
                        navigationIcon = {
                            IconButton(onClick = { scope.launch { drawerState.open() } }) {
                                Icon(AppDestinations.Home.icon, contentDescription = "Open navigation")
                            }
                        },
                    )
                },
                snackbarHost = { SnackbarHost(snackbarHostState) },
            ) { padding ->
                NavHost(
                    navController = navController,
                    startDestination = AppDestinations.Home.route,
                    modifier = Modifier.padding(padding),
                ) {
                    composable(AppDestinations.Home.route) { HomeScreen(ui, shell, viewModel) }
                    composable(AppDestinations.Chat.route) { ChatScreen(ui, viewModel) }
                    composable(AppDestinations.Code.route) { CodingWorkspaceScreen(ui, viewModel) }
                    composable(AppDestinations.Terminal.route) { TerminalScreen() }
                    composable(AppDestinations.Projects.route) { ProjectsScreen(ui) }
                    composable(AppDestinations.Files.route) { FilesScreen() }
                    composable(AppDestinations.Git.route) { GitScreen(ui, viewModel) }
                    composable(AppDestinations.Providers.route) { ProvidersScreen(ui) }
                    composable(AppDestinations.Agents.route) { AgentsScreen() }
                    composable(AppDestinations.Devices.route) { DevicesScreen(ui, viewModel) }
                    composable(AppDestinations.Tasks.route) { TasksScreen(ui) }
                    composable(AppDestinations.Diagnostics.route) { DiagnosticsScreen(ui) }
                    composable(AppDestinations.Models.route) { ModelsScreen(ui, viewModel) }
                    composable(AppDestinations.Tools.route) { ToolsScreen(ui) }
                    composable(AppDestinations.Plugins.route) { PluginsScreen(ui) }
                    composable(AppDestinations.History.route) { HistoryScreen(ui) }
                    composable(AppDestinations.Settings.route) { SettingsScreen(shell, viewModel) }
                }
            }
        }
    }
}

/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
   BACKGROUND
   ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */

@Composable
fun MordecaiBackground(content: @Composable () -> Unit) {
    Surface(
        modifier = Modifier.fillMaxSize(),
        color = MaterialTheme.colorScheme.background,
        contentColor = MaterialTheme.colorScheme.onBackground,
    ) {
        content()
    }
}

/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
   SHARED COMPONENTS — warm indie-game design language
   ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */

@Composable
fun WarmCard(
    modifier: Modifier = Modifier,
    content: @Composable () -> Unit,
) {
    Card(
        modifier = modifier.border(
            width = 1.dp,
            color = MaterialTheme.colorScheme.outlineVariant,
            shape = PixelShape.Factory.Md,
        ),
        colors = CardDefaults.cardColors(
            containerColor = MaterialTheme.colorScheme.surfaceVariant,
        ),
        shape = PixelShape.Factory.Md,
        elevation = CardDefaults.cardElevation(defaultElevation = 2.dp),
    ) {
        content()
    }
}

@Composable
fun WarmButton(
    onClick: () -> Unit,
    enabled: Boolean = true,
    modifier: Modifier = Modifier,
    content: @Composable () -> Unit,
) {
    Button(
        onClick = onClick,
        enabled = enabled,
        modifier = modifier,
        colors = androidx.compose.material3.ButtonDefaults.buttonColors(
            containerColor = MaterialTheme.colorScheme.primary,
            contentColor = MaterialTheme.colorScheme.onPrimary,
            disabledContainerColor = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.2f),
        ),
        shape = PixelShape.Factory.Sm,
    ) {
        content()
    }
}

@Composable
fun WarmTextButton(
    onClick: () -> Unit,
    enabled: Boolean = true,
    modifier: Modifier = Modifier,
    content: @Composable () -> Unit,
) {
    TextButton(
        onClick = onClick,
        enabled = enabled,
        modifier = modifier,
        colors = ButtonDefaults.textButtonColors(
            contentColor = MaterialTheme.colorScheme.primary,
            disabledContentColor = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.4f),
        ),
    ) {
        content()
    }
}

@Composable
fun WarmOutlinedTextField(
    value: String,
    onValueChange: (String) -> Unit,
    label: @Composable () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    singleLine: Boolean = false,
    minLines: Int = 1,
    maxLines: Int = 1,
) {
    OutlinedTextField(
        value = value,
        onValueChange = onValueChange,
        label = label,
        modifier = modifier,
        enabled = enabled,
        singleLine = singleLine,
        minLines = minLines,
        maxLines = maxLines,
        shape = PixelShape.Factory.Md,
    )
}

@Composable
fun WarmSwitch(
    checked: Boolean,
    onCheckedChange: (Boolean) -> Unit,
    modifier: Modifier = Modifier,
) {
    Switch(
        checked = checked,
        onCheckedChange = onCheckedChange,
        modifier = modifier,
        colors = androidx.compose.material3.SwitchDefaults.colors(
            checkedThumbColor = MaterialTheme.colorScheme.primary,
            uncheckedThumbColor = MaterialTheme.colorScheme.onSurfaceVariant,
            checkedTrackColor = MaterialTheme.colorScheme.primary.copy(alpha = 0.3f),
            uncheckedTrackColor = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.2f),
        ),
    )
}

@Composable
fun WarmDrawerSheet(content: @Composable () -> Unit) {
    ModalDrawerSheet() {
        content()
    }
}

@Composable
fun WarmNavigationItem(
    label: String,
    route: String,
    selected: Boolean,
    onClick: () -> Unit,
) {
    val icon = AppDestinations.fromRoute(route)?.icon
    NavigationDrawerItem(
        label = { Text(label, style = MordecaiTypeBody) },
        icon = {
            icon?.let { vector ->
                Icon(imageVector = vector, contentDescription = label)
            } ?: Icon(Icons.Filled.Home, contentDescription = null)
        },
        selected = selected,
        onClick = onClick,
        modifier = Modifier.padding(horizontal = 12.dp, vertical = 2.dp),
    )
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun WarmTopAppBar(
    title: @Composable () -> Unit,
    navigationIcon: @Composable () -> Unit,
) {
    TopAppBar(
        title = title,
        navigationIcon = navigationIcon,
    )
}

@Composable
fun WarmScaffold(
    topBar: @Composable () -> Unit,
    snackbarHost: @Composable () -> Unit,
    content: @Composable (PaddingValues) -> Unit,
) {
    Scaffold(
        topBar = topBar,
        snackbarHost = { snackbarHost() },
    ) { padding ->
        content(padding)
    }
}

@Composable
fun WarmStatusCard(title: String, value: String, detail: String) {
    WarmCard {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(title, style = MordecaiTypography.labelLarge, color = MaterialTheme.colorScheme.primary)
            Text(value, style = MordecaiTypography.titleMedium)
            Text(detail, style = MordecaiTypeSupporting)
        }
    }
}

@Composable
fun WarmEmptyState(title: String, detail: String) {
    WarmCard {
        Column(modifier = Modifier.padding(24.dp), horizontalAlignment = Alignment.CenterHorizontally) {
            Text(title, style = MordecaiTypography.titleSmall)
            Spacer(modifier = Modifier.height(8.dp))
            Text(detail, style = MordecaiTypeSupporting)
        }
    }
}

@Composable
fun WarmErrorBanner(message: String) {
    WarmCard {
        Column(modifier = Modifier.padding(12.dp)) {
            Text(message, style = MordecaiTypography.bodySmall, color = MaterialTheme.colorScheme.error)
        }
    }
}

@Composable
fun WarmScreenContent(
    loading: Boolean,
    error: String?,
    onRefresh: () -> Unit,
    content: @Composable () -> Unit,
) {
    if (loading) {
        Box(
            modifier = Modifier.fillMaxSize(),
            contentAlignment = Alignment.Center,
        ) {
            WarmLoadingIndicator()
        }
    } else if (error != null) {
        Column(
            modifier = Modifier.fillMaxSize().padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            WarmErrorBanner(error)
            WarmButton(onClick = onRefresh) { Text("Retry") }
            content()
        }
    } else {
        content()
    }
}

@Composable
fun WarmSettingToggle(
    label: String,
    checked: Boolean,
    onCheckedChange: (Boolean) -> Unit,
) {
    WarmCard {
        Row(
            modifier = Modifier.fillMaxWidth().padding(12.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(label, style = MordecaiTypeBody, modifier = Modifier.weight(1f))
            WarmSwitch(checked = checked, onCheckedChange = onCheckedChange)
        }
    }
}

@Composable
fun WarmLoadingIndicator() {
    Column(
        modifier = Modifier.fillMaxSize(),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        CircularProgressIndicator(
            color = MaterialTheme.colorScheme.primary,
        )
        Spacer(modifier = Modifier.height(12.dp))
        Text("Mordecai is working…", style = MordecaiTypeSupporting)
    }
}

/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
   ONBOARDING SCREEN — memorable first-launch experience
   ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */

@Composable
private fun OnboardingScreen(onComplete: (String, Boolean) -> Unit) {
    var selectedMode by rememberSaveable { mutableStateOf("standard") }
    var runRootAssessment by rememberSaveable { mutableStateOf(false) }
    val context = LocalContext.current

    Column(
        modifier = Modifier.fillMaxSize().systemBarsPadding().verticalScroll(rememberScrollState()).padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(20.dp),
    ) {
        // Header — introduce Mordecai and Morticia
        Column(
            modifier = Modifier.fillMaxWidth(),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Text("MORDECAI / ENGINEERING AI", style = MordecaiTypography.displayLarge, color = MaterialTheme.colorScheme.primary)
            Spacer(modifier = Modifier.height(12.dp))
            Text("Welcome to Mordecai.", style = MordecaiTypography.headlineMedium)
            Spacer(modifier = Modifier.height(8.dp))
            Text("A policy-bound coding environment for existing servers and supported AI providers, hosted by Mordecai and Morticia.", style = MordecaiTypeBody)
            Spacer(modifier = Modifier.height(16.dp))
            AssistantAvatar("mordecai", "neutral", sizeDp = 80, contentDescription = "Mordecai avatar")
            AssistantAvatar("morticia", "neutral", sizeDp = 80, contentDescription = "Morticia avatar")
        }

        // What Mordecai can do
        WarmCard {
            Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                Text("What Mordecai can do", style = MordecaiTypeSection)
                Spacer(modifier = Modifier.height(8.dp))
                OnboardingFeatureRow("Chat", "Talk to Mordecai or Morticia about code, architecture and debugging.")
                OnboardingFeatureRow("Coding Workspace", "Build, test and manage Android and engineering projects.")
                OnboardingFeatureRow("Device Management", "Connect to paired devices, run diagnostics and inspect capabilities.")
                OnboardingFeatureRow("Models & Providers", "Configure local and cloud AI providers, model bundles and routing.")
            }
        }

        // Mode selection
        WarmCard {
            Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                Text("Choose how to start", style = MordecaiTypeSection)
                Spacer(modifier = Modifier.height(8.dp))
                Column(modifier = Modifier.padding(vertical = 4.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        WarmSwitch(checked = selectedMode == "standard", onCheckedChange = { selectedMode = "standard" })
                        Column(modifier = Modifier.weight(1f).padding(start = 12.dp)) {
                            Text("Standard Mode", style = MordecaiTypography.titleMedium)
                            Text("Use the Android interface, cloud or paired devices, repository tools and app-sandbox terminal. No runtime is silently installed.", style = MordecaiTypeSupporting)
                        }
                    }
                    Spacer(modifier = Modifier.height(12.dp))
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        WarmSwitch(checked = selectedMode == "full", onCheckedChange = { selectedMode = "full" })
                        Column(modifier = Modifier.weight(1f).padding(start = 12.dp)) {
                            Text("Full Installation", style = MordecaiTypography.titleMedium)
                            Text("Installs an app-managed Mordecai runtime without Termux or root. A verified runtime package is currently required.", style = MordecaiTypeSupporting)
                            val abis = android.os.Build.SUPPORTED_ABIS.joinToString()
                            val storage = android.os.StatFs(context.filesDir.absolutePath)
                            val available = (storage.availableBlocksLong * storage.blockSizeLong)
                            Text("Architecture: $abis  ·  Available app storage: ${available / 1024 / 1024} MiB", style = MordecaiTypeSupporting)
                            Text("Runtime status: BLOCKED until a compatible packaged backend is available", style = MordecaiTypeSupporting, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                }
            }
        }

        // Optional root assessment
        WarmCard {
            Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    WarmSwitch(checked = runRootAssessment, onCheckedChange = { runRootAssessment = it })
                    Column(modifier = Modifier.weight(1f).padding(start = 12.dp)) {
                        Text("Run an optional root and device assessment", style = MordecaiTypography.titleMedium)
                        Text("Non-destructive only. Mordecai will report evidence, uncertainty and recovery needs; it will not unlock, flash or install anything.", style = MordecaiTypeSupporting)
                    }
                }
            }
        }

        // Connect to existing server
        WarmCard {
            Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("Connect to an existing Mordecai server", style = MordecaiTypeSection)
                Spacer(modifier = Modifier.height(8.dp))
                Text("If you already run a Mordecai backend on another device, enter its address to pair now.", style = MordecaiTypeSupporting)
                OutlinedTextField(
                    value = "",
                    onValueChange = {},
                    label = { Text("Server HTTPS URL") },
                    modifier = Modifier.fillMaxWidth(),
                    enabled = false,
                )
                TextButton(onClick = {}) { Text("Pair later") }
            }
        }

        Spacer(modifier = Modifier.height(20.dp))
        WarmButton(onClick = { onComplete(selectedMode, runRootAssessment) }, modifier = Modifier.fillMaxWidth()) {
            Text("Begin")
        }
    }
}

@Composable
private fun OnboardingFeatureRow(title: String, description: String) {
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        Text("•", style = MordecaiTypeSection, color = MaterialTheme.colorScheme.primary)
        Column {
            Text(title, style = MordecaiTypography.titleMedium)
            Text(description, style = MordecaiTypeSupporting)
        }
    }
}

/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
   HOME SCREEN — inviting dashboard with Mordecai present
   ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */

@Composable
private fun HomeScreen(ui: AppUiState, shell: ShellState, viewModel: AppViewModel) {
    WarmScreenContent(ui.loading, ui.error, viewModel::refresh) {
        LazyColumn(
            modifier = Modifier.fillMaxSize(),
            contentPadding = PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            item {
                // Hero — Mordecai greets the user
                WarmCard {
                    Column(modifier = Modifier.padding(20.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Column {
                                Text("Good to see you.", style = MordecaiTypography.headlineMedium)
                                Text("Mordecai is ${if (shell.backendReachable) "online and ready" else "offline — local features are available"}.", style = MordecaiTypeBody)
                            }
                            AssistantAvatar(
                                profileId = ui.activeAvatarProfileId,
                                expressionId = ui.avatar.optString("current_emotion").ifBlank { "neutral" },
                                sizeDp = 64,
                                contentDescription = "${if (ui.activeAvatarProfileId == "morticia") "Morticia" else "Mordecai"} home avatar",
                            )
                        }
                        Text(ui.avatar.optString("assistant_state").ifBlank { "idle" }.capitalize(), style = MordecaiTypeSupporting, color = MaterialTheme.colorScheme.primary)
                    }
                }
            }
            item { WarmStatusCard("Runtime", if (shell.backendReachable) "Healthy" else "Unavailable", shell.backendStatusText) }
            item { WarmStatusCard("Active provider", ui.status.optString("provider").ifBlank { shell.backendProvider ?: "Unknown" }, ui.status.optString("app_name").ifBlank { "Mordecai runtime" }) }
            item { WarmStatusCard("Resources", resourceSummary(ui), ui.repoSummary.optJSONObject("summary")?.optString("project_type") ?: "Repository telemetry") }
            item { WarmStatusCard("Current task", currentTaskSummary(ui), "Engineering task state") }
            item { WarmStatusCard("Recent activity", recentActivitySummary(ui), "Persisted runtime events") }
            ui.updateWarning?.let { item { WarmStatusCard("Update warning", it, "APK update check") } }
        }
    }
}

/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
   CHAT SCREEN — animated assistant avatar at the heart of conversation
   ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */

@Composable
private fun ChatScreen(ui: AppUiState, viewModel: AppViewModel) {
    Column(modifier = Modifier.fillMaxSize().padding(16.dp)) {
        if (ui.error != null && ui.error.startsWith("Chat:")) {
            WarmErrorBanner(ui.error)
        }

        // Assistant header — animated avatar + name + activity
        ChatAssistantHeader(
            profileId = ui.activeAvatarProfileId,
            expressionId = ui.avatar.optString("current_emotion").ifBlank { "neutral" },
            state = ui.avatar.optString("assistant_state").ifBlank { if (ui.loading) "working" else "idle" },
        )

        // Avatar profile selector
        AvatarProfileSelector(
            activeProfileId = ui.activeAvatarProfileId,
            profiles = ui.avatarProfiles,
            onSelect = viewModel::selectAvatarProfile,
        )

        // Message list
        LazyColumn(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            if (ui.chatMessages.isEmpty()) {
                item {
                    WarmEmptyState("No conversation yet", "Send a message to the existing Mordecai backend.")
                }
            } else {
                items(ui.chatMessages, key = { it.messageId }) { message ->
                    WarmChatBubble(
                        message = message,
                        profileId = ui.activeAvatarProfileId,
                    )
                }
            }
        }

        // Input area
        Row(modifier = Modifier.fillMaxWidth(), verticalAlignment = Alignment.Bottom) {
            WarmOutlinedTextField(
                value = ui.chatDraft,
                onValueChange = viewModel::setChatDraft,
                label = { Text("Message") },
                modifier = Modifier.weight(1f),
                minLines = 1,
                maxLines = 4,
            )
            Spacer(modifier = Modifier.width(8.dp))
            WarmButton(
                onClick = viewModel::sendChat,
                enabled = ui.chatDraft.isNotBlank() && !ui.loading,
                modifier = Modifier.height(48.dp),
            ) { Text("Send") }
        }
    }
}

@Composable
private fun WarmChatBubble(message: Any, profileId: String) {
    val isAssistant = message::class.simpleName == "AssistantMessage" || message is Map<*, *>
    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(
            containerColor = if (isAssistant) MaterialTheme.colorScheme.surfaceVariant else MaterialTheme.colorScheme.surface,
        ),
        shape = PixelShape.Factory.Lg,
        elevation = CardDefaults.cardElevation(defaultElevation = 1.dp),
    ) {
        Row(
            modifier = Modifier.padding(12.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalAlignment = Alignment.Top,
        ) {
            if (isAssistant) {
                AssistantAvatar(
                    profileId = profileId,
                    expressionId = "neutral",
                    sizeDp = 40,
                    contentDescription = "${if (profileId == "morticia") "Morticia" else "Mordecai"} avatar",
                )
            }
            Column(modifier = Modifier.weight(1f)) {
                val label = if (isAssistant) {
                    if (profileId == "morticia") "Morticia" else "Mordecai"
                } else {
                    "You"
                }
                Text(label, style = MordecaiTypography.labelLarge)
                Text(message.toString(), modifier = Modifier.padding(top = 4.dp), style = MordecaiTypeBody)
            }
        }
    }
}

/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
   CODING WORKSPACE — professional engineering environment
   ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */

@Composable
private fun CodingWorkspaceScreen(ui: AppUiState, viewModel: AppViewModel) {
    var taskGoal by rememberSaveable { mutableStateOf("") }
    LazyColumn(
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        item { WarmStatusCard("Repository", repoSummary(ui), "Repo index and impact context") }
        item { WarmStatusCard("Android project", ui.toolchainProject.optString("is_android"), "Build module detection") }
        item { WarmStatusCard("ADB", ui.adbDevices.optString("stdout").ifBlank { "No device response" }, "Connected devices") }
        item { WarmStatusCard("Git", ui.gitStatus.optString("branch").ifBlank { "Branch unavailable" }, ui.gitStatus.optString("status").ifBlank { "No Git status" }) }
        item {
            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    WarmButton(onClick = { viewModel.runGradleTask(":android-shell:assembleDebug") }) { Text("Build") }
                    WarmButton(onClick = { viewModel.runGradleTask(":android-shell:testDebugUnitTest") }) { Text("Unit tests") }
                }
                WarmOutlinedTextField(
                    value = taskGoal,
                    onValueChange = { taskGoal = it },
                    modifier = Modifier.fillMaxWidth(),
                    label = { Text("Engineering task goal") },
                )
                WarmButton(
                    onClick = { viewModel.createEngineeringTask(taskGoal) },
                    enabled = taskGoal.isNotBlank(),
                ) { Text("Create task") }
            }
        }
        val tasks = ui.engineeringTasks.optJSONArray("tasks") ?: JSONArray()
        if (tasks.length() == 0) {
            item { WarmEmptyState("No engineering tasks", "Create a task to use the real engineering API.") }
        } else {
            items(count = tasks.length()) { index ->
                val task = tasks.optJSONObject(index) ?: JSONObject()
                val id = task.optString("task_id").ifBlank { task.optString("id") }
                WarmCard {
                    Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        Text(task.optString("title").ifBlank { task.optString("goal", "Engineering task") }, style = MordecaiTypography.titleSmall)
                        Text("Status: ${task.optString("status", "unknown")}", style = MordecaiTypeSupporting)
                        if (id.isNotBlank()) {
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                WarmTextButton(onClick = { viewModel.runEngineeringTask(id) }) { Text("Run") }
                                WarmTextButton(onClick = { viewModel.verifyEngineeringTask(id) }) { Text("Verify") }
                                WarmTextButton(onClick = { viewModel.engineeringTaskAction(id, "cancel") }) { Text("Cancel") }
                            }
                        }
                    }
                }
            }
        }
        if (ui.codeActionOutput.isNotBlank()) { item { WarmStatusCard("Last action", ui.codeActionOutput, "Backend execution output") } }
        ui.error?.takeUnless { it.startsWith("Chat:") }?.let { item { WarmErrorBanner(it) } }
    }
}

/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
   TERMINAL SCREEN
   ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */

@Composable
private fun TerminalScreen() {
    val context = LocalContext.current
    val lastWorkingDir by rememberSaveable { mutableStateOf<String?>(null) }
    val workspaceDir = remember(lastWorkingDir, context.filesDir) {
        lastWorkingDir?.let(::File)
            ?: File(context.filesDir, "mordecai/workspace")
    }
    workspaceDir.mkdirs()
    val terminalSessionId by rememberSaveable {
        mutableStateOf(
            TerminalSessionManager.get(context).sessionIds().firstOrNull()
                ?: java.util.UUID.randomUUID().toString()
        )
    }
    Column(modifier = Modifier.fillMaxSize().padding(8.dp)) {
        WarmStatusCard("Execution profile", "Android sandbox", workspaceDir.absolutePath)
        MordecaiTerminal(modifier = Modifier.fillMaxSize(), sessionId = terminalSessionId, workingDirectory = workspaceDir)
    }
}

/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
   FILES SCREEN
   ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */

@Composable
private fun FilesScreen() {
    val context = LocalContext.current
    val workspace = remember { File(context.filesDir, "mordecai/workspace") }
    var selectedName by rememberSaveable { mutableStateOf("README.md") }
    var editorText by rememberSaveable { mutableStateOf("# Mordecai Workspace\n") }
    var message by rememberSaveable { mutableStateOf("") }
    val openDocument = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri: Uri? ->
        if (uri != null) {
            try {
                runCatching {
                    context.contentResolver.takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION)
                }
                val text = context.contentResolver.openInputStream(uri)?.use { input ->
                    input.bufferedReader().use { reader -> reader.readText().take(10_000_000) }
                }.orEmpty()
                editorText = text
                selectedName = uri.lastPathSegment?.substringAfterLast('/') ?: uri.toString()
                message = "Opened SAF document"
            } catch (error: Exception) {
                message = "Open failed: ${error.message ?: "document unavailable"}"
            }
        }
    }
    val createDocument = rememberLauncherForActivityResult(ActivityResultContracts.CreateDocument("text/plain")) { uri: Uri? ->
        if (uri != null) {
            try {
                runCatching {
                    context.contentResolver.takePersistableUriPermission(uri, Intent.FLAG_GRANT_WRITE_URI_PERMISSION)
                }
                context.contentResolver.openOutputStream(uri, "wt")?.use { output ->
                    output.writer(Charsets.UTF_8).use { writer -> writer.write(editorText) }
                } ?: throw IllegalStateException("Document output is unavailable")
                message = "Saved SAF document"
            } catch (error: Exception) {
                message = "Save failed: ${error.message ?: "document unavailable"}"
            }
        }
    }

    fun loadWorkspaceFile() {
        try {
            editorText = readWorkspaceFile(workspace, selectedName)
            message = ""
        } catch (error: SecurityException) {
            message = error.message ?: "Path escaped workspace"
        } catch (error: InvalidPathException) {
            message = "Invalid workspace path"
        } catch (error: IOException) {
            message = "Load failed: ${error.message ?: "file unavailable"}"
        }
    }

    Column(modifier = Modifier.fillMaxSize().padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        LaunchedEffect(Unit) { loadWorkspaceFile() }
        WarmOutlinedTextField(
            value = selectedName,
            onValueChange = { selectedName = it },
            modifier = Modifier.fillMaxWidth(),
            label = { Text("Relative file") },
        )
        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            WarmButton(onClick = { loadWorkspaceFile() }, modifier = Modifier.weight(1f)) { Text("Load") }
            WarmButton(
                onClick = { openDocument.launch(arrayOf("text/*", "application/json", "application/xml", "application/yaml")) },
                modifier = Modifier.weight(1f),
            ) { Text("Open") }
        }
        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            WarmButton(
                onClick = {
                    try {
                        ensureWorkspaceDirectory(workspace)
                        val target = WorkspaceFileResolver.resolve(workspace, selectedName)
                        val parent = target.parentFile ?: throw IOException("Target has no parent directory")
                        if (!parent.isDirectory && !parent.mkdirs()) {
                            throw IOException("Unable to create workspace subdirectory")
                        }
                        val file = WorkspaceFileResolver.resolve(workspace, selectedName)
                        file.writeText(editorText)
                        val relativePath = workspace.canonicalFile.toPath().relativize(file.toPath())
                        message = "Saved $relativePath"
                    } catch (error: SecurityException) {
                        message = error.message ?: "Path escaped workspace"
                    } catch (error: InvalidPathException) {
                        message = "Invalid workspace path"
                    } catch (error: IOException) {
                        message = "Save failed: ${error.message ?: "file unavailable"}"
                    }
                },
                modifier = Modifier.weight(1f),
            ) { Text("Save") }
            WarmButton(
                onClick = { createDocument.launch(selectedName.ifBlank { "mordecai.txt" }) },
                modifier = Modifier.weight(1f),
            ) { Text("Save as") }
        }
        if (message.isNotBlank()) Text(message, style = MordecaiTypeSupporting)
        MordecaiEditor(text = editorText, modifier = Modifier.fillMaxSize().weight(1f), onTextChanged = { editorText = it })
    }
}

private fun readWorkspaceFile(workspace: File, relativePath: String): String {
    ensureWorkspaceDirectory(workspace)
    val file = WorkspaceFileResolver.resolve(workspace, relativePath)
    if (file.exists() && !file.isFile) throw IOException("Selected path is not a regular file")
    return if (file.isFile) file.readText() else "# Mordecai Workspace\n"
}

private fun ensureWorkspaceDirectory(workspace: File) {
    if (!workspace.isDirectory && !workspace.mkdirs()) {
        throw IOException("Workspace directory is unavailable")
    }
}

/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
   PROJECTS SCREEN
   ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */

@Composable
private fun ProjectsScreen(ui: AppUiState) {
    LazyColumn(
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        item { WarmStatusCard("Repository", repoSummary(ui), ui.repoSummary.optString("contract", "repository-index")) }
        item { WarmStatusCard("Git", ui.gitStatus.optString("branch", "Unknown branch"), ui.gitStatus.optString("status", "No status")) }
        item { WarmStatusCard("Indexed files", ui.repoSummary.optJSONObject("stats")?.optInt("files", 0)?.toString() ?: "0", "Incremental repository index") }
    }
}

/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
   GIT SCREEN
   ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */

@Composable
private fun GitScreen(ui: AppUiState, viewModel: AppViewModel) {
    LazyColumn(
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        item { WarmStatusCard("Branch", ui.gitStatus.optString("branch", "Unknown"), "Live Git status") }
        item { WarmStatusCard("Working tree", ui.gitStatus.optString("status", "Unknown"), ui.gitStatus.optString("dirty", "No dirty-state response")) }
        item {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                WarmButton(onClick = viewModel::refresh) { Text("Refresh") }
            }
        }
    }
}

/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
   PROVIDERS SCREEN
   ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */

@Composable
    private fun ProvidersScreen(ui: AppUiState) {
    LazyColumn(
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        item { WarmStatusCard("Configured default", ui.providerRegistry.optString("configured_default_provider", "Unknown"), ui.providerRegistry.optString("preferred_provider", "No preferred provider")) }
        item {
            val fallback = ui.providerParity.optJSONArray("fallback_order")
            val fallbackNames = buildList {
                if (fallback != null) for (index in 0 until fallback.length()) add(fallback.optString(index))
            }.joinToString()
            val keyPools = ui.providerParity.optJSONObject("key_pools")
            WarmStatusCard(
                "Provider parity",
                if (ui.providerParity.optBoolean("paid_provider_opt_in")) "Paid opt-in enabled" else "Paid opt-in disabled",
                "Fallback: ${fallbackNames.ifBlank { "none" }}; key pools: ${keyPools?.length() ?: 0}",
            )
        }
        val summary = ui.providerRegistry.optJSONObject("summary")
        if (summary != null) {
            item {
                WarmStatusCard(
                    "Registry summary",
                    "${summary.optInt("auto_routable_count", 0)} auto-routable of ${summary.optInt("provider_count", 0)} providers",
                    "Schema v${summary.optInt("schema_version", 0)} · ${summary.optInt("migrations", 0)} migrations",
                )
            }
        }
        val health = ui.providerHealth
        if (health.length() == 0) item { WarmEmptyState("No provider health records", "Provider registration is not inference proof.") }
        items(count = health.length()) { index -> itemProviderRecord(health.optJSONObject(index) ?: JSONObject()) }
    }
}

/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
   AGENTS SCREEN
   ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */

@Composable
private fun AgentsScreen() {
    val identities = listOf("Architect", "Senior Developer", "Android Engineer", "Python Engineer", "Testing Engineer", "Security Engineer", "Research Engineer", "Database Engineer", "DevOps Engineer", "Documentation Engineer", "Independent Code Reviewer", "Release Engineer")
    LazyColumn(
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        identities.forEach { identity ->
            item { WarmStatusCard(identity, "Defined profile", "Execution identity and verifier separation require engineering identity acceptance") }
        }
    }
}

/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
   DEVICES SCREEN
   ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */

@Composable
private fun DevicesScreen(ui: AppUiState, viewModel: AppViewModel) {
    val context = LocalContext.current
    val pairing = remember { DevicePairingManager(context) }
    val capabilities = remember { AndroidDeviceCapabilityService(context) }
    val scope = rememberCoroutineScope()
    var hostUrl by rememberSaveable { mutableStateOf(pairing.pairedHost().orEmpty()) }
    var clientId by rememberSaveable { mutableStateOf("mordecai-client") }
    var pairingSecret by rememberSaveable { mutableStateOf("") }
    var pairStatus by rememberSaveable { mutableStateOf(if (pairing.pairedHost() == null) "Not paired" else "Paired") }
    var pendingRootOption by remember { mutableStateOf<JSONObject?>(null) }
    val qrBitmap = remember(hostUrl, pairingSecret) {
        if (hostUrl.isBlank() || pairingSecret.isBlank()) null
        else try {
            pairing.createQr(pairing.pairingQrPayload(hostUrl, pairingSecret), 512)
        } catch (_: Exception) {
            null
        }
    }

    pendingRootOption?.let { option ->
        AlertDialog(
            onDismissRequest = { pendingRootOption = null },
            title = { Text("Confirm ${option.optString("title")}", style = MordecaiTypography.titleSmall) },
            text = { Text("This route may involve irreversible or destructive device changes. Mordecai will remain in research-only mode unless you explicitly approve a separate privileged action.\n\n${option.optString("description")}", style = MordecaiTypeBody) },
            confirmButton = {
                TextButton(onClick = {
                    scope.launch {
                        try {
                            pairStatus = viewModel.confirmRootOption(option.optString("id"))
                        } catch (error: Exception) {
                            pairStatus = "Root confirmation blocked: ${error.message ?: "confirmation failed"}"
                        }
                        pendingRootOption = null
                    }
                }) { Text("I understand the risks") }
            },
            dismissButton = { TextButton(onClick = { pendingRootOption = null }) { Text("Cancel") } },
        )
    }

    LazyColumn(
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        item {
            val contract = ui.dipeReport.optString("contract", "Unavailable")
            val mutation = ui.dipeReport.optBoolean("mutation_performed", false)
            val apk = ui.dipeReport.optJSONObject("apk_analysis")
            val apkStatus = apk?.optString("status")?.ifBlank { "Not requested" } ?: "Not requested"
            WarmStatusCard("Device Intelligence", contract, "APK analysis: $apkStatus; mutation performed: $mutation")
        }
        item { WarmStatusCard("Platform Tools", if (ui.rootPlatformTools.optBoolean("fastboot_available")) "Fastboot available" else "Fastboot unavailable", ui.rootPlatformTools.optJSONArray("connected_fastboot_serials")?.toString() ?: "No serial discovered") }
        item {
            val enabled = ui.rootProcedures.optBoolean("mutation_adapters_enabled")
            val count = ui.rootProcedures.optJSONArray("procedures")?.length() ?: 0
            WarmStatusCard("Root procedures", "$count registered", if (enabled) "Mutation adapter enabled" else "Mutation adapter disabled; physical validation required")
        }
        item { WarmStatusCard("Root access inventory", if (ui.rootOptions.optBoolean("already_rooted")) "Already rooted" else "No verified root", ui.rootOptions.optString("disclaimer", "Inventory not loaded")) }
        item {
            val device = ui.rootAssessment.optJSONObject("device")
            val model = device?.optJSONObject("model")?.optString("value")?.ifBlank { "Unknown" } ?: "Unknown"
            val codename = device?.optJSONObject("device_codename")?.optString("value")?.ifBlank { "Unknown" } ?: "Unknown"
            val patch = device?.optJSONObject("security_patch_level")?.optString("value")?.ifBlank { "Unknown" } ?: "Unknown"
            val kernel = device?.optJSONObject("kernel_version")?.optString("value")?.ifBlank { "Unknown" } ?: "Unknown"
            val selinux = device?.optJSONObject("selinux_status")?.optString("value")?.ifBlank { "Unknown" } ?: "Unknown"
            WarmStatusCard("Device fingerprint", "$model / $codename", "Patch: $patch; kernel: $kernel; SELinux: $selinux")
        }
        item {
            val complete = ui.rootAssessment.optBoolean("complete")
            val modules = ui.rootAssessment.optJSONArray("modules")?.length() ?: 0
            val unresolved = ui.rootAssessment.optJSONArray("unresolved_questions")?.length() ?: 0
            WarmStatusCard(
                "Root assessment",
                if (complete) "Complete" else "Incomplete / $modules modules",
                "$unresolved unresolved items. No mutation performed.",
            )
        }
        ui.rootOptions.optJSONArray("options")?.let { options ->
            for (index in 0 until options.length()) {
                val option = options.optJSONObject(index) ?: continue
                item {
                    WarmCard {
                        Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Text(option.optString("title"), style = MordecaiTypography.titleSmall)
                            Text(option.optString("description"), style = MordecaiTypography.bodySmall)
                            Text("Status: ${option.optString("status")}", style = MordecaiTypeSupporting)
                            Text("Mutations: ${if (option.optBoolean("mutation_allowed")) "Cataloged" else "Disabled"}", style = MordecaiTypeSupporting)
                            WarmTextButton(onClick = { pendingRootOption = option }) { Text("Review and confirm") }
                        }
                    }
                }
            }
        }
        item { WarmStatusCard("ADB devices", ui.adbDevices.optString("stdout", "No adb response"), "Authorized device inventory") }
        item { WarmStatusCard("Android capabilities", capabilities.catalog().size.toString(), "Permission-bound device APIs") }
        capabilities.catalog().forEach { capability ->
            item {
                WarmCard {
                    Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        Text(capability.title, style = MordecaiTypography.titleSmall)
                        Text(capability.description, style = MordecaiTypography.bodySmall)
                        Text("Risk: ${capability.risk.name}", style = MordecaiTypeSupporting)
                        if (capability.risk == AndroidDeviceCapabilityService.Risk.READ) {
                            WarmButton(onClick = {
                                val result = capabilities.read(capability.id)
                                pairStatus = "${capability.title}: ${result.status} - ${result.detail}"
                            }) { Text("Read") }
                        } else {
                            Text("Operator approval required", style = MordecaiTypeSupporting)
                        }
                    }
                }
            }
        }
        item { WarmStatusCard("Paired device", pairStatus, pairing.pairedHost()?.ifBlank { "No host configured" } ?: "No host configured") }
        item {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                WarmOutlinedTextField(value = hostUrl, onValueChange = { hostUrl = it }, modifier = Modifier.fillMaxWidth(), label = { Text("Receiving device HTTPS URL") })
                WarmOutlinedTextField(value = clientId, onValueChange = { clientId = it }, modifier = Modifier.fillMaxWidth(), label = { Text("Client identity") })
                WarmOutlinedTextField(value = pairingSecret, onValueChange = { pairingSecret = it }, modifier = Modifier.fillMaxWidth(), label = { Text("Pairing secret") })
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    WarmButton(onClick = {
                        scope.launch {
                            try {
                                val result = pairing.pair(hostUrl, clientId, pairingSecret)
                                pairStatus = if (result.ok) "Approved" else "Blocked: ${result.detail}"
                            } catch (error: Exception) {
                                pairStatus = "Blocked: ${error.message ?: "pairing failed"}"
                            }
                        }
                    }) { Text("Pair") }
                    WarmTextButton(onClick = {
                        pairing.revokeLocalPairing()
                        pairStatus = "Not paired"
                    }) { Text("Revoke") }
                }
            }
        }
        item {
            if (qrBitmap != null) {
                Image(bitmap = qrBitmap.asImageBitmap(), contentDescription = "Mordecai device pairing QR", modifier = Modifier.fillMaxWidth())
            } else if (hostUrl.isNotBlank() && pairingSecret.isNotBlank()) {
                WarmEmptyState("Pairing QR unavailable", "Use HTTPS or loopback HTTP and a valid address.")
            } else WarmEmptyState("QR pairing", "Enter a receiving HTTPS address and pairing secret to generate a QR payload.")
        }
    }
}

/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
   TASKS SCREEN
   ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */

@Composable
private fun TasksScreen(ui: AppUiState) {
    val tasks = ui.engineeringTasks.optJSONArray("tasks") ?: JSONArray()
    LazyColumn(
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        item { WarmStatusCard("Engineering tasks", tasks.length().toString(), "Persisted task registry") }
        if (tasks.length() == 0) item { WarmEmptyState("No tasks", "Create a coding task from the Coding Workspace.") }
        items(count = tasks.length()) { index ->
            val task = tasks.optJSONObject(index) ?: JSONObject()
            WarmCard {
                Column(modifier = Modifier.padding(12.dp)) {
                    Text(task.optString("title").ifBlank { task.optString("goal", "Engineering task") }, style = MordecaiTypography.titleSmall)
                    Text("Status: ${task.optString("status", "unknown")}", style = MordecaiTypeSupporting)
                    Text("Phase: ${task.optString("phase", "unknown")}", style = MordecaiTypeSupporting)
                }
            }
        }
    }
}

/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
   DIAGNOSTICS SCREEN
   ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */

@Composable
private fun DiagnosticsScreen(ui: AppUiState) {
    LazyColumn(
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        item { WarmStatusCard("Backend", if (ui.health.optString("status") == "ok") "Healthy" else "Unavailable", ui.health.toString(2)) }
        item { WarmStatusCard("Plugin", ui.pluginDiagnostics.optString("bundle", "Unknown"), ui.pluginDiagnostics.optString("version", "Unknown version")) }
        item { WarmStatusCard("Tool manifest", ui.toolManifest.optInt("tool_count", 0).toString(), ui.toolManifest.optString("contract", "tool-manifest")) }
        item { WarmStatusCard("Android environment", ui.toolchainEnvironment.optString("platform", "Unknown"), ui.toolchainEnvironment.toString(2)) }
    }
}

/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
   MODELS SCREEN
   ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */

@Composable
private fun ModelsScreen(ui: AppUiState, viewModel: AppViewModel) {
    LazyColumn(
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        item { WarmStatusCard("Provider route", ui.providerRegistry.optString("preferred_provider").ifBlank { "Unknown" }, ui.providerRegistry.optString("configured_default_provider").ifBlank { "No configured default" }) }
        val providers = ui.providerRegistry.optJSONArray("providers") ?: JSONArray()
        if (providers.length() == 0) item { WarmEmptyState("No registered providers", "Refresh after the backend exposes a provider catalog.") }
        items(count = providers.length()) { index ->
            val provider = providers.optJSONObject(index) ?: JSONObject()
            WarmCard {
                Column(modifier = Modifier.padding(12.dp)) {
                    Text(provider.optString("name", "Provider"), style = MordecaiTypography.titleSmall)
                    Row(modifier = Modifier.fillMaxWidth()) {
                        Text("Type: ${provider.optString("integration_type", "unknown")}", style = MordecaiTypeSupporting)
                        Spacer(modifier = Modifier.width(8.dp))
                        Text("Category: ${provider.optString("category", "unknown")}", style = MordecaiTypeSupporting)
                    }
                    Row(modifier = Modifier.fillMaxWidth()) {
                        Text("Free tier: ${provider.optString("free_tier_classification", "unknown")}", style = MordecaiTypeSupporting)
                        Spacer(modifier = Modifier.width(8.dp))
                        Text("Verification: ${provider.optString("verification_status", "unknown")}", style = MordecaiTypeSupporting)
                        Spacer(modifier = Modifier.width(8.dp))
                        Text("Auto-routable: ${provider.optBoolean("auto_routable")}", style = MordecaiTypeSupporting)
                    }
                    Text("Health: ${provider.optString("health_status", "unknown")} · Enabled: ${provider.optBoolean("enabled")}", style = MordecaiTypeBody)
                    Text("Preferred: ${provider.optBoolean("preferred")}", style = MordecaiTypeSupporting)
                }
            }
        }
        val health = ui.providerHealth
        if (health.length() == 0) item { WarmEmptyState("No provider health records", "The health endpoint returned no persisted records.") }
        items(count = health.length()) { index -> itemProviderRecord(health.optJSONObject(index) ?: JSONObject()) }

        val activeProfile = ui.localModels.optString("active_profile").ifBlank { null }
        val routing = ui.localModels.optString("routing_preference").ifBlank { "automatic" }
        item { WarmStatusCard("Model routing", routing, if (activeProfile == null) "No active profile" else "Active: $activeProfile") }
        item {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.fillMaxWidth()) {
                listOf("local-only", "free", "automatic", "cloud-permitted", "user-selected").forEach { preference ->
                    AssistChip(
                        onClick = { viewModel.setModelRouting(preference, activeProfile) },
                        label = { Text(preference) },
                    )
                }
            }
        }

        val bundles = ui.localModels.optJSONArray("bundles") ?: JSONArray()
        item { WarmStatusCard("Managed model catalog", "${ui.localModels.optJSONArray("assets")?.length() ?: 0} assets", "No model weights are embedded in the APK") }
        if (bundles.length() == 0) item { WarmEmptyState("No model bundles", "Refresh after the backend exposes a local-model catalog.") }
        items(count = bundles.length()) { index ->
            val bundle = bundles.optJSONObject(index) ?: JSONObject()
            val approved = !bundle.optBoolean("requires_operator_approval")
            WarmCard {
                Column(modifier = Modifier.padding(12.dp)) {
                    Text(bundle.optString("display_name"), style = MordecaiTypography.titleSmall)
                    Text(bundle.optString("description"), style = MordecaiTypography.bodySmall)
                    Text("Installed: ${bundle.optInt("installed_assets")}/${bundle.optInt("total_assets")}", style = MordecaiTypeSupporting)
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        WarmButton(
                            onClick = { viewModel.installModelBundle(bundle.optString("bundle_id"), approved) },
                            enabled = bundle.optInt("installed_assets") < bundle.optInt("total_assets") || bundle.optBoolean("requires_operator_approval"),
                        ) { Text("Download") }
                    }
                }
            }
        }

        val assets = ui.localModels.optJSONArray("assets") ?: JSONArray()
        items(count = assets.length()) { index ->
            val asset = assets.optJSONObject(index) ?: JSONObject()
            val checksum = asset.optString("sha256").ifBlank { "SHA-256 unavailable" }
            WarmCard {
                Column(modifier = Modifier.padding(12.dp)) {
                    Text(asset.optString("display_name"), style = MordecaiTypography.titleSmall)
                    Text("${asset.optString("modality")} · ${if (asset.optBoolean("installed")) "installed" else "not installed"}", style = MordecaiTypography.bodySmall)
                    Text(checksum, style = MordecaiTypeSupporting)
                }
            }
        }

        val profiles = ui.localModels.optJSONArray("profiles") ?: JSONArray()
        items(count = profiles.length()) { index ->
            val profile = profiles.optJSONObject(index) ?: JSONObject()
            val name = profile.optString("name")
            if (name.isBlank()) return@items
            WarmCard {
                Column(modifier = Modifier.padding(12.dp)) {
                    Text(name, style = MordecaiTypography.titleSmall)
                    val family = profile.optString("family_id").ifBlank { "legacy profile" }
                    val acceptance = profile.optString("acceptance_status").ifBlank { "configured" }
                    Text("Family: $family · Provider: ${profile.optString("provider")} · ${profile.optString("modality")}", style = MordecaiTypography.bodySmall)
                    Text("Acceptance: $acceptance · Model available: ${profile.optBoolean("model_available")}", style = MordecaiTypeSupporting)
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        WarmTextButton(onClick = { viewModel.activateModel(name) }, enabled = profile.optBoolean("model_available") || profile.optString("provider") == "rule-based") { Text("Activate") }
                        WarmTextButton(onClick = { viewModel.removeModel(name) }) { Text("Remove") }
                    }
                }
            }
        }

        val diagnostics = ui.localModels.optJSONArray("diagnostics") ?: JSONArray()
        if (diagnostics.length() > 0) {
            item {
                WarmCard {
                    Column(modifier = Modifier.padding(12.dp)) {
                        Text("Failure diagnostics", style = MordecaiTypography.titleSmall)
                        for (index in 0 until diagnostics.length()) Text(diagnostics.optString(index), style = MordecaiTypography.bodySmall)
                    }
                }
            }
        }
        item { WarmTextButton(onClick = viewModel::refresh) { Text("Refresh catalog") } }
    }
}

/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
   TOOLS SCREEN
   ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */

@Composable
private fun ToolsScreen(ui: AppUiState) {
    val packages = ui.packageCatalog.optJSONArray("packages") ?: JSONArray()
    LazyColumn(
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        val tools = ui.toolManifest.optJSONArray("tools") ?: JSONArray()
        item { WarmStatusCard("Tool manifest", "${tools.length()} tools", ui.toolManifest.optString("contract", "tool-manifest")) }
        item { WarmStatusCard("Package catalog", "${packages.length()} entries", ui.packageCatalog.optString("architecture", "unknown architecture")) }
        items(count = packages.length()) { index ->
            val pkg = packages.optJSONObject(index) ?: JSONObject()
            WarmCard {
                Column(modifier = Modifier.padding(12.dp)) {
                    Text(pkg.optString("name", "Package"), style = MordecaiTypography.titleSmall)
                    Text("${pkg.optString("status", "unknown")} · ${pkg.optString("category", "uncategorized")}", style = MordecaiTypography.bodySmall)
                    Text(pkg.optString("description", "No description"), style = MordecaiTypeSupporting)
                    if (!pkg.optBoolean("install_supported")) Text("Install: blocked until managed runtime is packaged", style = MordecaiTypeSupporting)
                }
            }
        }
        if (tools.length() == 0) item { WarmEmptyState("No tools registered", "The runtime tool manifest is empty or unavailable.") }
        items(count = tools.length()) { index ->
            val tool = tools.optJSONObject(index) ?: JSONObject()
            WarmCard {
                Column(modifier = Modifier.padding(12.dp)) {
                    Text(tool.optString("name").ifBlank { tool.optString("tool") }, style = MordecaiTypography.titleSmall)
                    Text(tool.optString("description").ifBlank { "Registered runtime tool" }, style = MordecaiTypography.bodySmall)
                }
            }
        }
    }
}

/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
   PLUGINS SCREEN
   ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */

@Composable
private fun PluginsScreen(ui: AppUiState) {
    Column(
        modifier = Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        val plugin = ui.pluginDiagnostics
        WarmStatusCard("Plugin bundle", plugin.optString("bundle", "unknown"), "Version ${plugin.optString("version", "unknown")}")
        val healthy = plugin.optBoolean("healthy")
        WarmStatusCard("Read-only diagnostics", if (healthy) "Healthy" else "Blocked or incomplete", plugin.optString("description").ifBlank { "No plugin metadata returned" })
        val mcp = plugin.optJSONObject("mcp")
        if (mcp == null || mcp.length() == 0) WarmEmptyState("No MCP registration", "The plugin manifest does not expose an MCP server.")
        else Text(mcp.toString(2), style = MordecaiTypeSupporting)
        val runtime = ui.pluginRuntime
        val plugins = runtime.optJSONArray("plugins") ?: JSONArray()
        WarmStatusCard("Plugin runtime", "${plugins.length()} discovered", "Hash-pinned approval required; no silent install/update")
        if (plugins.length() == 0) WarmEmptyState("No local plugins discovered", "Only explicit local plugin roots are scanned.")
        else Text(plugins.toString(2), style = MordecaiTypeSupporting)
        val skills = ui.skills.optJSONArray("skills") ?: JSONArray()
        WarmStatusCard("Skills", "${skills.length()} discovered", "Bundled, user and project precedence")
        if (skills.length() > 0) Text(skills.toString(2), style = MordecaiTypeSupporting)
        val errors = plugin.optJSONArray("errors") ?: JSONArray()
        if (errors.length() > 0) {
            WarmCard {
                Column(modifier = Modifier.padding(12.dp)) {
                    for (index in 0 until errors.length()) Text(errors.optString(index), style = MordecaiTypography.bodySmall)
                }
            }
        }
    }
}

/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
   HISTORY SCREEN
   ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */

@Composable
private fun HistoryScreen(ui: AppUiState) {
    LazyColumn(
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        val plans = ui.agentPlans
        val sessions = ui.voiceSessions
        val timelines = ui.timelines
        val events = ui.events
        item { WarmStatusCard("Execution history", "${timelines.length()} timelines", "Persisted runtime execution records") }
        if (plans.length() == 0 && sessions.length() == 0 && timelines.length() == 0 && events.length() == 0) {
            item { WarmEmptyState("No persisted history", "Runtime activity will appear here after backend actions occur.") }
        }
        items(count = plans.length()) { index ->
            val plan = plans.optJSONObject(index) ?: JSONObject()
            WarmCard {
                Column(modifier = Modifier.padding(12.dp)) {
                    Text("Plan ${plan.optString("plan_id", "unknown")}", style = MordecaiTypography.titleSmall)
                    Text(plan.optString("final_response").ifBlank { plan.optString("status", "No response") }, style = MordecaiTypography.bodySmall)
                }
            }
        }
        items(count = sessions.length()) { index ->
            val session = sessions.optJSONObject(index) ?: JSONObject()
            WarmCard {
                Column(modifier = Modifier.padding(12.dp)) {
                    Text("Voice ${session.optString("session_id", "unknown")}", style = MordecaiTypography.titleSmall)
                    Text("Status: ${session.optString("status", "unknown")}", style = MordecaiTypography.bodySmall)
                }
            }
        }
        items(count = timelines.length()) { index ->
            val timeline = timelines.optJSONObject(index) ?: JSONObject()
            WarmCard {
                Column(modifier = Modifier.padding(12.dp)) {
                    Text(timeline.optString("status", "Timeline"), style = MordecaiTypography.titleSmall)
                    Text(timeline.optString("plan_id").ifBlank { timeline.optString("session_id", "No identifiers") }, style = MordecaiTypography.bodySmall)
                }
            }
        }
        items(count = events.length()) { index ->
            val event = events.optJSONObject(index) ?: JSONObject()
            WarmCard {
                Column(modifier = Modifier.padding(12.dp)) {
                    Text(event.optString("event_type").ifBlank { event.optString("type", "Runtime event") }, style = MordecaiTypography.titleSmall)
                    Text(event.optString("summary").ifBlank { event.toString(2) }, style = MordecaiTypography.bodySmall)
                }
            }
        }
    }
}

/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
   SETTINGS SCREEN
   ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */

@Composable
private fun SettingsScreen(shell: ShellState, viewModel: AppViewModel) {
    val context = LocalContext.current
    val ui by viewModel.state.collectAsStateWithLifecycle()
    var localShell by remember(shell) { mutableStateOf(shell) }
    Column(
        modifier = Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        WarmStatusCard("Backend", if (shell.backendReachable) "Online" else "Offline", shell.backendStatusText)

        Text("Assistant identity", style = MordecaiTypeSection)
        AvatarProfileSelector(
            activeProfileId = ui.activeAvatarProfileId,
            profiles = ui.avatarProfiles,
            onSelect = viewModel::selectAvatarProfile,
        )

        Text("Shell behaviour", style = MordecaiTypeSection)
        WarmSettingToggle("Shell service", localShell.shellServiceEnabled) { enabled ->
            viewModel.coordinator.setServiceEnabled(enabled)
            localShell = localShell.copy(shellServiceEnabled = enabled)
        }
        WarmSettingToggle("Wake phrase", localShell.wakeEnabled) { enabled ->
            viewModel.coordinator.setWakeEnabled(enabled)
            localShell = localShell.copy(wakeEnabled = enabled)
        }
        WarmSettingToggle("Lock-screen overlay", localShell.overlayEnabled) { enabled ->
            viewModel.coordinator.setOverlayEnabled(enabled)
            localShell = localShell.copy(overlayEnabled = enabled)
        }
        WarmSettingToggle("Advanced mode", localShell.advancedModeEnabled) { enabled ->
            viewModel.coordinator.setAdvancedMode(enabled)
            localShell = localShell.copy(advancedModeEnabled = enabled)
        }

        WarmButton(
            onClick = { context.startActivity(Intent(context, SettingsActivity::class.java)) },
            modifier = Modifier.fillMaxWidth(),
        ) { Text("Open permissions and provider settings") }
    }
}

/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
   SHARED HELPERS
   ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */

@Composable
private fun itemProviderRecord(record: JSONObject) {
    WarmCard {
        Column(modifier = Modifier.padding(12.dp)) {
            Text(record.optString("provider", "Provider"), style = MordecaiTypography.titleSmall)
            Text("Healthy: ${record.optBoolean("healthy")}", style = MordecaiTypography.bodySmall)
            record.optString("detail").takeIf { it.isNotBlank() }?.let { Text(it, style = MordecaiTypeSupporting) }
        }
    }
}

private fun resourceSummary(ui: AppUiState): String {
    val profiles = ui.localModels.optJSONArray("profiles")?.length() ?: 0
    val tools = ui.toolManifest.optJSONArray("tools")?.length() ?: 0
    return "$profiles local model profiles; $tools runtime tools"
}

private fun currentTaskSummary(ui: AppUiState): String {
    val tasks = ui.engineeringTasks.optJSONArray("tasks") ?: JSONArray()
    if (tasks.length() == 0) return "No active engineering task"
    for (index in 0 until tasks.length()) {
        val task = tasks.optJSONObject(index) ?: continue
        val status = task.optString("status", "unknown")
        if (status !in setOf("completed", "cancelled", "failed")) {
            return task.optString("title").ifBlank { task.optString("goal", task.optString("task_id", "Task")) }
        }
    }
    return "No active engineering task"
}

private fun recentActivitySummary(ui: AppUiState): String {
    if (ui.events.length() == 0) return "No recent persisted events"
    val event = ui.events.optJSONObject(ui.events.length() - 1) ?: JSONObject()
    return event.optString("summary").ifBlank { event.optString("event_type").ifBlank { event.toString(2) } }
}

private fun repoSummary(ui: AppUiState): String {
    val summary = ui.repoSummary.optJSONObject("summary") ?: JSONObject()
    val stats = ui.repoSummary.optJSONObject("stats") ?: JSONObject()
    val files = stats.optInt("files", 0)
    val languages = summary.optJSONArray("languages")?.length() ?: 0
    return "$files indexed files; $languages language groups"
}
