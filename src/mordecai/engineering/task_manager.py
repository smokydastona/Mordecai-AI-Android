"""
TaskManager – persistent task registry, event log and checkpoint persistence
for engineering tasks.

Uses the existing `CodingTask` dataclasses from workflow.py.
"""

from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from mordecai.engineering.workflow import (
    LEGACY_TASK_STATUS_MAP,
    CodingTask,
    TaskState,
    WorkflowError,
    transition_task,
)

TaskId = str
CHECKPOINT_VERSION = 1


@dataclass(frozen=True)
class TaskEvent:
    task_id: TaskId
    step_id: Optional[str] = None
    tool: Optional[str] = None
    result: Optional[str] = None
    finished: bool = False
    error: Optional[str] = None
    timestamp: float = field(default_factory=time.time)
    event_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    specialist_identity: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "event_id": self.event_id,
            "task_id": self.task_id,
            "step_id": self.step_id,
            "specialist_identity": self.specialist_identity,
            "tool": self.tool,
            "result": self.result,
            "finished": self.finished,
            "error": self.error,
            "timestamp": self.timestamp,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "TaskEvent":
        return cls(
            event_id=str(data.get("event_id") or uuid.uuid4().hex),
            task_id=str(data["task_id"]),
            step_id=data.get("step_id"),
            specialist_identity=data.get("specialist_identity"),
            tool=data.get("tool"),
            result=data.get("result"),
            finished=bool(data.get("finished", False)),
            error=data.get("error"),
            timestamp=float(data.get("timestamp") or time.time()),
        )


