package ai.mordecai.mcp;

import static org.assertj.core.api.Assertions.*;

import org.junit.jupiter.api.Test;
import java.io.File;
import java.util.List;

/**
 * Unit tests for Gradle command construction and task allowlisting.
 */
class GradleCommandTest {

    @Test
    void allowsAssembleDebugTask() {
        assertThat(GradleCommand.taskAllowed(":android-shell:assembleDebug")).isTrue();
    }

    @Test
    void allowsBundleReleaseForAnyModule() {
        assertThat(GradleCommand.taskAllowed(":app:bundleRelease")).isTrue();
        assertThat(GradleCommand.taskAllowed(":feature:assembleDebug")).isTrue();
    }

    @Test
    void allowsShellTestTask() {
        assertThat(GradleCommand.taskAllowed(":android-shell:testDebugUnitTest")).isTrue();
    }

    @Test
    void rejectsDisallowedTasks() {
        assertThat(GradleCommand.taskAllowed("assembleDebug")).isFalse();
        assertThat(GradleCommand.taskAllowed(":android-shell:help")).isFalse();
        assertThat(GradleCommand.taskAllowed(":android-shell:assembleDebug --offline")).isFalse();
        assertThat(GradleCommand.taskAllowed(":android-shell:assembleDebug; rm -rf /")).isFalse();
        assertThat(GradleCommand.taskAllowed(":android-shell:assembleDebug && true")).isFalse();
        assertThat(GradleCommand.taskAllowed(null)).isFalse();
        assertThat(GradleCommand.taskAllowed("")).isFalse();
    }

    @Test
    void buildContainsGradlewAndTask() {
        File repo = new File(".").getAbsoluteFile();
        List<String> argv = GradleCommand.build(repo.getPath(), ":android-shell:assembleDebug", 1800);
        assertThat(argv).contains(new File(repo, "gradlew").getAbsolutePath());
        assertThat(argv).contains("--no-daemon");
        assertThat(argv).contains(":android-shell:assembleDebug");
        assertThat(argv).doesNotContain("--offline");
    }

    @Test
    void buildRejectsDisallowedTask() {
        assertThatThrownBy(() -> GradleCommand.build(".", ":android-shell:help", 1800))
            .isInstanceOf(IllegalArgumentException.class)
            .hasMessageContaining("Task not allowed");
    }
}
