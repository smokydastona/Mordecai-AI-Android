package ai.mordecai.shell.ui

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import ai.mordecai.shell.coordinator.ShellCoordinator
import ai.mordecai.shell.state.ShellState
import ai.mordecai.shell.update.UpdateManager
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import org.json.JSONArray
import org.json.JSONObject
import java.util.UUID
import android.content.Context

data class ChatMessage(
    val messageId: String,
    val role: String,
    val text: String,
    val profileId: String = "mordecai",
    val expressionId: String = "neutral",
    val timestamp: Long = System.currentTimeMillis(),
)

data class AppUiState(
    val loading: Boolean = true,
    val error: String? = null,
    val health: JSONObject = JSONObject(),
    val status: JSONObject = JSONObject(),
    val providerRegistry: JSONObject = JSONObject(),
    val providerHealth: JSONArray = JSONArray(),
    val providerParity: JSONObject = JSONObject(),
    val skills: JSONObject = JSONObject(),
    val pluginRuntime: JSONObject = JSONObject(),
    val localModels: JSONObject = JSONObject(),
    val events: JSONArray = JSONArray(),
    val engineeringTasks: JSONObject = JSONObject(),
    val repoSummary: JSONObject = JSONObject(),
    val toolManifest: JSONObject = JSONObject(),
    val packageCatalog: JSONObject = JSONObject(),
    val pluginDiagnostics: JSONObject = JSONObject(),
    val toolchainEnvironment: JSONObject = JSONObject(),
    val toolchainProject: JSONObject = JSONObject(),
    val adbDevices: JSONObject = JSONObject(),
    val rootOptions: JSONObject = JSONObject(),
    val rootAssessment: JSONObject = JSONObject(),
    val dipeReport: JSONObject = JSONObject(),
    val rootPlatformTools: JSONObject = JSONObject(),
    val rootProcedures: JSONObject = JSONObject(),
    val agentPlans: JSONArray = JSONArray(),
    val voiceSessions: JSONArray = JSONArray(),
    val timelines: JSONArray = JSONArray(),
    val gitStatus: JSONObject = JSONObject(),
    val chatMessages: List<ChatMessage> = emptyList(),
    val chatDraft: String = "",
    val activeAvatarProfileId: String = "mordecai",
    val avatarProfiles: JSONArray = JSONArray(),
    val avatar: JSONObject = JSONObject(),
    val codeActionOutput: String = "",
    val updateWarning: String? = null,
)

