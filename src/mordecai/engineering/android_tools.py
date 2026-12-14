from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AndroidCommandResult:
    command: tuple[str, ...]
    cwd: str
    exit_code: int | None
    timed_out: bool
    stdout: str
    stderr: str
    duration_s: float


@dataclass(frozen=True)
class AndroidEnvironment:
    platform: str
    java_home: str
    java_executable: str
    java_version: str
    android_home: str
    sdk_present: bool
    platforms: tuple[str, ...]
    build_tools: tuple[str, ...]
    adb: str
    gradle_wrapper: str


@dataclass(frozen=True)
class AndroidProject:
    is_android_project: bool
    settings_file: str
    module_build_files: tuple[str, ...]
    min_sdk: str
    target_sdk: str
    compile_sdk: str


def _run(argv: list[str], cwd: Path, timeout: float = 300.0) -> AndroidCommandResult:
    started = time.time()
    timed_out = False
    exit_code: int | None = None
    out = err = ""
    try:
        proc = subprocess.run(argv, cwd=str(cwd), capture_output=True,
                              text=True, timeout=timeout, shell=False, check=False)
        exit_code = proc.returncode
        out = proc.stdout
        err = proc.stderr
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        out = exc.stdout.decode() if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        err = exc.stderr.decode() if isinstance(exc.stderr, bytes) else (exc.stderr or "")
    except OSError as exc:
        err = str(exc)
    return AndroidCommandResult(tuple(argv), str(cwd), exit_code, timed_out,
                                out, err, round(time.time() - started, 3))


def detect_android_environment(workspace: Path) -> AndroidEnvironment:
    workspace = workspace.resolve()
    java_home = os.environ.get("JAVA_HOME", "")
    java_executable = shutil.which("java") or ""
    java_version = ""
    if java_executable:
        result = _run([java_executable, "-version"], workspace, 30)
        java_version = (result.stderr or result.stdout).strip()[:2000]

    android_home = os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT") or ""
    sdk = Path(android_home) if android_home else Path("")
    sdk_present = bool(android_home) and sdk.is_dir()
    platforms: tuple[str, ...] = tuple()
    build_tools: tuple[str, ...] = tuple()
    if sdk_present:
        platform_dir = sdk / "platforms"
        if platform_dir.is_dir():
            platforms = tuple(sorted(path.name for path in platform_dir.iterdir() if path.is_dir()))
        build_dir = sdk / "build-tools"
        if build_dir.is_dir():
            build_tools = tuple(sorted((path.name for path in build_dir.iterdir() if path.is_dir()), reverse=True))

    adb = shutil.which("adb") or ""
    if sdk_present:
        candidate = sdk / "platform-tools" / ("adb.exe" if os.name == "nt" else "adb")
        if candidate.is_file():
            adb = str(candidate)

    if os.name == "nt":
        gradle_wrapper = str(workspace / "gradlew.bat")
        platform = "windows"
    else:
        gradle_wrapper = str(workspace / "gradlew")
        platform = "android-termux" if os.environ.get("TERMUX_VERSION") or os.environ.get("TERMUX_PREFIX") else "linux"

    return AndroidEnvironment(platform, java_home, java_executable, java_version,
                              android_home, sdk_present, platforms, build_tools,
                              adb, gradle_wrapper)


def detect_android_project(workspace: Path) -> AndroidProject:
    workspace = workspace.resolve()
    settings = workspace / "settings.gradle.kts"
    if not settings.is_file():
        settings = workspace / "settings.gradle"
    module_builds: list[str] = []
    for path in sorted(workspace.rglob("build.gradle.kts")):
        if ".gradle" not in path.parts and "build" not in path.parts:
            module_builds.append(path.relative_to(workspace).as_posix())
    for path in sorted(workspace.rglob("build.gradle")):
        if ".gradle" not in path.parts and "build" not in path.parts:
            rel = path.relative_to(workspace).as_posix()
            if rel not in module_builds:
                module_builds.append(rel)

    texts: list[str] = []
    for rel in module_builds:
        path = workspace / rel
        try:
            texts.append(path.read_text(encoding="utf-8", errors="ignore"))
        except OSError:
            pass

    def extract(prefix: str) -> str:
        for text in texts:
            match = re.search(rf"\b{re.escape(prefix)}\s*=?\s*(\d+)", text)
            if match:
                return match.group(1)
        return ""

    is_android = bool(module_builds) and any(
        "com.android" in text or "android" in text.lower() for text in texts
    )
    return AndroidProject(is_android, settings.relative_to(workspace).as_posix() if settings.is_file() else "",
                          tuple(module_builds), extract("minSdk"), extract("targetSdk"), extract("compileSdk"))


def gradle_task(workspace: Path, task: str, timeout: float = 600.0) -> AndroidCommandResult:
    workspace = workspace.resolve()
    wrapper = workspace / ("gradlew.bat" if os.name == "nt" else "gradlew")
    if not wrapper.is_file():
        return AndroidCommandResult((str(wrapper), task), str(workspace), None, False,
                                    "", "Gradle wrapper not found", 0.0)
    return _run([str(wrapper), task], workspace, timeout)


def adb_devices(workspace: Path) -> AndroidCommandResult:
    env = detect_android_environment(workspace)
    if not env.adb:
        return AndroidCommandResult(("adb", "devices", "-l"), str(workspace), None, False,
                                    "", "adb unavailable", 0.0)
    return _run([env.adb, "devices", "-l"], workspace, 30)


