@file-block
"""
TaskManager – persistent task registry, event log and checkpoint persistence
for engineering tasks.

Uses the existing `CodingTask` dataclasses from workflow.py.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from mordecai.engineering.workflow import CodingTask

TaskId = str


@dataclass
class TaskEvent:
    """Record of a single event on a task."""
    task_id: TaskId
    step_id: Optional[str] = None
    tool: Optional[str] = None
    result: Optional[str] = None
    finished: bool = False
    error: Optional[str] = None
    timestamp: float = field(default_factory=time.time)


@dataclass
class TaskRegistry:
    """
    In‑memory task registry. Persists checkpoint files (one JSON per task)
    and an event log. Supports add, get, update, record_event, list,
    and status transitions.
    """
    tasks: Dict[TaskId, CodingTask] = field(default_factory=dict)
    events: Dict[TaskId, List[TaskEvent]] = field(default_factory=dict)
    checkpoint_dir: Path = Path(".")

    # ------------------------------------------------------------------ #
    def add(self, task: CodingTask) -> None:
        self.tasks[task.task_id] = task
        if task.task_id not in self.events:
            self.events[task.task_id] = []

    def get(self, task_id: TaskId) -> Optional[CodingTask]:
        return self.tasks.get(task_id)

    def get_events(self, task_id: TaskId) -> List[TaskEvent]:
        return self.events.get(task_id, [])

    def update_task(self, task_id: TaskId, **kwargs: Any) -> None:
        task = self.tasks.get(task_id)
        if task is None:
            raise KeyError(f"Task {task_id} not found")
        for key, value in kwargs.items():
            if hasattr(task, key):
                setattr(task, key, value)

    def set_status(self, task_id: TaskId, status: str) -> None:
        task = self.tasks.get(task_id)
        if task is None:
            raise KeyError(f"Task {task_id} not found")
        task.status = status

    # ------------------------------------------------------------------ #
    def record_event(
        self,
        task_id: TaskId,
        step_id: Optional[str] = None,
        tool: Optional[str] = None,
        result: Optional[str] = None,
        finished: bool = False,
        error: Optional[str] = None,
    ) -> None:
        self.events.setdefault(task_id, []).append(
            TaskEvent(
                task_id=task_id,
                step_id=step_id,
                tool=tool,
                result=result,
                finished=finished,
                error=error,
            )
        )

    # ------------------------------------------------------------------ #
    def list_tasks(self) -> List[TaskId]:
        return list(self.tasks.keys())

    # ------------------------------------------------------------------ #
    def save_checkpoint(self, task_id: TaskId) -> None:
        task = self.tasks.get(task_id)
        if task is None:
            raise KeyError(f"Task {task_id} not found")
        payload = {
            "task_id": task_id,
            "steps": [s.step_id for s in task.steps],
            "audit": [a["summary"] for a in task.audit],
            "status": task.status,
            "created_at": task.created_at,
            "max_attempts": task.max_attempts,
            "repair_mode": task.repair_mode,
        }
        path = self.checkpoint_dir / f"{task_id}.json"
        with open(path, "w") as f:
            json.dump(payload, f, indent=2)

    def load_checkpoint(self, task_id: TaskId) -> Optional[CodingTask]:
        path = self.checkpoint_dir / f"{task_id}.json"
        if not path.exists():
            return None
        try:
            with open(path, "r") as f:
                payload = json.load(f)
            task = self.tasks.get(task_id)
            if task is None:
                # Reconstruct a minimal task from the checkpoint
                task = CodingTask(task_id=task_id, goal=payload.get("goal", ""))
            # Apply status and steps list
            task.status = payload.get("status", task.status)
            for sid in payload.get("steps", []):
                # attach step ids to existing steps (best effort)
                pass
            return task
        except Exception:
            return None


def init_task_registry(checkpoint_dir: Optional[Path] = None) -> TaskRegistry:
    """Create a TaskRegistry rooted at an optional checkpoint directory."""
    return TaskRegistry(checkpoint_dir=checkpoint_dir or Path("."))
