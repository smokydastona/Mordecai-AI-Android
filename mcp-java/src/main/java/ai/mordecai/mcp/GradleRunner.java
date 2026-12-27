package ai.mordecai.mcp;

import java.io.BufferedReader;
import java.io.File;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;

/**
 * Executes a Gradle command with a hard timeout. On timeout the process is
 * destroyed forcibly so nothing keeps running after the tool returns.
 */
public final class GradleRunner {

    private GradleRunner() {
    }

    public static GradleRunResult run(List<String> argv, String workingDirectory, int timeoutSeconds) {
        ProcessBuilder pb = new ProcessBuilder(argv);
        pb.directory(new File(workingDirectory == null ? "." : workingDirectory));
        pb.redirectErrorStream(true);

        Process process;
        try {
            process = pb.start();
        } catch (Exception e) {
            return new GradleRunResult(false, -1, "", false,
                    "Failed to start process: " + e.getMessage());
        }

        StringBuilder output = new StringBuilder();
        Thread reader = new Thread(() -> {
            try (BufferedReader in = new BufferedReader(
                    new InputStreamReader(process.getInputStream(), StandardCharsets.UTF_8))) {
                String line;
                while ((line = in.readLine()) != null) {
                    output.append(line).append('\n');
                }
            } catch (Exception ignored) {
            }
        }, "gradle-output-reader");
        reader.setDaemon(true);
        reader.start();

        boolean finished;
        try {
            finished = process.waitFor(timeoutSeconds, java.util.concurrent.TimeUnit.SECONDS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            process.destroyForcibly();
            return new GradleRunResult(false, -1, output.toString(), true,
                    "Interrupted while waiting for Gradle");
        }

        if (!finished) {
            process.destroyForcibly();
            try {
                process.waitFor(2, java.util.concurrent.TimeUnit.SECONDS);
            } catch (InterruptedException ignored) {
                Thread.currentThread().interrupt();
            }
            try {
                reader.join(2_000);
            } catch (InterruptedException ignored) {
                Thread.currentThread().interrupt();
            }
            return new GradleRunResult(false, -1, output.toString(), true,
                    "Gradle timed out after " + timeoutSeconds + " seconds");
        }

        try {
            reader.join(2_000);
        } catch (InterruptedException ignored) {
            Thread.currentThread().interrupt();
        }
        int exitCode;
        try {
            exitCode = process.exitValue();
        } catch (IllegalThreadStateException e) {
            exitCode = -1;
        }
        return new GradleRunResult(true, exitCode, output.toString(), false, null);
    }

    public static final class GradleRunResult {
        public final boolean finished;
        public final int exitCode;
        public final String output;
        public final boolean timedOut;
        public final String error;

        public GradleRunResult(boolean finished, int exitCode, String output,
                               boolean timedOut, String error) {
            this.finished = finished;
            this.exitCode = exitCode;
            this.output = output;
            this.timedOut = timedOut;
            this.error = error;
        }
    }
}
