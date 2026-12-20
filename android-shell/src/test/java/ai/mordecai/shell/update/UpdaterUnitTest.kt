package ai.mordecai.shell.update

import android.content.Context
import ai.mordecai.shell.runtime.RuntimeSignatureVerifier
import java.io.File
import java.security.KeyPairGenerator
import java.security.MessageDigest
import java.security.PrivateKey
import java.security.PublicKey
import java.security.Signature
import java.nio.charset.StandardCharsets
import java.util.Base64
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment

@RunWith(RobolectricTestRunner::class)
class UpdaterUnitTest {
    @get:Rule
    val temporary = TemporaryFolder()

    private val hex64 = "a".repeat(64)

    private val validManifest = """
        {
          "schema":"mordecai-release/v1",
          "repository":"smokydastona/Mordecai-AI-Android",
          "channel":"stable",
          "versionName":"0.2.0",
          "versionCode":2,
          "commitSha":"abc123def456",
          "publicationTimestamp":"2026-12-17T12:00:00Z",
          "apkAssetName":"mordecai-0.2.0.apk",
          "apkAssetSize":12345678,
          "apkSha256":"$hex64",
          "signingCertificateSha256":"${"b".repeat(64)}",
          "packageName":"ai.mordecai.shell",
          "minSdkVersion":"24",
          "runtimeCompatibility":{
            "supportedAbis":["arm64-v8a","x86_64","armeabi-v7a"],
            "requiresRoot":false,
            "requiresTermux":false,
            "minAndroidVersion":"7.0"
          }
        }
    """.trimIndent()

    private val validRuntimeAssetManifest = """
        {
          "schema":"mordecai-release/v1",
          "repository":"smokydastona/Mordecai-AI-Android",
          "channel":"stable",
          "versionName":"0.2.0",
          "versionCode":2,
          "commitSha":"abc123def456",
          "publicationTimestamp":"2026-12-17T12:00:00Z",
          "apkAssetName":"mordecai-0.2.0.apk",
          "apkAssetSize":12345678,
          "apkSha256":"$hex64",
          "signingCertificateSha256":"${"b".repeat(64)}",
          "packageName":"ai.mordecai.shell",
          "minSdkVersion":"24",
          "runtimeCompatibility":{
            "supportedAbis":["arm64-v8a","x86_64","armeabi-v7a"],
            "requiresRoot":false,
            "requiresTermux":false,
            "minAndroidVersion":"7.0"
          },
          "runtimeAsset":{
            "assetName":"mordecai-runtime-2.tar.gz",
            "downloadUrl":"https://objects.githubusercontent.com/assets/123456/runtime-2.tar.gz",
            "assetSize":1024,
            "assetSha256":"${"c".repeat(64)}"
          },
          "runtimeSignatures":{
            "ed25519SignatureB64":"${"d".repeat(88)}",
            "checksumsSha256":"${"c".repeat(64)}"
          }
        }
    """.trimIndent()

    private fun context(): Context = RuntimeEnvironment.getApplication()

    private fun githubClient() = GitHubReleaseClient("owner", "repository", "manifest.json", "manifest.signature")

    private fun testManifest(
        asset: ReleaseManifest.RuntimeAssetInfo? = null,
        signatures: ReleaseManifest.RuntimeSignatureInfo? = null,
    ): ReleaseManifest =
        ReleaseManifest(
            schema = "mordecai-release/v1",
            repository = "owner/repository",
            channel = "stable",
            versionName = "0.2.0",
            versionCode = 2,
            commitSha = "abc123def456",
            publicationTimestamp = "2026-12-17T12:00:00Z",
            apkAssetName = "mordecai-0.2.0.apk",
            apkAssetSize = 12345678,
            apkSha256 = "a".repeat(64),
            signingCertificateSha256 = "b".repeat(64),
            packageName = "ai.mordecai.shell",
            minSdkVersion = "24",
            runtimeCompatibility = ReleaseManifest.RuntimeCompatibilityInfo(
                supportedAbis = listOf("arm64-v8a", "x86_64", "armeabi-v7a"),
                requiresRoot = false,
                requiresTermux = false,
                minAndroidVersion = "7.0",
            ),
            runtimeAsset = asset,
            runtimeSignatures = signatures,
        )

    private fun sha256Hex(bytes: ByteArray): String =
        MessageDigest.getInstance("SHA-256").digest(bytes).joinToString("") { "%02x".format(it.toInt() and 0xff) }

