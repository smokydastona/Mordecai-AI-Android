package ai.mordecai.shell.backend

import android.content.Context
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.IOException
import java.io.InputStream
import java.time.Instant
import java.util.UUID
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicReference

internal const val MAX_OUTPUT_BYTES = 10_000_000

internal class BoundedOutputBuffer {
    private val buffer = ByteArrayOutputStream()

    @Synchronized
    fun append(bytes: ByteArray, length: Int) {
        val remaining = MAX_OUTPUT_BYTES - buffer.size()
        if (remaining > 0) buffer.write(bytes, 0, minOf(remaining, length))
    }

    @Synchronized
    fun snapshot(): ByteArray = buffer.toByteArray()
}

internal object ProcessOutputCapture {
    private const val DRAIN_GRACE_MILLIS = 1_000L

    private data class Drain(
        val thread: Thread,
        val failure: AtomicReference<IOException?>,
    )

    fun capture(process: Process, timeoutSeconds: Int): CommandResult {
        val stdout = BoundedOutputBuffer()
        val stderr = BoundedOutputBuffer()
        val stdoutStream = process.inputStream
        val stderrStream = process.errorStream
        val stdoutDrain = startDrain("mordecai-command-out", stdoutStream, stdout)
        val stderrDrain = startDrain("mordecai-command-err", stderrStream, stderr)
        try {
            val completed = process.waitFor(timeoutSeconds.toLong(), TimeUnit.SECONDS)
            val terminatedAfterTimeout = if (completed) {
                true
            } else {
                process.destroyForcibly()
                process.waitFor(DRAIN_GRACE_MILLIS, TimeUnit.MILLISECONDS)
            }

            val drainExpired = !joinDrains(listOf(stdoutDrain, stderrDrain))
            var readersFinished = !drainExpired
            if (drainExpired) {
                closeStream(stdoutStream, stdoutDrain.failure)
                closeStream(stderrStream, stderrDrain.failure)
                stdoutDrain.thread.interrupt()
                stderrDrain.thread.interrupt()
                readersFinished = joinDrains(listOf(stdoutDrain, stderrDrain))
            }

            val stdoutText = stdout.snapshot().decodeToString()
            val stderrText = stderr.snapshot().decodeToString()
            if (!completed) {
                val detail = if (terminatedAfterTimeout) {
                    "Command timed out"
                } else {
                    "Command timed out; process termination could not be confirmed"
                }
                return CommandResult(false, null, stdoutText, detail, "failed")
            }
            val captureFailure = stdoutDrain.failure.get() ?: stderrDrain.failure.get()
            if (captureFailure != null || drainExpired || !readersFinished) {
                val detail = captureFailure?.message ?: "Output streams did not close after the process exited"
                val error = if (stderrText.isEmpty()) detail else "$stderrText\n$detail"
                return CommandResult(false, process.exitValue(), stdoutText, error, "failed")
            }

            val exit = process.exitValue()
            return CommandResult(exit == 0, exit, stdoutText, stderrText, if (exit == 0) "completed" else "failed")
        } catch (interrupted: InterruptedException) {
            process.destroyForcibly()
            closeStream(stdoutStream, stdoutDrain.failure)
            closeStream(stderrStream, stderrDrain.failure)
            stdoutDrain.thread.interrupt()
            stderrDrain.thread.interrupt()
            Thread.currentThread().interrupt()
            throw interrupted
        }
    }

    private fun startDrain(name: String, stream: InputStream, output: BoundedOutputBuffer): Drain {
        val failure = AtomicReference<IOException?>()
        val thread = Thread({
            try {
                stream.use {
                    val bytes = ByteArray(4096)
                    while (true) {
                        val count = it.read(bytes)
                        if (count < 0) break
                        if (count > 0) output.append(bytes, count)
                    }
                }
            } catch (error: IOException) {
                failure.set(error)
            }
        }, name).apply {
            isDaemon = true
            start()
        }
        return Drain(thread, failure)
    }

    private fun joinDrains(drains: List<Drain>): Boolean {
        val deadline = System.nanoTime() + TimeUnit.MILLISECONDS.toNanos(DRAIN_GRACE_MILLIS)
        drains.forEach { drain ->
            val remaining = deadline - System.nanoTime()
            if (remaining > 0) {
                val millis = TimeUnit.NANOSECONDS.toMillis(remaining)
                val nanos = (remaining - TimeUnit.MILLISECONDS.toNanos(millis)).toInt()
                drain.thread.join(millis, nanos)
            }
        }
        return drains.none { it.thread.isAlive }
    }

    private fun closeStream(stream: InputStream, failure: AtomicReference<IOException?>) {
        try {
            stream.close()
        } catch (error: IOException) {
            failure.compareAndSet(null, error)
        }
    }
}

class AndroidSandboxBackend(
    private val context: Context,
    private val workspaceRoot: File = File(context.filesDir, "mordecai/workspace"),
) : ExecutionBackend {
    private data class SessionRuntime(
        val process: Process,
        val stdout: BoundedOutputBuffer,
        val stderr: BoundedOutputBuffer,
        val cwd: File,
    )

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
        ProcessOutputCapture.capture(process, maxSeconds)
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
        val stdout = BoundedOutputBuffer()
        val stderr = BoundedOutputBuffer()
        Thread({ process.inputStream.copyTo { bytes, length -> stdout.append(bytes, length) } }, "mordecai-term-out").start()
        Thread({ process.errorStream.copyTo { bytes, length -> stderr.append(bytes, length) } }, "mordecai-term-err").start()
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

    override suspend fun terminateSession(sessionId: String): Boolean = withContext(Dispatchers.IO) {
        val removed = sessions.remove(sessionId)
        if (removed != null) {
            removed.process.destroy()
            if (removed.process.isAlive) removed.process.destroyForcibly()
        }
        removed != null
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

    private fun java.io.InputStream.copyTo(onBytes: (ByteArray, Int) -> Unit) {
        val buffer = ByteArray(4096)
        var count: Int
        while (read(buffer).also { count = it } != -1) onBytes(buffer, count)
    }

    private companion object {
        const val SYSTEM_SHELL = "/system/bin/sh"
    }
}
