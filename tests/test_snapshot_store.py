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