    private fun generateEd25519Pair(): Pair<PrivateKey, PublicKey> {
        val pair = KeyPairGenerator.getInstance("Ed25519").generateKeyPair()
        return pair.private to pair.public
    }

    private fun rawPublicKeyBytes(publicKey: PublicKey): ByteArray {
        val encoded = publicKey.encoded ?: error("public key has no encoding")
        // SubjectPublicKeyInfo prefix for Ed25519 is 12 bytes before the raw 32-byte key.
        return encoded.drop(12).take(32).toByteArray()
    }

    private fun signEd25519Digest(privateKey: PrivateKey, digestHex: String): ByteArray {
        val sig = Signature.getInstance("Ed25519")
        sig.initSign(privateKey)
        sig.update(digestHex.toByteArray(StandardCharsets.UTF_8))
        return sig.sign()
    }

    private fun archiveBytes() = ByteArray(4096) { (it % 97).toByte() }

    @Test
    fun strictManifestParserAcceptsExactV1Document() {
        val manifest = ReleaseManifest.Parser.parse(validManifest)
        assertEquals("mordecai-release/v1", manifest.schema)
        assertEquals("smokydastona/Mordecai-AI-Android", manifest.repository)
        assertEquals("stable", manifest.channel)
        assertEquals("0.2.0", manifest.versionName)
        assertEquals(2L, manifest.versionCode)
        assertEquals("abc123def456", manifest.commitSha)
        assertEquals("ai.mordecai.shell", manifest.packageName)
        assertEquals("24", manifest.minSdkVersion)
        assertEquals("7.0", manifest.runtimeCompatibility.minAndroidVersion)
        assertFalse(manifest.runtimeCompatibility.requiresRoot)
        assertFalse(manifest.runtimeCompatibility.requiresTermux)
        assertTrue(manifest.runtimeCompatibility.supportedAbis.contains("arm64-v8a"))
        assertNull(manifest.runtimeAsset)
        assertNull(manifest.runtimeSignatures)
    }

    @Test
    fun strictManifestParserAcceptsRuntimeAssetContract() {
        val manifest = ReleaseManifest.Parser.parse(validRuntimeAssetManifest)
        assertNotNull(manifest.runtimeAsset)
        assertEquals("mordecai-runtime-2.tar.gz", manifest.runtimeAsset!!.assetName)
        assertEquals("https://objects.githubusercontent.com/assets/123456/runtime-2.tar.gz", manifest.runtimeAsset!!.downloadUrl)
        assertEquals(1024L, manifest.runtimeAsset!!.assetSize)
        assertEquals("c".repeat(64), manifest.runtimeAsset!!.assetSha256)
        assertNotNull(manifest.runtimeSignatures)
    }

    @Test
    fun strictManifestParserAcceptsMultipleSupportedAbis() {
        val text = validManifest.replace(
            "\"supportedAbis\":[\"arm64-v8a\",\"x86_64\",\"armeabi-v7a\"]",
            "\"supportedAbis\":[\"arm64-v8a\",\"x86_64\",\"armeabi-v7a\",\"riscv64\"]"
        )
        val manifest = ReleaseManifest.Parser.parse(text)
        assertEquals(listOf("arm64-v8a", "x86_64", "armeabi-v7a", "riscv64"), manifest.runtimeCompatibility.supportedAbis)
    }

    @Test
    fun strictManifestParserAcceptsEmptySupportedAbis() {
        val text = validManifest.replace(
            "\"supportedAbis\":[\"arm64-v8a\",\"x86_64\",\"armeabi-v7a\"]",
            "\"supportedAbis\":[]"
        )
        val manifest = ReleaseManifest.Parser.parse(text)
        assertTrue(manifest.runtimeCompatibility.supportedAbis.isEmpty())
    }

    @Test
    fun strictManifestParserRejectsNonArraySupportedAbis() {
        val text = validManifest.replace(
            "\"supportedAbis\":[\"arm64-v8a\",\"x86_64\",\"armeabi-v7a\"]",
            "\"supportedAbis\":\"arm64-v8a\""
        )
        try {
            ReleaseManifest.Parser.parse(text)
            assertFalse("non-array supportedAbis was accepted", true)
        } catch (_: ManifestException) {
            assertTrue(true)
        }
    }

