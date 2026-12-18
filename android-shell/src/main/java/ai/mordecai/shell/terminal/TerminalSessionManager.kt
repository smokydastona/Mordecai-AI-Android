package ai.mordecai.shell.terminal

import android.content.Context
import com.termux.terminal.TerminalSession
import com.termux.terminal.TerminalSessionClient
import java.io.File
import java.util.UUID

/**
 * Metadata persisted for each terminal PTY session so it can be restored
 * across process lifecycle (service restart, process death, recomposition).
 */
data class TerminalSessionMeta(
    val sessionId: String,
    val workingDirectory: String,
    val shell: String,
    val environment: List<String>,
    val createdAtMs: Long,
)

/**
 * Process-lifecycle-owned PTY session registry.
 *
 * Unlike [remember] in Compose (which is composition-scoped and lost when the
 * UI leaves the composition), this manager owns [TerminalSession] instances
 * keyed by a stable session ID. Session metadata is serialized to internal
 * storage so sessions can be restored after service restart or process death.
 *
 * Restoration creates a new [TerminalSession] with the same working directory,
 * shell, and environment — the underlying PTY process is recreated but the
 * session identity (sessionId) is preserved so callers can reconnect.
 */
class TerminalSessionManager private constructor(private val context: Context) {

    private val sessions = java.util.concurrent.ConcurrentHashMap<String, TerminalSession>()
    private val meta = java.util.concurrent.ConcurrentHashMap<String, TerminalSessionMeta>()

    private val sessionsFile: File = File(context.filesDir, "terminal-sessions.json")

    companion object {
        @Volatile private var instance: TerminalSessionManager? = null

        fun get(context: Context): TerminalSessionManager {
            return instance ?: synchronized(this) {
                instance ?: TerminalSessionManager(context.applicationContext).also { instance = it }
            }
        }
    }

    init {
        restore()
    }

    /**
     * Returns the live session for [sessionId], or null if none exists.
     */
    fun getSession(sessionId: String): TerminalSession? = sessions[sessionId]

    /**
     * Returns the metadata for [sessionId], or null if none exists.
     */
    fun getMeta(sessionId: String): TerminalSessionMeta? = meta[sessionId]

    /**
     * Returns an existing live session for [sessionId], or creates a new one.
     *
     * If metadata was previously restored from storage but the live session
     * has not yet been recreated, the stored [workingDirectory], [shell], and
     * [environment] are used so the restored session matches the original.
     */
    fun getOrCreateSession(
        sessionId: String,
        workingDirectory: File,
        client: TerminalSessionClient,
    ): TerminalSession {
        val existing = sessions[sessionId]
        if (existing != null) return existing

        val stored = meta[sessionId]
        val dir = if (stored != null) File(stored.workingDirectory) else workingDirectory
        val shell = if (stored != null) stored.shell else {
            if (File("/system/bin/sh").canExecute()) "/system/bin/sh" else "/bin/sh"
        }
        val environment = if (stored != null) stored.environment else listOf(
            "HOME=${context.filesDir.absolutePath}",
            "TERM=xterm-256color",
            "LANG=C.UTF-8",
        )

        dir.mkdirs()
        val session = TerminalSession(
            shell,
            dir.absolutePath,
            arrayOf(shell, "-i"),
            environment.toTypedArray(),
            null,
            client,
        )

        sessions[sessionId] = session
        meta[sessionId] = TerminalSessionMeta(
            sessionId = sessionId,
            workingDirectory = dir.absolutePath,
            shell = shell,
            environment = environment,
            createdAtMs = stored?.createdAtMs ?: System.currentTimeMillis(),
        )
        persist()
        return session
    }

    /**
     * Creates a new session with a randomly generated [UUID] session ID.
     * Returns the assigned session ID.
     */
    fun createSession(
        workingDirectory: File,
        client: TerminalSessionClient,
    ): String {
        val sessionId = UUID.randomUUID().toString()
        getOrCreateSession(sessionId, workingDirectory, client)
        return sessionId
    }

    /**
     * Removes and finishes the session for [sessionId], if any.
     */
    fun removeSession(sessionId: String) {
        sessions[sessionId]?.let { session ->
            try {
                session.finishIfRunning()
            } catch (_: Exception) {
                // Session may already be terminated; ignore.
            }
            sessions.remove(sessionId)
        }
        meta.remove(sessionId)
        persist()
    }

    /**
     * Finishes all live sessions and clears the registry. Call on app exit or
     * explicit user request to terminate all terminals.
     */
    fun shutdownAll() {
        sessions.values.forEach { session ->
            try {
                session.finishIfRunning()
            } catch (_: Exception) {
                // Ignore errors during shutdown.
            }
        }
        sessions.clear()
        meta.clear()
        persist()
    }

    /**
     * Returns all known session IDs.
     */
    fun sessionIds(): List<String> = meta.keys.toList()

    /**
     * Serializes session metadata to internal storage. Live [TerminalSession]
     * objects cannot be serialized (they wrap native PTY file descriptors), so
     * only the metadata needed to recreate them is stored.
     */
    private fun persist() {
        try {
            val entries = meta.entries.map { (_, m) ->
                org.json.JSONObject().apply {
                    put("sessionId", m.sessionId)
                    put("workingDirectory", m.workingDirectory)
                    put("shell", m.shell)
                    put("environment", org.json.JSONArray(m.environment))
                    put("createdAtMs", m.createdAtMs)
                }
            }
            val json = org.json.JSONObject().put("sessions", org.json.JSONArray(entries))
            context.openFileOutput("terminal-sessions.json", Context.MODE_PRIVATE).use { out ->
                out.write(json.toString().toByteArray())
            }
        } catch (_: Exception) {
            // Persistence failures must not break terminal operation.
        }
    }

    /**
     * Restores session metadata from internal storage. Live sessions are
     * recreated lazily on [getOrCreateSession] using the stored metadata.
     */
    private fun restore() {
        try {
            context.openFileInput("terminal-sessions.json").use { stream ->
                val json = org.json.JSONObject(stream.readBytes().decodeToString())
                val array = json.getJSONArray("sessions")
                for (i in 0 until array.length()) {
                    val obj = array.getJSONObject(i)
                    val sessionId = obj.getString("sessionId")
                    val workingDirectory = obj.getString("workingDirectory")
                    val shell = obj.getString("shell")
                    val environment = (0 until obj.getJSONArray("environment").length()).map {
                        obj.getJSONArray("environment").getString(it)
                    }
                    val createdAtMs = obj.getLong("createdAtMs")
                    meta[sessionId] = TerminalSessionMeta(
                        sessionId = sessionId,
                        workingDirectory = workingDirectory,
                        shell = shell,
                        environment = environment,
                        createdAtMs = createdAtMs,
                    )
                }
            }
        } catch (_: Exception) {
            // No saved sessions yet; start fresh.
        }
    }
}
