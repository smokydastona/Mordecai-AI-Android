package ai.mordecai.mcp;

import io.github.terseprompts.fastmcp.context.McpContext;
import io.github.terseprompts.fastmcp.annotations.McpParam;
import io.github.terseprompts.fastmcp.annotations.McpServer;
import io.github.terseprompts.fastmcp.annotations.McpTool;
import io.github.terseprompts.fastmcp.context.Context;
import io.github.terseprompts.fastmcp.core.FastMCP;

import java.io.File;
import java.util.List;
import java.util.Map;

/**
 * Standalone Java 17 MCP bridge for Mordecai Android development.
 *
 * Exposes read-only diagnostics and guarded build/inspect tools over MCP
 * stdio (SSE/Streamable HTTP are also supported by FastMCP4J). Delegates
 * health checks to the existing Python backend contracts instead of
 * duplicating business logic. All network access is loopback-only by default.
 */
@McpServer(
    name = "mordecai-java-mcp",
    version = "1.0.0"
)
public class MordecaiMcpServer {

    /**
     * Check if the Mordecai backend is reachable and healthy over loopback
     * HTTP. Verified only when the backend returns HTTP 200 with status=ok.
     */
    @McpTool(description = "Check if the Mordecai backend is reachable on loopback HTTP.")
    public Map<String, Object> mordecai_health(
        @McpParam(description = "Backend base URL (must be loopback)", examples = {"http://127.0.0.1:8000"}, defaultValue = "http://127.0.0.1:8000")
        String baseUrl,
        @McpContext Context ctx
    ) {
        return BackendClient.getHealth(baseUrl == null ? "http://127.0.0.1:8000" : baseUrl,
            "mordecai_health");
    }

    /**
     * Detect the local toolchain: JDK, Gradle wrapper, Android SDK 35,
     * build-tools 35.0.0, aapt2, and common commands. All checks are local.
     */
    @McpTool(description = "Detect the local JDK, Gradle, and Android toolchain.")
    public Map<String, Object> mordecai_toolchain_detect(@McpContext Context ctx) {
        Map<String, Object> detection = ToolchainDetector.detect();
        boolean ready = Boolean.TRUE.equals(detection.get("ready"));
        if (ready) {
            return Result.verified("mordecai_toolchain_detect", detection);
        }
        String reason = "toolchain incomplete";
        Object r = detection.get("reason");
        if (r instanceof String) {
            reason = (String) r;
        }
        return Result.blocked("mordecai_toolchain_detect", reason, detection);
    }

    /**
     * Detect whether a directory is an Android Gradle project and summarize
     * its settings. Local filesystem reads only.
     */
    @McpTool(description = "Detect whether a directory is an Android Gradle project.")
    public Map<String, Object> mordecai_android_project_detect(
        @McpParam(description = "Project directory (defaults to current directory)", defaultValue = ".")
        String projectDir,
        @McpContext Context ctx
    ) {
        return AndroidProjectDetector.detect(projectDir);
    }

    /**
     * Run an authorized Gradle test task for an Android project. Requires
     * authorized=true and a complete toolchain preflight.
     */
    @McpTool(description = "Run an authorized Gradle Android test task (requires explicit authorization).")
    public Map<String, Object> android_gradle_test(
        @McpParam(description = "Project directory (defaults to current directory)", defaultValue = ".")
        String projectDir,
        @McpParam(description = "Authorization flag; must be true")
        Boolean authorized,
        @McpParam(description = "Timeout in seconds (30-18000)", constraints = "minimum=30; maximum=18000", defaultValue = "1800")
        Integer timeoutSeconds,
        @McpContext Context ctx
    ) {
        return runGradle("android_gradle_test", projectDir, authorized,
            ":android-shell:testDebugUnitTest", timeoutSeconds, ctx);
    }