@dataclass
class TaskRegistry:
    """Durable task registry backed by atomic versioned JSON checkpoints."""

    tasks: Dict[TaskId, CodingTask] = field(default_factory=dict)
    events: Dict[TaskId, List[TaskEvent]] = field(default_factory=dict)
    checkpoint_dir: Path = Path(".")
    corruptions: Dict[str, dict] = field(default_factory=dict)
    corruption_health_path: Path = field(default=Path("."), init=False)

    def __post_init__(self) -> None:
        self.checkpoint_dir = Path(self.checkpoint_dir)
        self.checkpoint_dir.mkdir(parents=True, exist_ok=True)
        self.corruption_health_path = self.checkpoint_dir / "corruption-health.jsonl"
        self.load_corruption_health()
        self.load_all()

    def add(self, task: CodingTask) -> None:
        if task.task_id in self.tasks:
            raise WorkflowError(f"duplicate task_id {task.task_id}")
        self.tasks[task.task_id] = task
        self.events.setdefault(task.task_id, [])
        self.record_event(task.task_id, result="task created", finished=False)
        self.save_checkpoint(task.task_id)

    def store_task(self, task: CodingTask) -> None:
        self.add(task)

    def get(self, task_id: TaskId) -> Optional[CodingTask]:
        return self.tasks.get(task_id)

    def get_task(self, task_id: TaskId) -> Optional[CodingTask]:
        return self.get(task_id)

    def get_events(self, task_id: TaskId) -> List[TaskEvent]:
        return list(self.events.get(task_id, []))

    def get_task_events(self, task_id: TaskId) -> List[dict]:
        return [event.to_dict() for event in self.get_events(task_id)]

    def update_task(self, task_id: TaskId, task: Optional[CodingTask] = None, **kwargs: Any) -> None:
        current = self.tasks.get(task_id)
        if current is None:
            raise KeyError(f"Task {task_id} not found")
        if "status" in kwargs or "state" in kwargs:
            raise WorkflowError("task state changes must use the validated transition boundary")
        if task is not None:
            self.tasks[task_id] = task
            current = task
        for key, value in kwargs.items():
            if hasattr(current, key):
                setattr(current, key, value)
        self.save_checkpoint(task_id)

    def set_status(self, task_id: TaskId, status: str) -> None:
        task = self.tasks.get(task_id)
        if task is None:
            raise KeyError(f"Task {task_id} not found")
        target = LEGACY_TASK_STATUS_MAP.get(status)
        if target is None:
            try:
                target = TaskState(status)
            except ValueError as exc:
                raise WorkflowError(f"unknown task status {status!r}") from exc
        transition_task(self, task, target, "operator", f"status set to {target.value}")
        self.record_event(task_id, result=f"status:{status}", finished=status in {"completed", "cancelled", "failed"})

    def record_event(
        self,
        task_id: TaskId,
        step_id: Optional[str] = None,
        tool: Optional[str] = None,
        result: Optional[str] = None,
        finished: bool = False,
        error: Optional[str] = None,
        specialist_identity: Optional[str] = None,
    ) -> TaskEvent:
        if task_id not in self.tasks:
            raise KeyError(f"Task {task_id} not found")
        event = TaskEvent(
            task_id=task_id,
            step_id=step_id,
            specialist_identity=specialist_identity,
            tool=tool,
            result=result,
            finished=finished,
            error=error,
        )
        self.events.setdefault(task_id, []).append(event)
        self.save_checkpoint(task_id)
        return event

    def mark_completed(self, task_id: TaskId) -> None:
        task = self.tasks.get(task_id)
        if task is None:
            raise KeyError(f"Task {task_id} not found")
        transition_task(self, task, TaskState.COMPLETED, "verifier", "task completed")
        self.record_event(task_id, result="completed", finished=True)

    def mark_failed(self, task_id: TaskId) -> None:
        task = self.tasks.get(task_id)
        if task is None:
            raise KeyError(f"Task {task_id} not found")
        transition_task(self, task, TaskState.FAILED, "operator", "task failed")
        self.record_event(task_id, result="failed", finished=True)

    def mark_cancelled(self, task_id: TaskId) -> None:
        task = self.tasks.get(task_id)
        if task is None:
            raise KeyError(f"Task {task_id} not found")
        transition_task(self, task, TaskState.CANCELLED, "operator", "cancelled by user")
        self.record_event(task_id, result="cancelled", finished=True)

    def record_error(self, task_id: TaskId, error: str) -> None:
        task = self.tasks.get(task_id)
        if task is None:
            raise KeyError(f"Task {task_id} not found")
        transition_task(self, task, TaskState.BLOCKED, "operator", error)
        self.record_event(task_id, result="error", error=str(error), finished=False)

    def list_tasks(self, workspace_id: Optional[str] = None, status: Optional[str] = None) -> List[TaskId]:
        ids = list(self.tasks)
        if status:
            ids = [task_id for task_id in ids if self.tasks[task_id].status == status]
        return ids

    def save_checkpoint(self, task_id: TaskId) -> None:
        task = self.tasks.get(task_id)
        if task is None:
            raise KeyError(f"Task {task_id} not found")
        payload = {
            "checkpoint_version": CHECKPOINT_VERSION,
            "task": task.to_dict(),
            "events": [event.to_dict() for event in self.events.get(task_id, [])],
        }
        path = self.checkpoint_dir / f"{task_id}.checkpoint.json"
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
        tmp.replace(path)
        task._mark_verification_persisted()

    def load_checkpoint(self, task_id: TaskId) -> Optional[CodingTask]:
        path = self.checkpoint_dir / f"{task_id}.checkpoint.json"
        if not path.exists():
            return None
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            version = int(payload.get("checkpoint_version", 0))
            if version != CHECKPOINT_VERSION:
                raise WorkflowError(f"unsupported checkpoint version {version}")
            persisted_task = payload["task"]
            was_completed = (
                isinstance(persisted_task, dict)
                and (
                    persisted_task.get("state") == TaskState.COMPLETED.value
                    or persisted_task.get("status") == TaskState.COMPLETED.value
                )
            )
            task = CodingTask.from_dict(persisted_task)
            task._mark_verification_persisted()
            if task.task_id != task_id:
                raise WorkflowError("checkpoint task_id mismatch")
            events = [TaskEvent.from_dict(item) for item in payload.get("events", [])]
            previous_state = task.state
            task.recover_interrupted()
            self.tasks[task_id] = task
            self.events[task_id] = events
            if task.state != previous_state:
                self.events[task_id].append(TaskEvent(
                    task_id=task_id,
                    result="interrupted task recovered as paused; explicit resume is required",
                ))
            if task.state != previous_state or (was_completed and task.state != TaskState.COMPLETED):
                self.save_checkpoint(task_id)
            return task
        except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError, WorkflowError) as exc:
            quarantine = path.with_name(path.name + ".corrupt")
            quarantine_name = str(quarantine)
            try:
                path.replace(quarantine)
            except OSError:
                quarantine_name = str(path)
            record = {
                "task_id": task_id,
                "checkpoint_path": str(path),
                "quarantined_path": quarantine_name,
                "reason": f"{type(exc).__name__}: {exc}",
                "detected_at": time.time(),
                "recovery_status": "quarantined",
            }
            self.corruptions[task_id] = record
            self._persist_corruption_record(record)
            return None

    def load_corruption_health(self) -> None:
        if not self.corruption_health_path.is_file():
            return
        try:
            for line in self.corruption_health_path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                record = json.loads(line)
                task_id = str(record.get("task_id") or "")
                if task_id:
                    self.corruptions[task_id] = record
        except (OSError, json.JSONDecodeError, TypeError):
            pass

    def _persist_corruption_record(self, record: dict) -> None:
        self.corruption_health_path.parent.mkdir(parents=True, exist_ok=True)
        with self.corruption_health_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, sort_keys=True) + "\n")
            handle.flush()
            try:
                import os
                os.fsync(handle.fileno())
            except (OSError, AttributeError):
                pass

    def corruption_records(self) -> list[dict]:
        return [dict(record) for record in sorted(self.corruptions.values(), key=lambda item: item["task_id"])]

    def load_all(self) -> None:
        for path in sorted(self.checkpoint_dir.glob("*.checkpoint.json")):
            task_id = path.name[: -len(".checkpoint.json")]
            self.load_checkpoint(task_id)


def init_task_registry(checkpoint_dir: Optional[Path] = None) -> TaskRegistry:
    return TaskRegistry(checkpoint_dir=checkpoint_dir or Path(".mordecai/task-checkpoints"))
