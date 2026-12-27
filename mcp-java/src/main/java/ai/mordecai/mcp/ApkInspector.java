package ai.mordecai.mcp;

import java.io.File;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * Inspects an APK with aapt2 dump badging. The APK path must resolve inside
 * the allowed root directory; escape attempts are blocked.
 */
public final class ApkInspector {

    private ApkInspector() {
    }

    public static Map<String, Object> inspect(String apkPath, String rootDir) {
        Map<String, Object> data = new LinkedHashMap<>();
        File root = new File(rootDir == null ? "." : rootDir);
        File apk;
        try {
            apk = new File(apkPath).getAbsoluteFile();
        } catch (Exception e) {
            return Result.blocked("android_apk_inspect", "Invalid APK path: " + apkPath, data);
        }
        File rootCanon;
        try {
            rootCanon = root.getCanonicalFile();
        } catch (Exception e) {
            rootCanon = root.getAbsoluteFile();
        }
        File apkCanon;
        try {
            apkCanon = apk.getCanonicalFile();
        } catch (Exception e) {
            apkCanon = apk.getAbsoluteFile();
        }
        boolean inside = apkCanon.equals(rootCanon)
                || isUnder(apkCanon, rootCanon);
        data.put("apk_path", apkPath);
        data.put("resolved_path", apkCanon.getPath());
        data.put("inside_root", inside);
        if (!inside) {
            return Result.blocked("android_apk_inspect",
                    "APK path escapes the allowed root: " + apkPath, data);
        }
        if (!apkCanon.isFile()) {
            return Result.blocked("android_apk_inspect", "APK not found: " + apkPath,
                    data);
        }
        String aapt2 = findAapt2(root);
        if (aapt2 == null) {
            return Result.blocked("android_apk_inspect",
                    "executable aapt2 not found (set ANDROID_HOME/ANDROID_SDK_ROOT with build-tools 35.0.0)",
                    data);
        }
        GradleRunner.GradleRunResult run = GradleRunner.run(
                java.util.List.of(aapt2, "dump", "badging", apkCanon.getPath()),
                root.getPath(), 120);
        data.put("command", "aapt2 dump badging " + apkCanon.getPath());
        data.put("exit_code", run.exitCode);
        data.put("timed_out", run.timedOut);
        if (run.error != null) {
            data.put("error", run.error);
        }
        if (run.finished && run.exitCode == 0) {
            data.put("badging", run.output);
            return Result.verified("android_apk_inspect", data);
        }
        String reason = run.timedOut ? "aapt2 timed out"
                : "aapt2 dump badging failed (exit " + run.exitCode + ")";
        if (run.output != null && !run.output.isBlank()) {
            data.put("output", run.output);
        }
        return Result.error("android_apk_inspect", reason, data);
    }

    private static boolean isUnder(File child, File parent) {
        String childPath = child.getPath();
        String parentPath = parent.getPath();
        return childPath.startsWith(parentPath + File.separator);
    }

    private static String findAapt2(File root) {
        String sdkHome = System.getenv("ANDROID_HOME");
        if (sdkHome == null || sdkHome.isBlank()) {
            sdkHome = System.getenv("ANDROID_SDK_ROOT");
        }
        if (sdkHome != null) {
            File buildTools = new File(new File(sdkHome, "build-tools"), "35.0.0");
            File aapt2 = new File(buildTools, "aapt2");
            if (aapt2.canExecute()) {
                return aapt2.getAbsolutePath();
            }
            // Fall back to any build-tools aapt2 binary.
            File bt = new File(sdkHome, "build-tools");
            if (bt.isDirectory()) {
                File[] candidates = bt.listFiles((d, name) -> name.startsWith("35"));
                if (candidates != null) {
                    for (File candidate : candidates) {
                        File a = new File(candidate, "aapt2");
                        if (a.canExecute()) {
                            return a.getAbsolutePath();
                        }
                    }
                }
            }
        }
        return null;
    }
}