def adb_install(workspace: Path, apk_path: str, serial: str = "") -> AndroidCommandResult:
    env = detect_android_environment(workspace)
    workspace = workspace.resolve()
    apk = (workspace / apk_path).resolve() if not Path(apk_path).is_absolute() else Path(apk_path)
    if workspace not in apk.parents and apk != workspace:
        return AndroidCommandResult(("adb", "install", "-r", apk_path), str(workspace), None, False,
                                    "", "APK path escapes workspace", 0.0)
    if not apk.is_file():
        return AndroidCommandResult(("adb", "install", "-r", apk_path), str(workspace), None, False,
                                    "", "APK not found", 0.0)
    if not env.adb:
        return AndroidCommandResult(("adb", "install", "-r", apk_path), str(workspace), None, False,
                                    "", "adb unavailable", 0.0)
    argv = [env.adb]
    if serial:
        if not re.fullmatch(r"[A-Za-z0-9._:-]{1,128}", serial):
            return AndroidCommandResult(("adb", "install", "-r", apk_path), str(workspace), None, False,
                                        "", "invalid ADB serial", 0.0)
        argv += ["-s", serial]
    argv += ["install", "-r", str(apk)]
    return _run(argv, workspace, 300)


def adb_launch(workspace: Path, package: str, serial: str = "") -> AndroidCommandResult:
    env = detect_android_environment(workspace)
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+", package):
        return AndroidCommandResult(("adb", "shell", "monkey", package), str(workspace), None, False,
                                    "", "invalid Android package name", 0.0)
    if not env.adb:
        return AndroidCommandResult(("adb", "shell", "monkey", package), str(workspace), None, False,
                                    "", "adb unavailable", 0.0)
    argv = [env.adb]
    if serial:
        if not re.fullmatch(r"[A-Za-z0-9._:-]{1,128}", serial):
            return AndroidCommandResult(("adb", "shell", "monkey", package), str(workspace), None, False,
                                        "", "invalid ADB serial", 0.0)
        argv += ["-s", serial]
    argv += ["shell", "monkey", "-p", package, "-c", "android.intent.category.LAUNCHER", "1"]
    return _run(argv, workspace, 60)


def adb_logcat(workspace: Path, serial: str = "", lines: int = 200,
               package: str = "") -> AndroidCommandResult:
    env = detect_android_environment(workspace)
    if not env.adb:
        return AndroidCommandResult(("adb", "logcat", "-d"), str(workspace), None, False,
                                    "", "adb unavailable", 0.0)
    if lines < 1 or lines > 5000:
        return AndroidCommandResult(("adb", "logcat", "-d"), str(workspace), None, False,
                                    "", "lines must be between 1 and 5000", 0.0)
    argv = [env.adb]
    if serial:
        if not re.fullmatch(r"[A-Za-z0-9._:-]{1,128}", serial):
            return AndroidCommandResult(("adb", "logcat", "-d"), str(workspace), None, False,
                                        "", "invalid ADB serial", 0.0)
        argv += ["-s", serial]
    argv += ["logcat", "-d", "-t", str(lines)]
    if package:
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+", package):
            return AndroidCommandResult(tuple(argv), str(workspace), None, False,
                                        "", "invalid Android package name", 0.0)
        pid_argv = list(argv[:-4]) + ["shell", "pidof", "-s", package]
        pid_result = _run(pid_argv, workspace, 30)
        pid = (pid_result.stdout or "").strip().split()[0] if pid_result.stdout else ""
        if pid_result.exit_code != 0 or not pid.isdigit():
            return AndroidCommandResult(tuple(pid_argv), str(workspace), pid_result.exit_code,
                                        pid_result.timed_out, pid_result.stdout,
                                        f"Package {package} is not running or has no PID", pid_result.duration_s)
        argv += ["--pid=" + pid]
    return _run(argv, workspace, 60)


def inspect_apk(workspace: Path, apk_path: str) -> AndroidCommandResult:
    workspace = workspace.resolve()
    apk = (workspace / apk_path).resolve() if not Path(apk_path).is_absolute() else Path(apk_path)
    if workspace not in apk.parents and apk != workspace:
        return AndroidCommandResult(("apk-inspect", apk_path), str(workspace), None, False,
                                    "", "APK path escapes workspace", 0.0)
    if not apk.is_file():
        return AndroidCommandResult(("apk-inspect", apk_path), str(workspace), None, False,
                                    "", "APK not found", 0.0)
    env = detect_android_environment(workspace)
    sdk = Path(env.android_home) if env.android_home else Path()
    aapt = sdk / "build-tools"
    aapt_binary = ""
    if aapt.is_dir():
        candidates = sorted(aapt.rglob("aapt2.exe" if os.name == "nt" else "aapt2"), reverse=True)
        if candidates:
            aapt_binary = str(candidates[0])
    aapt_binary = aapt_binary or (shutil.which("aapt2") or "")
    if not aapt_binary:
        return AndroidCommandResult(("aapt2", "badging", apk_path), str(workspace), None, False,
                                    "", "aapt2 unavailable", 0.0)
    return _run([aapt_binary, "dump", "badging", str(apk)], workspace, 60)
