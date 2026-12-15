from pathlib import Path

import pytest

from mordecai.engineering.snapshot_store import SnapshotError, SnapshotStore


def test_snapshot_preserves_original_across_repeated_writes(tmp_path):
    workspace = tmp_path / "repo"
    workspace.mkdir()
    target = workspace / "sample.txt"
    target.write_text("original", encoding="utf-8")
    store = SnapshotStore(workspace, tmp_path / "snapshots")

    first = store.capture_before_write("task-1", "sample.txt")
    target.write_text("edit-one", encoding="utf-8")
    store.record_successful_write("task-1", "sample.txt")
    target.write_text("edit-two", encoding="utf-8")
    store.record_successful_write("task-1", "sample.txt")
    again = store.capture_before_write("task-1", "sample.txt")

    assert first.original_sha256 == again.original_sha256
    assert store.inspect("task-1")[0]["original"]["existed_before"] is True
    assert store.rollback_file("task-1", "sample.txt")["rolled_back"] is True
    assert target.read_text(encoding="utf-8") == "original"


def test_snapshot_detects_external_modification(tmp_path):
    workspace = tmp_path / "repo"
    workspace.mkdir()
    target = workspace / "sample.txt"
    target.write_text("original", encoding="utf-8")
    store = SnapshotStore(workspace, tmp_path / "snapshots")
    store.capture_before_write("task-1", "sample.txt")
    target.write_text("agent-edit", encoding="utf-8")
    store.record_successful_write("task-1", "sample.txt")
    target.write_text("external-edit", encoding="utf-8")

    with pytest.raises(SnapshotError, match="external modification conflict"):
        store.rollback_file("task-1", "sample.txt")


def test_snapshot_rolls_back_new_file_and_reports_corrupt(tmp_path):
    workspace = tmp_path / "repo"
    workspace.mkdir()
    target = workspace / "new.txt"
    store = SnapshotStore(workspace, tmp_path / "snapshots")
    store.capture_before_write("task-1", "new.txt")
    target.write_text("created", encoding="utf-8")
    store.record_successful_write("task-1", "new.txt")

    assert store.rollback_file("task-1", "new.txt")["rolled_back"] is True
    assert not target.exists()

    target.write_text("x", encoding="utf-8")
    store.capture_before_write("task-2", "new.txt")
    original = store._snapshot_path("task-2", "new.txt")
    original.write_text("{bad", encoding="utf-8")
    with pytest.raises(SnapshotError, match="corrupt snapshot"):
        store.rollback_file("task-2", "new.txt")


def test_snapshot_deletion_state_rolls_back_and_rejects_external_recreation(tmp_path):
    workspace = tmp_path / "repo"
    workspace.mkdir()
    target = workspace / "deleted.txt"
    target.write_text("original", encoding="utf-8")
    store = SnapshotStore(workspace, tmp_path / "snapshots")
    store.capture_before_write("task-delete", "deleted.txt")
    target.unlink()
    state = store.record_successful_delete("task-delete", "deleted.txt")

    assert state.exists_after is False
    assert state.latest_written_sha256 is None
    assert store.rollback_file("task-delete", "deleted.txt")["rolled_back"] is True
    assert target.read_text(encoding="utf-8") == "original"

    target.unlink()
    store.capture_before_write("task-delete-2", "deleted.txt")
    store.record_successful_delete("task-delete-2", "deleted.txt")
    target.write_text("externally recreated", encoding="utf-8")
    with pytest.raises(SnapshotError, match="external modification conflict"):
        store.rollback_file("task-delete-2", "deleted.txt")


