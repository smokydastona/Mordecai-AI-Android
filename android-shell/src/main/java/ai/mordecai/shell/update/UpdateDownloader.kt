package ai.mordecai.shell.update

import java.io.File
import java.io.RandomAccessFile
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.atomic.AtomicBoolean

class UpdateDownloader {
    sealed class Result {
        data class Completed(val file: File) : Result()
        data object Cancelled : Result()
        data class Failed(val message: String) : Result()
    }

    private val cancelled = AtomicBoolean(false)

    fun cancel() {
        cancelled.set(true)
    }

    fun download(url: String, destination: File, expectedBytes: Long = -1): Result {
        cancelled.set(false)
        destination.parentFile?.mkdirs()
        val part = File(destination.absolutePath + ".part")
        var existing = if (part.exists()) part.length() else 0L

        return try {
            var connection = openConnection(url, existing)
            var status = connection.responseCode
            var redirectCount = 0
            while (status in 300..399 && redirectCount < 5) {
                val location = connection.getHeaderField("Location")
                connection.disconnect()
                if (location.isNullOrBlank()) return Result.Failed("download redirect has no location")
                connection = openConnection(location, existing)
                status = connection.responseCode
                redirectCount++
            }
            if (status in 300..399) {
                connection.disconnect()
                return Result.Failed("too many download redirects")
            }
            if (status == 416 && existing > 0) {
                part.delete()
                existing = 0
                connection.disconnect()
                connection = openConnection(url, 0)
                status = connection.responseCode
            }
            if (status !in 200..299 && status != 206) {
                connection.disconnect()
                return Result.Failed("download returned HTTP $status")
            }
            val acceptsResume = status == 206
            if (acceptsResume && existing > 0) {
                val range = connection.getHeaderField("Content-Range")
                if (!contentRangeMatches(range, existing, expectedBytes)) {
                    connection.disconnect()
                    return Result.Failed("server Content-Range does not match staged download")
                }
            }
            val append = acceptsResume && existing > 0
            val mode = if (append) "rw" else "rw"

            connection.inputStream.use { input ->
                RandomAccessFile(part, mode).use { output ->
                    if (append) output.seek(existing) else output.setLength(0)
                    val buffer = ByteArray(8192)
                    var written = if (append) existing else 0L
                    while (true) {
                        if (cancelled.get()) return Result.Cancelled
                        val read = input.read(buffer)
                        if (read < 0) break
                        output.write(buffer, 0, read)
                        written += read
                        if (expectedBytes >= 0 && written > expectedBytes) {
                            return Result.Failed("download exceeds declared asset size")
                        }
                    }
                    output.fd.sync()
                }
            }
            connection.disconnect()

            if (expectedBytes >= 0 && part.length() != expectedBytes) {
                return Result.Failed("download size mismatch")
            }
            if (destination.exists()) destination.delete()
            try {
                java.nio.file.Files.move(part.toPath(), destination.toPath(), java.nio.file.StandardCopyOption.REPLACE_EXISTING, java.nio.file.StandardCopyOption.ATOMIC_MOVE)
            } catch (_: Exception) {
                try {
                    java.nio.file.Files.move(part.toPath(), destination.toPath(), java.nio.file.StandardCopyOption.REPLACE_EXISTING)
                } catch (_: Exception) {
                    return Result.Failed("could not stage completed APK")
                }
            }
            Result.Completed(destination)
        } catch (error: Exception) {
            Result.Failed(error.message ?: "download interrupted")
        }
    }

    companion object {
        fun contentRangeMatches(contentRange: String?, start: Long, expectedBytes: Long): Boolean {
            val match = contentRange?.let { Regex("bytes (\\d+)-(\\d+)/(\\d+|\\*)").matchEntire(it.trim()) } ?: return false
            val rangeStart = match.groupValues[1].toLongOrNull() ?: return false
            val rangeEnd = match.groupValues[2].toLongOrNull() ?: return false
            val totalText = match.groupValues[3]
            val total = totalText.toLongOrNull()
            if (rangeStart != start || rangeEnd < rangeStart) return false
            if (total == null || total <= 0) return false
            if (rangeEnd >= total) return false
            if (rangeEnd - rangeStart + 1 != total - rangeStart) return false
            if (expectedBytes >= 0 && total != expectedBytes) return false
            return true
        }
    }

    private fun openConnection(url: String, resumeAt: Long): HttpURLConnection {
        val parsedUrl = URL(url)
        if (parsedUrl.protocol != "https" || parsedUrl.host.lowercase() !in setOf(
                "api.github.com", "github.com", "objects.githubusercontent.com", "release-assets.githubusercontent.com",
            )) {
            throw UpdateException("download host is not allowlisted")
        }
        val connection = parsedUrl.openConnection() as HttpURLConnection
        connection.instanceFollowRedirects = false
        connection.connectTimeout = 15_000
        connection.readTimeout = 30_000
        if (resumeAt > 0) connection.setRequestProperty("Range", "bytes=$resumeAt-")
        connection.requestMethod = "GET"
        return connection
    }
}
