package ai.mordecai.mcp;

import java.io.File;
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Pattern;

/**
 * Builds and validates Gradle invocation arguments. Task names are validated
 * against an allowlist; arbitrary Gradle flags are not accepted.
 */
public final class GradleCommand {

    private static final Pattern ALLOWED_TASK = Pattern.compile(
            "^:[A-Za-z0-9_-]+:(assemble|bundle)(Debug|Release)$|^:android-shell:testDebugUnitTest$");

    private GradleCommand() {
    }

    public static List<String> build(String projectDir, String task, Integer timeoutSeconds) {
        if (!ALLOWED_TASK.matcher(task).matches()) {
            throw new IllegalArgumentException("Task not allowed: " + task);
        }
        List<String> argv = new ArrayList<>();
        File gradlew = new File(projectDir == null ? "." : projectDir, "gradlew");
        argv.add(gradlew.getAbsolutePath());
        argv.add("--no-daemon");
        argv.add(task);
        return argv;
    }

    public static boolean taskAllowed(String task) {
        return task != null && ALLOWED_TASK.matcher(task).matches();
    }
}
