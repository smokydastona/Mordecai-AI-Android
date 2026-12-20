package ai.mordecai.shell.update

/**
 * Strict release document schema for `mordecai-release/v1`.
 *
 * All fields are required. The manifest is signed with Ed25519 and verified
 * by the application using a trusted public key provisioned at build time.
 */
data class ReleaseManifest(
    /** Schema identifier: "mordecai-release/v1" */
    val schema: String,
    /** Repository identity: "owner/repository" */
    val repository: String,
    /** Release channel: stable | beta | nightly */
    val channel: String,
    /** Semantic version name, e.g. "1.0.0" */
    val versionName: String,
    /** Integer version code */
    val versionCode: Long,
    /** Git commit SHA this release was built from */
    val commitSha: String,
    /** ISO-8601 publication timestamp */
    val publicationTimestamp: String,
    /** APK asset file name */
    val apkAssetName: String,
    /** APK asset size in bytes */
    val apkAssetSize: Long,
    /** SHA-256 of the APK asset */
    val apkSha256: String,
    /** SHA-256 of the APK signing certificate */
    val signingCertificateSha256: String,
    /** Application package identifier */
    val packageName: String,
    /** Minimum supported Android version (API level as integer string) */
    val minSdkVersion: String,
    /** Runtime compatibility information */
    val runtimeCompatibility: RuntimeCompatibilityInfo,
    /** Runtime asset metadata */
    val runtimeAsset: RuntimeAssetInfo?,
    /** Runtime signatures and checksums */
    val runtimeSignatures: RuntimeSignatureInfo?,
) {
    data class RuntimeCompatibilityInfo(
        val supportedAbis: List<String>,
        val requiresRoot: Boolean,
        val requiresTermux: Boolean,
        val minAndroidVersion: String,
    )

    data class RuntimeAssetInfo(
        /** Human-readable runtime archive file name. */
        val assetName: String,
        /** HTTPS download URL; only allowlisted GitHub hosts may serve runtime assets. */
        val downloadUrl: String,
        /** Archive size in bytes; must be positive and within the manifest bound. */
        val assetSize: Long,
        /** Lowercase 64-character SHA-256 of the archive. */
        val assetSha256: String,
    )

    data class RuntimeSignatureInfo(
        /** Base64-encoded Ed25519 signature over the runtime archive checksum. */
        val ed25519SignatureB64: String,
        /** Runtime asset checksums metadata. */
        val checksumsSha256: String,
    )

    fun mismatchFor(
        apkSha256: String,
        actualPackageName: String,
        actualVersionCode: Long,
        actualVersionName: String,
        actualCertificateSha256: String,
    ): String? {
        if (apkSha256 != this.apkSha256) return "APK SHA-256 mismatch"
        if (actualPackageName != packageName) return "package name mismatch"
        if (actualVersionCode != versionCode) return "versionCode mismatch"
        if (actualVersionName != versionName) return "versionName mismatch"
        if (actualCertificateSha256 != signingCertificateSha256) return "signing certificate SHA-256 mismatch"
        return null
    }

    object Parser {
        private const val SCHEMA = "mordecai-release/v1"

        /** Largest runtime archive the manifest may reference (2 GiB). */
        private const val MAX_RUNTIME_ASSET_SIZE_BYTES: Long = 2_000_000_000

        /** Hosts allowed to serve release and runtime asset downloads. */
        private val ALLOWED_DOWNLOAD_HOSTS = setOf(
            "github.com",
            "objects.githubusercontent.com",
            "release-assets.githubusercontent.com",
        )

        private val REQUIRED_KEYS = setOf(
            "schema", "repository", "channel", "versionName", "versionCode",
            "commitSha", "publicationTimestamp", "apkAssetName", "apkAssetSize",
            "apkSha256", "signingCertificateSha256", "packageName", "minSdkVersion",
            "runtimeCompatibility",
        )

        /** Top-level keys the v1 parser accepts; `runtimeAsset` and `runtimeSignatures` are optional. */
        private val KNOWN_KEYS = REQUIRED_KEYS + setOf("runtimeAsset", "runtimeSignatures")

        fun parse(text: String): ReleaseManifest {
            val root = StrictJsonObject.parse(text)
            val missing = REQUIRED_KEYS - root.keys
            if (missing.isNotEmpty()) {
                throw ManifestException("missing required manifest keys: ${missing.sorted().joinToString(", ")}")
            }
            if (root.string("schema") != SCHEMA) {
                throw ManifestException("unsupported release schema")
            }

            val unknownKeys = root.keys - KNOWN_KEYS
            if (unknownKeys.isNotEmpty()) {
                throw ManifestException("unknown manifest keys: ${unknownKeys.sorted().joinToString(", ")}")
            }

            val channel = root.nonBlankString("channel")
            if (channel !in setOf("stable", "beta", "nightly")) {
                throw ManifestException("invalid release channel: $channel")
            }

            val runtimeCompat = root.optObject("runtimeCompatibility") ?: throw ManifestException("runtimeCompatibility is required")
            val supportedAbis = runtimeCompat.array("supportedAbis")?.mapIndexed { index, value ->
                value as? String
                    ?: throw ManifestException(
                        "runtimeCompatibility.supportedAbis[$index] must be a string"
                    )
            } ?: emptyList()
            val requiresRoot = runtimeCompat.optBoolean("requiresRoot", false)
            val requiresTermux = runtimeCompat.optBoolean("requiresTermux", false)
            val minAndroidVersion = runtimeCompat.nonBlankString("minAndroidVersion")

            val runtimeAsset = root.optObject("runtimeAsset")?.let { obj ->
                validateRuntimeAsset(obj)
            }

            // A runtime asset without verifiable signature metadata must be
            // blocked: signature metadata is mandatory whenever an asset is present.
            val runtimeSignatures = if (runtimeAsset == null) {
                null
            } else {
                root.optObject("runtimeSignatures")?.let { sigObj ->
                    ReleaseManifest.RuntimeSignatureInfo(
                        ed25519SignatureB64 = sigObj.nonBlankString("ed25519SignatureB64"),
                        checksumsSha256 = sigObj.nonBlankString("checksumsSha256"),
                    )
                } ?: throw ManifestException("runtimeSignatures is required when runtimeAsset is present")
            }

            return ReleaseManifest(
                schema = root.string("schema"),
                repository = root.nonBlankString("repository"),
                channel = channel,
                versionName = root.nonBlankString("versionName"),
                versionCode = root.longField("versionCode"),
                commitSha = root.nonBlankString("commitSha"),
                publicationTimestamp = root.nonBlankString("publicationTimestamp"),
                apkAssetName = root.nonBlankString("apkAssetName"),
                apkAssetSize = root.longField("apkAssetSize"),
                apkSha256 = root.hexString("apkSha256"),
                signingCertificateSha256 = root.hexString("signingCertificateSha256"),
                packageName = root.nonBlankString("packageName"),
                minSdkVersion = root.nonBlankString("minSdkVersion"),
                runtimeCompatibility = RuntimeCompatibilityInfo(
                    supportedAbis = supportedAbis,
                    requiresRoot = requiresRoot,
                    requiresTermux = requiresTermux,
                    minAndroidVersion = minAndroidVersion,
                ),
                runtimeAsset = runtimeAsset,
                runtimeSignatures = runtimeSignatures,
            )
        }

        private fun validateRuntimeAsset(obj: StrictJsonObject): ReleaseManifest.RuntimeAssetInfo {
            val assetName = obj.nonBlankString("assetName")
            val downloadUrl = obj.nonBlankString("downloadUrl")
            validateDownloadUrl(downloadUrl)
            val assetSize = obj.longField("assetSize")
            if (assetSize <= 0) {
                throw ManifestException("assetSize must be positive")
            }
            if (assetSize > MAX_RUNTIME_ASSET_SIZE_BYTES) {
                throw ManifestException("assetSize exceeds the $MAX_RUNTIME_ASSET_SIZE_BYTES byte manifest bound")
            }
            val assetSha256 = obj.hexString("assetSha256")
            return ReleaseManifest.RuntimeAssetInfo(assetName, downloadUrl, assetSize, assetSha256)
        }

        private fun validateDownloadUrl(url: String) {
            if (!url.startsWith("https://", ignoreCase = true)) {
                throw ManifestException("runtime download URL must use HTTPS: $url")
            }
            val parsed = try {
                java.net.URL(url)
            } catch (_: Exception) {
                throw ManifestException("runtime download URL is not parseable: $url")
            }
            val host = parsed.host ?: throw ManifestException("runtime download URL has no host: $url")
            if (host.lowercase() !in ALLOWED_DOWNLOAD_HOSTS) {
                throw ManifestException("runtime download URL host is not allowlisted: $host")
            }
            // Redirect policy: redirects are followed manually, hop by hop, and every
            // redirect target must pass the same HTTPS and allowlist checks during
            // download. The manifest must reference a direct allowlisted host.
        }
    }
}

class ManifestException(message: String) : IllegalArgumentException(message)
