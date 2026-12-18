package ai.mordecai.shell.update

import ai.mordecai.shell.BuildConfig
import android.content.Context
import android.os.Build
import java.io.File

class UpdateManager(
    private val context: Context,
    private val github: GitHubReleaseClient,
    publicKeyBase64: String,
    private val channel: ReleaseChannel = ReleaseChannel.STABLE,
) {
    private val signatureVerifier = ReleaseSignatureVerifier(publicKeyBase64)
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