class AppViewModel(
    application: Application,
    val coordinator: ShellCoordinator,
    private val repository: ShellRepository,
) : AndroidViewModel(application) {
    private val prefs = application.getSharedPreferences("mordecai-shell-prefs", Context.MODE_PRIVATE)
    private val activeProfilePref = "assistant_avatar_profile"
    private val chatHistoryPref = "assistant_chat_history"
    private val _state = MutableStateFlow(
        AppUiState(
            activeAvatarProfileId = prefs.getString(activeProfilePref, "mordecai") ?: "mordecai",
            chatMessages = loadChatHistory(),
        ),
    )
    val state: StateFlow<AppUiState> = _state.asStateFlow()
    val shellState: StateFlow<ShellState> = coordinator.state

    init {
        viewModelScope.launch(Dispatchers.IO) {
            try {
                val result = UpdateManager.create(application).checkForUpdate()
                val warning = when (result) {
                    is UpdateManager.CheckResult.Available -> "Update available: ${result.manifest.versionName} (${result.manifest.versionCode})"
                    is UpdateManager.CheckResult.Blocked -> "Update check unavailable: ${result.reason}"
                    is UpdateManager.CheckResult.NoUpdate -> null
                }
                _state.value = _state.value.copy(updateWarning = warning)
            } catch (_: Exception) {
                _state.value = _state.value.copy(updateWarning = "Update check unavailable")
            }
        }
        refresh()
    }

    fun refresh() {
        viewModelScope.launch {
            _state.value = _state.value.copy(loading = true, error = null)
            val failures = mutableListOf<String>()
            suspend fun <T> load(label: String, block: suspend () -> T, apply: (T) -> Unit) {
                try {
                    apply(block())
                } catch (error: Exception) {
                    failures += "$label: ${error.message ?: "request failed"}"
                }
            }
            load("Health", { repository.health() }) { _state.value = _state.value.copy(health = it) }
            load("Status", { repository.status() }) { _state.value = _state.value.copy(status = it) }
            load("Avatar", { repository.avatar() }) { _state.value = _state.value.copy(avatar = it) }
            load("Avatar profiles", { repository.avatarProfiles() }) {
                val active = it.optString("active_profile").ifBlank { _state.value.activeAvatarProfileId }
                _state.value = _state.value.copy(
                    avatarProfiles = it.optJSONArray("profiles") ?: JSONArray(),
                    activeAvatarProfileId = active,
                )
            }
            load("Provider registry", { repository.providerRegistry() }) { _state.value = _state.value.copy(providerRegistry = it) }
            load("Provider health", { repository.providerHealth() }) { _state.value = _state.value.copy(providerHealth = it) }
            load("Provider parity", { repository.providerParity() }) { _state.value = _state.value.copy(providerParity = it) }
            load("Skills", { repository.skillsCatalog() }) { _state.value = _state.value.copy(skills = it) }
            load("Plugin runtime", { repository.pluginRuntime() }) { _state.value = _state.value.copy(pluginRuntime = it) }
            load("Local models", { repository.localModels() }) { _state.value = _state.value.copy(localModels = it) }
            load("Events", { repository.events() }) { _state.value = _state.value.copy(events = it) }
            load("Engineering tasks", { repository.engineeringTasks() }) { _state.value = _state.value.copy(engineeringTasks = it) }
            load("Repository summary", { repository.repoSummary() }) { _state.value = _state.value.copy(repoSummary = it) }
            load("Tool manifest", { repository.toolManifest() }) { _state.value = _state.value.copy(toolManifest = it) }
            load("Package catalog", { repository.packageCatalog() }) { _state.value = _state.value.copy(packageCatalog = it) }
            load("Plugin diagnostics", { repository.pluginDiagnostics() }) { _state.value = _state.value.copy(pluginDiagnostics = it) }
            load("Android environment", { repository.androidToolchainEnvironment() }) { _state.value = _state.value.copy(toolchainEnvironment = it) }
            load("Android project", { repository.androidToolchainProject() }) { _state.value = _state.value.copy(toolchainProject = it) }
            load("ADB devices", { repository.adbDevices() }) { _state.value = _state.value.copy(adbDevices = it) }
            load("Root access options", { repository.rootOptions() }) { _state.value = _state.value.copy(rootOptions = it) }
            load("Root assessment", { repository.rootAssessment() }) { _state.value = _state.value.copy(rootAssessment = it) }
            load("Device Intelligence", { repository.dipeReport() }) { _state.value = _state.value.copy(dipeReport = it) }
            load("Root platform tools", { repository.rootPlatformTools() }) { _state.value = _state.value.copy(rootPlatformTools = it) }
            load("Root procedures", { repository.rootProcedures() }) { _state.value = _state.value.copy(rootProcedures = it) }
            load("Agent plans", { repository.agentPlans() }) { _state.value = _state.value.copy(agentPlans = it) }
            load("Voice sessions", { repository.voiceSessions() }) { _state.value = _state.value.copy(voiceSessions = it) }
            load("Timelines", { repository.runtimeTimelines() }) { _state.value = _state.value.copy(timelines = it) }
            load("Git status", { repository.gitStatus() }) { _state.value = _state.value.copy(gitStatus = it) }
            _state.value = _state.value.copy(
                loading = false,
                error = failures.firstOrNull(),
            )
            coordinator.refreshState()
        }
    }

    fun installModelBundle(bundleId: String, acknowledge: Boolean = false) {
        viewModelScope.launch {
            try {
                val result = repository.localModelInstall(emptyList(), bundleId, acknowledge)
                val skipped = result.optJSONArray("skipped_assets")?.length() ?: 0
                _state.value = _state.value.copy(error = null, codeActionOutput = if (skipped > 0) "Model bundle already installed" else "Model bundle installation completed")
                refresh()
            } catch (error: Exception) {
                _state.value = _state.value.copy(error = "Model install failed: ${error.message ?: "unknown failure"}")
            }
        }
    }

    fun activateModel(profileName: String) {
        viewModelScope.launch {
            try {
                val result = repository.localModelActivate(profileName)
                val diagnostic = result.optJSONArray("diagnostics")?.optString(0) ?: ""
                _state.value = _state.value.copy(error = if (result.optBoolean("ok")) null else diagnostic.ifBlank { null }, codeActionOutput = diagnostic)
                refresh()
            } catch (error: Exception) {
                _state.value = _state.value.copy(error = "Activate model failed: ${error.message ?: "unknown failure"}")
            }
        }
    }

    fun removeModel(profileName: String) {
        viewModelScope.launch {
            try {
                val result = repository.localModelRemove(profileName)
                val diagnostic = result.optJSONArray("diagnostics")?.optString(0) ?: ""
                _state.value = _state.value.copy(error = if (result.optBoolean("ok")) null else diagnostic.ifBlank { null }, codeActionOutput = diagnostic)
                refresh()
            } catch (error: Exception) {
                _state.value = _state.value.copy(error = "Remove model failed: ${error.message ?: "unknown failure"}")
            }
        }
    }

    fun setModelRouting(preference: String, selectedProfile: String? = null) {
        viewModelScope.launch {
            try {
                val result = repository.localModelRouting(preference, selectedProfile)
                val diagnostic = result.optJSONArray("diagnostics")?.optString(0) ?: ""
                _state.value = _state.value.copy(error = if (result.optBoolean("ok")) null else diagnostic.ifBlank { null }, codeActionOutput = diagnostic)
                refresh()
            } catch (error: Exception) {
                _state.value = _state.value.copy(error = "Routing update failed: ${error.message ?: "unknown failure"}")
            }
        }
    }

    fun runRootAssessment() {
        viewModelScope.launch {
            try {
                val report = repository.rootAssessment()
                _state.value = _state.value.copy(error = null, rootAssessment = report)
            } catch (error: Exception) {
                _state.value = _state.value.copy(error = "Root assessment blocked: ${error.message ?: "unknown failure"}")
            }
        }
    }

    suspend fun confirmRootOption(optionId: String): String {
        return try {
            val result = repository.confirmRootOption(optionId)
            val message = result.optString("message", "Risk acknowledgment recorded")
            _state.value = _state.value.copy(error = null, codeActionOutput = message)
            message
        } catch (error: Exception) {
            val message = "Root confirmation blocked: ${error.message ?: "unknown failure"}"
            _state.value = _state.value.copy(error = message)
            message
        }
    }

    fun setChatDraft(value: String) {
        _state.value = _state.value.copy(chatDraft = value)
    }

    fun sendChat() {
        val message = _state.value.chatDraft.trim()
        if (message.isEmpty()) return
        val profileId = _state.value.activeAvatarProfileId
        val updated = _state.value.chatMessages + ChatMessage(
            messageId = UUID.randomUUID().toString(),
            role = "user",
            text = message,
            profileId = profileId,
            expressionId = "neutral",
        )
        _state.value = _state.value.copy(chatMessages = updated, chatDraft = "", loading = true)
        persistChatHistory(updated)
        viewModelScope.launch {
            try {
                val response = repository.chat(message, profileId, "$profileId-chat")
                val reply = response.optString("reply").ifBlank { "Backend returned no reply." }
                val provider = response.optString("provider").ifBlank { null }
                val text = if (provider == null) reply else "$reply\n\nProvider: $provider"
                val returnedProfile = response.optString("profile_id").ifBlank { profileId }
                val expression = response.optString("avatar_emotion").ifBlank { "neutral" }
                val messages = _state.value.chatMessages + ChatMessage(
                    messageId = response.optString("task_id").ifBlank { UUID.randomUUID().toString() },
                    role = "assistant",
                    text = text,
                    profileId = returnedProfile,
                    expressionId = expression,
                )
                _state.value = _state.value.copy(
                    chatMessages = messages,
                    loading = false,
                    error = null,
                )
                persistChatHistory(messages)
            } catch (error: Exception) {
                _state.value = _state.value.copy(
                    loading = false,
                    error = "Chat: ${error.message ?: "request failed"}",
                )
            }
        }
    }

    fun createEngineeringTask(goal: String) {
        if (goal.isBlank()) return
        runCodeAction("Creating task") { repository.engineeringTaskCreate(goal) }
    }

    fun runEngineeringTask(taskId: String) {
        runCodeAction("Running task $taskId") { repository.engineeringTaskRun(taskId) }
    }

    fun verifyEngineeringTask(taskId: String) {
        runCodeAction("Verifying task $taskId") { repository.engineeringTaskVerify(taskId) }
    }

    fun runGradleTask(task: String) {
        runCodeAction("Running $task") { repository.gradleTask(task) }
    }

    fun engineeringTaskAction(taskId: String, action: String) {
        runCodeAction("$action task $taskId") { repository.engineeringTaskAction(taskId, action) }
    }

    private fun runCodeAction(label: String, block: suspend () -> JSONObject) {
        viewModelScope.launch {
            _state.value = _state.value.copy(codeActionOutput = "$label...", loading = true)
            try {
                val result = block()
                _state.value = _state.value.copy(codeActionOutput = result.toString(2), loading = false, error = null)
                refresh()
            } catch (error: Exception) {
                _state.value = _state.value.copy(
                    codeActionOutput = "$label failed: ${error.message ?: "request failed"}",
                    loading = false,
                    error = "Code: ${error.message ?: "request failed"}",
                )
            }
        }
    }

    fun selectAvatarProfile(profileId: String) {
        if (profileId !in setOf("mordecai", "morticia")) return
        viewModelScope.launch {
            try {
                val result = repository.selectAvatarProfile(profileId)
                val selected = result.optString("profile_id").ifBlank { profileId }
                prefs.edit().putString(activeProfilePref, selected).apply()
                _state.value = _state.value.copy(
                    activeAvatarProfileId = selected,
                    avatar = result,
                    error = null,
                )
            } catch (error: Exception) {
                _state.value = _state.value.copy(error = "Avatar profile: ${error.message ?: "selection failed"}")
            }
        }
    }

    private fun persistChatHistory(messages: List<ChatMessage>) {
        val payload = JSONArray()
        messages.takeLast(200).forEach { message ->
            payload.put(
                JSONObject()
                    .put("message_id", message.messageId)
                    .put("role", message.role)
                    .put("text", message.text)
                    .put("profile_id", message.profileId.ifBlank { "mordecai" })
                    .put("expression_id", message.expressionId.ifBlank { "neutral" })
                    .put("timestamp", message.timestamp),
            )
        }
        prefs.edit().putString(chatHistoryPref, payload.toString()).apply()
    }

    private fun loadChatHistory(): List<ChatMessage> {
        val raw = prefs.getString(chatHistoryPref, null) ?: return emptyList()
        return try {
            val payload = JSONArray(raw)
            buildList {
                for (index in 0 until payload.length()) {
                    val item = payload.optJSONObject(index) ?: continue
                    add(
                        ChatMessage(
                            messageId = item.optString("message_id").ifBlank { UUID.randomUUID().toString() },
                            role = item.optString("role"),
                            text = item.optString("text"),
                            profileId = item.optString("profile_id").ifBlank { "mordecai" },
                            expressionId = item.optString("expression_id").ifBlank { "neutral" },
                            timestamp = item.optLong("timestamp", System.currentTimeMillis()),
                        ),
                    )
                }
            }
        } catch (_: Exception) {
            emptyList()
        }
    }

    companion object {
        fun factory(application: Application, coordinator: ShellCoordinator, repository: ShellRepository): ViewModelProvider.Factory =
            object : ViewModelProvider.Factory {
                override fun <T : ViewModel> create(modelClass: Class<T>): T {
                    @Suppress("UNCHECKED_CAST")
                    return AppViewModel(application, coordinator, repository) as T
                }
            }
    }
}
