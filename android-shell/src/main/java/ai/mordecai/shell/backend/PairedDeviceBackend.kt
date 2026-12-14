package ai.mordecai.shell.backend

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL

class PairedDeviceBackend(
    private val baseUrlProvider: () -> String,
) : ExecutionBackend {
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

    override suspend fun execute(request: CommandRequest): CommandResult = CommandResult(
        false,
        null,
        "",
        "Paired-device command execution requires authenticated device authorization",
        "blocked",
    )

    override suspend fun createSession(request: TerminalSessionRequest): TerminalSession =
        throw UnsupportedOperationException("Paired terminal sessions require authenticated device pairing")

    override suspend fun readSession(sessionId: String): TerminalOutput =
        throw UnsupportedOperationException("Paired terminal session is not authenticated")

    override suspend fun writeSession(sessionId: String, input: ByteArray) =
        throw UnsupportedOperationException("Paired terminal session is not authenticated")

    override suspend fun resizeSession(sessionId: String, columns: Int, rows: Int) =
        throw UnsupportedOperationException("Paired terminal session is not authenticated")

    override suspend fun terminateSession(sessionId: String) = Unit
}
