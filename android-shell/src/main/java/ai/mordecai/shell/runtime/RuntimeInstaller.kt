package ai.mordecai.shell.runtime

import java.io.BufferedInputStream
import java.io.File
import java.io.FileInputStream
import java.io.FileOutputStream
import java.io.RandomAccessFile
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest
import java.util.concurrent.atomic.AtomicBoolean
import java.util.zip.GZIPInputStream
import java.util.zip.ZipInputStream

class RuntimeInstaller(
    private val storage: RuntimeStorage,
    private val compatibility: RuntimeCompatibility,
    private val minimumFreeBytes: Long = 1_500_000_000L,
    private val signatureVerifier: RuntimeSignatureVerifier = RuntimeSignatureVerifier.Unconfigured,
) {
    interface ProgressListener {
        fun report(state: AndroidRuntimeManager.State, progress: Int, detail: String)
    }

    sealed class Result {
        data class Installed(val version: String, val activeDirectory: File) : Result()
        data class Blocked(val reason: String) : Result()
        data class Failed(val reason: String) : Result()
        data object Cancelled : Result()
    }

    private val cancelled = AtomicBoolean(false)

    fun cancel() {
        cancelled.set(true)
    }

    fun install(
        version: String,
        archiveUrl: String,
        expectedSha256: String,
        archiveSize: Long = -1,
        signature: ByteArray? = null,
        listener: ProgressListener? = null,
    ): Result {
        cancelled.set(false)
        storage.initialize()
        val report = compatibility.report()
        if (!report.nativeBackendAvailable) {
            return Result.Blocked("No packaged native Android backend is present; Chaquopy or standalone CPython are not claimed.")
        }
        if (!report.supported) return Result.Blocked(report.detail)

        listener?.report(AndroidRuntimeManager.State.CHECKING_STORAGE, 10, "Checking app-private storage")
        val storageCheck = storage.checkStorage(minimumFreeBytes)
        if (!storageCheck.ok) return Result.Failed(storageCheck.detail)

        listener?.report(AndroidRuntimeManager.State.DOWNLOADING, 20, "Downloading staged runtime archive")
        val archiveName = "runtime-${version.sanitize()}.archive"
        val archive = File(storage.downloads, archiveName)
        val download = downloadResumable(archiveUrl, archive, archiveSize)
        when (download) {
            is DownloadResult.Cancelled -> return Result.Cancelled
            is DownloadResult.Failed -> return Result.Failed(download.reason)
            is DownloadResult.Completed -> Unit
        }
        if (cancelled.get()) return Result.Cancelled

        listener?.report(AndroidRuntimeManager.State.VERIFYING, 55, "Verifying SHA-256")
        val actual = sha256(archive)
        if (cancelled.get()) return Result.Cancelled
        if (!actual.equals(expectedSha256.trim(), ignoreCase = true)) {
            storage.recordDiagnostics("checksum mismatch for $version: expected $expectedSha256, actual $actual")
            return Result.Failed("SHA-256 mismatch")
        }

        listener?.report(AndroidRuntimeManager.State.VERIFYING, 62, "Verifying archive signature")
        if (cancelled.get()) return Result.Cancelled
        val signatureResult = signatureVerifier.verify(archive, signature)
        if (cancelled.get()) return Result.Cancelled
        if (signatureResult !is RuntimeSignatureVerifier.Result.Verified) {
            val reason = when (signatureResult) {
                is RuntimeSignatureVerifier.Result.Unavailable -> "Archive signature verification unavailable: no verification key configured"
                is RuntimeSignatureVerifier.Result.InvalidSignature -> "Archive signature mismatch"
                is RuntimeSignatureVerifier.Result.InvalidKey -> "Archive verification key is invalid"
                else -> "Archive signature verification failed"
            }
            storage.recordDiagnostics(reason)
            return Result.Blocked(reason)
        }

        listener?.report(AndroidRuntimeManager.State.INSTALLING, 70, "Extracting runtime into a staging directory")
        val candidate = File(storage.staging, version.sanitize())
        candidate.deleteRecursively()
        candidate.mkdirs()
        val extracted = try {
            extractArchive(archive, candidate)
        } catch (error: Exception) {
            storage.recordDiagnostics("interrupted or invalid staged extraction: ${error.message ?: error::class.java.name}")
            return Result.Failed(error.message ?: "staged archive extraction failed")
        }
        if (cancelled.get()) return Result.Cancelled
        if (!extracted) return Result.Failed("archive format is unsupported")

        listener?.report(AndroidRuntimeManager.State.CONFIGURING, 85, "Writing runtime configuration")
        if (cancelled.get()) return Result.Cancelled
        if (!writeRuntimeMarker(candidate, version)) return Result.Failed("could not write staged runtime marker")

        listener?.report(AndroidRuntimeManager.State.STARTING, 92, "Switching active runtime version")
        if (cancelled.get()) return Result.Cancelled
        return when (val switched = storage.switchActive(candidate, version)) {
            is RuntimeStorage.ActiveSwitch.Active -> {
                listener?.report(AndroidRuntimeManager.State.READY, 100, "Runtime version ${switched.version} installed")
                Result.Installed(switched.version, storage.active)
            }
            is RuntimeStorage.ActiveSwitch.Failed -> {
                storage.recordDiagnostics("active switch failed: ${switched.reason}; previous active retained where possible")
                Result.Failed(switched.reason)
            }
        }
    }

    fun verifyChecksum(file: File, expectedSha256: String): Boolean =
        file.exists() && sha256(file).equals(expectedSha256.trim(), ignoreCase = true)

    private fun downloadResumable(urlText: String, destination: File, expectedBytes: Long): DownloadResult {
        destination.parentFile?.mkdirs()
        val part = File(destination.absolutePath + ".part")
        var existing = if (part.exists()) part.length() else 0L
        var connection: HttpURLConnection? = null
        try {
            val url = URL(urlText)
            if (url.protocol != "https") return DownloadResult.Failed("runtime archive download requires HTTPS")
            connection = url.openConnection() as HttpURLConnection
            connection.instanceFollowRedirects = true
            connection.connectTimeout = 15_000
            connection.readTimeout = 30_000
            if (existing > 0) connection.setRequestProperty("Range", "bytes=$existing-")
            val code = connection.responseCode
            if (code == 416 && existing > 0) {
                part.delete()
                existing = 0
                connection.disconnect()
                connection = url.openConnection() as HttpURLConnection
                connection.instanceFollowRedirects = true
                connection.connectTimeout = 15_000
                connection.readTimeout = 30_000
            }
            val status = connection.responseCode
            if (status !in 200..299 && status != 206) return DownloadResult.Failed("download returned HTTP $status")
            val append = status == 206 && existing > 0
            connection.inputStream.use { input ->
                RandomAccessFile(part, "rw").use { output ->
                    if (append) output.seek(existing) else output.setLength(0)
                    val buffer = ByteArray(8192)
                    var written = if (append) existing else 0L
                    while (true) {
                        if (cancelled.get()) return DownloadResult.Cancelled
                        val read = input.read(buffer)
                        if (read < 0) break
                        output.write(buffer, 0, read)
                        written += read
                        if (expectedBytes >= 0 && written > expectedBytes) return DownloadResult.Failed("download exceeds declared archive size")
                    }
                    output.fd.sync()
                }
            }
            if (expectedBytes >= 0 && part.length() != expectedBytes) return DownloadResult.Failed("download size mismatch")
            destination.delete()
            part.renameTo(destination)
            if (!destination.exists()) return DownloadResult.Failed("could not stage completed runtime archive")
            return DownloadResult.Completed(destination)
        } catch (error: Exception) {
            return DownloadResult.Failed(error.message ?: "download interrupted")
        } finally {
            connection?.disconnect()
        }
    }

    private fun extractArchive(archive: File, destination: File): Boolean {
        val name = archive.name.lowercase()
        return when {
            name.endsWith(".zip") || isZip(archive) -> extractZip(archive, destination)
            name.endsWith(".tar.gz") || name.endsWith(".tgz") || isGzip(archive) -> extractTarGz(archive, destination)
            else -> false
        }
    }

    private fun isZip(file: File): Boolean = file.inputStream().use { it.read() == 0x50 && it.read() == 0x4b }

    private fun isGzip(file: File): Boolean = file.inputStream().use { it.read() == 0x1f && it.read() == 0x8b }

    private fun extractZip(archive: File, destination: File): Boolean {
        ZipInputStream(BufferedInputStream(FileInputStream(archive))).use { zip ->
            while (true) {
                val entry = zip.nextEntry ?: break
                val target = safeTarget(destination, entry.name)
                if (entry.isDirectory) target.mkdirs()
                else {
                    target.parentFile?.mkdirs()
                    FileOutputStream(target).use { output -> zip.copyTo(output) }
                }
                zip.closeEntry()
            }
        }
        return true
    }

    private fun extractTarGz(archive: File, destination: File): Boolean {
        GZIPInputStream(BufferedInputStream(FileInputStream(archive))).use { input ->
            var remaining = 0
            val buffer = ByteArray(512)
            while (true) {
                val read = readFully(input, buffer)
                if (read == 0) break
                if (read < 512) throw IllegalStateException("truncated tar header")
                if (buffer.all { it == 0.toByte() }) break
                val nameBytes = buffer.copyOfRange(0, 100)
                val name = nameBytes.takeWhile { it != 0.toByte() }.toByteArray().toString(Charsets.UTF_8)
                val sizeText = buffer.copyOfRange(124, 136).takeWhile { it != 0.toByte() }.toByteArray().toString(Charsets.UTF_8).trim()
                val size = if (sizeText.isBlank()) 0L else parseOctal(sizeText)
                val type = buffer[156].toInt().toChar()
                val target = safeTarget(destination, name)
                remaining = ((size + 511) / 512).toInt()
                if (type == '5') target.mkdirs()
                else if (type == 'x' || type == 'g' || type == 'L' || type == 'K') {
                    var left = size
                    val chunk = ByteArray(8192)
                    while (left > 0) {
                        val count = input.read(chunk, 0, minOf(chunk.size.toLong(), left).toInt())
                        if (count < 0) throw IllegalStateException("truncated tar metadata")
                        left -= count
                    }
                    val pad = ((512 - (size % 512)) % 512).toInt()
                    if (pad > 0) repeat(pad) { input.read() }
                }
                else if (type == '0' || type == '\u0000') {
                    target.parentFile?.mkdirs()
                    FileOutputStream(target).use { output ->
                        var left = size
                        val chunk = ByteArray(8192)
                        while (left > 0) {
                            val count = input.read(chunk, 0, minOf(chunk.size.toLong(), left).toInt())
                            if (count < 0) throw IllegalStateException("truncated tar payload")
                            output.write(chunk, 0, count)
                            left -= count
                        }
                        val pad = ((512 - (size % 512)) % 512).toInt()
                        if (pad > 0) repeat(pad) { input.read() }
                    }
                } else if (type == '2' || type == '1') {
                    throw IllegalArgumentException("tar links are not permitted in runtime archives")
                }
                if (remaining == 0) Unit
            }
        }
        return true
    }

    private fun readFully(input: java.io.InputStream, buffer: ByteArray): Int {
        var offset = 0
        while (offset < buffer.size) {
            val read = input.read(buffer, offset, buffer.size - offset)
            if (read < 0) break
            offset += read
        }
        return offset
    }

    private fun parseOctal(text: String): Long {
        var value = 0L
        for (char in text.trim()) {
            if (char !in '0'..'7') throw IllegalArgumentException("invalid tar size")
            value = value * 8 + (char - '0')
        }
        return value
    }

    private fun safeTarget(root: File, name: String): File {
        val target = File(root, name.replace('\u0000', ' ')).canonicalFile
        val base = root.canonicalFile
        if (target != base && !target.path.startsWith(base.path + File.separator)) {
            throw IllegalArgumentException("archive path traversal is not permitted")
        }
        return target
    }

    private fun writeRuntimeMarker(directory: File, version: String): Boolean {
        val marker = File(directory, "RUNTIME_VERSION")
        return try {
            marker.writeText(version)
            true
        } catch (_: Exception) {
            false
        }
    }

    fun sha256(file: File): String {
        val digest = MessageDigest.getInstance("SHA-256")
        FileInputStream(file).use { input ->
            val buffer = ByteArray(8192)
            while (true) {
                val read = input.read(buffer)
                if (read < 0) break
                digest.update(buffer, 0, read)
            }
        }
        return digest.digest().joinToString("") { "%02x".format(it) }
    }

    private fun String.sanitize(): String = replace(Regex("[^A-Za-z0-9._-]"), "_")

    private sealed class DownloadResult {
        data class Completed(val file: File) : DownloadResult()
        data class Failed(val reason: String) : DownloadResult()
        data object Cancelled : DownloadResult()
    }
}

interface RuntimeSignatureVerifier {
    sealed class Result {
        data object Verified : Result()
        /** No runtime asset is declared; there is nothing to verify. */
        data object Unavailable : Result()
        /** A runtime asset is declared but its signature metadata is absent or empty. */
        data object MissingSignature : Result()
        /** The signature payload or trusted key is malformed or unusable. */
        data object InvalidKey : Result()
        /** The archive SHA-256 does not match the manifest digest. */
        data object ChecksumMismatch : Result()
        /** The Ed25519 signature verification failed. */
        data object InvalidSignature : Result()
        /** The staged archive download failed or was interrupted. */
        data class DownloadFailed(val reason: String) : Result()
    }

    fun verify(archive: File, signature: ByteArray?): Result

    companion object {
        val Unconfigured = object : RuntimeSignatureVerifier {
            override fun verify(archive: File, signature: ByteArray?): Result = Result.Unavailable
        }
    }
}
