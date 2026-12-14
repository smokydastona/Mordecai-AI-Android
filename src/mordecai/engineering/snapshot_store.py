from __future__ import annotations

import base64
import hashlib
import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass(frozen=True)
class OriginalSnapshot:
    version: int
    task_id: str
    relative_path: str
    existed_before: bool
    original_sha256: Optional[str]
    original_bytes_b64: Optional[str]
    created_at: float


@dataclass(frozen=True)
class AppliedFileState:
    task_id: str
    relative_path: str
    exists_after: bool
    latest_written_sha256: str | None
    updated_at: float


class SnapshotError(RuntimeError):
    pass


class SnapshotStore:
    def __init__(self, workspace: Path, state_dir: Path) -> None:
        self.workspace = workspace.resolve()
        self.state_dir = state_dir.resolve()
        self.state_dir.mkdir(parents=True, exist_ok=True)

    def _task_dir(self, task_id: str) -> Path:
        if not task_id or any(ch in task_id for ch in "/\\\n\r\x00"):
            raise SnapshotError("invalid task_id")
        return self.state_dir / task_id

    def _confine(self, task_id: str, path: Path | str) -> tuple[Path, str]:
        target = (self.workspace / str(path)).resolve() if not Path(path).is_absolute() else Path(path).resolve()
        if target != self.workspace and self.workspace not in target.parents:
            raise SnapshotError("snapshot path escapes workspace")
        rel = target.relative_to(self.workspace).as_posix()
        if not rel:
            raise SnapshotError("workspace root cannot be snapshotted as a file")
        return target, rel

    def _snapshot_path(self, task_id: str, rel: str) -> Path:
        key = hashlib.sha256(rel.encode("utf-8")).hexdigest()
        return self._task_dir(task_id) / "originals" / f"{key}.json"

    def _state_path(self, task_id: str, rel: str) -> Path:
        key = hashlib.sha256(rel.encode("utf-8")).hexdigest()
        return self._task_dir(task_id) / "applied" / f"{key}.json"

    @staticmethod
    def _write_json_atomic(path: Path, payload: dict) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps(payload, sort_keys=True), encoding="utf-8", newline="")
        try:
            with tmp.open("rb") as handle:
                handle.flush()
                import os
                os.fsync(handle.fileno())
        except (OSError, AttributeError):
            pass
        tmp.replace(path)

    def capture_before_write(self, task_id: str, path: Path | str) -> OriginalSnapshot:
        target, rel = self._confine(task_id, path)
        if target.is_symlink():
            raise SnapshotError("refusing symlink snapshot target")
        if target.exists() and not target.is_file():
            raise SnapshotError("snapshot target is not a regular file")

        snapshot_path = self._snapshot_path(task_id, rel)
        if snapshot_path.is_file():
            record = json.loads(snapshot_path.read_text(encoding="utf-8"))
            return OriginalSnapshot(
                version=int(record["version"]), task_id=str(record["task_id"]),
                relative_path=str(record["relative_path"]), existed_before=bool(record["existed_before"]),
                original_sha256=record.get("original_sha256"),
                original_bytes_b64=record.get("original_bytes_b64"),
                created_at=float(record["created_at"]),
            )

        if target.is_file():
            original = target.read_bytes()
            if b"\x00" in original:
                raise SnapshotError("unsupported binary file modification")
            snapshot = OriginalSnapshot(1, task_id, rel, True,
                                        hashlib.sha256(original).hexdigest(),
                                        base64.b64encode(original).decode("ascii"), time.time())
        else:
            snapshot = OriginalSnapshot(1, task_id, rel, False, None, None, time.time())

        self._write_json_atomic(snapshot_path, {
            "version": snapshot.version, "task_id": snapshot.task_id,
            "relative_path": snapshot.relative_path,
            "existed_before": snapshot.existed_before,
            "original_sha256": snapshot.original_sha256,
            "original_bytes_b64": snapshot.original_bytes_b64,
            "created_at": snapshot.created_at,
        })
        return snapshot

    def record_successful_write(self, task_id: str, path: Path | str) -> AppliedFileState:
        target, rel = self._confine(task_id, path)
        if not target.is_file():
            raise SnapshotError("successful write target is missing")
        data = target.read_bytes()
        state = AppliedFileState(task_id, rel, True, hashlib.sha256(data).hexdigest(), time.time())
        self._write_json_atomic(self._state_path(task_id, rel), {
            "task_id": state.task_id, "relative_path": state.relative_path,
            "exists_after": state.exists_after,
            "latest_written_sha256": state.latest_written_sha256,
            "updated_at": state.updated_at,
        })
        return state

    def record_successful_delete(self, task_id: str, path: Path | str) -> AppliedFileState:
        target, rel = self._confine(task_id, path)
        if target.exists() or target.is_symlink():
            raise SnapshotError("successful delete target still exists")
        state = AppliedFileState(task_id, rel, False, None, time.time())
        self._write_json_atomic(self._state_path(task_id, rel), {
            "task_id": state.task_id,
            "relative_path": state.relative_path,
            "exists_after": state.exists_after,
            "latest_written_sha256": state.latest_written_sha256,
            "updated_at": state.updated_at,
        })
        return state

    def inspect(self, task_id: str) -> list[dict]:
        task_dir = self._task_dir(task_id)
        if not task_dir.is_dir():
            return []
        originals: dict[str, dict] = {}
        for path in sorted((task_dir / "originals").glob("*.json") if (task_dir / "originals").is_dir() else []):
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
                originals[str(record["relative_path"])] = record
            except (OSError, json.JSONDecodeError, KeyError, TypeError):
                originals[path.name] = {"snapshot_error": "corrupt original snapshot"}

        states: dict[str, dict] = {}
        for path in sorted((task_dir / "applied").glob("*.json") if (task_dir / "applied").is_dir() else []):
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
                states[str(record["relative_path"])] = record
            except (OSError, json.JSONDecodeError, KeyError, TypeError):
                states[path.name] = {"snapshot_error": "corrupt applied state"}

        return [{"original": originals.get(rel), "applied": states.get(rel), "relative_path": rel}
                for rel in sorted(set(originals) | set(states))]

    def rollback_file(self, task_id: str, path: Path | str) -> dict:
        target, rel = self._confine(task_id, path)
        snapshot_path = self._snapshot_path(task_id, rel)
        if not snapshot_path.is_file():
            raise SnapshotError(f"no immutable snapshot for {rel}")
        try:
            record = json.loads(snapshot_path.read_text(encoding="utf-8"))
            snapshot = OriginalSnapshot(
                int(record["version"]), str(record["task_id"]), str(record["relative_path"]),
                bool(record["existed_before"]), record.get("original_sha256"),
                record.get("original_bytes_b64"), float(record["created_at"]),
            )
        except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
            raise SnapshotError(f"corrupt snapshot for {rel}: {exc}")

        state_path = self._state_path(task_id, rel)
        if state_path.is_file():
            try:
                state_record = json.loads(state_path.read_text(encoding="utf-8"))
                exists_after = bool(state_record.get("exists_after", True))
                if not exists_after:
                    if target.exists() or target.is_symlink():
                        raise SnapshotError(f"external modification conflict for deleted file {rel}")
                else:
                    expected = str(state_record["latest_written_sha256"])
                    if not target.is_file():
                        raise SnapshotError(f"external modification conflict for missing file {rel}")
                    current = hashlib.sha256(target.read_bytes()).hexdigest()
                    if current != expected:
                        raise SnapshotError(f"external modification conflict for {rel}")
            except (OSError, json.JSONDecodeError, KeyError, TypeError) as exc:
                raise SnapshotError(f"cannot validate applied state for {rel}: {exc}")

        if snapshot.existed_before:
            if snapshot.original_bytes_b64 is None:
                raise SnapshotError(f"missing original bytes for {rel}")
            original = base64.b64decode(snapshot.original_bytes_b64)
            if snapshot.original_sha256 and hashlib.sha256(original).hexdigest() != snapshot.original_sha256:
                raise SnapshotError(f"original snapshot checksum mismatch for {rel}")
            target.parent.mkdir(parents=True, exist_ok=True)
            tmp = target.with_name(target.name + ".mordecai-rollback.tmp")
            tmp.write_bytes(original)
            with tmp.open("r+b") as handle:
                handle.flush()
                import os
                try:
                    os.fsync(handle.fileno())
                except (OSError, AttributeError):
                    pass
            tmp.replace(target)
        elif target.is_file() or target.is_symlink():
            target.unlink()

        state_path.unlink(missing_ok=True)
        return {"task_id": task_id, "file": rel, "rolled_back": True}

    def rollback_task(self, task_id: str) -> dict:
        rolled_back: list[str] = []
        conflicts: list[dict] = []
        for item in self.inspect(task_id):
            rel = str(item["relative_path"])
            if "snapshot_error" in str(item):
                conflicts.append({"file": rel, "reason": "corrupt snapshot"})
                continue
            try:
                self.rollback_file(task_id, rel)
                rolled_back.append(rel)
            except SnapshotError as exc:
                conflicts.append({"file": rel, "reason": str(exc)})
        return {"task_id": task_id, "rolled_back": rolled_back, "conflicts": conflicts}
