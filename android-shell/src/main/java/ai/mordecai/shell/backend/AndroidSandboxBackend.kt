package ai.mordecai.shell.backend

import android.content.Context
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.ByteArrayOutputStream
import java.io.File
import java.time.Instant
import java.util.UUID
import java.util.concurrent.ConcurrentHashMap

class AndroidSandboxBackend(
    private val context: Context,
    private val workspaceRoot: File = File(context.filesDir, "mordecai/workspace"),
) : ExecutionBackend {
    private data class SessionRuntime(
        val process: Process,
        val stdout: OutputBuffer,
        val stderr: OutputBuffer,
        val cwd: File,
    )

    private class OutputBuffer {
        private val buffer = ByteArrayOutputStream()
        @Synchronized fun append(bytes: ByteArray) {
            val remaining = MAX_OUTPUT - buffer.size()
            if (remaining <= 0) return
            buffer.write(bytes, 0, minOf(remaining, bytes.size))
        }
        @Synchronized fun snapshot(): ByteArray = buffer.toByteArray()
    }

    private val sessions = ConcurrentHashMap<String, SessionRuntime>()

    init {
        workspaceRoot.mkdirs()
    }

    override suspend fun health(): RuntimeHealth = RuntimeHealth(
        status = "available",
        reachable = true,
        detail = "Android application sandbox available at ${workspaceRoot.absolutePath}",
    )

    override suspend fun execute(request: CommandRequest): CommandResult = withContext(Dispatchers.IO) {
        val cwd = confinedCwd(request.cwd)
        val maxSeconds = request.timeoutSeconds.coerceIn(1, 86400)
        val process = ProcessBuilder(request.argv)
            .directory(cwd)
            .redirectErrorStream(false)
            .apply {
                environment()["HOME"] = context.filesDir.absolutePath
                request.environment.forEach { (key, value) -> environment()[key] = value }
            }
            .start()
        val stdout = process.inputStream.readBytes().take(MAX_OUTPUT).toByteArray()
        val stderr = process.errorStream.readBytes().take(MAX_OUTPUT).toByteArray()
        val completed = process.waitFor(maxSeconds.toLong(), java.util.concurrent.TimeUnit.SECONDS)
        if (!completed) {
            process.destroyForcibly()
            return@withContext CommandResult(false, null, stdout.decodeToString(), "Command timed out", "failed")
        }
        val exit = process.exitValue()
        CommandResult(exit == 0, exit, stdout.decodeToString(), stderr.decodeToString(), if (exit == 0) "completed" else "failed")
    }

    override suspend fun createSession(request: TerminalSessionRequest): TerminalSession = withContext(Dispatchers.IO) {
        val cwd = confinedCwd(request.cwd)
        val shell = if (File(request.shell).isAbsolute) request.shell else "${SYSTEM_SHELL}"
        val shellFile = File(shell)
        if (!shellFile.canExecute()) {
            throw IllegalStateException("Requested shell is unavailable: $shell")
        }
        val process = ProcessBuilder(listOf(shell, "-i"))
            .directory(cwd)
            .redirectErrorStream(false)
            .apply { environment()["TERM"] = "xterm-256color" }
            .start()
        val stdout = OutputBuffer()
        val stderr = OutputBuffer()
        Thread({ process.inputStream.copyTo { stdout.append(it) } }, "mordecai-term-out").start()
        Thread({ process.errorStream.copyTo { stderr.append(it) } }, "mordecai-term-err").start()
        val id = UUID.randomUUID().toString()
        sessions[id] = SessionRuntime(process, stdout, stderr, cwd)
        TerminalSession(id, "running", cwd.absolutePath, shell, request.executionProfile, Instant.now().toString())
    }

    override suspend fun readSession(sessionId: String): TerminalOutput = withContext(Dispatchers.IO) {
        val session = sessions[sessionId] ?: throw IllegalArgumentException("Unknown terminal session")
        val exited = !session.process.isAlive
        TerminalOutput(
            sessionId,
            if (exited) "exited" else "running",
            session.stdout.snapshot(),
            session.stderr.snapshot(),
            if (exited) session.process.exitValue() else null,
        )
    }

    override suspend fun writeSession(sessionId: String, input: ByteArray) = withContext(Dispatchers.IO) {
        val session = sessions[sessionId] ?: throw IllegalArgumentException("Unknown terminal session")
        if (!session.process.isAlive) throw IllegalStateException("Terminal session is not running")
        session.process.outputStream.write(input)
        session.process.outputStream.flush()
    }

    override suspend fun resizeSession(sessionId: String, columns: Int, rows: Int) {
        if (columns !in 20..500 || rows !in 5..300) throw IllegalArgumentException("Invalid terminal dimensions")
        sessions[sessionId] ?: throw IllegalArgumentException("Unknown terminal session")
    }

    override suspend fun terminateSession(sessionId: String) = withContext(Dispatchers.IO) {
        val session = sessions.remove(sessionId) ?: return@withContext
        session.process.destroy()
        if (session.process.isAlive) session.process.destroyForcibly()
    }

    private fun confinedCwd(requested: String): File {
        val candidate = if (requested.isBlank()) workspaceRoot else File(requested)
        val root = workspaceRoot.canonicalFile
        val cwd = (if (candidate.isAbsolute) candidate else File(root, candidate.path)).canonicalFile
        if (cwd != root && !cwd.toPath().startsWith(root.toPath())) {
            throw SecurityException("Working directory escapes the Android sandbox workspace")
        }
        if (!cwd.exists()) cwd.mkdirs()
        if (!cwd.isDirectory) throw SecurityException("Working directory is not a directory")
        return cwd
    }

    private fun java.io.InputStream.copyTo(onBytes: (ByteArray) -> Unit) {
        val buffer = ByteArray(4096)
        var count: Int
        while (read(buffer).also { count = it } != -1) onBytes(buffer.copyOf(count))
    }

    private companion object {
        const val SYSTEM_SHELL = "/system/bin/sh"
        const val MAX_OUTPUT = 10_000_000
    }
}