    @Test
    fun strictManifestParserRejectsSupportedAbisContainingNonStrings() {
        val text = validManifest.replace(
            "\"supportedAbis\":[\"arm64-v8a\",\"x86_64\",\"armeabi-v7a\"]",
            "\"supportedAbis\":[\"arm64-v8a\",42,true]"
        )
        try {
            ReleaseManifest.Parser.parse(text)
            assertFalse("supportedAbis with non-string elements was accepted", true)
        } catch (_: ManifestException) {
            assertTrue(true)
        }
    }

    @Test
    fun strictManifestParserRejectsMissingAndUnknownFields() {
        val malformed = listOf(
            "{}",
            validManifest.replace("mordecai-release/v1", "mordecai-release/v2"),
            validManifest.replace("\"channel\":\"stable\"", "\"channel\":\"alpha\""),
            validManifest.replace("\"repository\":\"smokydastona/Mordecai-AI-Android\"", "\"repository\":42"),
            validManifest.replace("}", ",\"extra\":true}"),
        )
        malformed.forEach { text ->
            try {
                ReleaseManifest.Parser.parse(text)
                assertFalse("malformed manifest was accepted: $text", true)
            } catch (_: ManifestException) {
                assertTrue(true)
            }
        }
    }

    @Test
    fun strictManifestParserRejectsRuntimeAssetMissingDownloadUrl() {
        val text = validRuntimeAssetManifest.replace("\"downloadUrl\":\"https://objects.githubusercontent.com/assets/123456/runtime-2.tar.gz\",", "")
        try {
            ReleaseManifest.Parser.parse(text)
            assertFalse("manifest without downloadUrl was accepted", true)
        } catch (_: ManifestException) {
            assertTrue(true)
        }
    }

    @Test
    fun strictManifestParserRejectsBlankAssetName() {
        val text = validRuntimeAssetManifest.replace("\"assetName\":\"mordecai-runtime-2.tar.gz\"", "\"assetName\":\"   \"")
        try {
            ReleaseManifest.Parser.parse(text)
            assertFalse("blank asset name was accepted", true)
        } catch (_: ManifestException) {
            assertTrue(true)
        }
    }

    @Test
    fun strictManifestParserRejectsNonHttpsDownloadUrl() {
        val text = validRuntimeAssetManifest.replace("https://objects.githubusercontent.com", "http://objects.githubusercontent.com")
        try {
            ReleaseManifest.Parser.parse(text)
            assertFalse("non-HTTPS download URL was accepted", true)
        } catch (_: ManifestException) {
            assertTrue(true)
        }
    }

    @Test
    fun strictManifestParserRejectsDisallowedDownloadHost() {
        val text = validRuntimeAssetManifest.replace("https://objects.githubusercontent.com/assets/123456/runtime-2.tar.gz", "https://evil.example.com/runtime.tar.gz")
        try {
            ReleaseManifest.Parser.parse(text)
            assertFalse("disallowed download host was accepted", true)
        } catch (_: ManifestException) {
            assertTrue(true)
        }
    }

    @Test
    fun strictManifestParserRejectsInvalidAssetSize() {
        val base = validRuntimeAssetManifest
        listOf("\"assetSize\":0", "\"assetSize\":-1", "\"assetSize\":${2_000_000_001L}").forEach { replacement ->
            val text = base.replace("\"assetSize\":1024", replacement)
            try {
                ReleaseManifest.Parser.parse(text)
                assertFalse("asset size $replacement was accepted", true)
            } catch (_: ManifestException) {
                assertTrue(true)
            }
        }
    }

    @Test
    fun strictManifestParserRejectsInvalidAssetSha256() {
        val text = validRuntimeAssetManifest.replace("\"assetSha256\":\"${"c".repeat(64)}\"", "\"assetSha256\":\"not-a-sha256\"")
        try {
            ReleaseManifest.Parser.parse(text)
            assertFalse("invalid asset SHA-256 was accepted", true)
        } catch (_: ManifestException) {
            assertTrue(true)
        }
    }

    @Test
    fun strictManifestParserRequiresRuntimeSignaturesWhenRuntimeAssetPresent() {
        val text = validRuntimeAssetManifest
            .replace("""            "assetSha256":"${"c".repeat(64)}"
          },""", """            "assetSha256":"${"c".repeat(64)}"
          }""")
            .replace(""",\n          "runtimeSignatures":{
            "ed25519SignatureB64":"${"d".repeat(88)}",
            "checksumsSha256":"${"c".repeat(64)}"
          }""", "")
        try {
            ReleaseManifest.Parser.parse(text)
            assertFalse("runtime asset without signatures was accepted", true)
        } catch (_: ManifestException) {
            assertTrue(true)
        }
    }

