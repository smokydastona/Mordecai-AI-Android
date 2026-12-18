package ai.mordecai.shell.update

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

class UpdaterUnitTest {
    @get:Rule
    val temporary = TemporaryFolder()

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
          "apkSha256":"${"a".repeat(64)}",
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
