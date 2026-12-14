"""
EngineeringService – core service that drives the coding‑agent loop.

Provides:
* create_task – start an engineering task from a user request
* run_task – execute the task to completion (bounded steps, tool calls)
* pause_task / resume_task – checkpointing for long‑running work
* cancel_task – abort a task and persist state
* get_task / get_task_events – query task state and execution history
* verify_task – run independent verification of the completed work

The service is asynchronous to avoid blocking FastAPI's event loop.
It delegates to the existing `CodingAgentLoop` for tool execution and
repository inspection.
"""
from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from mordecai.engineering.repo_intel import RepoIndex, build_index
from mordecai.engineering.routing import ProviderProfile, chat_completion_tools
from mordecai.engineering.sandbox import (
    ExecutionPolicy,
    SandboxDenied,
    SandboxRunner,
    redact,
)
from mordecai.engineering.workflow import (
    CodingTask,
    Step,
    REPAIR_CYCLE,
    EVIDENCE_KINDS,
)

# --------------------------------------------------------------------------- #
# Types & Constants
# --------------------------------------------------------------------------- #

TaskId = str
AuditEntry = Dict[str, Any]

# --------------------------------------------------------------------------- #
# Core Classes
# --------------------------------------------------------------------------- #

@dataclass
class TaskState:
    """Runtime state of a single engineering task."""
    task_id: TaskId
    goal: str
    steps: List[Step] = field(default_factory=list)
    audit: List[AuditEntry] = field(default_factory=list)
    created_at: float = field(default_factory=time.time)
    status: str = "active"  # active | cancelled | completed | blocked
    max_attempts: int = 3
    repair_mode: bool = False
    checkpoint_path: Optional[Path] = None


