package ai.mordecai.mcp;

import static org.assertj.core.api.Assertions.*;

import org.junit.jupiter.api.Test;
import java.nio.file.Files;
import java.nio.file.Path;

/**
 * Unit tests for APK path validation. No real APK parsing is required.
 */
class ApkInspectorTest {

    @Test
    void blocksPathEscapingRoot() throws Exception {
        Path root = Files.createTempDirectory("apk-root");
        java.util.Map<String, Object> result = ApkInspector.inspect(
            root.resolve("../escape.apk").toString(), root.toString());
        assertThat(result.get("status")).isEqualTo("blocked");
        assertThat((String) result.get("reason")).contains("escapes");
        Files.walk(root).sorted(java.util.Comparator.reverseOrder())
            .map(Path::toFile).forEach(java.io.File::delete);
    }

    @Test
    void blocksMissingApkInsideRoot() throws Exception {
        Path root = Files.createTempDirectory("apk-root");
        java.util.Map<String, Object> result = ApkInspector.inspect(
            root.resolve("missing.apk").toString(), root.toString());
        assertThat(result.get("status")).isEqualTo("blocked");
        assertThat((String) result.get("reason")).contains("not found");
        Files.walk(root).sorted(java.util.Comparator.reverseOrder())
            .map(Path::toFile).forEach(java.io.File::delete);
    }

    @Test
    void rejectsSymlinkEscape() throws Exception {
        Path root = Files.createTempDirectory("apk-root");
        Path outside = Files.createTempDirectory("apk-outside");
        Path link = root.resolve("link.apk");
        try {
            Files.createSymbolicLink(link, outside.resolve("target.apk"));
        } catch (UnsupportedOperationException e) {
            // Symlinks unsupported on this filesystem; skip.
            Files.walk(outside).sorted(java.util.Comparator.reverseOrder())
                .map(Path::toFile).forEach(java.io.File::delete);
            Files.walk(root).sorted(java.util.Comparator.reverseOrder())
                .map(Path::toFile).forEach(java.io.File::delete);
            return;
        }
        java.util.Map<String, Object> result = ApkInspector.inspect(link.toString(), root.toString());
        assertThat(result.get("status")).isEqualTo("blocked");
        Files.walk(outside).sorted(java.util.Comparator.reverseOrder())
            .map(Path::toFile).forEach(java.io.File::delete);
        Files.walk(root).sorted(java.util.Comparator.reverseOrder())
            .map(Path::toFile).forEach(java.io.File::delete);
    }
}