    @Test
    fun packageAndVersionMismatchIsRejectedByManifestValues() {
        val manifest = ReleaseManifest.Parser.parse(validManifest)
        assertEquals("package name mismatch", manifest.mismatchFor(
            manifest.apkSha256,
            "different.package",
            manifest.versionCode,
            manifest.versionName,
            manifest.signingCertificateSha256,
        ))
        assertEquals("versionCode mismatch", manifest.mismatchFor(
            manifest.apkSha256,
            manifest.packageName,
            1,
            manifest.versionName,
            manifest.signingCertificateSha256,
        ))
        assertEquals("signing certificate SHA-256 mismatch", manifest.mismatchFor(
            manifest.apkSha256,
            manifest.packageName,
            manifest.versionCode,
            manifest.versionName,
            "d".repeat(64),
        ))
    }

    @Test
    fun missingPublicKeyIsExplicitlyUnavailable() {
        val verifier = ReleaseSignatureVerifier("")
        assertTrue(verifier.verify("manifest".toByteArray(), "signature".toByteArray()) is ReleaseSignatureVerifier.Result.Unavailable)
    }

    @Test
    fun runtimeSignatureVerificationVerifiesSignedArchive() {
        val (privateKey, publicKey) = generateEd25519Pair()
        val content = archiveBytes()
        val digest = sha256Hex(content)
        val signature = signEd25519Digest(privateKey, digest)
        val publicKeyBase64 = Base64.getEncoder().encodeToString(rawPublicKeyBytes(publicKey))
        val signatureBase64 = Base64.getEncoder().encodeToString(signature)

        val manifest = testManifest(
            asset = ReleaseManifest.RuntimeAssetInfo(
                assetName = "runtime.tar.gz",
                downloadUrl = "https://github.com/owner/repository/releases/download/v2/runtime.tar.gz",
                assetSize = content.size.toLong(),
                assetSha256 = digest,
            ),
            signatures = ReleaseManifest.RuntimeSignatureInfo(
                ed25519SignatureB64 = signatureBase64,
                checksumsSha256 = digest,
            ),
        )

        var staged = false
        var cleaned = false
        val result = UpdateManager(context(), githubClient(), publicKeyBase64).verifyRuntimeSignature(manifest) { url, destination, expectedBytes ->
            assertEquals("https://github.com/owner/repository/releases/download/v2/runtime.tar.gz", url)
            assertEquals(content.size.toLong(), expectedBytes)
            destination.outputStream().use { it.write(content) }
            staged = true
            UpdateDownloader.Result.Completed(destination)
        }
        assertTrue(staged)
        assertTrue(result is RuntimeSignatureVerifier.Result.Verified)
        assertTrue(File(context().cacheDir, "updates/runtime-2.tar.gz").exists())
        assertFalse(File(context().cacheDir, "updates/runtime-2.tar.gz.part").exists())
    }

    @Test
    fun runtimeSignatureVerificationRejectsChecksumMismatch() {
        val publicKeyBase64 = Base64.getEncoder().encodeToString(ByteArray(32))
        val content = archiveBytes()

        val manifest = testManifest(
            asset = ReleaseManifest.RuntimeAssetInfo(
                assetName = "runtime.tar.gz",
                downloadUrl = "https://github.com/owner/repository/releases/download/v2/runtime.tar.gz",
                assetSize = content.size.toLong(),
                assetSha256 = "0".repeat(64),
            ),
            signatures = ReleaseManifest.RuntimeSignatureInfo(
                ed25519SignatureB64 = Base64.getEncoder().encodeToString(ByteArray(64)),
                checksumsSha256 = "0".repeat(64),
            ),
        )

        val result = UpdateManager(context(), githubClient(), publicKeyBase64).verifyRuntimeSignature(manifest) { _, destination, _ ->
            destination.outputStream().use { it.write(content) }
            UpdateDownloader.Result.Completed(destination)
        }
        assertTrue(result is RuntimeSignatureVerifier.Result.ChecksumMismatch)
        assertFalse(File(context().cacheDir, "updates/runtime-2.tar.gz").exists())
        assertFalse(File(context().cacheDir, "updates/runtime-2.tar.gz.part").exists())
    }

