package ai.mordecai.shell.runtime

import android.content.Context
import java.io.File

class RuntimeStorage private constructor(val root: File) {
    val downloads: File get() = File(root, "downloads")
    val archives: File get() = File(root, "archives")
    val staging: File get() = File(root, "staging")
    val versions: File get() = File(root, "versions")
    val active: File get() = File(root, "active")
    val previous: File get() = File(root, "previous")
    val diagnostics: File get() = File(root, "diagnostics")
    val stateFile: File get() = File(root, "state.json")

    data class Check(val ok: Boolean, val freeBytes: Long, val detail: String)

    fun initialize() {
        listOf(root, downloads, archives, staging, versions, active, previous, diagnostics).forEach {
            it.mkdirs()
        }
    }

    fun checkStorage(minimumFreeBytes: Long): Check {
        initialize()
        val free = root.usableSpace
        return Check(
            ok = free >= minimumFreeBytes,
            freeBytes = free,
            detail = if (free >= minimumFreeBytes) "Sufficient app-private storage" else "Insufficient app-private storage",
        )
    }

    fun versionDirectory(version: String): File = File(versions, version.sanitize())

    fun previousVersionDirectory(version: String): File = File(previous, version.sanitize())

    fun switchActive(candidate: File, version: String): ActiveSwitch {
        initialize()
        val oldVersion = activeVersion()
        try {
            val destination = versionDirectory(version)
            destination.deleteRecursively()
            if (!copyTree(candidate, destination)) {
                throw IllegalStateException("could not create versioned runtime directory")
            }

            val previousDir = previousVersionDirectory(oldVersion ?: "unknown")
            if (active.exists()) {
                previousDir.deleteRecursively()
                if (!active.renameTo(previousDir)) {
                    throw IllegalStateException("could not retain previous runtime")
                }
                File(root, "previous-version.txt").writeText(oldVersion ?: "unknown")
            }
            if (!candidate.renameTo(active)) {
                if (previousDir.exists() && previousDir.renameTo(active)) {
                    activeVersionMarker().writeText(oldVersion ?: "unknown")
                }
                throw IllegalStateException("could not atomically activate runtime directory")
            }
            activeVersionMarker().writeText(version)
            return ActiveSwitch.Active(version)
        } catch (error: Exception) {
            return ActiveSwitch.Failed(error.message ?: "active-version switch failed")
        }
    }

    fun rollbackActive(): Boolean {
        val oldActiveVersion = activeVersion()
        val marker = File(root, "previous-version.txt")
        val previousName = marker.takeIf { it.exists() }?.readText()?.trim()?.takeIf { it.isNotBlank() }
            ?: previous.listFiles()?.filter { it.isDirectory }?.maxByOrNull { it.lastModified() }?.name
        val previousVersion = if (previousName == null) null else previousVersionDirectory(previousName)
        if (previousVersion == null || !previousVersion.exists()) return false
        val recoverySlot = File(previous, ".recovery-active")
        recoverySlot.deleteRecursively()
        if (active.exists() && !active.renameTo(recoverySlot)) return false
        if (!previousVersion.renameTo(active)) {
            if (recoverySlot.exists()) recoverySlot.renameTo(active)
            return false
        }
        val recoveryDestination = previousVersionDirectory(oldActiveVersion ?: "unknown")
        recoveryDestination.deleteRecursively()
        if (recoverySlot.exists() && !recoverySlot.renameTo(recoveryDestination)) return false
        activeVersionMarker().writeText(previousName ?: "unknown")
        marker.writeText(oldActiveVersion ?: "unknown")
        return true
    }

    fun activeVersion(): String? = activeVersionMarker().takeIf { it.exists() }?.readText()?.trim()?.takeIf { it.isNotBlank() }

    fun recordDiagnostics(text: String) {
        initialize()
        val file = File(diagnostics, "runtime-diagnostics.log")
        file.appendText(text.trimEnd() + "\n")
    }

    private fun activeVersionMarker(): File = File(root, "active-version.txt")

    private fun copyTree(source: File, destination: File): Boolean {
        if (!source.exists()) return false
        destination.deleteRecursively()
        destination.mkdirs()
        source.walkTopDown().forEach { item ->
            val relative = item.relativeTo(source).path
            val target = if (relative.isEmpty()) destination else File(destination, relative)
            if (item.isDirectory) target.mkdirs() else {
                target.parentFile?.mkdirs()
                item.inputStream().use { input ->
                    target.outputStream().use { output -> input.copyTo(output) }
                }
            }
        }
        return destination.exists()
    }

    private fun String.sanitize(): String = replace(Regex("[^A-Za-z0-9._-]"), "_")

    sealed class ActiveSwitch {
        data class Active(val version: String) : ActiveSwitch()
        data class Failed(val reason: String) : ActiveSwitch()
    }

    companion object {
        fun fromContext(context: Context): RuntimeStorage = RuntimeStorage(File(context.filesDir, "mordecai-runtime"))
        fun forRoot(root: File): RuntimeStorage = RuntimeStorage(root)
    }
}
