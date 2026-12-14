package ai.mordecai.shell

import java.io.File

class RootDetector {
    data class RootStatus(
        val state: String,
        val uid: Int?,
        val suBinary: Boolean,
        val magiskPresent: Boolean,
        val evidence: String,
    )

    fun detect(): RootStatus {
        val uid = runIdCommand()
        val suPaths = listOf("/system/bin/su", "/system/xbin/su", "/sbin/su", "/vendor/bin/su")
        val suBinary = suPaths.any { File(it).exists() }
        val magiskPresent = listOf("/data/adb/magisk", "/sbin/.magisk").any { File(it).exists() }
        val state = when {
            uid != null && uid == 0 -> "uid0_verified"
            suBinary -> "su_binary_present_unverified"
            magiskPresent -> "magisk_present_unverified"
            uid != null -> "uid${uid}_not_root"
            else -> "unknown"
        }
        val evidence = buildString {
            uid?.let { append("uid=$it;") }
            append("su=$suBinary;")
            append("magisk=$magiskPresent")
        }
        return RootStatus(state, uid, suBinary, magiskPresent, evidence)
    }

    fun isRootAvailable(): Boolean {
        val status = detect()
        if (status.state == "uid0_verified") {
            return true
        }
        return false
    }

    private fun runIdCommand(): Int? {
        return try {
            val process = ProcessBuilder("sh", "-c", "id -u").redirectErrorStream(true).start()
            val uidText = process.inputStream.bufferedReader().use { it.readText().trim() }
            val exitCode = process.waitFor()
            if (exitCode == 0) uidText.toIntOrNull() else null
        } catch (_: Exception) {
            null
        }
    }
}