"""Phase 3 -- coding-agent workflow with specialist roles and evidence gates.

Learnings distilled (not copied) from OpenHands/Aider/mini-SWE-agent/Cline/Goose:
plan-vs-act separation, reproduce-before-fix, small verifiable steps,
reviewable diffs, and human/policy approval for destructive actions.

Core invariants enforced here:
* Specialists share one task/evidence store but may NOT approve their own
  work -- ``verify`` requires a *different* role than the step's author,
  and verification must cite executed evidence (test/static/build result),
  not agreement between agents.
* The repair cycle is a state machine:
  reproduce -> root_cause -> regression_test -> fix -> targeted_tests ->
  regression_tests -> static_security -> diff_review -> (commit gate).
  Steps cannot be marked complete out of order when ``repair_mode`` is on.
* Every transition is auditable (role, evidence, timestamp).
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

from mordecai.engineering.permissions import TaskPermissions
from mordecai.engineering.verification import (
    VerificationError,
    VerificationRecord,
    has_successful_task_verification,
)

ROLES = {"architect", "repository_analyst", "developer", "debugger", "test_engineer",
         "security_reviewer", "performance_engineer", "android_engineer",
         "linux_engineer", "documentation_engineer", "verifier", "operator"}

REPAIR_CYCLE = (
    "reproduce", "root_cause", "regression_test", "fix",
    "targeted_tests", "regression_tests", "static_security", "diff_review",
)
EVIDENCE_KINDS = {"reproduction", "test_execution", "static_analysis",
                  "build", "diff", "benchmark", "manual_observation"}


class TaskState(StrEnum):
    CREATED = "created"
    QUEUED = "queued"
    INSPECTING = "inspecting"
    PLANNING = "planning"
    AWAITING_APPROVAL = "awaiting_approval"
    EXECUTING = "executing"
    TESTING = "testing"
    REPAIRING = "repairing"
    REVIEWING = "reviewing"
    VERIFYING = "verifying"
    COMPLETED = "completed"
    FAILED = "failed"
    BLOCKED = "blocked"
    CANCELLED = "cancelled"
    PAUSED = "paused"


TASK_TRANSITIONS: dict[TaskState, frozenset[TaskState]] = {
    TaskState.CREATED: frozenset({TaskState.QUEUED, TaskState.INSPECTING, TaskState.PLANNING, TaskState.BLOCKED, TaskState.CANCELLED, TaskState.FAILED}),
    TaskState.QUEUED: frozenset({TaskState.INSPECTING, TaskState.PAUSED, TaskState.BLOCKED, TaskState.CANCELLED, TaskState.FAILED}),
    TaskState.INSPECTING: frozenset({TaskState.PLANNING, TaskState.BLOCKED, TaskState.CANCELLED, TaskState.FAILED}),
    TaskState.PLANNING: frozenset({TaskState.AWAITING_APPROVAL, TaskState.EXECUTING, TaskState.VERIFYING, TaskState.BLOCKED, TaskState.CANCELLED, TaskState.FAILED}),
    TaskState.AWAITING_APPROVAL: frozenset({TaskState.EXECUTING, TaskState.PAUSED, TaskState.BLOCKED, TaskState.CANCELLED}),
    TaskState.EXECUTING: frozenset({TaskState.TESTING, TaskState.REPAIRING, TaskState.REVIEWING, TaskState.VERIFYING, TaskState.PAUSED, TaskState.BLOCKED, TaskState.CANCELLED, TaskState.FAILED}),
    TaskState.TESTING: frozenset({TaskState.REPAIRING, TaskState.VERIFYING, TaskState.PAUSED, TaskState.BLOCKED, TaskState.CANCELLED, TaskState.FAILED}),
    TaskState.REPAIRING: frozenset({TaskState.TESTING, TaskState.VERIFYING, TaskState.PAUSED, TaskState.BLOCKED, TaskState.CANCELLED, TaskState.FAILED}),
    TaskState.REVIEWING: frozenset({TaskState.REPAIRING, TaskState.VERIFYING, TaskState.PAUSED, TaskState.BLOCKED, TaskState.CANCELLED, TaskState.FAILED}),
    TaskState.VERIFYING: frozenset({TaskState.COMPLETED, TaskState.REPAIRING, TaskState.PAUSED, TaskState.BLOCKED, TaskState.CANCELLED, TaskState.FAILED}),
    TaskState.PAUSED: frozenset({TaskState.QUEUED, TaskState.INSPECTING, TaskState.PLANNING, TaskState.EXECUTING, TaskState.CANCELLED, TaskState.BLOCKED, TaskState.FAILED}),
    TaskState.BLOCKED: frozenset({TaskState.PAUSED, TaskState.QUEUED, TaskState.CANCELLED, TaskState.FAILED}),
    TaskState.FAILED: frozenset(),
    TaskState.CANCELLED: frozenset(),
    TaskState.COMPLETED: frozenset(),
}


LEGACY_TASK_STATUS_MAP: dict[str, TaskState] = {
    "active": TaskState.CREATED,
    "ready": TaskState.QUEUED,
    "submitted": TaskState.QUEUED,
    "running": TaskState.EXECUTING,
    "in_progress": TaskState.EXECUTING,
    "paused": TaskState.PAUSED,
    "verifying": TaskState.VERIFYING,
    "completed": TaskState.COMPLETED,
    "failed": TaskState.FAILED,
    "blocked": TaskState.BLOCKED,
    "cancelled": TaskState.CANCELLED,
}


def transition_task(workflow: object, task: "CodingTask", target: TaskState,
                   role: str, detail: str = "") -> TaskState:
    task.transition_to(target, role=role, detail=detail)
    update_task = getattr(workflow, "update_task", None)
    if callable(update_task):
        update_task(task.task_id, task)
    return task.state


class WorkflowError(RuntimeError):
    pass


@dataclass
class Evidence:
    kind: str
    summary: str
    detail: str = ""
    at: float = field(default_factory=time.time)

    def __post_init__(self) -> None:
        if self.kind not in EVIDENCE_KINDS:
            raise WorkflowError(f"unknown evidence kind {self.kind!r}; expected one of {sorted(EVIDENCE_KINDS)}")

    def to_dict(self) -> dict:
        return {"kind": self.kind, "summary": self.summary,
                "detail": self.detail, "at": self.at}


@dataclass
class Step:
    step_id: str
    title: str
    role: str
    status: str = "pending"  # pending|in_progress|completed|blocked|verified
    evidence: list[Evidence] = field(default_factory=list)
    verified_by: str | None = None
    repair_stage: str | None = None
    attempts: int = 0

    def __post_init__(self) -> None:
        if self.role not in ROLES:
            raise WorkflowError(f"unknown role {self.role!r}; expected one of {sorted(ROLES)}")


def generate_task_branch_name(task_id: str, goal: str, repair_mode: bool = False) -> str:
    lowered = goal.lower()
    if repair_mode or any(word in lowered for word in ("fix", "bug", "crash", "repair", "resolve")):
        prefix = "fix"
    elif any(word in lowered for word in ("test", "regression", "qa")):
        prefix = "test"
    elif any(word in lowered for word in ("doc", "readme", "comment")):
        prefix = "docs"
    elif any(word in lowered for word in ("chore", "update", "upgrade", "dependency")):
        prefix = "chore"
    else:
        prefix = "feature"
    words = re.findall(r"[a-z0-9]+", lowered)
    prefix_words = {"fix", "bug", "crash", "repair", "resolve", "test", "regression",
                    "qa", "doc", "docs", "readme", "comment", "chore", "update",
                    "upgrade", "dependency", "dependencies"}
    meaningful = [word for word in words if word not in prefix_words]
    slug = "-".join(meaningful[:8]) or "coding-task"
    hash_value = hashlib.sha256(task_id.encode("utf-8")).hexdigest()[:6]
    prefix_text = f"{prefix}/"
    suffix = f"-{hash_value}"
    max_slug_chars = 50 - len(prefix_text) - len(suffix)
    slug = slug[:max_slug_chars].rstrip("-") or "coding-task"
    return f"{prefix_text}{slug}{suffix}".replace(" ", "-")


@dataclass
class CodingTask:
    task_id: str
    goal: str
    repair_mode: bool = False
    steps: list[Step] = field(default_factory=list)
    audit: list[dict] = field(default_factory=list)
    created_at: float = field(default_factory=time.time)
    status: str = "active"  # active|cancelled
    max_attempts: int = 3
    title: str = ""
    branch_name: str = ""
    progress: int = 0
    max_duration_seconds: int = 300
    keep_alive: bool = False
    agent_session_id: str = ""
    started_at: float | None = None
    deadline_at: float | None = None
    paused_at: float | None = None
    permissions: TaskPermissions = field(default_factory=TaskPermissions)
    state: TaskState = TaskState.CREATED
    idempotency_key: str = ""
    verification_records: list[VerificationRecord] = field(default_factory=list)
    _persisted_verification_digest: str | None = field(default=None, init=False, repr=False)

    def __post_init__(self) -> None:
        if self.state != TaskState.CREATED:
            return
        try:
            self.state = TaskState(str(self.status))
        except ValueError:
            self.state = LEGACY_TASK_STATUS_MAP.get(str(self.status), TaskState.CREATED)

    def transition_to(self, state: TaskState | str, role: str = "operator", detail: str = "") -> TaskState:
        try:
            target = state if isinstance(state, TaskState) else TaskState(str(state))
        except ValueError as exc:
            raise WorkflowError(f"unknown task state {state!r}") from exc
        if role not in ROLES:
            raise WorkflowError(f"unknown role {role!r}")
        if target != self.state and target not in TASK_TRANSITIONS.get(self.state, frozenset()):
            raise WorkflowError(f"invalid task transition {self.state.value} -> {target.value}")
        if target == TaskState.COMPLETED and role != "verifier":
            raise WorkflowError("only the verifier may complete a task")
        if target == TaskState.COMPLETED and not has_successful_task_verification(
            self.task_id, self.verification_records
        ):
            raise WorkflowError(
                "task completion requires persisted successful task-linked execution evidence"
            )
        if target == TaskState.COMPLETED and self._persisted_verification_digest != self._verification_digest():
            raise WorkflowError("task completion requires unchanged persisted verification evidence")
        if target == TaskState.COMPLETED:
            self._audit(
                "completion_approved",
                "",
                role,
                f"verification-sha256:{self._verification_digest()}",
            )
        if target == self.state:
            self.status = target.value
            self._audit("state_transition", "", role, detail or f"{target.value}")
            return target
        self.state = target
        self.status = target.value
        self._audit("state_transition", "", role, detail or f"{target.value}")
        return target

    def recover_interrupted(self) -> TaskState:
        if self.state in {TaskState.EXECUTING, TaskState.TESTING, TaskState.REPAIRING,
                          TaskState.REVIEWING, TaskState.VERIFYING}:
            self.paused_at = time.time()
            return self.transition_to(TaskState.PAUSED, role="operator",
                                      detail="interruption persisted; explicit resume is required")
        return self.state

    def sync_legacy_state(self) -> TaskState:
        """Keep the legacy status field synchronized with canonical state."""
        if self.state == TaskState.COMPLETED and not self.has_valid_completion:
            raise WorkflowError("completed task is missing verifier approval or valid execution evidence")
        self.status = self.state.value
        return self.state

    @property
    def has_valid_completion(self) -> bool:
        approval = next(
            (item for item in reversed(self.audit)
             if item.get("event") == "completion_approved" and item.get("role") == "verifier"),
            None,
        )
        return (
            self.state == TaskState.COMPLETED
            and has_successful_task_verification(self.task_id, self.verification_records)
            and approval is not None
            and approval.get("detail") in {
                f"verification-sha256:{self._verification_digest()}",
                "successful task-linked verification evidence present",
            }
        )

    def _verification_digest(self) -> str:
        records = [
            VerificationRecord.from_dict(record.to_dict()).to_dict()
            for record in self.verification_records
        ]
        encoded = json.dumps(records, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        return hashlib.sha256(encoded.encode("utf-8")).hexdigest()

    def _mark_verification_persisted(self) -> None:
        self._persisted_verification_digest = self._verification_digest()

    def record_verification(self, record: VerificationRecord) -> None:
        if self.state != TaskState.VERIFYING:
            raise WorkflowError("verification evidence can only be recorded while task is verifying")
        if record.task_id != self.task_id:
            raise WorkflowError("verification record task_id does not match task")
        self.verification_records.append(record)
        self._audit(
            "verification_recorded",
            "",
            record.executor_identity or "verifier",
            f"{record.level.value}: {record.name}; passed={record.passed}",
        )

    # -- plan construction ----------------------------------------------
    def add_step(self, step_id: str, title: str, role: str,
                 repair_stage: str | None = None) -> Step:
        if any(s.step_id == step_id for s in self.steps):
            raise WorkflowError(f"duplicate step_id {step_id}")
        if repair_stage is not None and repair_stage not in REPAIR_CYCLE:
            raise WorkflowError(f"unknown repair stage {repair_stage!r}")
        step = Step(step_id=step_id, title=title, role=role, repair_stage=repair_stage)
        self.steps.append(step)
        self._audit("step_added", step_id, role, title)
        return step

    def plan_repair(self, title: str, *, author_role: str = "debugger") -> list[Step]:
        """Create the canonical 8-stage repair plan for a defect."""
        stage_roles = {
            "reproduce": author_role, "root_cause": author_role,
            "regression_test": "test_engineer", "fix": "developer",
            "targeted_tests": "test_engineer", "regression_tests": "test_engineer",
            "static_security": "security_reviewer", "diff_review": "verifier",
        }
        return [self.add_step(f"repair-{stage}", f"{stage.replace('_', ' ').title()}: {title}",
                              stage_roles[stage], repair_stage=stage)
                for stage in REPAIR_CYCLE]

    def _step(self, step_id: str) -> Step:
        for s in self.steps:
            if s.step_id == step_id:
                return s
        raise WorkflowError(f"unknown step {step_id}")

    def _check_active(self) -> None:
        if self.status == "cancelled":
            raise WorkflowError(f"task {self.task_id} is cancelled; resume() it before mutating")

    def cancel(self, role: str, reason: str) -> None:
        """Cancel the task. Completed/verified steps keep their evidence."""
        if role not in ROLES:
            raise WorkflowError(f"unknown role {role!r}")
        if self.state not in {TaskState.COMPLETED, TaskState.CANCELLED}:
            self.state = TaskState.CANCELLED
        self.status = "cancelled"
        self._audit("cancelled", "", role, reason)

    def set_progress(self, progress: int, detail: str = "") -> int:
        if progress < 0 or progress > 100:
            raise WorkflowError("progress must be between 0 and 100")
        self.progress = progress
        self._audit("progress", "", "operator", detail or f"progress {progress}%")
        return progress

    def resume(self) -> int:
        """Resume after interruption/cancel: in-progress steps return to
        pending so they are re-driven exactly once; completed/verified
        steps are never re-executed. Returns the number of steps reset."""
        if self.state in {TaskState.PAUSED, TaskState.BLOCKED}:
            self.transition_to(TaskState.QUEUED, role="operator", detail="task resumed")
        else:
            self.status = "active"
            self.state = TaskState.QUEUED
        reset = 0
        for s in self.steps:
            if s.status == "in_progress":
                s.status = "pending"
                reset += 1
        self._audit("resumed", "", "operator", f"reset {reset} in-progress step(s)")
        return reset

    def retry(self, step_id: str, role: str) -> Step:
        """Requeue a blocked/failed step within the bounded attempt budget."""
        self._check_active()
        step = self._step(step_id)
        if step.status not in {"blocked", "pending"}:
            raise WorkflowError(f"step {step_id} status={step.status} cannot be retried")
        if step.attempts >= self.max_attempts:
            raise WorkflowError(
                f"step {step_id} exhausted its attempt budget ({self.max_attempts}); "
                "escalate to the operator instead of looping")
        step.attempts += 1
        step.status = "pending"
        self._audit("retry", step_id, role, f"attempt {step.attempts}")
        return step

    def next_pending(self) -> Step | None:
        for s in self.steps:
            if s.status == "pending":
                return s
        return None

    # -- persistence (survive backgrounding/process death) -----------------
    def to_dict(self) -> dict:
        self.sync_legacy_state()
        return {
            "task_id": self.task_id, "goal": self.goal,
            "repair_mode": self.repair_mode, "status": self.status,
            "state": self.state.value,
            "max_attempts": self.max_attempts, "created_at": self.created_at,
            "title": self.title, "branch_name": self.branch_name,
            "progress": self.progress, "max_duration_seconds": self.max_duration_seconds,
            "keep_alive": self.keep_alive, "agent_session_id": self.agent_session_id,
            "started_at": self.started_at, "deadline_at": self.deadline_at,
            "paused_at": self.paused_at,
            "idempotency_key": self.idempotency_key,
            "permissions": {
                "allow_file_reads": self.permissions.allow_file_reads,
                "allow_file_writes": self.permissions.allow_file_writes,
                "allow_commands": self.permissions.allow_commands,
                "allow_network": self.permissions.allow_network,
                "allow_git_write": self.permissions.allow_git_write,
                "allow_package_install": self.permissions.allow_package_install,
                "allow_deployment": self.permissions.allow_deployment,
                "allow_paid_models": self.permissions.allow_paid_models,
                "require_destructive_approval": self.permissions.require_destructive_approval,
            },
            "audit": self.audit,
            "verification_records": [record.to_dict() for record in self.verification_records],
            "steps": [{"step_id": s.step_id, "title": s.title, "role": s.role,
                       "status": s.status, "verified_by": s.verified_by,
                       "repair_stage": s.repair_stage, "attempts": s.attempts,
                       "evidence": [e.to_dict() for e in s.evidence]}
                      for s in self.steps],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "CodingTask":
        if not isinstance(data, dict) or "task_id" not in data or "goal" not in data:
            raise WorkflowError("task payload missing task_id/goal")
        permissions_data = data.get("permissions") or {}
        permissions = TaskPermissions(
            allow_file_reads=bool(permissions_data.get("allow_file_reads", True)),
            allow_file_writes=bool(permissions_data.get("allow_file_writes", False)),
            allow_commands=bool(permissions_data.get("allow_commands", False)),
            allow_network=bool(permissions_data.get("allow_network", False)),
            allow_git_write=bool(permissions_data.get("allow_git_write", False)),
            allow_package_install=bool(permissions_data.get("allow_package_install", False)),
            allow_deployment=bool(permissions_data.get("allow_deployment", False)),
            allow_paid_models=bool(permissions_data.get("allow_paid_models", False)),
            require_destructive_approval=bool(permissions_data.get("require_destructive_approval", True)),
        )
        try:
            persisted_state = TaskState(str(data.get("state") or ""))
        except ValueError:
            persisted_state = LEGACY_TASK_STATUS_MAP.get(str(data.get("status") or "active"), TaskState.CREATED)
        try:
            verification_records = [
                VerificationRecord.from_dict(item)
                for item in data.get("verification_records", [])
            ]
        except VerificationError as exc:
            raise WorkflowError(f"invalid persisted verification record: {exc}") from exc
        task = cls(task_id=str(data["task_id"]), goal=str(data["goal"]),
                   repair_mode=bool(data.get("repair_mode", False)),
                   status=persisted_state.value,
                   state=persisted_state,
                   max_attempts=int(data.get("max_attempts") or 3),
                   created_at=float(data.get("created_at") or time.time()),
                   audit=list(data.get("audit") or []),
                   title=str(data.get("title") or ""),
                   branch_name=str(data.get("branch_name") or ""),
                   progress=max(0, min(100, int(data.get("progress") or 0))),
                   max_duration_seconds=max(30, int(data.get("max_duration_seconds") or 300)),
                   keep_alive=bool(data.get("keep_alive", False)),
                   idempotency_key=str(data.get("idempotency_key") or ""),
                   agent_session_id=str(data.get("agent_session_id") or ""),
                   started_at=float(data["started_at"]) if data.get("started_at") is not None else None,
                   deadline_at=float(data["deadline_at"]) if data.get("deadline_at") is not None else None,
                   paused_at=float(data["paused_at"]) if data.get("paused_at") is not None else None,
                   permissions=permissions,
                   verification_records=verification_records)
        for sd in data.get("steps") or []:
            step = Step(step_id=str(sd["step_id"]), title=str(sd.get("title") or ""),
                        role=str(sd.get("role") or "developer"),
                        status=str(sd.get("status") or "pending"),
                        verified_by=sd.get("verified_by"),
                        repair_stage=sd.get("repair_stage"),
                        attempts=int(sd.get("attempts") or 0),
                        evidence=[Evidence(kind=str(e["kind"]), summary=str(e.get("summary") or ""),
                                           detail=str(e.get("detail") or ""),
                                           at=float(e.get("at") or 0.0))
                                  for e in (sd.get("evidence") or [])])
            task.steps.append(step)
        if task.state == TaskState.COMPLETED and not task.has_valid_completion:
            task.state = TaskState.BLOCKED
            task.status = TaskState.BLOCKED.value
            task._audit(
                "completion_rejected",
                "",
                "operator",
                "persisted completed state lacks successful task-linked execution evidence",
            )
        return task

    def fork(self, new_task_id: str, goal: str | None = None) -> "CodingTask":
        """Branch a checkpoint into an independent task while preserving evidence."""
        if not new_task_id.strip():
            raise WorkflowError("fork task_id must not be empty")
        forked = CodingTask.from_dict(self.to_dict())
        forked.task_id = new_task_id
        forked.goal = (goal or self.goal).strip() or self.goal
        forked.state = TaskState.CREATED
        forked.status = TaskState.CREATED.value
        forked.verification_records = []
        forked.branch_name = generate_task_branch_name(new_task_id, forked.goal, forked.repair_mode)
        forked.agent_session_id = new_task_id
        forked.progress = 0
        reset = 0
        for step in forked.steps:
            if step.status == "in_progress":
                step.status = "pending"
                reset += 1
        forked._audit("forked", "", "operator",
                      f"forked from {self.task_id}; reset {reset} in-progress step(s)")
        return forked

    def save(self, path: Path) -> None:
        """Atomic checkpoint: write-then-replace so an interrupted save
        never leaves a torn task file behind."""
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(self.to_dict()), encoding="utf-8")
        tmp.replace(path)
        self._mark_verification_persisted()

    @classmethod
    def load(cls, path: Path) -> "CodingTask":
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except OSError as exc:
            raise WorkflowError(f"cannot read task checkpoint {path}: {exc}") from exc
        except json.JSONDecodeError as exc:
            raise WorkflowError(f"corrupt task checkpoint {path}: {exc}") from exc
        task = cls.from_dict(data)
        task._mark_verification_persisted()
        previous_state = task.state
        task.recover_interrupted()
        was_completed = (
            isinstance(data, dict)
            and (
                data.get("state") == TaskState.COMPLETED.value
                or data.get("status") == TaskState.COMPLETED.value
            )
        )
        if task.state != previous_state or (was_completed and task.state != TaskState.COMPLETED):
            task.save(path)
        return task

    def _audit(self, event: str, step_id: str, role: str, detail: str) -> None:
        self.audit.append({"event": event, "step_id": step_id, "role": role,
                           "detail": detail, "at": time.time()})

    def _check_repair_order(self, step: Step) -> None:
        if not self.repair_mode or step.repair_stage is None:
            return
        idx = REPAIR_CYCLE.index(step.repair_stage)
        prior = [s for s in self.steps if s.repair_stage and REPAIR_CYCLE.index(s.repair_stage) < idx]
        incomplete = [s.step_id for s in prior if s.status not in {"completed", "verified"}]
        if incomplete:
            raise WorkflowError(
                f"repair stage {step.repair_stage!r} cannot start before {incomplete} complete")

    # -- execution / verification ----------------------------------------
    def attach_evidence(self, step_id: str, evidence: Evidence, role: str) -> None:
        step = self._step(step_id)
        if role not in ROLES:
            raise WorkflowError(f"unknown role {role!r}")
        step.evidence.append(evidence)
        self._audit("evidence", step_id, role, f"{evidence.kind}: {evidence.summary}")

    def complete(self, step_id: str, role: str, *, require_evidence: bool = True) -> Step:
        self._check_active()
        step = self._step(step_id)
        if role != step.role:
            raise WorkflowError(f"step {step_id} is owned by {step.role}, not {role}")
        self._check_repair_order(step)
        if require_evidence and not step.evidence:
            raise WorkflowError(f"step {step_id} cannot complete without evidence")
        step.status = "completed"
        self._audit("completed", step_id, role, step.title)
        return step

    def verify(self, step_id: str, verifier_role: str, evidence_summary: str) -> Step:
        """Independent verification: different role + executed-evidence citation."""
        self._check_active()
        step = self._step(step_id)
        if step.status != "completed":
            raise WorkflowError(f"step {step_id} must be completed before verification")
        if verifier_role == step.role:
            raise WorkflowError("author cannot verify own work (separation of duties)")
        if verifier_role not in ROLES:
            raise WorkflowError(f"unknown role {verifier_role!r}")
        if not step.evidence:
            raise WorkflowError(f"step {step_id} has no evidence to verify")
        kinds = {e.kind for e in step.evidence}
        if not (kinds & {"test_execution", "static_analysis", "build", "reproduction", "benchmark"}):
            raise WorkflowError(
                f"verification needs executed evidence, got only {sorted(kinds)}")
        step.status = "verified"
        step.verified_by = verifier_role
        self._audit("verified", step_id, verifier_role, evidence_summary)
        return step

    def block(self, step_id: str, role: str, reason: str) -> Step:
        step = self._step(step_id)
        step.status = "blocked"
        self._audit("blocked", step_id, role, reason)
        return step

    # -- gates -------------------------------------------------------------
    def commit_gate(self) -> dict:
        """All steps verified (or completed w/ evidence) + diff evidence present."""
        blockers: list[str] = []
        for s in self.steps:
            if s.status not in {"completed", "verified"}:
                blockers.append(f"{s.step_id}: status={s.status}")
            elif not s.evidence:
                blockers.append(f"{s.step_id}: no evidence")
        if self.repair_mode:
            stages = {s.repair_stage for s in self.steps if s.repair_stage}
            missing = [st for st in REPAIR_CYCLE if st not in stages]
            if missing:
                blockers.append(f"repair plan incomplete, missing stages: {missing}")
        return {"allowed": not blockers, "blockers": blockers,
                "verified": sum(1 for s in self.steps if s.status == "verified"),
                "steps": len(self.steps)}

    def summary(self) -> dict:
        self.sync_legacy_state()
        return {"task_id": self.task_id, "goal": self.goal, "repair_mode": self.repair_mode,
                "status": self.status, "title": self.title, "branch_name": self.branch_name,
                "progress": self.progress, "max_duration_seconds": self.max_duration_seconds,
                "keep_alive": self.keep_alive, "agent_session_id": self.agent_session_id,
                "steps": [{"step_id": s.step_id, "title": s.title, "role": s.role,
                           "status": s.status, "attempts": s.attempts,
                           "repair_stage": s.repair_stage,
                           "verified_by": s.verified_by,
                           "evidence": [e.kind for e in s.evidence]} for s in self.steps],
                "commit_gate": self.commit_gate()}