    /**
     * Run an authorized Gradle build task for an Android project (any module,
     * assemble/bundle Debug/Release). Requires authorized=true and a complete
     * toolchain preflight. Does not install tools or modify device state.
     */
    @McpTool(description = "Run an authorized Gradle Android build task (requires explicit authorization).")
    public Map<String, Object> android_gradle_build(
        @McpParam(description = "Project directory (defaults to current directory)", defaultValue = ".")
        String projectDir,
        @McpParam(description = "Gradle task, e.g. :app:assembleDebug or :android-shell:assembleDebug", defaultValue = ":android-shell:assembleDebug")
        String task,
        @McpParam(description = "Authorization flag; must be true")
        Boolean authorized,
        @McpParam(description = "Timeout in seconds (30-18000)", constraints = "minimum=30; maximum=18000", defaultValue = "1800")
        Integer timeoutSeconds,
        @McpContext Context ctx
    ) {
        return runGradle("android_gradle_build", projectDir, authorized, task, timeoutSeconds, ctx);
    }

    /**
     * Inspect an APK with aapt2 dump badging. The APK path must resolve
     * inside the allowed root directory.
     */
    @McpTool(description = "Inspect an APK with aapt2 dump badging (path must be inside the project root).")
    public Map<String, Object> android_apk_inspect(
        @McpParam(description = "Path to the APK file (must be inside the project root)")
        String apkPath,
        @McpParam(description = "Allowed root directory (defaults to current directory)", defaultValue = ".")
        String rootDir,
        @McpContext Context ctx
    ) {
        return ApkInspector.inspect(apkPath, rootDir);
    }

    /**
     * Bridge metadata: name, transport, loopback-only policy, Java
     * requirement, and exposed tool names.
     */
    @McpTool(description = "Return Java MCP bridge metadata.")
    public Map<String, Object> mordecai_bridge_info(@McpContext Context ctx) {
        Map<String, Object> data = new java.util.LinkedHashMap<>();
        data.put("name", "mordecai-java-mcp");
        data.put("version", "1.0.0");
        data.put("language_version", "17");
        data.put("transport", "stdio");
        data.put("loopback_only", true);
        data.put("tools", List.of(
            "mordecai_health",
            "mordecai_toolchain_detect",
            "mordecai_android_project_detect",
            "android_gradle_test",
            "android_gradle_build",
            "android_apk_inspect",
            "mordecai_bridge_info"));
        return Result.verified("mordecai_bridge_info", data);
    }

    private Map<String, Object> runGradle(String tool, String projectDir, Boolean authorized,
                                          String task, Integer timeoutSeconds, Context ctx) {
        Map<String, Object> data = new java.util.LinkedHashMap<>();
        data.put("project_dir", projectDir == null ? "." : projectDir);
        data.put("task", task);

        if (authorized != Boolean.TRUE) {
            return Result.blocked(tool, "Authorization required: set authorized=true", data);
        }

        Map<String, Object> preflight = ToolchainDetector.detectPreflight();
        if (!Boolean.TRUE.equals(preflight.get("ready"))) {
            data.put("preflight", preflight);
            String reason = (String) preflight.getOrDefault("reason", "toolchain incomplete");
            if (ctx != null) {
                ctx.warning(reason);
            }
            return Result.blocked(tool, reason, data);
        }

        List<String> argv;
        try {
            argv = GradleCommand.build(projectDir, task, timeoutSeconds);
        } catch (IllegalArgumentException e) {
            return Result.error(tool, e.getMessage(), data);
        }
        data.put("command", String.join(" ", argv));

        int timeout = timeoutSeconds != null && timeoutSeconds > 0 ? timeoutSeconds : 1800;
        GradleRunner.GradleRunResult run = GradleRunner.run(argv, projectDir, timeout);
        data.put("exit_code", run.exitCode);
        data.put("timed_out", run.timedOut);
        if (run.output != null && !run.output.isBlank()) {
            data.put("output", run.output);
        }
        if (run.error != null) {
            data.put("error", run.error);
        }

        if (run.timedOut) {
            return Result.error(tool, "Gradle timed out after " + timeout + " seconds", data);
        }
        if (!run.finished || run.exitCode != 0) {
            return Result.error(tool, "Gradle exited with code " + run.exitCode, data);
        }
        return Result.verified(tool, data);
    }

    public static void main(String[] args) {
        FastMCP.server(MordecaiMcpServer.class)
            .stdio()
            .run();
    }
}
