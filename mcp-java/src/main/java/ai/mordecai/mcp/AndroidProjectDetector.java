package ai.mordecai.mcp;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Detects whether a directory is an Android Gradle project. All checks are
 * local filesystem reads; no network, no Gradle execution.
 */
public final class AndroidProjectDetector {

    private static final Pattern COMPILE_SDK = Pattern.compile("compileSdk\\s*=?\\s*(\\d+)");
    private static final Pattern NAMESPACE = Pattern.compile("namespace\\s*=\\s*\"([^\"]+)\"");
    private static final Pattern MIN_SDK = Pattern.compile("minSdk\\s*=?\\s*(\\d+)");

    private AndroidProjectDetector() {
    }

    public static Map<String, Object> detect(String projectDir) {
        Map<String, Object> data = new LinkedHashMap<>();
        File dir = new File(projectDir == null ? "" : projectDir);
        if (!dir.isDirectory()) {
            return Result.blocked("mordecai_android_project_detect",
                    "Project directory does not exist: " + projectDir, data);
        }

        data.put("project_dir", dir.getAbsolutePath());
        File settings = new File(dir, "settings.gradle.kts");
        if (!settings.isFile()) {
            settings = new File(dir, "settings.gradle");
        }
        data.put("has_settings_gradle", settings.isFile());

        File manifest = new File(dir, "src/main/AndroidManifest.xml");
        data.put("has_android_manifest", manifest.isFile());
        data.put("has_gradle_wrapper", new File(dir, "gradlew").isFile());
        data.put("has_local_properties", new File(dir, "local.properties").isFile());

        StringBuilder sources = new StringBuilder();
        collectBuildFiles(dir, sources);
        boolean isAndroid = sources.length() > 0
                && (sources.indexOf("com.android") >= 0 || sources.indexOf("android") >= 0);
        data.put("is_android_project", isAndroid);

        Matcher compileSdkMatcher = COMPILE_SDK.matcher(sources);
        if (compileSdkMatcher.find()) {
            data.put("compile_sdk", compileSdkMatcher.group(1));
        }
        Matcher namespaceMatcher = NAMESPACE.matcher(sources);
        if (namespaceMatcher.find()) {
            data.put("namespace", namespaceMatcher.group(1));
        }
        Matcher minSdkMatcher = MIN_SDK.matcher(sources);
        if (minSdkMatcher.find()) {
            data.put("min_sdk", minSdkMatcher.group(1));
        }

        if (!isAndroid) {
            return Result.blocked("mordecai_android_project_detect",
                    "Not an Android Gradle project: " + dir.getAbsolutePath(), data);
        }
        return Result.verified("mordecai_android_project_detect", data);
    }

    private static void collectBuildFiles(File dir, StringBuilder out) {
        File[] builds = dir.listFiles((d, name) -> name.equals("build.gradle.kts") || name.equals("build.gradle"));
        if (builds != null) {
            for (File build : builds) {
                try {
                    out.append(new String(Files.readAllBytes(build.toPath()), StandardCharsets.UTF_8));
                    out.append("\n");
                } catch (Exception ignored) {
                }
            }
        }
        File[] modules = dir.listFiles(File::isDirectory);
        if (modules != null) {
            for (File module : modules) {
                String name = module.getName();
                if (name.equals(".gradle") || name.equals("build") || name.equals(".git")) {
                    continue;
                }
                collectBuildFiles(module, out);
            }
        }
    }
}