    @Test
    fun runtimeSignatureVerificationRejectsInvalidSignature() {
        val (privateKey, publicKey) = generateEd25519Pair()
        val content = archiveBytes()
        val digest = sha256Hex(content)
        val wrongKey = KeyPairGenerator.getInstance("Ed25519").generateKeyPair()
        val signature = signEd25519Digest(wrongKey.private, digest)
        val signatureBase64 = Base64.getEncoder().encodeToString(signature)

        val manifest = testManifest(
            asset = ReleaseManifest.RuntimeAssetInfo(
                assetName = "runtime.tar.gz",
                downloadUrl = "https://github.com/owner/repository/releases/download/v2/runtime.tar.gz",
                assetSize = content.size.toLong(),
                assetSha256 = digest,
            ),
            signatures = ReleaseManifest.RuntimeSignatureInfo(
                ed25519SignatureB64 = signatureBase64,
                checksumsSha256 = digest,
            ),
        )

        val result = UpdateManager(context(), githubClient(), Base64.getEncoder().encodeToString(rawPublicKeyBytes(publicKey)))
            .verifyRuntimeSignature(manifest) { _, destination, _ ->
                destination.outputStream().use { it.write(content) }
                UpdateDownloader.Result.Completed(destination)
            }
        assertTrue(result is RuntimeSignatureVerifier.Result.InvalidSignature)
        assertFalse(File(context().cacheDir, "updates/runtime-2.tar.gz").exists())
    }

    @Test
    fun runtimeSignatureVerificationBlocksMissingSignatureMetadata() {
        val publicKeyBase64 = Base64.getEncoder().encodeToString(ByteArray(32))
        val content = archiveBytes()

        val manifest = testManifest(
            asset = ReleaseManifest.RuntimeAssetInfo(
                assetName = "runtime.tar.gz",
                downloadUrl = "https://github.com/owner/repository/releases/download/v2/runtime.tar.gz",
                assetSize = content.size.toLong(),
                assetSha256 = sha256Hex(content),
            ),
            signatures = null,
        )

        val result = UpdateManager(context(), githubClient(), publicKeyBase64).verifyRuntimeSignature(manifest) { _, _, _ ->
            error("downloader must not be invoked when signature metadata is missing")
        }
        assertTrue(result is RuntimeSignatureVerifier.Result.MissingSignature)
    }

    @Test
    fun runtimeSignatureVerificationBlocksMalformedSignaturePayload() {
        val publicKeyBase64 = Base64.getEncoder().encodeToString(ByteArray(32))
        val content = archiveBytes()

        val manifest = testManifest(
            asset = ReleaseManifest.RuntimeAssetInfo(
                assetName = "runtime.tar.gz",
                downloadUrl = "https://github.com/owner/repository/releases/download/v2/runtime.tar.gz",
                assetSize = content.size.toLong(),
                assetSha256 = sha256Hex(content),
            ),
            signatures = ReleaseManifest.RuntimeSignatureInfo(
                ed25519SignatureB64 = "!!!not-base64!!!",
                checksumsSha256 = sha256Hex(content),
            ),
        )

        val result = UpdateManager(context(), githubClient(), publicKeyBase64).verifyRuntimeSignature(manifest) { _, _, _ ->
            error("downloader must not be invoked with malformed signature metadata")
        }
        assertTrue(result is RuntimeSignatureVerifier.Result.InvalidKey)
    }

    @Test
    fun runtimeSignatureVerificationBlocksDownloadFailure() {
        val publicKeyBase64 = Base64.getEncoder().encodeToString(ByteArray(32))
        val content = archiveBytes()
        val digest = sha256Hex(content)

        val manifest = testManifest(
            asset = ReleaseManifest.RuntimeAssetInfo(
                assetName = "runtime.tar.gz",
                downloadUrl = "https://github.com/owner/repository/releases/download/v2/runtime.tar.gz",
                assetSize = content.size.toLong(),
                assetSha256 = digest,
            ),
            signatures = ReleaseManifest.RuntimeSignatureInfo(
                ed25519SignatureB64 = Base64.getEncoder().encodeToString(ByteArray(64)),
                checksumsSha256 = digest,
            ),
        )

        val result = UpdateManager(context(), githubClient(), publicKeyBase64).verifyRuntimeSignature(manifest) { _, _, _ ->
            UpdateDownloader.Result.Failed("repository unavailable")
        }
        assertTrue(result is RuntimeSignatureVerifier.Result.DownloadFailed)
        assertEquals("repository unavailable", (result as RuntimeSignatureVerifier.Result.DownloadFailed).reason)
        assertFalse(File(context().cacheDir, "updates/runtime-2.tar.gz").exists())
        assertFalse(File(context().cacheDir, "updates/runtime-2.tar.gz.part").exists())
    }

