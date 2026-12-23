package ai.mordecai.shell.backend

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.atomic.AtomicLong

/**
 * Paired device backend — health-checks a paired Android device.
 * Command execution requires authenticated device authorization.
 */
class PairedDeviceBackend(
    private val baseUrlProvider: () -> String,
) : ExecutionBackend {

    private val sessionCounter = AtomicLong(0)
    private val sessions = ConcurrentHashMap<String, PairedSession>()

    private data class PairedSession(
        val sessionId: String,
        val status: String = "running",
        val createdAt: String = java.time.Instant.now().toString(),
    )

    override suspend fun health(): RuntimeHealth = withContext(Dispatchers.IO) {
        val baseUrl = baseUrlProvider().trimEnd('/')
        if (baseUrl.isBlank()) return@withContext RuntimeHealth("not_paired", false, "No paired device is configured")
        try {
            val connection = URL("$baseUrl/api/v1/device/health").openConnection() as HttpURLConnection
            connection.connectTimeout = 3000
            connection.readTimeout = 3000
            val body = (if (connection.responseCode in 200..299) connection.inputStream else connection.errorStream)
                ?.bufferedReader()?.use { it.readText() }.orEmpty()
            RuntimeHealth(
                if (connection.responseCode in 200..299) "healthy" else "failed",
                connection.responseCode in 200..299,
                body,
            )
        } catch (error: Exception) {
            RuntimeHealth("unreachable", false, "Paired device unreachable: ${error.message ?: "network failure"}")
        }
    }

    override suspend fun execute(request: CommandRequest): CommandResult = withContext(Dispatchers.IO) {
        // Paired-device command execution requires authenticated device authorization
        CommandResult(
            false,
            null,
            "",
            "Paired-device command execution requires authenticated device authorization",
            "blocked",
        )
    }

    override suspend fun createSession(request: TerminalSessionRequest): TerminalSession {
        val sessionId = "paired-${sessionCounter.incrementAndGet()}"
        val session = PairedSession(sessionId = sessionId)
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
        // In production, this would read from the paired device
        return TerminalOutput(sessionId, session.status, byteArrayOf(), byteArrayOf(), null)
    }

    override suspend fun writeSession(sessionId: String, input: ByteArray) {
        // In production, this would write to the paired device
    }

    override suspend fun resizeSession(sessionId: String, columns: Int, rows: Int) {
        // In production, this would resize on the paired device
    }

    override suspend fun terminateSession(sessionId: String): Boolean {
        return sessions.remove(sessionId) != null
    }
}
