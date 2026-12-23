package ai.mordecai.shell.backend

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.atomic.AtomicLong

/**
 * Cloud provider backend — delegates command execution to a remote HTTP endpoint.
 *
 * Does NOT expose terminal sessions; cloud providers use chat-style APIs.
 */
class CloudProviderBackend(
    private val baseUrlProvider: () -> String,
) : ExecutionBackend {

    private val sessionCounter = AtomicLong(0)
    private val sessions = ConcurrentHashMap<String, CloudSession>()

    private data class CloudSession(
        val sessionId: String,
        val status: String = "running",
        val createdAt: String = java.time.Instant.now().toString(),
    )

    override suspend fun health(): RuntimeHealth = withContext(Dispatchers.IO) {
        val baseUrl = baseUrlProvider().trimEnd('/')
        val status = if (baseUrl == DEFAULT_BASE_URL) "local-backend" else "configured"
        try {
            val connection = URL("$baseUrl/health").openConnection() as HttpURLConnection
            connection.requestMethod = "GET"
            connection.connectTimeout = 2000
            connection.readTimeout = 2000
            connection.inputStream.bufferedReader().use { _ ->
                RuntimeHealth(status, true, "Cloud provider reachable")
            }
        } catch (error: Exception) {
            RuntimeHealth(status, false, "Cloud provider unreachable: ${error.message ?: "network failure"}")
        }
    }

    override suspend fun execute(request: CommandRequest): CommandResult = withContext(Dispatchers.IO) {
        val prompt = request.environment["prompt"] ?: request.argv.joinToString(" ")
        try {
            val connection = URL("${baseUrlProvider().trimEnd('/')}/api/chat").openConnection() as HttpURLConnection
            connection.requestMethod = "POST"
            connection.connectTimeout = 5000
            connection.readTimeout = request.timeoutSeconds.coerceIn(1, 86400) * 1000
            connection.doOutput = true
            connection.setRequestProperty("Content-Type", "application/json")
            connection.outputStream.use { it.write(JSONObject().put("message", prompt).toString().toByteArray()) }
            val body = (if (connection.responseCode in 200..299) connection.inputStream else connection.errorStream)
                ?.bufferedReader()?.use { it.readText() }.orEmpty()
            if (connection.responseCode !in 200..299) {
                CommandResult(false, connection.responseCode, "", body, "failed")
            } else {
                val payload = JSONObject(body)
                CommandResult(true, 0, payload.optString("reply"), "", "completed")
            }
        } catch (error: Exception) {
            CommandResult(false, null, "", error.message ?: "Cloud provider request failed", "failed")
        }
    }

    override suspend fun createSession(request: TerminalSessionRequest): TerminalSession {
        val sessionId = "cloud-${sessionCounter.incrementAndGet()}"
        val session = CloudSession(
            sessionId = sessionId,
            status = "running",
        )
        sessions[sessionId] = session
        return TerminalSession(
            sessionId = sessionId,
            status = "running",
            cwd = request.cwd,
            shell = request.shell,
            executionProfile = request.executionProfile,
            createdAt = session.createdAt,
        )
    }

    override suspend fun readSession(sessionId: String): TerminalOutput {
        val session = sessions[sessionId]
            ?: return TerminalOutput(sessionId, "not_found", byteArrayOf(), byteArrayOf(), -1)
        if (session.status != "running") {
            return TerminalOutput(sessionId, session.status, byteArrayOf(), byteArrayOf(), 0)
        }
        // Cloud sessions are chat-based; no stdout/stderr stream
        return TerminalOutput(sessionId, "running", byteArrayOf(), "Cloud provider sessions use chat API, not terminal streams.".toByteArray(), null)
    }

    override suspend fun writeSession(sessionId: String, input: ByteArray) {
        sessions[sessionId]?.let { session ->
            if (session.status == "running") {
                // For cloud providers, writing would translate to chat message
                // This is a no-op; use execute() with prompt instead
            }
        }
    }

    override suspend fun resizeSession(sessionId: String, columns: Int, rows: Int) {
        // Cloud sessions don't have terminal dimensions
    }

    override suspend fun terminateSession(sessionId: String): Boolean {
        return sessions.remove(sessionId) != null
    }

    companion object {
        const val DEFAULT_BASE_URL = "http://127.0.0.1:8000"
    }
}