    @Test
    fun runtimeSignatureVerificationBlocksCancelledDownload() {
        val publicKeyBase64 = Base64.getEncoder().encodeToString(ByteArray(32))
        val content = archiveBytes()
        val digest = sha256Hex(content)

        val manifest = testManifest(
            asset = ReleaseManifest.RuntimeAssetInfo(
                assetName = "runtime.tar.gz",
                downloadUrl = "https://github.com/owner/repository/releases/download/v2/runtime.tar.gz",
                assetSize = content.size.toLong(),
                assetSha256 = digest,
            ),
            signatures = ReleaseManifest.RuntimeSignatureInfo(
                ed25519SignatureB64 = Base64.getEncoder().encodeToString(ByteArray(64)),
                checksumsSha256 = digest,
            ),
        )

        val result = UpdateManager(context(), githubClient(), publicKeyBase64).verifyRuntimeSignature(manifest) { _, _, _ ->
            UpdateDownloader.Result.Cancelled
        }
        assertTrue(result is RuntimeSignatureVerifier.Result.DownloadFailed)
        assertFalse(File(context().cacheDir, "updates/runtime-2.tar.gz").exists())
    }

    @Test
    fun runtimeSignatureWithNoAssetIsUnavailable() {
        val result = UpdateManager(context(), githubClient(), Base64.getEncoder().encodeToString(ByteArray(32)))
            .verifyRuntimeSignature(testManifest()) { _, _, _ ->
                error("downloader must not be invoked when no runtime asset exists")
            }
        assertTrue(result is RuntimeSignatureVerifier.Result.Unavailable)
    }

    @Test
    fun historyPersistsNewestFirstAndSurvivesReopen() {
        val historyFile = temporary.newFile("update-history.json")
        val history = UpdateHistoryStore.forFile(historyFile)
        history.record(UpdateHistoryStore.Entry(100, 1, 2, "failed", "test failure"))
        history.record(UpdateHistoryStore.Entry(200, 1, 2, "installed", "test install"))

        val reopened = UpdateHistoryStore.forFile(historyFile)
        val entries = reopened.readEntries()
        assertEquals(2, entries.size)
        assertEquals("installed", entries.first().status)
        assertEquals("failed", entries.last().status)
    }

    @Test
    fun interruptedDownloadLeavesRecoverableState() {
        val recoveryFile = temporary.newFile("recovery.json")
        val recovery = UpdateRecoveryManager.forFile(recoveryFile)
        recovery.markDownloading(1, 2)
        assertEquals("downloading", recovery.read().state)
        assertEquals(1L, recovery.read().previousVersionCode)
        assertEquals(2L, recovery.read().stagedVersionCode)

        recovery.markFailed("process interrupted")
        val reopened = UpdateRecoveryManager.forFile(recoveryFile)
        assertEquals("failed", reopened.read().state)
        assertEquals(1L, reopened.read().previousVersionCode)
        assertEquals(2L, reopened.read().stagedVersionCode)
        assertEquals("process interrupted", reopened.read().detail)
    }

    @Test
    fun recoveryCanDistinguishReadyInstallAndInstalled() {
        val recoveryFile = temporary.newFile("recovery-ready.json")
        val recovery = UpdateRecoveryManager.forFile(recoveryFile)
        recovery.markReady(1, 2)
        assertEquals("ready_to_install", recovery.read().state)
        recovery.markInstalled()
        assertEquals("idle", recovery.read().state)
    }

    @Test
    fun contentRangeMustMatchTheRequestedResumeOffsetAndSize() {
        assertTrue(UpdateDownloader.contentRangeMatches("bytes 100-199/200", 100, 200))
        assertFalse(UpdateDownloader.contentRangeMatches("bytes 0-99/200", 100, 200))
        assertFalse(UpdateDownloader.contentRangeMatches("bytes 100-199/201", 100, 200))
        assertFalse(UpdateDownloader.contentRangeMatches("bytes 100-200/201", 100, 200))
        assertFalse(UpdateDownloader.contentRangeMatches(null, 100, 200))
    }

    @Test
    fun cancellationLeavesExplicitRecoveryState() {
        val recoveryFile = temporary.newFile("recovery-cancelled.json")
        val recovery = UpdateRecoveryManager.forFile(recoveryFile)
        recovery.markDownloading(1, 2)
        recovery.markCancelled("operator cancelled staged download")
        assertEquals("cancelled", recovery.read().state)
        assertEquals("operator cancelled staged download", recovery.read().detail)
    }
}
