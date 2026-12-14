package ai.mordecai.shell.update

import org.json.JSONArray
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL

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

    fun fetchStableRelease(): ReleasePayload {
        val releaseUrl = "https://api.github.com/repos/$owner/$repository/releases/latest"
        val release = readJson(releaseUrl)
        if (release.optBoolean("draft") || release.optBoolean("prerelease")) {
            throw UpdateException("latest GitHub release is not a stable publication")
        }

        val assets = release.optJSONArray("assets") ?: throw UpdateException("stable release has no assets")
        val manifestAsset = findAsset(assets, manifestAssetName)
        val signatureAsset = findAsset(assets, signatureAssetName)
        val manifestBytes = downloadBytes(manifestAsset.downloadUrl, 1_000_000)
        val signatureBytes = downloadBytes(signatureAsset.downloadUrl, 128)
        val manifest = ReleaseManifest.Parser.parse(manifestBytes.toString(Charsets.UTF_8))
        val apkAsset = findAsset(assets, manifest.apkAssetName)

        return ReleasePayload(manifest, manifestBytes, signatureBytes, apkAsset)
    }

    private fun findAsset(assets: JSONArray, name: String): Asset {
        for (index in 0 until assets.length()) {
            val item = assets.optJSONObject(index) ?: continue
            if (item.optString("name") == name) {
                val downloadUrl = item.optString("browser_download_url")
                if (downloadUrl.isBlank()) throw UpdateException("asset $name has no download URL")
                val size = item.optLong("size", -1)
                if (size < 0) throw UpdateException("asset $name has no valid size")
                return Asset(name, downloadUrl, size)
            }
        }
        throw UpdateException("required GitHub asset not found: $name")
    }

    private fun readJson(url: String): JSONObject {
        val text = downloadBytes(url, 2_000_000).toString(Charsets.UTF_8)
        return JSONObject(text)
    }

    private fun downloadBytes(url: String, maximumBytes: Int): ByteArray = downloadBytes(url, maximumBytes, 0)

    private fun downloadBytes(url: String, maximumBytes: Int, redirectCount: Int): ByteArray {
        if (redirectCount > 5) throw UpdateException("too many GitHub redirects")
        val parsedUrl = URL(url)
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
