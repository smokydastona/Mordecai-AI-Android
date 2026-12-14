package ai.mordecai.shell.update

import android.content.Context
import java.io.File
import java.nio.file.Files
import java.nio.file.StandardCopyOption
import java.util.Base64

class UpdateRecoveryManager private constructor(private val file: File) {
    constructor(context: Context) : this(File(context.filesDir, "updates/recovery.json"))

    data class State(
        val state: String,
        val previousVersionCode: Long,
        val stagedVersionCode: Long,
        val detail: String,
        val updatedUtc: Long,
    )

    @Synchronized
    fun read(): State {
        if (!file.exists()) return State("idle", -1, -1, "", 0)
        return try {
            val values = file.readLines(Charsets.UTF_8).associate { line ->
                val split = line.split('=', limit = 2)
                split[0] to split.getOrElse(1) { "" }
            }
            State(
                state = decode(values["state"] ?: ""),
                previousVersionCode = values["previousVersionCode"]?.toLongOrNull() ?: -1,
                stagedVersionCode = values["stagedVersionCode"]?.toLongOrNull() ?: -1,
                detail = decode(values["detail"] ?: ""),
                updatedUtc = values["updatedUtc"]?.toLongOrNull() ?: 0,
            )
        } catch (_: Exception) {
            State("corrupt", -1, -1, "recovery state could not be parsed", System.currentTimeMillis())
        }
    }

    fun markDownloading(previousVersionCode: Long, stagedVersionCode: Long) {
        write(State("downloading", previousVersionCode, stagedVersionCode, "APK staged download in progress", System.currentTimeMillis()))
    }

    fun markReady(previousVersionCode: Long, stagedVersionCode: Long) {
        write(State("ready_to_install", previousVersionCode, stagedVersionCode, "verified APK awaiting PackageInstaller confirmation", System.currentTimeMillis()))
    }

    fun markInstalling(previousVersionCode: Long, stagedVersionCode: Long) {
        write(State("install_pending", previousVersionCode, stagedVersionCode, "PackageInstaller confirmation session active", System.currentTimeMillis()))
    }

    fun markInstalled() {
        val old = read()
        write(State("idle", old.previousVersionCode, old.stagedVersionCode, "update installed", System.currentTimeMillis()))
    }

    fun markCancelled(detail: String) {
        val old = read()
        write(State("cancelled", old.previousVersionCode, old.stagedVersionCode, detail, System.currentTimeMillis()))
    }

    fun markFailed(detail: String) {
        val old = read()
        write(State("failed", old.previousVersionCode, old.stagedVersionCode, detail, System.currentTimeMillis()))
    }

    @Synchronized
    private fun write(state: State) {
        file.parentFile?.mkdirs()
        val text = listOf(
            "state=${encode(state.state)}",
            "previousVersionCode=${state.previousVersionCode}",
            "stagedVersionCode=${state.stagedVersionCode}",
            "detail=${encode(state.detail)}",
            "updatedUtc=${state.updatedUtc}",
        ).joinToString("\n")
        val temp = File(file.absolutePath + ".tmp")
        temp.writeText(text, Charsets.UTF_8)
        try {
            Files.move(temp.toPath(), file.toPath(), StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE)
        } catch (_: Exception) {
            Files.move(temp.toPath(), file.toPath(), StandardCopyOption.REPLACE_EXISTING)
        }
    }

    companion object {
        fun forFile(file: File): UpdateRecoveryManager = UpdateRecoveryManager(file)

        private fun encode(value: String): String = Base64.getEncoder().encodeToString(value.toByteArray(Charsets.UTF_8))

        private fun decode(value: String): String = try {
            Base64.getDecoder().decode(value).toString(Charsets.UTF_8)
        } catch (_: Exception) {
            ""
        }
    }
}
