package ai.mordecai.shell.ui

import ai.mordecai.shell.backend.ShellBackendClient
import org.json.JSONArray
import org.json.JSONObject

interface ShellRepository {
    suspend fun health(): JSONObject
    suspend fun status(): JSONObject
    suspend fun chat(message: String, profileId: String? = null, sessionId: String? = null): JSONObject
    suspend fun avatar(): JSONObject
    suspend fun avatarProfiles(): JSONObject
    suspend fun selectAvatarProfile(profileId: String): JSONObject
    suspend fun providerRegistry(): JSONObject
    suspend fun providerHealth(): JSONArray
    suspend fun providerParity(): JSONObject
    suspend fun skillsCatalog(): JSONObject
    suspend fun pluginRuntime(): JSONObject
    suspend fun localModels(): JSONObject
    suspend fun localModelInstall(assetIds: List<String>, bundleId: String? = null, acknowledge: Boolean = false): JSONObject
    suspend fun localModelActivate(profileName: String): JSONObject
    suspend fun localModelRemove(profileName: String): JSONObject
    suspend fun localModelRouting(preference: String, selectedProfile: String? = null): JSONObject
    suspend fun events(limit: Int = 50): JSONArray
    suspend fun engineeringTasks(): JSONObject
    suspend fun engineeringTaskEvents(taskId: String): JSONObject
    suspend fun engineeringTaskCreate(goal: String): JSONObject
    suspend fun engineeringTaskRun(taskId: String): JSONObject
    suspend fun engineeringTaskAction(taskId: String, action: String): JSONObject
    suspend fun engineeringTaskVerify(taskId: String): JSONObject
    suspend fun repoSummary(): JSONObject
    suspend fun toolManifest(): JSONObject
    suspend fun packageCatalog(): JSONObject
    suspend fun pluginDiagnostics(): JSONObject
    suspend fun androidToolchainEnvironment(): JSONObject
    suspend fun androidToolchainProject(): JSONObject
    suspend fun adbDevices(): JSONObject
    suspend fun rootOptions(): JSONObject
    suspend fun rootAssessment(): JSONObject
    suspend fun dipeReport(): JSONObject
    suspend fun rootPlatformTools(): JSONObject
    suspend fun rootProcedures(): JSONObject
    suspend fun confirmRootOption(optionId: String): JSONObject
    suspend fun gradleTask(task: String): JSONObject
    suspend fun agentPlans(): JSONArray
    suspend fun voiceSessions(): JSONArray
    suspend fun runtimeTimelines(): JSONArray
    suspend fun gitStatus(): JSONObject
}

