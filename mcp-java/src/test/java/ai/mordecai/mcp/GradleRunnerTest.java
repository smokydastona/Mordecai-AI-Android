package ai.mordecai.mcp;

import static org.assertj.core.api.Assertions.*;

import org.junit.jupiter.api.Test;
import java.util.List;

/**
 * Unit tests for timeout handling and process output capture.
 */
class GradleRunnerTest {

    @Test
    void capturesStdoutAndExitCode() {
        GradleRunner.GradleRunResult run = GradleRunner.run(
            List.of("/bin/echo", "hello"), ".", 10);
        assertThat(run.finished).isTrue();
        assertThat(run.timedOut).isFalse();
        assertThat(run.exitCode).isEqualTo(0);
        assertThat(run.output).contains("hello");
    }

    @Test
    void timesOutAndKillsProcess() {
        GradleRunner.GradleRunResult run = GradleRunner.run(
            List.of("/bin/sleep", "5"), ".", 1);
        assertThat(run.finished).isFalse();
        assertThat(run.timedOut).isTrue();
        assertThat(run.exitCode).isNotEqualTo(0);
    }

    @Test
    void capturesNonZeroExitCode() {
        GradleRunner.GradleRunResult run = GradleRunner.run(
            List.of("/bin/sh", "-c", "exit 7"), ".", 10);
        assertThat(run.finished).isTrue();
        assertThat(run.exitCode).isEqualTo(7);
        assertThat(run.timedOut).isFalse();
    }
}
