from mordecai.engineering.android_tools import (
    detect_android_environment,
    detect_android_project,
    gradle_task,
    inspect_apk,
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


def test_real_repository_android_environment_and_project():
    from pathlib import Path

    root = Path(".").resolve()
    environment = detect_android_environment(root)
    project = detect_android_project(root)
    assert environment.platform in {"windows", "linux", "android-termux"}
    assert isinstance(environment.sdk_present, bool)
    assert project.is_android_project is True
    assert project.compile_sdk == "35"
