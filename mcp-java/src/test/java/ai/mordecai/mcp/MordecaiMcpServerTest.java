package ai.mordecai.mcp;

import static org.assertj.core.api.Assertions.*;

import org.junit.jupiter.api.Test;
import java.util.Map;

/**
 * Unit tests for MordecaiMcpServer core logic.
 * Tests validation, toolchain detection, and project detection
 * without requiring network or external processes.
 */
class MordecaiMcpServerTest {

    private final MordecaiMcpServer server = new MordecaiMcpServer();

    @Test
    void mordecaiHealth_rejectsNonLoopbackUrl() {
        Map<String, Object> result = server.mordecaiHealth("http://example.com:8000", null);
        assertThat(result.get("status")).isEqualTo("blocked");
        assertThat((String) result.get("reason")).contains("Only loopback URLs are allowed");
    }

    @Test
    void mordecaiHealth_acceptsLocalhost() {
        Map<String, Object> result = server.mordecaiHealth("http://localhost:8000", null);
        assertThat(result.get("status")).isEqualTo("verified");
        assertThat(result.get("reachable")).isEqualTo(true);
    }

    @Test
    void mordecaiHealth_accepts127Dot0Dot0Dot1() {
        Map<String, Object> result = server.mordecaiHealth("http://127.0.0.1:8000", null);
        assertThat(result.get("status")).isEqualTo("verified");
        assertThat(result.get("reachable")).isEqualTo(true);
    }

    @Test
    void mordecaiHealth_acceptsIpv6Loopback() {
        Map<String, Object> result = server.mordecaiHealth("http://[::1]:8000", null);
        assertThat(result.get("status")).isEqualTo("verified");
    }

    @Test
    void mordecaiHealth_rejectsBlankUrl() {
        Map<String, Object> result = server.mordecaiHealth("", null);
        assertThat(result.get("status")).isEqualTo("blocked");
    }

    @Test
    void mordecaiToolchainDetect_returnsVerified() {
        Map<String, Object> result = server.mordecaiToolchainDetect(null);
        assertThat(result.get("status")).isEqualTo("verified");
        assertThat(result.get("toolchains")).isInstanceOf(Map.class);
        @SuppressWarnings("unchecked")
        Map<String, Object> toolchains = (Map<String, Object>) result.get("toolchains");
        assertThat(toolchains).containsKey("java");
        assertThat(toolchains).containsKey("gradle");
        assertThat(toolchains).containsKey("android_sdk");
    }

    @Test
    void mordecaiAndroidProjectDetect_blocksMissingDirectory() {
        Map<String, Object> result = server.mordecaiAndroidProjectDetect("/nonexistent/path/xyz", null);
        assertThat(result.get("status")).isEqualTo("blocked");
    }

    @Test
    void mordecaiAndroidProjectDetect_identifiesRootProject() {
        Map<String, Object> result = server.mordecaiAndroidProjectDetect("..", null);
        assertThat(result.get("status")).isEqualTo("verified");
        assertThat(result.get("has_gradle_wrapper")).isEqualTo(true);
        assertThat(result.get("has_settings_gradle")).isEqualTo(true);
        assertThat(result.get("has_build_gradle")).isEqualTo(true);
    }

    @Test
    void serverInfo_returnsMetadata() {
        Map<String, Object> info = server.serverInfo();
        assertThat(info.get("name")).isEqualTo("mordecai-java-mcp");
        assertThat(info.get("java_requirement")).isEqualTo("17+");
        assertThat(info.get("loopback_only")).isEqualTo(true);
    }

    @Test
    void javaBridgeUsage_returnsNonEmptyText() {
        String usage = server.javaBridgeUsage();
        assertThat(usage).isNotEmpty();
        assertThat(usage).contains("stdio");
        assertThat(usage).contains("SSE");
    }
}
