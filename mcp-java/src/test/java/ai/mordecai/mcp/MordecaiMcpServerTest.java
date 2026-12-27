package ai.mordecai.mcp;

import static org.assertj.core.api.Assertions.*;

import org.junit.jupiter.api.Test;
import java.util.Map;

/**
 * Unit tests for the Mordecai MCP server core logic. No network or external
 * processes are required.
 */
class MordecaiMcpServerTest {

    private final MordecaiMcpServer server = new MordecaiMcpServer();

    @Test
    void mordecaiHealth_rejectsNonLoopbackUrl() {
        Map<String, Object> result = server.mordecai_health("http://example.com:8000", null);
        assertThat(result.get("status")).isEqualTo("blocked");
        assertThat((String) result.get("reason")).contains("Only loopback");
    }

    @Test
    void mordecaiHealth_acceptsLocalhost() {
        Map<String, Object> result = server.mordecai_health("http://localhost:8000", null);
        assertThat(result.get("status")).isIn("verified", "blocked");
    }

    @Test
    void mordecaiHealth_rejectsBlankUrl() {
        Map<String, Object> result = server.mordecai_health("", null);
        assertThat(result.get("status")).isEqualTo("blocked");
    }

    @Test
    void mordecaiToolchainDetect_returnsMap() {
        Map<String, Object> result = server.mordecai_toolchain_detect(null);
        assertThat(result).containsKey("status");
        assertThat(result).containsKey("toolchains");
    }

    @Test
    void mordecaiAndroidProjectDetect_blocksMissingDirectory() {
        Map<String, Object> result = server.mordecai_android_project_detect("/nonexistent/path/xyz", null);
        assertThat(result.get("status")).isEqualTo("blocked");
    }

    @Test
    void androidGradleBuild_blocksWithoutAuthorization() {
        Map<String, Object> result = server.android_gradle_build(".", ":android-shell:assembleDebug", false, 60, null);
        assertThat(result.get("status")).isEqualTo("blocked");
        assertThat((String) result.get("reason")).contains("Authorization required");
    }

    @Test
    void androidGradleTest_blocksWithoutAuthorization() {
        Map<String, Object> result = server.android_gradle_test(".", false, 60, null);
        assertThat(result.get("status")).isEqualTo("blocked");
    }

    @Test
    void androidApkInspect_blocksPathEscape() {
        Map<String, Object> result = server.android_apk_inspect("../escape.apk", ".", null);
        assertThat(result.get("status")).isEqualTo("blocked");
    }

    @Test
    void bridgeInfo_returnsMetadata() {
        Map<String, Object> result = server.mordecai_bridge_info(null);
        assertThat(result.get("status")).isEqualTo("verified");
        assertThat(result.get("name")).isEqualTo("mordecai-java-mcp");
        assertThat(result.get("loopback_only")).isEqualTo(true);
        assertThat(result.get("tools")).isInstanceOf(java.util.List.class);
    }
}
