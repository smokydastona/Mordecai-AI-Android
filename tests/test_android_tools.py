from mordecai.engineering.android_tools import (
    detect_android_environment,
    detect_android_project,
    gradle_task,
    inspect_apk,
    adb_devices,
    adb_install,
    adb_launch,
    adb_logcat,
)


def test_detect_android_project_synthetic(tmp_path):
    (tmp_path / "settings.gradle.kts").write_text("include(':app')", encoding="utf-8")
    app = tmp_path / "app"
    app.mkdir()
    (app / "build.gradle.kts").write_text(
        "plugins { id(\"com.android.application\") }\n"
        "android { compileSdk = 35; defaultConfig { minSdk = 29; targetSdk = 35 } }",
        encoding="utf-8",
    )
    project = detect_android_project(tmp_path)
    assert project.is_android_project is True
    assert project.min_sdk == "29"
    assert project.target_sdk == "35"
    assert project.compile_sdk == "35"


def test_gradle_and_apk_report_missing_honestly(tmp_path):
    gradle = gradle_task(tmp_path, "tasks")
    assert gradle.exit_code is None
    assert "Gradle wrapper not found" in gradle.stderr

    result = inspect_apk(tmp_path, "missing.apk")
    assert result.exit_code is None
    assert "APK not found" in result.stderr


def test_android_lifecycle_reports_missing_adb_honestly(tmp_path, monkeypatch):
    import mordecai.engineering.android_tools as android_tools

    empty_path = tmp_path / "empty-path"
    empty_path.mkdir()
    monkeypatch.setenv("PATH", str(empty_path))
    monkeypatch.delenv("ANDROID_HOME", raising=False)
    monkeypatch.delenv("ANDROID_SDK_ROOT", raising=False)
    monkeypatch.setattr(android_tools.shutil, "which", lambda _name: None)

    devices = adb_devices(tmp_path)
    assert devices.exit_code is None
    assert "adb unavailable" in devices.stderr

    install = adb_install(tmp_path, "app/build/outputs/apk/debug/app.apk")
    assert install.exit_code is None

    launch = adb_launch(tmp_path, "ai.mordecai.shell")
    assert launch.exit_code is None

    logcat = adb_logcat(tmp_path, lines=200)
    assert logcat.exit_code is None


def test_android_lifecycle_validates_paths_and_packages(tmp_path):
    outside = adb_install(tmp_path, "../outside.apk")
    assert outside.exit_code is None
    assert "escapes workspace" in outside.stderr

    invalid_package = adb_launch(tmp_path, "not a package")
    assert invalid_package.exit_code is None
    assert "invalid Android package name" in invalid_package.stderr


def test_real_repository_android_environment_and_project():
    from pathlib import Path

    root = Path(".").resolve()
    environment = detect_android_environment(root)
    project = detect_android_project(root)
    assert environment.platform in {"windows", "linux", "android-termux"}
    assert isinstance(environment.sdk_present, bool)
    assert project.is_android_project is True
    assert project.compile_sdk == "35"
