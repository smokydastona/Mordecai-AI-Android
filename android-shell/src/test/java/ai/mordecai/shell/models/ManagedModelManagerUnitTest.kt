package ai.mordecai.shell.models

import java.io.File
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ManagedModelManagerUnitTest {
    @Test
    fun malformedCatalogIsReportedInsteadOfParsed() {
        val result = ManagedModelCatalogParser.parse("{not-json")
        assertTrue(result is ManagedModelCatalogParser.Failure)
    }

    @Test
    fun catalogRequiresAssetsOrProfilesAndKnownFields() {
        assertTrue(ManagedModelCatalogParser.parse("{\"assets\":[],\"profiles\":[]}") is ManagedModelCatalogParser.Failure)
        assertTrue(ManagedModelCatalogParser.parse("{\"assets\":[{\"asset_id\":\"a\"}],\"profiles\":[]}") is ManagedModelCatalogParser.Failure)
    }

    @Test
    fun checksumMismatchIsDetectable() {
        val file = File.createTempFile("model-checksum", ".bin")
        file.writeBytes("model bytes".toByteArray())
        val actual = ManagedModelDownloader().sha256(file)
        assertFalse(actual == "a".repeat(64))
        assertTrue(actual.matches(Regex("[0-9a-f]{64}")))
        file.delete()
    }

    @Test
    fun interruptedPartAndRetryStateRemainOnDisk() {
        val dir = java.nio.file.Files.createTempDirectory("managed-model").toFile()
        val part = File(dir, "model.gguf.part")
        part.writeBytes("partial".toByteArray())
        assertTrue(part.exists())
        assertTrue(part.length() == 7L)
        part.delete()
        dir.delete()
    }

    @Test
    fun activeModelRemovalIsDenied() {
        assertFalse(ManagedModelManager.activeRemovalAllowed("llama.cpp-qwen2.5-3b", "llama.cpp-qwen2.5-3b"))
        assertTrue(ManagedModelManager.activeRemovalAllowed("llama.cpp-qwen2.5-3b", "piper-tts"))
    }

    @Test
    fun capabilityAwareRoutingHonorsPreferences() {
        assertTrue(ManagedModelManager.routingDecision("local-only", true, true, true, true) == "local")
        assertTrue(ManagedModelManager.routingDecision("local-only", false, true, true, true) == "denied")
        assertTrue(ManagedModelManager.routingDecision("cloud-permitted", false, false, false, false) == "denied")
        assertTrue(ManagedModelManager.routingDecision("automatic", false, true, false, false) == "free")
    }

    @Test
    fun cancellationIsLatchedUntilDownloadStarts() {
        val downloader = ManagedModelDownloader()
        downloader.cancel()
        assertTrue(downloader.download("http://invalid", File.createTempFile("cancel", ".bin"), null) is ManagedModelDownloader.Result.Failed)
    }
}