class HttpShellRepository(
    private val client: ShellBackendClient,
) : ShellRepository {
    override suspend fun health(): JSONObject = client.getJson("/health")
    override suspend fun status(): JSONObject = client.getJson("/api/status")
    override suspend fun chat(message: String, profileId: String?, sessionId: String?): JSONObject {
        val payload = JSONObject().put("message", message)
        if (!profileId.isNullOrBlank()) payload.put("profile_id", profileId)
        if (!sessionId.isNullOrBlank()) payload.put("session_id", sessionId)
        return client.postJsonSnapshot("/api/chat", payload)
    }
    override suspend fun avatar(): JSONObject = client.getJson("/api/avatar")
    override suspend fun avatarProfiles(): JSONObject = client.getJson("/api/avatar/profiles")
    override suspend fun selectAvatarProfile(profileId: String): JSONObject =
        client.postJsonSnapshot("/api/avatar/profile", JSONObject().put("profile_id", profileId))
    override suspend fun providerRegistry(): JSONObject = client.getJson("/api/runtime/provider-registry")
    override suspend fun providerHealth(): JSONArray = client.getJsonArray("/api/runtime/provider-health")
    override suspend fun providerParity(): JSONObject = client.getJson("/api/runtime/provider-parity")
    override suspend fun skillsCatalog(): JSONObject = client.getJson("/api/skills")
    override suspend fun pluginRuntime(): JSONObject = client.getJson("/api/plugins/runtime")
    override suspend fun localModels(): JSONObject = client.getJson("/api/local-models")
    override suspend fun localModelInstall(assetIds: List<String>, bundleId: String?, acknowledge: Boolean): JSONObject {
        val payload = JSONObject().put("asset_ids", org.json.JSONArray(assetIds)).put("acknowledge_operator_approval", acknowledge)
        if (!bundleId.isNullOrBlank()) payload.put("bundle_id", bundleId)
        return client.postJsonSnapshot("/api/local-models/install", payload)
    }
    override suspend fun localModelActivate(profileName: String): JSONObject =
        client.postJsonSnapshot("/api/local-models/activate", JSONObject().put("profile_name", profileName))
    override suspend fun localModelRemove(profileName: String): JSONObject =
        client.postJsonSnapshot("/api/local-models/remove", JSONObject().put("profile_name", profileName))
    override suspend fun localModelRouting(preference: String, selectedProfile: String?): JSONObject {
        val payload = JSONObject().put("preference", preference)
        if (!selectedProfile.isNullOrBlank()) payload.put("selected_profile", selectedProfile)
        return client.postJsonSnapshot("/api/local-models/routing", payload)
    }
    override suspend fun events(limit: Int): JSONArray = client.getJsonArray("/api/events?limit=$limit")
    override suspend fun engineeringTasks(): JSONObject = client.getJson("/api/engineering/tasks")
    override suspend fun engineeringTaskEvents(taskId: String): JSONObject =
        client.getJson("/api/engineering/tasks/$taskId/events")
    override suspend fun engineeringTaskCreate(goal: String): JSONObject =
        client.postJsonSnapshot("/api/engineering/tasks", JSONObject().put("goal", goal))
    override suspend fun engineeringTaskRun(taskId: String): JSONObject =
        client.postJsonSnapshot("/api/engineering/tasks/$taskId/run", JSONObject())
    override suspend fun engineeringTaskAction(taskId: String, action: String): JSONObject =
        client.postJsonSnapshot("/api/engineering/tasks/$taskId/$action", JSONObject())
    override suspend fun engineeringTaskVerify(taskId: String): JSONObject =
        client.postJsonSnapshot("/api/engineering/tasks/$taskId/verify", JSONObject())
    override suspend fun repoSummary(): JSONObject = client.getJson("/api/engineering/repo/summary")
    override suspend fun toolManifest(): JSONObject = client.getJson("/api/runtime/tool-manifest")
    override suspend fun packageCatalog(): JSONObject = client.getJson("/api/v1/packages/catalog")
    override suspend fun pluginDiagnostics(): JSONObject = client.getJson("/api/plugins/diagnostics")
    override suspend fun androidToolchainEnvironment(): JSONObject = client.getJson("/api/android/toolchain/environment")
    override suspend fun androidToolchainProject(): JSONObject = client.getJson("/api/android/toolchain/project")
    override suspend fun adbDevices(): JSONObject = client.getJson("/api/android/toolchain/adb/devices")
    override suspend fun rootOptions(): JSONObject = client.getJson("/api/android/root/options")
    override suspend fun rootAssessment(): JSONObject = client.getJson("/api/android/root/assessment")
    override suspend fun dipeReport(): JSONObject = client.getJson("/api/android/dipe/report")
    override suspend fun rootPlatformTools(): JSONObject = client.getJson("/api/android/root/platform-tools")
    override suspend fun rootProcedures(): JSONObject = client.getJson("/api/android/root/procedures")
    override suspend fun confirmRootOption(optionId: String): JSONObject =
        client.postJsonSnapshot("/api/android/root/confirm", JSONObject()
            .put("option_id", optionId)
            .put("understood_risk", true))
    override suspend fun gradleTask(task: String): JSONObject =
        client.postJsonSnapshot("/api/android/toolchain/gradle", JSONObject().put("task", task).put("timeout_seconds", 600))
    override suspend fun agentPlans(): JSONArray = client.getJsonArray("/api/agent/plans")
    override suspend fun voiceSessions(): JSONArray = client.getJsonArray("/api/voice/sessions")
    override suspend fun runtimeTimelines(): JSONArray = client.getJsonArray("/api/runtime/timelines?limit=100")
    override suspend fun gitStatus(): JSONObject = client.getJson("/api/git/status")
}
