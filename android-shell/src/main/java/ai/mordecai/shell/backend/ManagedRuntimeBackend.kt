package ai.mordecai.shell.backend

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL

class ManagedRuntimeBackend(
    private val baseUrlProvider: () -> String,
) : ExecutionBackend {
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

    override suspend fun execute(request: CommandRequest): CommandResult = CommandResult(
        false,
        null,
        "",
        "Managed runtime backend is unavailable until a real packaged Android backend passes the runtime compatibility spike",
        "blocked",
    )

    override suspend fun createSession(request: TerminalSessionRequest): TerminalSession =
        throw UnsupportedOperationException("Managed runtime terminal sessions require the packaged runtime and authenticated terminal API")

    override suspend fun readSession(sessionId: String): TerminalOutput =
        throw UnsupportedOperationException("Managed runtime terminal sessions are not installed")

    override suspend fun writeSession(sessionId: String, input: ByteArray) =
        throw UnsupportedOperationException("Managed runtime terminal sessions are not installed")

    override suspend fun resizeSession(sessionId: String, columns: Int, rows: Int) =
        throw UnsupportedOperationException("Managed runtime terminal sessions are not installed")

    override suspend fun terminateSession(sessionId: String) = Unit
}
