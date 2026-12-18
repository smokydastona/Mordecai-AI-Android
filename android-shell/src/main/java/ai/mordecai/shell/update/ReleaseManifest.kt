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
        val assetName: String?,
        val assetSize: Long?,
        val assetSha256: String?,
    )

    data class RuntimeSignatureInfo(
        val ed25519SignatureB64: String?,
        val checksumsSha256: String?,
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
        private val REQUIRED_KEYS = setOf(
            "schema", "repository", "channel", "versionName", "versionCode",
            "commitSha", "publicationTimestamp", "apkAssetName", "apkAssetSize",
            "apkSha256", "signingCertificateSha256", "packageName", "minSdkVersion",
            "runtimeCompatibility",
        )

        fun parse(text: String): ReleaseManifest {
            val root = StrictJsonObject.parse(text)
            val missing = REQUIRED_KEYS - root.keys
            if (missing.isNotEmpty()) {
                throw ManifestException("missing required manifest keys: ${missing.sorted().joinToString(", ")}")
            }
            if (root.string("schema") != SCHEMA) {
                throw ManifestException("unsupported release schema")
            }

            val channel = root.nonBlankString("channel")
            if (channel !in setOf("stable", "beta", "nightly")) {
                throw ManifestException("invalid release channel: $channel")
            }

            val runtimeCompat = root.optObject("runtimeCompatibility") ?: throw ManifestException("runtimeCompatibility is required")
            val supportedAbis = runtimeCompat.array("supportedAbis")?.let { arr ->
                (0 until arr.length()).mapNotNull { arr.optString(it) }
            } ?: emptyList()
            val requiresRoot = runtimeCompat.optBoolean("requiresRoot", false)
            val requiresTermux = runtimeCompat.optBoolean("requiresTermux", false)
            val minAndroidVersion = runtimeCompat.nonBlankString("minAndroidVersion")

            val runtimeAsset = root.optObject("runtimeAsset")?.let {
                ReleaseManifest.RuntimeAssetInfo(
                    assetName = it.optString("assetName"),
                    assetSize = it.optLong("assetSize", -1).takeIf { it >= 0 },
                    assetSha256 = it.optString("assetSha256"),
                )
            }

            val runtimeSignatures = root.optObject("runtimeSignatures")?.let {
                ReleaseManifest.RuntimeSignatureInfo(
                    ed25519SignatureB64 = it.optString("ed25519SignatureB64"),
                    checksumsSha256 = it.optString("checksumsSha256"),
                )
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
    }
}

class ManifestException(message: String) : IllegalArgumentException(message)
