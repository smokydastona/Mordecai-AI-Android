package ai.mordecai.shell.update

import org.json.JSONArray
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL

enum class ReleaseChannel {
    STABLE, BETA, NIGHTLY;

    fun endpoint(owner: String, repository: String): String = when (this) {
        STABLE -> "https://api.github.com/repos/$owner/$repository/releases/latest"
        BETA -> "https://api.github.com/repos/$owner/$repository/releases?per_page=10"
        NIGHTLY -> "https://api.github.com/repos/$owner/$repository/releases?per_page=10"
    }
}

class GitHubReleaseClient(
    private val owner: String,
    private val repository: String,
    private val manifestAssetName: String,
    private val signatureAssetName: String,
) {
    data class ReleasePayload(
        val manifest: ReleaseManifest,
        val manifestBytes: ByteArray,
        val signatureBytes: ByteArray,
        val apkAsset: Asset,
    )

    data class Asset(val name: String, val downloadUrl: String, val size: Long)

    fun fetchRelease(channel: ReleaseChannel): ReleasePayload {
        val releaseUrl = channel.endpoint(owner, repository)
        val releases = readJsonArray(releaseUrl)

        val candidate = when (channel) {
            ReleaseChannel.STABLE -> {
                // Latest release must not be draft or prerelease
                findStableRelease(releases)
            }
            ReleaseChannel.BETA -> {
                // Latest non-draft release, prerelease acceptable
                findBetaRelease(releases)
            }
            ReleaseChannel.NIGHTLY -> {
                // Any non-draft release
                findNightlyRelease(releases)
            }
        } ?: throw UpdateException("no suitable release found for channel $channel")

        if (candidate.optBoolean("draft", false)) {
            throw UpdateException("selected GitHub release is a draft")
        }

        val assets = candidate.optJSONArray("assets") ?: throw UpdateException("release has no assets")
        val manifestAsset = findAsset(assets, manifestAssetName)
        val signatureAsset = findAsset(assets, signatureAssetName)
        val manifestBytes = downloadBytes(manifestAsset.downloadUrl, 1_000_000)
        val signatureBytes = downloadBytes(signatureAsset.downloadUrl, 128)
        val manifest = ReleaseManifest.Parser.parse(manifestBytes.toString(Charsets.UTF_8))
        val apkAsset = findAsset(assets, manifest.apkAssetName)

        return ReleasePayload(manifest, manifestBytes, signatureBytes, apkAsset)
    }

    fun fetchStableRelease(): ReleasePayload = fetchRelease(ReleaseChannel.STABLE)

    private fun findStableRelease(releases: JSONArray): JSONObject? {
        for (index in 0 until releases.length()) {
            val item = releases.optJSONObject(index) ?: continue
            if (!item.optBoolean("draft", false) && !item.optBoolean("prerelease", false)) {
                return item
            }
        }
        return null
    }

    private fun findBetaRelease(releases: JSONArray): JSONObject? {
        for (index in 0 until releases.length()) {
            val item = releases.optJSONObject(index) ?: continue
            if (!item.optBoolean("draft", false)) {
                return item
            }
        }
        return null
    }

    private fun findNightlyRelease(releases: JSONArray): JSONObject? {
        for (index in 0 until releases.length()) {
            val item = releases.optJSONObject(index) ?: continue
            if (!item.optBoolean("draft", false)) {
                return item
            }
        }
        return null
    }

    private fun readJsonArray(urlString: String): JSONArray {
        val bytes = downloadBytes(urlString, 5_000_000)
        val text = String(bytes, Charsets.UTF_8)
        return JSONArray(text)
    }

    private fun readJson(urlString: String): JSONObject {
        val bytes = downloadBytes(urlString, 5_000_000)
        val text = String(bytes, Charsets.UTF_8)
        return JSONObject(text)
    }

    private fun findAsset(assets: JSONArray, name: String): Asset {
        for (index in 0 until assets.length()) {
            val item = assets.optJSONObject(index) ?: continue
            if (item.optString("name", "") == name) {
                val downloadUrl = item.optString("browser_download_url", "")
                    .takeIf { it.isNotBlank() }
                    ?: throw UpdateException("asset $name has no download URL")
                val size = item.optLong("size", -1L).takeIf { it >= 0 }
                    ?: throw UpdateException("asset $name has no size")
                return Asset(name, downloadUrl, size)
            }
        }
        throw UpdateException("asset not found: $name")
    }

    private fun downloadBytes(urlString: String, maximumBytes: Long, redirectCount: Int = 0): ByteArray {
        val parsedUrl = URL(urlString)
        if (parsedUrl.protocol != "https" || parsedUrl.host.lowercase() !in setOf(
            "api.github.com", "github.com", "objects.githubusercontent.com", "release-assets.githubusercontent.com",
        )) {
            throw UpdateException("GitHub download host is not allowlisted")
        }
        val connection = parsedUrl.openConnection() as HttpURLConnection
        connection.instanceFollowRedirects = false
        connection.requestMethod = "GET"
        connection.setRequestProperty("Accept", "application/vnd.github+json")
        connection.setRequestProperty("X-GitHub-Api-Version", "2022-11-28")
        connection.connectTimeout = 15_000
        connection.readTimeout = 30_000
        val status = connection.responseCode
        if (status in 300..399) {
            val location = connection.getHeaderField("Location")
            connection.disconnect()
            if (location.isNullOrBlank()) throw UpdateException("GitHub redirect has no location")
            return downloadBytes(location, maximumBytes, redirectCount + 1)
        }
        if (status !in 200..299) {
            connection.disconnect()
            throw UpdateException("GitHub returned HTTP $status")
        }
        connection.inputStream.use { input ->
            val output = java.io.ByteArrayOutputStream()
            val buffer = ByteArray(8192)
            var total = 0
            while (true) {
                val read = input.read(buffer)
                if (read < 0) break
                total += read
                if (total > maximumBytes) {
                    throw UpdateException("GitHub response exceeds $maximumBytes bytes")
                }
                output.write(buffer, 0, read)
            }
            return output.toByteArray()
        }
    }
}

class UpdateException(message: String) : IllegalStateException(message)
