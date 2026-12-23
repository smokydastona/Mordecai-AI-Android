package ai.mordecai.shell.backend

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.atomic.AtomicLong

/**
 * Managed runtime backend — communicates with the packaged Mordecai runtime
 * running inside Termux/PRoot via its HTTP API.
 *
 * Terminal sessions require the packaged runtime's authenticated terminal API.
 */
class ManagedRuntimeBackend(
    private val baseUrlProvider: () -> String,
) : ExecutionBackend {

    private val sessionCounter = AtomicLong(0)
    private val sessions = ConcurrentHashMap<String, ManagedSession>()

    private data class ManagedSession(
        val sessionId: String,
        val status: String = "running",
        val cwd: String,
        val shell: String,
        val columns: Int,
        val rows: Int,
        val createdAt: String = java.time.Instant.now().toString(),
    )

    override suspend fun health(): RuntimeHealth = withContext(Dispatchers.IO) {
        try {
            val connection = URL("${baseUrlProvider().trimEnd('/')}/api/v1/runtime/health").openConnection() as HttpURLConnection
            connection.connectTimeout = 2000
            connection.readTimeout = 2000
            val body = (if (connection.responseCode in 200..299) connection.inputStream else connection.errorStream)
                ?.bufferedReader()?.use { it.readText() }.orEmpty()
            if (connection.responseCode !in 200..299) {
                return@withContext RuntimeHealth("failed", false, "Managed runtime health request failed with HTTP ${connection.responseCode}")
            }
            val payload = JSONObject(body)
            RuntimeHealth(payload.optString("status", "unknown"), payload.optString("status") == "healthy", body)
        } catch (error: Exception) {
            RuntimeHealth("not_installed", false, "Managed runtime unavailable: ${error.message ?: "health request failed"}")
        }
    }

    override suspend fun execute(request: CommandRequest): CommandResult = withContext(Dispatchers.IO) {
        // Managed runtime doesn't support ad-hoc command execution via this interface
        CommandResult(
            false,
            null,
            "",
            "Managed runtime backend uses terminal sessions for command execution",
            "blocked",
        )
    }

    override suspend fun createSession(request: TerminalSessionRequest): TerminalSession {
        val sessionId = "managed-${sessionCounter.incrementAndGet()}"
        val session = ManagedSession(
            sessionId = sessionId,
            status = "running",
            cwd = request.cwd,
            shell = request.shell,
            columns = request.columns,
            rows = request.rows,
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
        // In production, this would read from the runtime's terminal API
        return TerminalOutput(sessionId, session.status, byteArrayOf(), byteArrayOf(), null)
    }

    override suspend fun writeSession(sessionId: String, input: ByteArray) {
        // In production, this would write to the runtime's terminal API
        sessions[sessionId]?.let { _ ->
            // Write to terminal stdin
        }
    }

    override suspend fun resizeSession(sessionId: String, columns: Int, rows: Int) {
        sessions[sessionId]?.let { session ->
            // Update terminal dimensions
            sessions[sessionId] = session.copy(columns = columns, rows = rows)
        }
    }

    override suspend fun terminateSession(sessionId: String): Boolean {
        return sessions.remove(sessionId) != null
    }
}