@pytest.mark.parametrize("operation", ["capture", "rollback"])
def test_snapshot_rejects_symlink_before_resolving(tmp_path, monkeypatch, operation):
    workspace = tmp_path / "repo"
    workspace.mkdir()
    target = workspace / "target.txt"
    target.write_text("original", encoding="utf-8")
    store = SnapshotStore(workspace, tmp_path / "snapshots")
    store.capture_before_write("task-1", target)
    target.write_text("agent-edit", encoding="utf-8")
    store.record_successful_write("task-1", target)
    alias = workspace / "alias.txt"
    original_resolve = Path.resolve
    original_is_symlink = Path.is_symlink

    def resolve(path, *args, **kwargs):
        if path == alias:
            return target
        return original_resolve(path, *args, **kwargs)

    def is_symlink(path):
        return path == alias or original_is_symlink(path)

    monkeypatch.setattr(Path, "resolve", resolve)
    monkeypatch.setattr(Path, "is_symlink", is_symlink)
    with pytest.raises(SnapshotError, match="symlink"):
        if operation == "capture":
            store.capture_before_write("task-1", alias)
        else:
            store.rollback_file("task-1", alias)
    assert target.read_text(encoding="utf-8") == "agent-edit"


@pytest.mark.parametrize("operation", ["write_file", "delete_file", "create_file", "rollback_file"])
def test_agent_mutations_reject_symlink_before_resolving(tmp_path, monkeypatch, operation):
    from mordecai.engineering.agent_loop import CodingAgentLoop

    workspace = tmp_path / "repo"
    workspace.mkdir()
    target = workspace / "target.txt"
    if operation != "create_file":
        target.write_text("original", encoding="utf-8")
    loop = CodingAgentLoop(workspace, allow_file_writes=True)
    if operation == "rollback_file":
        ok, _ = loop.execute_tool("write_file", {"path": "target.txt", "content": "agent-edit"})
        assert ok
    expected = target.read_text(encoding="utf-8") if target.exists() else None
    alias = workspace / "alias.txt"
    original_resolve = Path.resolve
    original_is_symlink = Path.is_symlink

    def resolve(path, *args, **kwargs):
        if path == alias:
            return target
        return original_resolve(path, *args, **kwargs)

    def is_symlink(path):
        return path == alias or original_is_symlink(path)

    monkeypatch.setattr(Path, "resolve", resolve)
    monkeypatch.setattr(Path, "is_symlink", is_symlink)
    ok, result = loop.execute_tool(operation, {"path": "alias.txt", "content": "replacement"})
    assert ok is False
    assert "symlink" in result["error"]
    assert (target.read_text(encoding="utf-8") if target.exists() else None) == expected


@pytest.mark.parametrize("operation", ["write_file", "delete_file", "create_file", "rollback_file"])
def test_agent_mutations_reject_real_symlink(tmp_path, operation):
    from mordecai.engineering.agent_loop import CodingAgentLoop

    workspace = tmp_path / "repo"
    workspace.mkdir()
    target = workspace / "target.txt"
    if operation != "create_file":
        target.write_text("original", encoding="utf-8")
    loop = CodingAgentLoop(workspace, allow_file_writes=True)
    if operation == "rollback_file":
        ok, _ = loop.execute_tool("write_file", {"path": "target.txt", "content": "agent-edit"})
        assert ok
    expected = target.read_text(encoding="utf-8") if target.exists() else None
    alias = workspace / "alias.txt"
    try:
        alias.symlink_to(target)
    except OSError as exc:
        pytest.skip(f"file symlinks unavailable: {exc}")

    ok, result = loop.execute_tool(operation, {"path": "alias.txt", "content": "replacement"})
    assert ok is False
    assert "symlink" in result["error"]
    assert (target.read_text(encoding="utf-8") if target.exists() else None) == expected


def test_agent_write_rejects_target_changed_after_snapshot(tmp_path, monkeypatch):
    from mordecai.engineering.agent_loop import CodingAgentLoop

    source = tmp_path / "source.txt"
    source.write_text("original", encoding="utf-8")
    other = tmp_path / "other.txt"
    other.write_text("untouched", encoding="utf-8")
    loop = CodingAgentLoop(tmp_path, allow_file_writes=True)
    original_confine = loop._confine_mutation
    calls = 0

    def confine(path):
        nonlocal calls
        calls += 1
        return original_confine(path) if calls == 1 else other

    monkeypatch.setattr(loop, "_confine_mutation", confine)
    ok, result = loop.execute_tool("write_file", {"path": "source.txt", "content": "replacement"})
    assert ok is False
    assert "write target changed" in result["error"]
    assert source.read_text(encoding="utf-8") == "original"
    assert other.read_text(encoding="utf-8") == "untouched"