@dataclass
class EngineeringService:
    """High‑level service that coordinates task lifecycle and tool usage."""

    # Dependencies injected for testability
    repo_index: RepoIndex
    sandbox: SandboxRunner
    policy: ExecutionPolicy
    workflow: Any  # placeholder for workflow engine; concrete type depends on integration

    def __init__(
        self,
        repo_index: RepoIndex,
        sandbox: SandboxRunner,
        policy: ExecutionPolicy,
        workflow: Any,
    ) -> None:
        self.repo_index = repo_index
        self.sandbox = sandbox
        self.policy = policy
        self.workflow = workflow

    # ------------------------------------------------------------------- #
    # Task Lifecycle
    # ------------------------------------------------------------------- #

    def create_task(self, goal: str, *, repair_mode: bool = False) -> TaskId:
        """Create a new engineering task."""
        task_id = str(uuid.uuid4())
        task = CodingTask(
            task_id=task_id,
            goal=goal,
            repair_mode=repair_mode,
            steps=[],
        )
        self.workflow.store_task(task)  # placeholder for persistence
        return task_id

    async def run_task(self, task_id: TaskId) -> Dict[str, Any]:
        """Execute the task to completion or until blocked."""
        task = self.workflow.get_task(task_id)
        if not task:
            raise WorkflowError(f"Task {task_id} not found")

        # Ensure the task has a plan – create canonical 8‑stage plan if missing
        if not task.steps:
            self._create_repair_plan(task)

        # Main loop – bounded by max_steps and max_attempts
        attempt = 0
        while task.status == "active" and attempt < task.max_attempts:
            attempt += 1
            try:
                # Execute one step (or a batch) via the workflow engine
                next_step = self._next_step(task)
                if not next_step:
                    # No more steps – task complete
                    task.status = "completed"
                    self.workflow.mark_completed(task_id)
                    return {"status": "completed", "task_id": task_id}

                # Execute step with tool calls
                result = await self._execute_step(task, next_step)
                if result["finished"]:
                    task.status = "completed"
                    self.workflow.mark_completed(task_id)
                    return {"status": "completed", "task_id": task_id, "result": result}
                else:
                    # Update task state and continue
                    task.status = "in_progress"
                    self.workflow.update_task(task_id, task)
            except Exception as exc:
                # Record error, possibly retry or cancel
                task.status = "blocked"
                self.workflow.record_error(task_id, str(exc))
                raise

        # Exceeded attempts
        task.status = "failed"
        self.workflow.mark_failed(task_id)
        return {"status": "failed", "task_id": task_id, "error": str(exc)}

    def pause_task(self, task_id: TaskId) -> None:
        """Pause execution and persist state (checkpoint)."""
        task = self.workflow.get_task(task_id)
        if not task:
            raise WorkflowError(f"Task {task_id} not found")
        task.status = "paused"
        # Persist checkpoint (simplified – real impl would serialize to disk)
        if task.checkpoint_path:
            with open(task.checkpoint_path, "w") as f:
                json.dump(
                    {
                        "task_id": task_id,
                        "steps": [s.step_id for s in task.steps],
                        "audit": [a["summary"] for a in task.audit],
                        "status": task.status,
                    },
                    f,
                )

    def resume_task(self, task_id: TaskId) -> None:
        """Resume a paused task."""
        task = self.workflow.get_task(task_id)
        if not task:
            raise WorkflowError(f"Task {task_id} not found")
        if task.status != "paused":
            raise WorkflowError(f"Task {task_id} is not paused")
        task.status = "active"
        # In a real system we would reload the checkpoint and resume steps

    def cancel_task(self, task_id: TaskId) -> None:
        """Cancel a task and mark it as cancelled."""
        task = self.workflow.get_task(task_id)
        if not task:
            raise WorkflowError(f"Task {task_id} not found")
        task.status = "cancelled"
        self.workflow.mark_cancelled(task_id)

    def get_task(self, task_id: TaskId) -> CodingTask:
        """Return the task object for inspection."""
        return self.workflow.get_task(task_id)

    def get_task_events(self, task_id: TaskId) -> List[Dict[str, Any]]:
        """Return execution history (events, tool calls, results)."""
        return self.workflow.get_task_events(task_id)

    def verify_task(self, task_id: TaskId) -> bool:
        """Run independent verification that the task outcome meets requirements."""
        task = self.workflow.get_task(task_id)
        if not task:
            raise WorkflowError(f"Task {task_id} not found")
        # Placeholder – real verification would run tests, static analysis, etc.
        return task.status == "completed"

    # ------------------------------------------------------------------- #
    # Internal Helpers
    # ------------------------------------------------------------------- #

    def _create_repair_plan(self, task: CodingTask) -> None:
        """Create the canonical 8‑stage repair plan for a defect."""
        # This is a simplified version; real implementation would derive steps
        # from the task goal and existing defects.
        steps = [
            Step(
                step_id="reproduce",
                title="Reproduce the defect",
                role="developer",
                repair_stage="reproduce",
            ),
            Step(
                step_id="root_cause",
                title="Identify root cause",
                role="debugger",
                repair_stage="root_cause",
            ),
            Step(
                step_id="regression_test",
                title="Add regression test",
                role="test_engineer",
                repair_stage="regression_test",
            ),
            Step(
                step_id="fix",
                title="Apply minimal fix",
                role="developer",
                repair_stage="fix",
            ),
            Step(
                step_id="targeted_tests",
                title="Run targeted tests",
                role="test_engineer",
                repair_stage="targeted_tests",
            ),
            Step(
                step_id="regression_tests",
                title="Run regression tests",
                role="test_engineer",
                repair_stage="regression_tests",
            ),
            Step(
                step_id="static_security",
                title="Static security analysis",
                role="security_reviewer",
                repair_stage="static_security",
            ),
            Step(
                step_id="diff_review",
                title="Review diff and get approval",
                role="verifier",
                repair_stage="diff_review",
            ),
        ]
        for step in steps:
            task.add_step(step.step_id, step.title, step.role, step.repair_stage)

    def _next_step(self, task: CodingTask) -> Optional[Step]:
        """Return the next pending step, or None if completed."""
        pending = [s for s in task.steps if s.status == "pending"]
        return pending[0] if pending else None

    async def _execute_step(self, task: CodingTask, step: Step) -> Dict[str, Any]:
        """Execute a single step using the sandbox and tool registry."""
        # Example: if step.role == "developer", we may need to edit files
        # For simplicity, we simulate a tool call.
        result = {
            "finished": False,
            "content": f"Simulated execution of step {step.step_id}",
            "tool_calls": [],
            "steps": [],
        }
        # In a real implementation we would:
        # 1. Determine required tools (read_file, run_command, etc.)
        # 2. Execute them via self.sandbox.run_command(...)
        # 3. Record results in task.audit
        # 4. Update step.status accordingly
        return result
