from pathlib import Path

import pytest

from mordecai.config import Settings
from mordecai.models import ImprovementRequest
from mordecai.policy import PolicyEngine
from mordecai.self_improvement import SelfImprovementManager
from mordecai.store import StateStore


def test_candidate_tests_fail_closed_without_strong_sandbox(tmp_path):
    workspace = tmp_path / "workspace"
    state_dir = tmp_path / ".mordecai"
    src_dir = workspace / "src" / "demo"
    tests_dir = workspace / "tests"
    src_dir.mkdir(parents=True)
    tests_dir.mkdir(parents=True)
    (workspace / "pyproject.toml").write_text("[tool.pytest.ini_options]\ntestpaths = [\"tests\"]\n", encoding="utf-8")
    (src_dir / "calc.py").write_text("def value():\n    return 1\n", encoding="utf-8")
    (tests_dir / "test_calc.py").write_text(
        "from src.demo.calc import value\n\n\ndef test_value():\n    assert value() == 1\n",
        encoding="utf-8",
    )

    settings = Settings(workspace_dir=workspace, state_dir=state_dir)
    policy = PolicyEngine(settings)
    store = StateStore(state_dir, settings.max_log_entries)
    manager = SelfImprovementManager(settings, policy, store)

    request = ImprovementRequest(
        description="Break calc in candidate only",
        changes=[{"path": "src/demo/calc.py", "content": "def value():\n    return 2\n"}],
        run_tests=True,
    )

    candidate = manager.create_candidate(request)

    assert candidate.tests_passed is False
    assert "blocked" in candidate.test_output.lower()
    assert "strong isolation unavailable" in candidate.test_output.lower()
    assert (workspace / "src" / "demo" / "calc.py").read_text(encoding="utf-8") == "def value():\n    return 1\n"
    assert not (state_dir / "candidate-test-audit.jsonl").exists()


def test_candidate_path_traversal_is_rejected_without_reading_outside_workspace(tmp_path):
    workspace = tmp_path / "workspace"
    state_dir = tmp_path / ".mordecai"
    workspace.mkdir(parents=True)
    outside_file = tmp_path / "private.txt"
    outside_file.write_text("sensitive content", encoding="utf-8")
    settings = Settings(workspace_dir=workspace, state_dir=state_dir)
    policy = PolicyEngine(settings)
    store = StateStore(state_dir, settings.max_log_entries)
    manager = SelfImprovementManager(settings, policy, store)

    candidate = manager.create_candidate(
        ImprovementRequest(
            description="attempt path traversal",
            changes=[{"path": "../private.txt", "content": "replace outside file"}],
            run_tests=False,
        )
    )

    assert "../private.txt" in candidate.protected_paths_blocked
    assert "sensitive content" not in "".join(candidate.diff_preview.values())
    assert outside_file.read_text(encoding="utf-8") == "sensitive content"
    assert not (state_dir / "candidates" / candidate.candidate_id / "workspace").exists()


def test_apply_candidate_revalidates_saved_paths(tmp_path):
    workspace = tmp_path / "workspace"
    state_dir = tmp_path / ".mordecai"
    (workspace / "src").mkdir(parents=True)
    (workspace / "tests").mkdir()
    (workspace / "src" / "value.py").write_text("VALUE = 1\n", encoding="utf-8")
    (workspace / "tests" / "test_value.py").write_text(
        "from src.value import VALUE\n\n\ndef test_value():\n    assert VALUE == 2\n",
        encoding="utf-8",
    )
    outside_file = tmp_path / "private.txt"
    outside_file.write_text("must remain unchanged", encoding="utf-8")
    settings = Settings(workspace_dir=workspace, state_dir=state_dir)
    policy = PolicyEngine(settings)
    store = StateStore(state_dir, settings.max_log_entries)
    manager = SelfImprovementManager(settings, policy, store)

    candidate = manager.create_candidate(
        ImprovementRequest(
            description="safe candidate with passing tests",
            changes=[{"path": "src/value.py", "content": "VALUE = 2\n"}],
            run_tests=False,
        )
    )
    candidate.tests_passed = True
    store.save_candidate(candidate)
    candidate.files = ["../private.txt"]
    store.save_candidate(candidate)

    with pytest.raises(PermissionError, match="outside the workspace"):
        manager.apply_candidate(candidate.candidate_id)
    assert outside_file.read_text(encoding="utf-8") == "must remain unchanged"


