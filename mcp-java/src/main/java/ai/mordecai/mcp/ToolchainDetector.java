package ai.mordecai.mcp;

import java.io.File;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * Detects the local toolchain (JDK, Gradle, Android SDK, build tools,
 * supporting commands). Delegates nothing to the network; all checks are
 * local process or filesystem checks.
 */
public final class ToolchainDetector {

    private ToolchainDetector() {
    }

    public static Map<String, Object> detect() {
        Map<String, Object> toolchains = new LinkedHashMap<>();
        boolean javaOk = detectJava(toolchains);
        detectGradle(toolchains);
        detectAndroid(toolchains);
        detectCommands(toolchains);

        boolean ready = javaOk;
        return result(ready, toolchains);
    }

    public static Map<String, Object> detectPreflight() {
        Map<String, Object> toolchains = new LinkedHashMap<>();
        boolean javaOk = detectJava(toolchains);
        detectGradle(toolchains);
        detectAndroid(toolchains);
        detectCommands(toolchains);

        boolean ready = javaOk
                && Boolean.TRUE.equals(toolchains.getOrDefault("gradle_wrapper", false))
                && Boolean.TRUE.equals(toolchains.getOrDefault("sdk_available", false))
                && Boolean.TRUE.equals(toolchains.getOrDefault("platform_35", false))
                && Boolean.TRUE.equals(toolchains.getOrDefault("build_tools_35", false))
                && Boolean.TRUE.equals(toolchains.getOrDefault("aapt2", false));

        Map<String, Object> result = result(ready, toolchains);
        result.put("ready", ready);
        if (!ready) {
            String reason = firstMissing(toolchains);
            result.put("reason", reason);
        }
        return result;
    }

    private static Map<String, Object> result(boolean ready, Map<String, Object> toolchains) {
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("ready", ready);
        out.put("toolchains", toolchains);
        return out;
    }

    private static boolean detectJava(Map<String, Object> toolchains) {
        Map<String, Object> javaInfo = new LinkedHashMap<>();
        String version = System.getProperty("java.version");
        String home = System.getProperty("java.home");
        javaInfo.put("version", version == null ? "unknown" : version);
        javaInfo.put("home", home);
        javaInfo.put("available", version != null);
        boolean ok = version != null;
        if (ok) {
            int major = majorVersion(version);
            javaInfo.put("major", major);
            javaInfo.put("meets_17", major >= 17);
            ok = major >= 17;
        } else {
            javaInfo.put("meets_17", false);
        }
        toolchains.put("java", javaInfo);
        return ok;
    }

    private static void detectGradle(Map<String, Object> toolchains) {
        Map<String, Object> info = new LinkedHashMap<>();
        File wrapper = new File("gradlew");
        boolean wrapperExists = wrapper.exists() && wrapper.canRead();
        info.put("gradle_wrapper", wrapperExists);
        info.put("gradle_wrapper_executable", wrapperExists && wrapper.canExecute());
        boolean commandOk = runCommandAvailable("gradle", "--version");
        info.put("gradle_command", commandOk);
        toolchains.put("gradle", info);
    }

    private static void detectAndroid(Map<String, Object> toolchains) {
        Map<String, Object> info = new LinkedHashMap<>();
        String sdkHome = System.getenv("ANDROID_HOME");
        if (sdkHome == null || sdkHome.isBlank()) {
            sdkHome = System.getenv("ANDROID_SDK_ROOT");
        }
        boolean sdkAvailable = sdkHome != null && new File(sdkHome).isDirectory();
        info.put("sdk_home", sdkHome == null ? "" : sdkHome);
        info.put("sdk_available", sdkAvailable);

        boolean platform35 = sdkAvailable && new File(new File(sdkHome, "platforms"), "android-35").isDirectory();
        info.put("platform_35", platform35);

        File buildTools = new File(new File(sdkHome, "build-tools"), "35.0.0");
        boolean buildTools35 = sdkAvailable && buildTools.isDirectory();
        info.put("build_tools_35", buildTools35);
        info.put("build_tools_dir", buildTools35 ? buildTools.getAbsolutePath() : "");

        boolean aapt2 = buildTools35
                && new File(buildTools, "aapt2").canExecute();
        info.put("aapt2", aapt2);
        boolean d8 = buildTools35 && new File(buildTools, "d8").canExecute();
        info.put("d8", d8);
        boolean adb = runCommandAvailable("adb", "version");
        info.put("adb", adb);
        toolchains.put("android_sdk", info);
    }

    private static void detectCommands(Map<String, Object> toolchains) {
        Map<String, Object> info = new LinkedHashMap<>();
        info.put("python3", runCommandAvailable("python3", "--version"));
        info.put("node", runCommandAvailable("node", "--version"));
        info.put("git", runCommandAvailable("git", "--version"));
        info.put("javac", runCommandAvailable("javac", "-version"));
        toolchains.put("commands", info);
    }

    private static boolean runCommandAvailable(String command, String arg) {
        try {
            ProcessBuilder pb = new ProcessBuilder(command, arg);
            pb.redirectErrorStream(true);
            Process p = pb.start();
            boolean finished = p.waitFor(5, java.util.concurrent.TimeUnit.SECONDS);
            return finished && p.exitValue() == 0;
        } catch (Exception e) {
            return false;
        }
    }

    private static int majorVersion(String version) {
        try {
            String first = version.split("\\.", 2)[0];
            return Integer.parseInt(first);
        } catch (Exception e) {
            return 0;
        }
    }

    private static String firstMissing(Map<String, Object> toolchains) {
        Map<String, Object> sdk = asMap(toolchains.get("android_sdk"));
        if (!Boolean.TRUE.equals(toolchainsKey(toolchains, "java", "meets_17"))) {
            return "JDK 17+ not found";
        }
        if (!Boolean.TRUE.equals(toolchainsKey(toolchains, "gradle", "gradle_wrapper"))) {
            return "Gradle wrapper not found";
        }
        if (!Boolean.TRUE.equals(sdk == null ? false : sdk.get("sdk_available"))) {
            return "Android SDK not found (set ANDROID_HOME or ANDROID_SDK_ROOT)";
        }
        if (!Boolean.TRUE.equals(sdk == null ? false : sdk.get("platform_35"))) {
            return "Android platform 35 not installed";
        }
        if (!Boolean.TRUE.equals(sdk == null ? false : sdk.get("build_tools_35"))) {
            return "Android build-tools 35.0.0 not installed";
        }
        if (!Boolean.TRUE.equals(sdk == null ? false : sdk.get("aapt2"))) {
            return "executable aapt2 not found";
        }
        return "toolchain incomplete";
    }

    @SuppressWarnings("unchecked")
    private static Map<String, Object> asMap(Object value) {
        return value instanceof Map ? (Map<String, Object>) value : new LinkedHashMap<>();
    }

    @SuppressWarnings("unchecked")
    private static boolean toolchainsKey(Map<String, Object> toolchains, String section, String key) {
        Map<String, Object> map = asMap(toolchains.get(section));
        return Boolean.TRUE.equals(map.get(key));
    }
}
