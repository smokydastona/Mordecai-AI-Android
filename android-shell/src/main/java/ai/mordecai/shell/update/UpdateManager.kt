package ai.mordecai.shell.update

import ai.mordecai.shell.BuildConfig
import ai.mordecai.shell.runtime.Ed25519RuntimeSignatureVerifier
import ai.mordecai.shell.runtime.RuntimeSignatureVerifier
import android.content.Context
import android.os.Build
import java.io.File
import java.io.FileOutputStream
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest

class UpdateManager(
    private val context: Context,
    private val github: GitHubReleaseClient,
    publicKeyBase64: String,
    private val channel: ReleaseChannel = ReleaseChannel.STABLE,
) {
    private val signatureVerifier = ReleaseSignatureVerifier(publicKeyBase64)
    private val runtimeSignatureVerifier = Ed25519RuntimeSignatureVerifier.createFromBase64(publicKeyBase64)
    private val apkVerifier = ApkIntegrityVerifier(context)
    private val downloader = UpdateDownloader()
    private val installer = UpdateInstaller(context)
    private val history = UpdateHistoryStore(context)
    private val recovery = UpdateRecoveryManager(context)

    sealed class CheckResult {
        data class Available(val manifest: ReleaseManifest) : CheckResult()
        data object NoUpdate : CheckResult()
        data class Blocked(val reason: String) : CheckResult()
    }

    sealed class DownloadResult {
        data class Ready(val apk: File, val manifest: ReleaseManifest) : DownloadResult()
        data class Blocked(val reason: String) : DownloadResult()
        data object Cancelled : DownloadResult()
    }

    fun checkForUpdate(): CheckResult {
        return try {
            val payload = github.fetchRelease(channel)
            val currentCode = currentVersionCode()
            if (payload.manifest.versionCode <= currentCode) return CheckResult.NoUpdate
            when (signatureVerifier.verify(payload.manifestBytes, payload.signatureBytes)) {
                is ReleaseSignatureVerifier.Result.Verified -> CheckResult.Available(payload.manifest)
                is ReleaseSignatureVerifier.Result.Unavailable -> CheckResult.Blocked("Ed25519 public key not configured")
                is ReleaseSignatureVerifier.Result.InvalidKey -> CheckResult.Blocked("Ed25519 public key is invalid")
                is ReleaseSignatureVerifier.Result.InvalidSignature -> CheckResult.Blocked("release manifest signature mismatch")
            }
        } catch (error: Exception) {
            CheckResult.Blocked(error.message ?: "release check failed")
        }
    }

    fun downloadAndVerify(): DownloadResult {
        val payload = try {
            github.fetchRelease(channel)
        } catch (error: Exception) {
            return DownloadResult.Blocked(error.message ?: "release check failed")
        }

        val currentCode = currentVersionCode()
        if (payload.manifest.versionCode <= currentCode) {
            return DownloadResult.Blocked("release is not newer than the installed version")
        }
        val signature = signatureVerifier.verify(payload.manifestBytes, payload.signatureBytes)
        if (signature != ReleaseSignatureVerifier.Result.Verified) {
            val reason = when (signature) {
                is ReleaseSignatureVerifier.Result.Unavailable -> "Ed25519 public key not configured"
                is ReleaseSignatureVerifier.Result.InvalidKey -> "Ed25519 public key is invalid"
                is ReleaseSignatureVerifier.Result.InvalidSignature -> "release manifest signature mismatch"
                else -> "release signature could not be verified"
            }
            recordFailure(currentCode, payload.manifest.versionCode, reason)
            return DownloadResult.Blocked(reason)
        }

        val destination = File(context.cacheDir, "updates/${payload.manifest.versionCode}.apk")
        recovery.markDownloading(currentCode, payload.manifest.versionCode)
        return when (val download = downloader.download(payload.apkAsset.downloadUrl, destination, payload.apkAsset.size)) {
            is UpdateDownloader.Result.Completed -> {
                when (val integrity = apkVerifier.verify(download.file, payload.manifest)) {
                    is ApkIntegrityVerifier.Result.Valid -> {
                        // If the release carries runtime signatures, verify the
                        // standalone runtime archive before marking the update ready.
                        val runtimeCheck = verifyRuntimeSignature(payload.manifest)
                        when (runtimeCheck) {
                            is RuntimeSignatureVerifier.Result.Verified -> Unit
                            is RuntimeSignatureVerifier.Result.Unavailable -> {
                                recovery.markReady(currentCode, payload.manifest.versionCode)
                                return DownloadResult.Ready(download.file, payload.manifest)
                            }
                            else -> {
                                download.file.delete()
                                val reason = when (runtimeCheck) {
                                    is RuntimeSignatureVerifier.Result.InvalidSignature -> "runtime archive signature mismatch"
                                    is RuntimeSignatureVerifier.Result.InvalidKey -> "runtime verification key is invalid"
                                    else -> "runtime archive signature verification failed"
                                }
                                recordFailure(currentCode, payload.manifest.versionCode, reason)
                                return DownloadResult.Blocked(reason)
                            }
                        }
                        recovery.markReady(currentCode, payload.manifest.versionCode)
                        DownloadResult.Ready(download.file, payload.manifest)
                    }
                    is ApkIntegrityVerifier.Result.Invalid -> {
                        download.file.delete()
                        val reason = integrity.reason
                        recordFailure(currentCode, payload.manifest.versionCode, reason)
                        DownloadResult.Blocked(reason)
                    }
                }
            }
            is UpdateDownloader.Result.Cancelled -> DownloadResult.Cancelled
            is UpdateDownloader.Result.Failed -> {
                val reason = download.message
                recordFailure(currentCode, payload.manifest.versionCode, reason)
                DownloadResult.Blocked(reason)
            }
        }
    }

    /**
     * Verifies the standalone runtime archive referenced by the release manifest.
     *
     * Downloads the runtime archive from [ReleaseManifest.runtimeAsset.archiveUrl],
     * checks its SHA-256 against [ReleaseManifest.runtimeAsset.archiveSha256], then
     * verifies the Ed25519 signature from [ReleaseManifest.runtimeSignatures].
     *
     * Returns [RuntimeSignatureVerifier.Result.Unavailable] when the manifest carries
     * no runtime asset or signatures (nothing to verify). Returns
     * [RuntimeSignatureVerifier.Result.Verified] only when both checksum and
     * signature pass. Fail-closed on any error.
     */
    private fun verifyRuntimeSignature(manifest: ReleaseManifest): RuntimeSignatureVerifier.Result {
        val asset = manifest.runtimeAsset ?: return RuntimeSignatureVerifier.Result.Unavailable
        val signatures = manifest.runtimeSignatures ?: return RuntimeSignatureVerifier.Result.Unavailable
        val signatureBytes = try {
            android.util.Base64.decode(signatures.ed25519SignatureB64, android.util.Base64.DEFAULT)
        } catch (_: Exception) {
            return RuntimeSignatureVerifier.Result.InvalidKey
        }
        if (signatureBytes.isEmpty()) return RuntimeSignatureVerifier.Result.Unavailable

        val archive = File(context.cacheDir, "updates/runtime-${manifest.versionCode}.tar.gz")
        return try {
            downloadFile(asset.archiveUrl, archive)
            val actual = sha256File(archive)
            if (!actual.equals(asset.archiveSha256, ignoreCase = true)) {
                archive.delete()
                RuntimeSignatureVerifier.Result.InvalidSignature
            } else {
                runtimeSignatureVerifier.verify(archive, signatureBytes).also { result ->
                    if (result !is RuntimeSignatureVerifier.Result.Verified) {
                        archive.delete()
                    }
                }
            }
        } catch (_: Exception) {
            archive.delete()
            RuntimeSignatureVerifier.Result.Unavailable
        }
    }

    private fun downloadFile(urlString: String, destination: File) {
        destination.parentFile.mkdirs()
        val url = URL(urlString)
        val connection = url.openConnection() as HttpURLConnection
        connection.connectTimeout = 30000
        connection.readTimeout = 30000
        try {
            connection.inputStream.use { input ->
                destination.outputStream().use { output ->
                    val buffer = ByteArray(8192)
                    while (true) {
                        val read = input.read(buffer)
                        if (read < 0) break
                        output.write(buffer, 0, read)
                    }
                }
            }
        } finally {
            connection.disconnect()
        }
    }

    private fun sha256File(file: File): String {
        val digest = MessageDigest.getInstance("SHA-256")
        file.inputStream().use { input ->
            val buffer = ByteArray(8192)
            while (true) {
                val read = input.read(buffer)
                if (read < 0) break
                digest.update(buffer, 0, read)
            }
        }
        return digest.digest().joinToString("") { "%02x".format(it.toInt() and 0xff) }
    }

    fun install(apk: File, manifest: ReleaseManifest, fromVersionCode: Long): UpdateInstaller.Result {
        recovery.markInstalling(fromVersionCode, manifest.versionCode)
        val result = installer.startConfirmation(apk, manifest)
        if (result is UpdateInstaller.Result.Failed) {
            recordFailure(fromVersionCode, manifest.versionCode, result.reason)
        }
        return result
    }

    fun cancelDownload() {
        downloader.cancel()
        recovery.markCancelled("user cancelled update download")
    }

    fun currentVersionCode(): Long {
        val info = context.packageManager.getPackageInfo(context.packageName, 0)
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
            info.longVersionCode
        } else {
            @Suppress("DEPRECATION")
            info.versionCode.toLong()
        }
    }

    fun readHistory(): List<UpdateHistoryStore.Entry> = history.readEntries()

    fun readRecoveryState(): UpdateRecoveryManager.State = recovery.read()

    companion object {
        fun create(context: Context): UpdateManager {
            val parts = BuildConfig.GITHUB_RELEASE_REPOSITORY.split('/', limit = 2)
            require(parts.size == 2 && parts.all { it.isNotBlank() }) {
                "MORDECAI_GITHUB_RELEASE_REPOSITORY must be owner/repository"
            }
            val github = GitHubReleaseClient(
                owner = parts[0],
                repository = parts[1],
                manifestAssetName = BuildConfig.RELEASE_MANIFEST_ASSET,
                signatureAssetName = BuildConfig.RELEASE_SIGNATURE_ASSET,
            )
            val channelString = BuildConfig.RELEASE_CHANNEL ?: "stable"
            val channel = when (channelString.lowercase()) {
                "beta" -> ReleaseChannel.BETA
                "nightly" -> ReleaseChannel.NIGHTLY
                else -> ReleaseChannel.STABLE
            }
            return UpdateManager(context, github, BuildConfig.RELEASE_ED25519_PUBLIC_KEY_BASE64, channel)
        }
    }

    private fun recordFailure(from: Long, to: Long, detail: String) {
        history.record(UpdateHistoryStore.Entry(
            timestampUtc = System.currentTimeMillis(),
            fromVersionCode = from,
            toVersionCode = to,
            status = "failed",
            detail = detail,
        ))
        recovery.markFailed(detail)
    }
}
