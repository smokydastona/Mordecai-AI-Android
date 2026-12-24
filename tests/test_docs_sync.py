from scripts.check_docs_sync import changed_files, detect_base_ref, validate_docs_sync


def test_docs_sync_requires_changelog_readme_and_docs_for_code_changes():
    errors = validate_docs_sync(["src/mordecai/main.py"])

    assert any("CHANGELOG.md" in error for error in errors)
    assert any("README.md" in error for error in errors)
    assert any("docs/" in error for error in errors)


def test_docs_sync_requires_copilot_instructions_for_process_changes():
    errors = validate_docs_sync([".github/workflows/ci.yml", "CHANGELOG.md", "README.md", "docs/architecture.md"])

    assert any(".github/copilot-instructions.md" in error for error in errors)


def test_docs_sync_passes_when_required_docs_are_present():
    errors = validate_docs_sync(
        [
            "src/mordecai/main.py",
            "CHANGELOG.md",
            "README.md",
            "docs/architecture.md",
        ]
    )

    assert errors == []


def test_docs_sync_treats_android_shell_and_gradle_files_as_implementation():
    errors = validate_docs_sync(["android-shell/src/main/java/ai/mordecai/shell/MainActivity.kt", "settings.gradle.kts"])

    assert any("CHANGELOG.md" in error for error in errors)
    assert any("README.md" in error for error in errors)
    assert any("docs/" in error for error in errors)


def test_docs_sync_passes_for_documentation_only_changes():
    # A documentation-only push is not an implementation or process change,
    # so no docs sync is required.
    errors = validate_docs_sync(["CHANGELOG.md", "README.md", "docs/mordeflori-image-build.md"])
    assert errors == []


def test_docs_sync_requires_all_docs_for_multi_commit_implementation_push():
    # A push containing multiple implementation commits across files must
    # still satisfy every required documentation file.
    errors = validate_docs_sync(
        [
            "src/mordecai/main.py",
            "scripts/check_docs_sync.py",
            "CHANGELOG.md",
            "README.md",
            "docs/mordeflori-image-build.md",
            ".github/copilot-instructions.md",
        ]
    )
    assert errors == []


def test_docs_sync_reports_missing_each_required_doc():
    errors = validate_docs_sync(
        [
            "src/mordecai/main.py",
            ".github/workflows/build-mordeflori-image.yml",
        ]
    )
    assert any("CHANGELOG.md" in error for error in errors)
    assert any("README.md" in error for error in errors)
    assert any("docs/" in error for error in errors)
    assert any(".github/copilot-instructions.md" in error for error in errors)


def test_changed_files_handles_double_dot_range(monkeypatch):
    calls = []

    def fake_git(*args):
        calls.append(args)
        if args[:3] == ("diff", "--name-only", "HEAD^...HEAD"):
            return "src/mordecai/main.py\nCHANGELOG.md\nREADME.md\ndocs/architecture.md\n"
        raise AssertionError(f"unexpected git call: {args}")

    monkeypatch.setattr("scripts.check_docs_sync._git", fake_git)
    paths = changed_files("HEAD^...HEAD")
    assert calls == [("diff", "--name-only", "HEAD^...HEAD")]
    assert "src/mordecai/main.py" in paths


def test_changed_files_handles_triple_dot_range(monkeypatch):
    calls = []

    def fake_git(*args):
        calls.append(args)
        if args[:3] == ("diff", "--name-only", "origin/main...HEAD"):
            return "src/mordecai/main.py\nCHANGELOG.md\n"
        raise AssertionError(f"unexpected git call: {args}")

    monkeypatch.setattr("scripts.check_docs_sync._git", fake_git)
    paths = changed_files("origin/main...HEAD")
    assert calls == [("diff", "--name-only", "origin/main...HEAD")]
    assert "CHANGELOG.md" in paths


def test_changed_files_appends_head_to_single_ref(monkeypatch):
    calls = []

    def fake_git(*args):
        calls.append(args)
        if args[:3] == ("diff", "--name-only", "HEAD^...HEAD"):
            return "src/mordecai/main.py\n"
        raise AssertionError(f"unexpected git call: {args}")

    monkeypatch.setattr("scripts.check_docs_sync._git", fake_git)
    paths = changed_files("HEAD^")
    assert calls == [("diff", "--name-only", "HEAD^...HEAD")]
    assert "src/mordecai/main.py" in paths


def test_detect_base_ref_uses_github_base_ref(monkeypatch):
    monkeypatch.setenv("GITHUB_BASE_REF", "main")
    monkeypatch.delenv("GITHUB_EVENT_BEFORE", raising=False)
    assert detect_base_ref(None) == "origin/main"


def test_detect_base_ref_uses_event_before(monkeypatch):
    monkeypatch.delenv("GITHUB_BASE_REF", raising=False)
    monkeypatch.setenv("GITHUB_EVENT_BEFORE", "abc123def456")
    assert detect_base_ref(None) == "abc123def456"


def test_detect_base_ref_ignores_zero_event_before(monkeypatch):
    monkeypatch.delenv("GITHUB_BASE_REF", raising=False)
    monkeypatch.setenv("GITHUB_EVENT_BEFORE", "0000000000000000000000000000000000000000")
    calls = []

    def fake_git(*args):
        calls.append(args)
        return "HEAD"

    monkeypatch.setattr("scripts.check_docs_sync._git", fake_git)
    assert detect_base_ref(None) == "HEAD"
    assert calls == [("rev-parse", "HEAD^")]