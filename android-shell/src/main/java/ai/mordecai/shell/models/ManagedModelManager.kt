package ai.mordecai.shell.models

import android.content.Context
import java.io.File
import java.io.FileOutputStream
import java.io.RandomAccessFile
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest
import java.util.concurrent.atomic.AtomicBoolean
import org.json.JSONObject

object ManagedModelCatalogParser {
    fun parse(payload: String): Result {
        return try {
            val root = JSONObject(payload)
            val assets = root.optJSONArray("assets") ?: throw IllegalArgumentException("catalog assets array is missing")
            val profiles = root.optJSONArray("profiles") ?: throw IllegalArgumentException("catalog profiles array is missing")
            if (assets.length() == 0 && profiles.length() == 0) throw IllegalArgumentException("catalog contains no assets or profiles")
            for (index in 0 until assets.length()) {
                val asset = assets.optJSONObject(index) ?: throw IllegalArgumentException("catalog asset at index $index is not an object")
                if (asset.optString("asset_id").isBlank()) throw IllegalArgumentException("catalog asset at index $index has no asset_id")
                if (asset.optString("source_url").isBlank()) throw IllegalArgumentException("catalog asset '${asset.optString("asset_id")}' has no source_url")
                val sha = asset.optString("sha256").ifBlank { null }
                if (sha != null && !Regex("[0-9a-fA-F]{64}").matches(sha)) throw IllegalArgumentException("catalog asset '${asset.optString("asset_id")}' has malformed SHA-256")
            }
            Parsed(root)
        } catch (error: Exception) {
            Failure(error.message ?: "malformed model catalog")
        }
    }

    sealed class Result
    data class Parsed(val root: JSONObject) : Result()
    data class Failure(val diagnostic: String) : Result()
}

class ManagedModelDownloader {
    private val cancelled = AtomicBoolean(false)

    fun cancel() { cancelled.set(true) }

    fun download(url: String, destination: File, sha256: String?, expectedBytes: Long = -1): Result {
        cancelled.set(false)
        destination.parentFile?.mkdirs()
        val part = File(destination.absolutePath + ".part")
        val existing = if (part.exists()) part.length() else 0L
        var connection: HttpURLConnection? = null
        try {
            val parsed = URL(url)
            if (parsed.protocol != "https") return Result.Failed("model download requires HTTPS")
            var activeConnection = parsed.openConnection() as HttpURLConnection
            connection = activeConnection
            activeConnection.instanceFollowRedirects = false
            activeConnection.connectTimeout = 15_000
            activeConnection.readTimeout = 30_000
            if (existing > 0) activeConnection.setRequestProperty("Range", "bytes=$existing-")
            var status = activeConnection.responseCode
            var redirectCount = 0
            while (status in 300..399 && redirectCount < 5) {
                val location = activeConnection.getHeaderField("Location") ?: return Result.Failed("download redirect has no location")
                activeConnection.disconnect()
                activeConnection = URL(location).openConnection() as HttpURLConnection
                connection = activeConnection
                activeConnection.instanceFollowRedirects = false
                activeConnection.connectTimeout = 15_000
                activeConnection.readTimeout = 30_000
                if (existing > 0) activeConnection.setRequestProperty("Range", "bytes=$existing-")
                status = activeConnection.responseCode
                redirectCount++
            }
            if (status in 300..399) return Result.Failed("too many download redirects")
            if (status == 416 && existing > 0) {
                part.delete()
                activeConnection.disconnect()
                activeConnection = URL(url).openConnection() as HttpURLConnection
                connection = activeConnection
                activeConnection.connectTimeout = 15_000
                activeConnection.readTimeout = 30_000
                status = activeConnection.responseCode
            }
            if (status !in 200..299 && status != 206) return Result.Failed("download returned HTTP $status")
            val append = status == 206 && existing > 0
            RandomAccessFile(part, "rw").use { output ->
                if (append) output.seek(existing) else output.setLength(0)
                activeConnection.inputStream.use { input ->
                    val buffer = ByteArray(8192)
                    var written = if (append) existing else 0L
                    while (true) {
                        if (cancelled.get()) return Result.Cancelled
                        val read = input.read(buffer)
                        if (read < 0) break
                        output.write(buffer, 0, read)
                        written += read
                        if (expectedBytes >= 0 && written > expectedBytes) return Result.Failed("download exceeds declared asset size")
                    }
                    output.fd.sync()
                }
            }
            activeConnection.disconnect()
            if (expectedBytes >= 0 && part.length() != expectedBytes) return Result.Failed("download size mismatch")
            if (!sha256.isNullOrBlank()) {
                val actual = sha256(part)
                val normalized = sha256.trim().lowercase()
                if (!Regex("[0-9a-f]{64}").matches(normalized)) return Result.Failed("catalog SHA-256 is malformed")
                if (actual != normalized) return Result.Failed("SHA-256 mismatch: expected $normalized, got $actual")
            }
            if (destination.exists()) destination.delete()
            part.renameTo(destination)
            if (!destination.exists()) return Result.Failed("could not stage completed model")
            return Result.Completed(destination)
        } catch (error: Exception) {
            return Result.Failed(error.message ?: "model download interrupted")
        } finally {
            connection?.disconnect()
        }
    }

