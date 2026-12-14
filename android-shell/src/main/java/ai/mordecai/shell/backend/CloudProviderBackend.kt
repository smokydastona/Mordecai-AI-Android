package ai.mordecai.shell.backend

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL

class CloudProviderBackend(
    private val baseUrlProvider: () -> String,
) : ExecutionBackend {
    override suspend fun health(): RuntimeHealth = RuntimeHealth(
        status = if (baseUrlProvider().trimEnd('/') == ShellBackendClient.DEFAULT_BASE_URL) "local-backend" else "configured",
        reachable = false,
        detail = "Cloud provider health is provider-specific; use provider diagnostics",
    )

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

    override suspend fun createSession(request: TerminalSessionRequest): TerminalSession =
        throw UnsupportedOperationException("Cloud providers do not expose terminal sessions")

    override suspend fun readSession(sessionId: String): TerminalOutput =
        throw UnsupportedOperationException("Cloud providers do not expose terminal sessions")

    override suspend fun writeSession(sessionId: String, input: ByteArray) =
        throw UnsupportedOperationException("Cloud providers do not expose terminal sessions")

    override suspend fun resizeSession(sessionId: String, columns: Int, rows: Int) =
        throw UnsupportedOperationException("Cloud providers do not expose terminal sessions")

    override suspend fun terminateSession(sessionId: String) = Unit
}
