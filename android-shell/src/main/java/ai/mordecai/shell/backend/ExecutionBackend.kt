package ai.mordecai.shell.backend

import java.util.concurrent.ConcurrentHashMap

data class RuntimeHealth(
    val status: String,
    val reachable: Boolean,
    val detail: String,
)

data class CommandRequest(
    val argv: List<String>,
    val cwd: String,
    val timeoutSeconds: Int = 3600,
    val environment: Map<String, String> = emptyMap(),
)

data class CommandResult(
    val ok: Boolean,
    val exitCode: Int?,
    val stdout: String,
    val stderr: String,
    val status: String,
)

data class TerminalSessionRequest(
    val cwd: String,
    val shell: String,
    val columns: Int = 100,
    val rows: Int = 30,
    val executionProfile: String,
    val timeoutSeconds: Int = 3600,
)

data class TerminalSession(
    val sessionId: String,
    val status: String,
    val cwd: String,
    val shell: String,
    val executionProfile: String,
    val createdAt: String,
)

data class TerminalOutput(
    val sessionId: String,
    val status: String,
    val stdout: ByteArray,
    val stderr: ByteArray,
    val exitCode: Int? = null,
)

interface ExecutionBackend {
    suspend fun health(): RuntimeHealth
    suspend fun execute(request: CommandRequest): CommandResult
    suspend fun createSession(request: TerminalSessionRequest): TerminalSession
    suspend fun readSession(sessionId: String): TerminalOutput
    suspend fun writeSession(sessionId: String, input: ByteArray)
    suspend fun resizeSession(sessionId: String, columns: Int, rows: Int)
    suspend fun terminateSession(sessionId: String): Boolean
}

object ExecutionBackends {
    val profiles = setOf("android-sandbox", "managed-runtime", "paired-device", "cloud-provider")
}
