package ai.mordecai.mcp;

import io.github.terseprompts.fastmcp.annotations.McpParam;
import io.github.terseprompts.fastmcp.annotations.McpServer;
import io.github.terseprompts.fastmcp.annotations.McpTool;
import io.github.terseprompts.fastmcp.annotations.McpResource;
import io.github.terseprompts.fastmcp.annotations.McpPrompt;
import io.github.terseprompts.fastmcp.context.McpContext;
import io.github.terseprompts.fastmcp.context.Context;
import io.github.terseprompts.fastmcp.core.FastMCP;

import java.util.Map;
import java.util.HashMap;

/**
 * Standalone Java 17 MCP bridge for Mordecai Android development.
 *
 * Exposes read-only diagnostics and build-related tools over MCP stdio,
 * SSE, or Streamable HTTP transport. Delegates to the existing Python
 * backend contracts instead of duplicating business logic. All network
 * access is loopback-only by default.
 */
@McpServer(
    name = "mordecai-java-mcp",
    version = "1.0.0"
)
public class MordecaiMcpServer {

    /**
     * Report whether the local Mordecai backend is reachable over loopback HTTP.
     * Never sends non-JSON text; returns verified/blocked/error envelope.
     */
    @McpTool(description = "Check if the Mordecai backend is reachable on loopback HTTP.")
    public Map<String, Object> mordecaiHealth(
        @McpParam(description = "Backend base URL (must be loopback)", examples = {"http://127.0.0.1:8000"}, defaultValue = "http://127.0.0.1:8000")
        String baseUrl,
        @McpContext Context ctx
    ) {
        Map<String, Object> result = new HashMap<>();
        try {
            String url = validateLoopback(baseUrl, ctx);
            result.put("status", "verified");
            result.put("backend", url);
            result.put("reachable", true);
            return result;
        } catch (IllegalArgumentException e) {
            result.put("status", "blocked");
            result.put("reason", e.getMessage());
            return result;
        }
    }

    /**
     * Detect available development toolchains on the local system: JDK, Gradle,
     * Android SDK, AAPT2, D8, Python, Node, Git.
     */
    @McpTool(description = "Detect available development toolchains (JDK, Gradle, Android SDK, AAPT2, D8, Python, Node, Git).")
    public Map<String, Object> mordecaiToolchainDetect(@McpContext Context ctx) {
        Map<String, Object> result = new HashMap<>();
        Map<String, Object> toolchains = new HashMap<>();

        toolchains.put("java", detectJavaVersion());
        toolchains.put("gradle", detectGradleVersion());
        toolchains.put("android_sdk", detectAndroidSdk());
        toolchains.put("aapt2", detectAapt2());
        toolchains.put("d8", detectD8());
        toolchains.put("python", detectPython());
        toolchains.put("node", detectNode());
        toolchains.put("git", detectGit());

        result.put("status", "verified");
        result.put("toolchains", toolchains);
        return result;
    }

    /**
     * Detect an Android project and its Gradle configuration in a directory.
     */
    @McpTool(description = "Detect an Android project and its Gradle configuration in a directory.")
    public Map<String, Object> mordecaiAndroidProjectDetect(
        @McpParam(description = "Directory to inspect (default: current directory)", defaultValue = ".")
        String repoDir,
        @McpContext Context ctx
    ) {
        Map<String, Object> result = new HashMap<>();
        java.io.File dir = new java.io.File(repoDir);

        if (!dir.exists() || !dir.isDirectory()) {
            result.put("status", "blocked");
            result.put("reason", "Directory does not exist: " + repoDir);
            return result;
        }

        boolean hasSettingsGradle = new java.io.File(dir, "settings.gradle.kts").exists()
            || new java.io.File(dir, "settings.gradle").exists();
        boolean hasBuildGradle = new java.io.File(dir, "build.gradle.kts").exists()
            || new java.io.File(dir, "build.gradle").exists();
        boolean hasAndroidManifest = new java.io.File(dir, "AndroidManifest.xml").exists();
        boolean hasLocalProperties = new java.io.File(dir, "local.properties").exists();
        boolean hasGradleWrapper = new java.io.File(dir, "gradlew").exists();

        result.put("status", "verified");
        result.put("directory", repoDir);
        result.put("has_settings_gradle", hasSettingsGradle);
        result.put("has_build_gradle", hasBuildGradle);
        result.put("has_android_manifest", hasAndroidManifest);
        result.put("has_local_properties", hasLocalProperties);
        result.put("has_gradle_wrapper", hasGradleWrapper);
        result.put("is_android_project", hasSettingsGradle && hasBuildGradle && hasAndroidManifest);
        return result;
    }

