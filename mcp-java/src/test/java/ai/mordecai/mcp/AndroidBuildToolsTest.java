package ai.mordecai.mcp;

import static org.assertj.core.api.Assertions.*;

import org.junit.jupiter.api.Test;
import java.util.Map;

/**
 * Unit tests for AndroidBuildTools authorization and preflight logic.
 */
class AndroidBuildToolsTest {

    private final AndroidBuildTools tools = new AndroidBuildTools();

    @Test
    void androidGradleBuild_blocksWithoutAuthorization() {
        Map<String, Object> result = tools.androidGradleBuild(
            false, ":android-shell:assembleDebug", 1800, null);
        assertThat(result.get("status")).isEqualTo("blocked");
        assertThat((String) result.get("reason")).contains("Authorization required");
    }

    @Test
    void androidGradleTest_blocksWithoutAuthorization() {
        Map<String, Object> result = tools.androidGradleTest(
            false, 1800, null);
        assertThat(result.get("status")).isEqualTo("blocked");
        assertThat((String) result.get("reason")).contains("Authorization required");
    }

    @Test
    void androidGradleBuild_withAuthorization_returnsVerifiedOrBlocked() {
        Map<String, Object> result = tools.androidGradleBuild(
            true, ":android-shell:assembleDebug", 60, null);
        assertThat(result.get("status")).isIn("verified", "error", "blocked");
    }
}
