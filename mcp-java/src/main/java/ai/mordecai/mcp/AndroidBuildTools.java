package ai.mordecai.mcp;

import io.github.terseprompts.fastmcp.annotations.McpParam;
import io.github.terseprompts.fastmcp.annotations.McpServer;
import io.github.terseprompts.fastmcp.annotations.McpTool;
import io.github.terseprompts.fastmcp.context.McpContext;
import io.github.terseprompts.fastmcp.context.Context;
import io.github.terseprompts.fastmcp.core.FastMCP;

import java.io.File;
import java.util.Map;
import java.util.HashMap;

/**
 * Android build and test tools for the Java MCP bridge.
 * Guards: requires explicit authorization, validates SDK/JDK/Gradle before
 * invoking Gradle, returns verified/blocked/error envelopes matching the
 * Python MCP server contract.
 */
@McpServer(
    name = "mordecai-android-build-tools",
    version = "1.0.0"
)
public class AndroidBuildTools {

    /**
     * Run a Gradle build task for the Android shell project.
     * Requires authorized=true. Validates toolchain first.
     */
    @McpTool(description = "Run a Gradle Android build task (requires explicit authorization).")
    public Map<String, Object> androidGradleBuild(
        @McpParam(description = "Authorization flag; must be true")
        Boolean authorized,
        @McpParam(description = "Gradle task (default: :android-shell:assembleDebug)", defaultValue = ":android-shell:assembleDebug")
        String task,
        @McpParam(description = "Timeout in seconds (30-18000)", constraints = "minimum=30; maximum=18000", defaultValue = "1800")
        Integer timeoutSeconds,
        @McpContext Context ctx
    ) {
        if (authorized != Boolean.TRUE) {
            return blocked("android_gradle_build", "Authorization required: set authorized=true", ctx);
        }

        Map<String, Object> preflight = preflightCheck(ctx);
        if (!Boolean.TRUE.equals(preflight.get("ready"))) {
            return blocked("android_gradle_build", "Toolchain not ready: " + preflight.get("reason"), ctx);
        }

        try {
            ProcessBuilder pb = new ProcessBuilder("./gradlew", task);
            pb.directory(new File("."));
            pb.redirectErrorStream(true);
            Process process = pb.start();

            String output = readProcessOutput(process, timeoutSeconds != null ? timeoutSeconds : 1800);
            int exitCode = process.waitFor();

            Map<String, Object> result = new HashMap<>();
            result.put("status", exitCode == 0 ? "verified" : "error");
            result.put("task", task);
            result.put("exit_code", exitCode);
            result.put("output", output);
            return result;
        } catch (Exception e) {
            Map<String, Object> result = new HashMap<>();
            result.put("status", "error");
            result.put("task", task);
            result.put("reason", e.getMessage());
            return result;
        }
    }

    /**
     * Run Android Gradle unit tests.
     */
    @McpTool(description = "Run Android Gradle unit tests (read-only verification).")
    public Map<String, Object> androidGradleTest(
        @McpParam(description = "Authorization flag; must be true")
        Boolean authorized,
        @McpParam(description = "Timeout in seconds (30-18000)", constraints = "minimum=30; maximum=18000", defaultValue = "1800")
        Integer timeoutSeconds,
        @McpContext Context ctx
    ) {
        if (authorized != Boolean.TRUE) {
            return blocked("android_gradle_test", "Authorization required: set authorized=true", ctx);
        }

        Map<String, Object> preflight = preflightCheck(ctx);
        if (!Boolean.TRUE.equals(preflight.get("ready"))) {
            return blocked("android_gradle_test", "Toolchain not ready: " + preflight.get("reason"), ctx);
        }

        try {
            ProcessBuilder pb = new ProcessBuilder("./gradlew", ":android-shell:testDebugUnitTest");
            pb.directory(new File("."));
            pb.redirectErrorStream(true);
            Process process = pb.start();

            String output = readProcessOutput(process, timeoutSeconds != null ? timeoutSeconds : 1800);
            int exitCode = process.waitFor();

            Map<String, Object> result = new HashMap<>();
            result.put("status", exitCode == 0 ? "verified" : "error");
            result.put("exit_code", exitCode);
            result.put("output", output);
            return result;
        } catch (Exception e) {
            Map<String, Object> result = new HashMap<>();
            result.put("status", "error");
            result.put("reason", e.getMessage());
            return result;
        }
    }

    // ---- private helpers ----

    private Map<String, Object> blocked(String tool, String reason, Context ctx) {
        Map<String, Object> result = new HashMap<>();
        result.put("status", "blocked");
        result.put("tool", tool);
        result.put("reason", reason);
        if (ctx != null) {
            ctx.warning(reason);
        }
        return result;
    }

    private Map<String, Object> preflightCheck(Context ctx) {
        Map<String, Object> result = new HashMap<>();
        result.put("ready", false);

        if (System.getProperty("java.version") == null) {
            result.put("reason", "JDK not found");
            return result;
        }

        File gradlew = new File("gradlew");
        if (!gradlew.exists()) {
            result.put("reason", "Gradle wrapper not found: ./gradlew");
            return result;
        }

        String sdkHome = System.getenv("ANDROID_HOME");
        if (sdkHome == null) {
            sdkHome = System.getenv("ANDROID_SDK_ROOT");
        }
        if (sdkHome == null || !new File(sdkHome).exists()) {
            result.put("reason", "Android SDK not found (set ANDROID_HOME or ANDROID_SDK_ROOT)");
            return result;
        }

        result.put("ready", true);
        return result;
    }

    private String readProcessOutput(Process process, int timeoutSeconds) throws Exception {
        StringBuilder sb = new StringBuilder();
        java.io.BufferedReader reader = new java.io.BufferedReader(
            new java.io.InputStreamReader(process.getInputStream()));
        String line;
        while ((line = reader.readLine()) != null) {
            sb.append(line).append("\n");
        }
        boolean finished = process.waitFor(timeoutSeconds, java.util.concurrent.TimeUnit.SECONDS);
        if (!finished) {
            process.destroyForcibly();
            sb.append("\n[process timed out after ").append(timeoutSeconds).append(" seconds]");
        }
        return sb.toString();
    }

    public static void main(String[] args) {
        FastMCP.server(AndroidBuildTools.class)
            .stdio()
            .run();
    }
}