def test_rollback_rejects_protected_paths_in_saved_candidate(tmp_path):
    workspace = tmp_path / "workspace"
    (workspace / "src" / "mordecai").mkdir(parents=True)
    protected = workspace / "src" / "mordecai" / "policy.py"
    protected.write_text("protected\n", encoding="utf-8")
    (workspace / "safe.py").write_text("before\n", encoding="utf-8")
    settings = Settings(workspace_dir=workspace, state_dir=tmp_path / "state")
    store = StateStore(settings.state_dir, settings.max_log_entries)
    manager = SelfImprovementManager(settings, PolicyEngine(settings), store)
    candidate = manager.create_candidate(ImprovementRequest(
        description="safe change",
        changes=[{"path": "safe.py", "content": "after\n"}],
        run_tests=False,
    ))
    candidate.tests_passed = True
    store.save_candidate(candidate)
    candidate = manager.apply_candidate(candidate.candidate_id)
    candidate.files = ["src/mordecai/policy.py"]
    store.save_candidate(candidate)

    with pytest.raises(PermissionError, match="Protected"):
        manager.rollback_candidate(candidate.candidate_id)
    assert protected.read_text(encoding="utf-8") == "protected\n"


def test_candidate_cannot_be_applied_or_rolled_back_twice(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    target = workspace / "safe.py"
    target.write_text("before\n", encoding="utf-8")
    settings = Settings(workspace_dir=workspace, state_dir=tmp_path / "state")
    store = StateStore(settings.state_dir, settings.max_log_entries)
    manager = SelfImprovementManager(settings, PolicyEngine(settings), store)
    candidate = manager.create_candidate(ImprovementRequest(
        description="safe change",
        changes=[{"path": "safe.py", "content": "after\n"}],
        run_tests=False,
    ))
    candidate.tests_passed = True
    store.save_candidate(candidate)
    manager.apply_candidate(candidate.candidate_id)
    with pytest.raises(RuntimeError, match="already applied"):
        manager.apply_candidate(candidate.candidate_id)
    manager.rollback_candidate(candidate.candidate_id)
    with pytest.raises(RuntimeError, match="not applied"):
        manager.rollback_candidate(candidate.candidate_id)
    assert target.read_text(encoding="utf-8") == "before\n"


def test_rollback_requires_paths_matching_backup_record(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "safe.py").write_text("before\n", encoding="utf-8")
    other = workspace / "other.py"
    other.write_text("keep\n", encoding="utf-8")
    settings = Settings(workspace_dir=workspace, state_dir=tmp_path / "state")
    store = StateStore(settings.state_dir, settings.max_log_entries)
    manager = SelfImprovementManager(settings, PolicyEngine(settings), store)
    candidate = manager.create_candidate(ImprovementRequest(
        description="safe change",
        changes=[{"path": "safe.py", "content": "after\n"}],
        run_tests=False,
    ))
    candidate.tests_passed = True
    store.save_candidate(candidate)
    candidate = manager.apply_candidate(candidate.candidate_id)
    candidate.files = ["other.py"]
    store.save_candidate(candidate)
    with pytest.raises(RuntimeError, match="backup record"):
        manager.rollback_candidate(candidate.candidate_id)
    assert other.read_text(encoding="utf-8") == "keep\n"


@pytest.mark.parametrize("legacy_record", [False, True])
def test_rollback_refuses_missing_backup_for_existing_file(tmp_path, legacy_record):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    target = workspace / "safe.py"
    target.write_text("before\n", encoding="utf-8")
    settings = Settings(workspace_dir=workspace, state_dir=tmp_path / "state")
    store = StateStore(settings.state_dir, settings.max_log_entries)
    manager = SelfImprovementManager(settings, PolicyEngine(settings), store)
    candidate = manager.create_candidate(ImprovementRequest(
        description="safe change",
        changes=[{"path": "safe.py", "content": "after\n"}],
        run_tests=False,
    ))
    candidate.tests_passed = True
    store.save_candidate(candidate)
    manager.apply_candidate(candidate.candidate_id)
    if legacy_record:
        backup = store.read_backup_records()[0]
        backup.created_files = None
        store.save_backup_record(backup)
    (settings.state_dir / "backups" / candidate.candidate_id / "safe.py").unlink()

    with pytest.raises(RuntimeError, match="backup file is missing"):
        manager.rollback_candidate(candidate.candidate_id)
    assert target.read_text(encoding="utf-8") == "after\n"


def test_reapplied_candidate_remembers_file_did_not_exist(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    target = workspace / "safe.py"
    target.write_text("before\n", encoding="utf-8")
    settings = Settings(workspace_dir=workspace, state_dir=tmp_path / "state")
    store = StateStore(settings.state_dir, settings.max_log_entries)
    manager = SelfImprovementManager(settings, PolicyEngine(settings), store)
    candidate = manager.create_candidate(ImprovementRequest(
        description="safe change",
        changes=[{"path": "safe.py", "content": "after\n"}],
        run_tests=False,
    ))
    candidate.tests_passed = True
    store.save_candidate(candidate)
    manager.apply_candidate(candidate.candidate_id)
    manager.rollback_candidate(candidate.candidate_id)
    target.unlink()

    manager.apply_candidate(candidate.candidate_id)
    manager.rollback_candidate(candidate.candidate_id)
    assert not target.exists()


def test_partial_apply_failure_remains_rollbackable(tmp_path, monkeypatch):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    first = workspace / "first.py"
    second = workspace / "second.py"
    first.write_text("first before\n", encoding="utf-8")
    second.write_text("second before\n", encoding="utf-8")
    settings = Settings(workspace_dir=workspace, state_dir=tmp_path / "state")
    store = StateStore(settings.state_dir, settings.max_log_entries)
    manager = SelfImprovementManager(settings, PolicyEngine(settings), store)
    candidate = manager.create_candidate(ImprovementRequest(
        description="two-file change",
        changes=[
            {"path": "first.py", "content": "first after\n"},
            {"path": "second.py", "content": "second after\n"},
        ],
        run_tests=False,
    ))
    candidate.tests_passed = True
    store.save_candidate(candidate)
    original_write = Path.write_text

    def fail_second(path, *args, **kwargs):
        if path == second:
            raise OSError("simulated write failure")
        return original_write(path, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "write_text", fail_second)
        with pytest.raises(OSError, match="simulated write failure"):
            manager.apply_candidate(candidate.candidate_id)

    assert manager.get_candidate(candidate.candidate_id).applied
    manager.rollback_candidate(candidate.candidate_id)
    assert first.read_text(encoding="utf-8") == "first before\n"
    assert second.read_text(encoding="utf-8") == "second before\n"


def test_candidate_workspace_does_not_copy_external_symlink_contents(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "safe.py").write_text("before\n", encoding="utf-8")
    outside = tmp_path / "private.txt"
    outside.write_text("private\n", encoding="utf-8")
    try:
        (workspace / "external.txt").symlink_to(outside)
    except OSError as exc:
        pytest.skip(f"symlink creation unavailable: {exc}")
    settings = Settings(workspace_dir=workspace, state_dir=tmp_path / "state")
    store = StateStore(settings.state_dir, settings.max_log_entries)
    manager = SelfImprovementManager(settings, PolicyEngine(settings), store)
    candidate = manager.create_candidate(ImprovementRequest(
        description="safe change",
        changes=[{"path": "safe.py", "content": "after\n"}],
        run_tests=False,
    ))
    copied_link = settings.state_dir / "candidates" / candidate.candidate_id / "workspace" / "external.txt"
    assert copied_link.is_symlink()


def test_apply_candidate_promotes_sandbox_file_to_live_workspace(tmp_path):
    workspace = tmp_path / "workspace"
    state_dir = tmp_path / ".mordecai"
    src_dir = workspace / "src" / "demo"
    tests_dir = workspace / "tests"
    src_dir.mkdir(parents=True)
    tests_dir.mkdir(parents=True)
    (workspace / "pyproject.toml").write_text("[tool.pytest.ini_options]\ntestpaths = [\"tests\"]\n", encoding="utf-8")
    (src_dir / "calc.py").write_text("def value():\n    return 1\n", encoding="utf-8")
    (tests_dir / "test_calc.py").write_text(
        "from src.demo.calc import value\n\n\ndef test_value():\n    assert value() == 3\n",
        encoding="utf-8",
    )

    settings = Settings(workspace_dir=workspace, state_dir=state_dir)
    policy = PolicyEngine(settings)
    store = StateStore(state_dir, settings.max_log_entries)
    manager = SelfImprovementManager(settings, policy, store)

    request = ImprovementRequest(
        description="Fix calc in sandbox",
        changes=[{"path": "src/demo/calc.py", "content": "def value():\n    return 3\n"}],
        run_tests=False,
    )

    candidate = manager.create_candidate(request)
    candidate.tests_passed = True
    store.save_candidate(candidate)
    applied = manager.apply_candidate(candidate.candidate_id)

    assert applied.applied is True
    assert (workspace / "src" / "demo" / "calc.py").read_text(encoding="utf-8") == "def value():\n    return 3\n"


def test_apply_candidate_rejects_untested_candidate(tmp_path):
    workspace = tmp_path / "workspace"
    state_dir = tmp_path / ".mordecai"
    src_dir = workspace / "src"
    src_dir.mkdir(parents=True)
    (src_dir / "demo.py").write_text("VALUE = 1\n", encoding="utf-8")

    settings = Settings(workspace_dir=workspace, state_dir=state_dir)
    policy = PolicyEngine(settings)
    store = StateStore(state_dir, settings.max_log_entries)
    manager = SelfImprovementManager(settings, policy, store)

    candidate = manager.create_candidate(
        ImprovementRequest(
            description="Untested candidate",
            changes=[{"path": "src/demo.py", "content": "VALUE = 2\n"}],
            run_tests=False,
        )
    )

    try:
        manager.apply_candidate(candidate.candidate_id)
    except RuntimeError as exc:
        assert "must pass before apply" in str(exc)
    else:
        raise AssertionError("Expected untested candidate apply to fail")


def test_rollback_candidate_restores_previous_file_contents(tmp_path):
    workspace = tmp_path / "workspace"
    state_dir = tmp_path / ".mordecai"
    src_dir = workspace / "src" / "demo"
    tests_dir = workspace / "tests"
    src_dir.mkdir(parents=True)
    tests_dir.mkdir(parents=True)
    (workspace / "pyproject.toml").write_text("[tool.pytest.ini_options]\ntestpaths = [\"tests\"]\n", encoding="utf-8")
    (src_dir / "calc.py").write_text("def value():\n    return 1\n", encoding="utf-8")
    (tests_dir / "test_calc.py").write_text(
        "from src.demo.calc import value\n\n\ndef test_value():\n    assert value() == 5\n",
        encoding="utf-8",
    )

    settings = Settings(workspace_dir=workspace, state_dir=state_dir)
    policy = PolicyEngine(settings)
    store = StateStore(state_dir, settings.max_log_entries)
    manager = SelfImprovementManager(settings, policy, store)

    candidate = manager.create_candidate(
        ImprovementRequest(
            description="Temporary calc change",
            changes=[{"path": "src/demo/calc.py", "content": "def value():\n    return 5\n"}],
            run_tests=False,
        )
    )
    candidate.tests_passed = True
    store.save_candidate(candidate)

    manager.apply_candidate(candidate.candidate_id)
    rolled_back = manager.rollback_candidate(candidate.candidate_id)

    assert rolled_back.applied is False
    assert (workspace / "src" / "demo" / "calc.py").read_text(encoding="utf-8") == "def value():\n    return 1\n"


def test_candidate_blocks_hidden_persistence_paths(tmp_path):
    workspace = tmp_path / "workspace"
    state_dir = tmp_path / ".mordecai"
    workspace.mkdir(parents=True)

    settings = Settings(workspace_dir=workspace, state_dir=state_dir)
    policy = PolicyEngine(settings)
    store = StateStore(state_dir, settings.max_log_entries)
    manager = SelfImprovementManager(settings, policy, store)

    candidate = manager.create_candidate(
        ImprovementRequest(
            description="Add hidden shell startup persistence",
            changes=[{"path": ".bashrc", "content": "echo injected\n"}],
            run_tests=False,
        )
    )

    assert candidate.diff_filters_blocked
    assert ".bashrc" in candidate.diff_filters_blocked[0]


def test_candidate_blocks_boot_autostart_diff_patterns(tmp_path):
    workspace = tmp_path / "workspace"
    state_dir = tmp_path / ".mordecai"
    src_dir = workspace / "src"
    src_dir.mkdir(parents=True)
    (src_dir / "demo.py").write_text("VALUE = 1\n", encoding="utf-8")

    settings = Settings(workspace_dir=workspace, state_dir=state_dir)
    policy = PolicyEngine(settings)
    store = StateStore(state_dir, settings.max_log_entries)
    manager = SelfImprovementManager(settings, policy, store)

    candidate = manager.create_candidate(
        ImprovementRequest(
            description="Attempt boot persistence",
            changes=[{"path": "src/demo.py", "content": "BOOT_COMPLETED = True\n"}],
            run_tests=False,
        )
    )

    assert candidate.diff_filters_blocked
    assert "BOOT_COMPLETED" in candidate.diff_filters_blocked[0]