    fun sha256(file: File): String {
        val digest = MessageDigest.getInstance("SHA-256")
        file.inputStream().use { input ->
            val buffer = ByteArray(8192)
            while (true) {
                val read = input.read(buffer)
                if (read < 0) break
                digest.update(buffer, 0, read)
            }
        }
        return digest.digest().joinToString("") { "%02x".format(it) }
    }

    sealed class Result {
        data class Completed(val file: File) : Result()
        data object Cancelled : Result()
        data class Failed(val message: String) : Result()
    }
}

class ManagedModelManager(private val context: Context) {
    private val metadataFile = File(context.filesDir, "managed-models.json")

    fun storageStatus(expectedAdditionalBytes: Long): JSONObject {
        val usable = context.filesDir.usableSpace
        return JSONObject()
            .put("available_bytes", usable)
            .put("required_bytes", expectedAdditionalBytes)
            .put("insufficient", usable < expectedAdditionalBytes)
    }

    fun readActiveProfile(): String? {
        val payload = readMetadata()
        return payload.optString("active_profile").ifBlank { null }
    }

    fun setActiveProfile(profileName: String, assetInstalled: Boolean): Result {
        if (!assetInstalled) return Result(false, "Model asset is not installed for '$profileName'")
        val payload = readMetadata().put("active_profile", profileName)
        writeMetadata(payload)
        return Result(true, "Active model updated")
    }

    fun removeProfile(profileName: String, remove: () -> Unit): Result {
        if (readActiveProfile() == profileName) return Result(false, "Cannot remove the active model; activate another profile first")
        remove()
        return Result(true, "Model removed")
    }

    fun readMetadata(): JSONObject {
        return try {
            if (!metadataFile.exists()) JSONObject()
            else JSONObject(metadataFile.readText())
        } catch (error: Exception) {
            JSONObject().put("diagnostic", "Could not read model metadata: ${error.message ?: "malformed JSON"}")
        }
    }

    fun writeMetadata(payload: JSONObject) {
        val temp = File(metadataFile.absolutePath + ".tmp")
        temp.writeText(payload.toString(2))
        if (metadataFile.exists()) metadataFile.delete()
        temp.renameTo(metadataFile)
    }

    data class Result(val ok: Boolean, val diagnostic: String)

    companion object {
        fun activeRemovalAllowed(activeProfile: String?, profileName: String): Boolean = activeProfile != profileName

        fun routingDecision(preference: String, localHealthy: Boolean, freeHealthy: Boolean, selectedAvailable: Boolean, paidAllowed: Boolean): String {
            return when (preference) {
                "local-only" -> if (localHealthy) "local" else "denied"
                "free" -> if (freeHealthy) "free" else if (localHealthy) "local" else "denied"
                "user-selected" -> if (selectedAvailable) "selected" else "denied"
                "cloud-permitted" -> if (paidAllowed) "cloud" else "denied"
                else -> if (localHealthy) "local" else if (freeHealthy) "free" else "denied"
            }
        }
    }
}
