package ai.mordecai.mcp;

import static org.assertj.core.api.Assertions.*;

import org.junit.jupiter.api.Test;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

/**
 * Unit tests for Android project detection.
 */
class AndroidProjectDetectorTest {

    @Test
    void blocksMissingDirectory() {
        MapResult r = detect("/nonexistent/path/xyz");
        assertThat(r.status).isEqualTo("blocked");
    }

    @Test
    void detectsAndroidProject() throws Exception {
        Path dir = Files.createTempDirectory("android-project");
        Files.writeString(dir.resolve("settings.gradle.kts"), "rootProject.name = \"demo\"");
        Files.writeString(dir.resolve("build.gradle.kts"),
            "plugins { id(\"com.android.application\") version \"8.6.0\" }\nandroid { compileSdk = 35 namespace = \"com.example.demo\" }");
        Files.createDirectories(dir.resolve("src/main"));
        Files.writeString(dir.resolve("src/main/AndroidManifest.xml"), "<manifest/>");
        MapResult r = detect(dir.toString());
        assertThat(r.status).isEqualTo("verified");
        assertThat(r.has("has_settings_gradle")).isTrue();
        assertThat(r.get("compile_sdk")).isEqualTo("35");
        assertThat(r.get("namespace")).isEqualTo("com.example.demo");
        Files.walk(dir).sorted(java.util.Comparator.reverseOrder()).map(Path::toFile).forEach(File::delete);
    }

    @Test
    void blocksNonAndroidProject() throws Exception {
        Path dir = Files.createTempDirectory("plain-project");
        Files.writeString(dir.resolve("build.gradle.kts"), "plugins { id(\"java-library\") }");
        MapResult r = detect(dir.toString());
        assertThat(r.status).isEqualTo("blocked");
        Files.walk(dir).sorted(java.util.Comparator.reverseOrder()).map(Path::toFile).forEach(File::delete);
    }

    private MapResult detect(String path) {
        return new MapResult(AndroidProjectDetector.detect(path));
    }

    private static final class MapResult {
        private final java.util.Map<String, Object> map;
        String status;
        MapResult(java.util.Map<String, Object> map) {
            this.map = map;
            this.status = (String) map.get("status");
        }
        boolean has(String key) { return map.containsKey(key); }
        Object get(String key) { return map.get(key); }
    }
}