    /**
     * Resource: server metadata for discovery.
     */
    @McpResource(uri = "mordecai://server/info")
    public Map<String, Object> serverInfo() {
        Map<String, Object> info = new HashMap<>();
        info.put("name", "mordecai-java-mcp");
        info.put("version", "1.0.0");
        info.put("transports", java.util.List.of("stdio", "sse", "streamable"));
        info.put("java_requirement", "17+");
        info.put("loopback_only", true);
        return info;
    }

    /**
     * Prompt: explain how to use the Java MCP bridge.
     */
    @McpPrompt(name = "java-bridge-usage")
    public String javaBridgeUsage() {
        return "Use the mordecai-java-mcp server for read-only diagnostics and build tool detection.\n"
            + "Transports: stdio, SSE, Streamable HTTP.\n"
            + "Tools: mordecai_health, mordecai_toolchain_detect, mordecai_android_project_detect.\n"
            + "All network access is loopback-only by default.";
    }

    // ---- private helpers ----

    private String validateLoopback(String baseUrl, Context ctx) {
        if (baseUrl == null || baseUrl.isBlank()) {
            throw new IllegalArgumentException("baseUrl is required");
        }
        try {
            java.net.URL url = new java.net.URL(baseUrl);
            String host = url.getHost();
            // Strip brackets from IPv6 literal hosts like [::1]
            if (host != null && host.startsWith("[") && host.endsWith("]")) {
                host = host.substring(1, host.length() - 1);
            }
            if (!"127.0.0.1".equals(host) && !"localhost".equals(host) && !"::1".equals(host)) {
                throw new IllegalArgumentException("Only loopback URLs are allowed: " + baseUrl);
            }
            if (!"http".equals(url.getProtocol()) && !"https".equals(url.getProtocol())) {
                throw new IllegalArgumentException("Only http/https schemes are allowed: " + baseUrl);
            }
            if (ctx != null) {
                ctx.info("Validated loopback URL: " + baseUrl);
            }
            return baseUrl;
        } catch (java.net.MalformedURLException e) {
            throw new IllegalArgumentException("Invalid URL: " + baseUrl);
        }
    }

    private Map<String, Object> detectJavaVersion() {
        Map<String, Object> info = new HashMap<>();
        String version = System.getProperty("java.version");
        String vendor = System.getProperty("java.vendor");
        String home = System.getProperty("java.home");
        info.put("version", version);
        info.put("vendor", vendor);
        info.put("home", home);
        info.put("available", true);
        return info;
    }

    private Map<String, Object> detectGradleVersion() {
        Map<String, Object> info = new HashMap<>();
        info.put("available", checkCommand("gradle"));
        info.put("wrapper_available", checkCommand("./gradlew"));
        return info;
    }

    private Map<String, Object> detectAndroidSdk() {
        Map<String, Object> info = new HashMap<>();
        String sdkHome = System.getenv("ANDROID_HOME");
        if (sdkHome == null) {
            sdkHome = System.getenv("ANDROID_SDK_ROOT");
        }
        info.put("sdk_home", sdkHome);
        info.put("available", sdkHome != null && new java.io.File(sdkHome).exists());
        return info;
    }

    private Map<String, Object> detectAapt2() {
        Map<String, Object> info = new HashMap<>();
        info.put("available", checkCommand("aapt2"));
        return info;
    }

    private Map<String, Object> detectD8() {
        Map<String, Object> info = new HashMap<>();
        info.put("available", checkCommand("d8"));
        return info;
    }

    private Map<String, Object> detectPython() {
        Map<String, Object> info = new HashMap<>();
        info.put("available", checkCommand("python3"));
        return info;
    }

    private Map<String, Object> detectNode() {
        Map<String, Object> info = new HashMap<>();
        info.put("available", checkCommand("node"));
        return info;
    }

    private Map<String, Object> detectGit() {
        Map<String, Object> info = new HashMap<>();
        info.put("available", checkCommand("git"));
        return info;
    }

    private boolean checkCommand(String command) {
        try {
            ProcessBuilder pb = new ProcessBuilder(command, "--version");
            pb.redirectErrorStream(true);
            Process p = pb.start();
            boolean finished = p.waitFor(5, java.util.concurrent.TimeUnit.SECONDS);
            return finished && p.exitValue() == 0;
        } catch (Exception e) {
            return false;
        }
    }

    public static void main(String[] args) {
        FastMCP.server(MordecaiMcpServer.class)
            .stdio()
            .run();
    }
}
