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

import base64
import hashlib
import json
import re
import sys
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Protocol

from mordecai.engineering.agent_loop import (
    CodingAgentLoop,
    available_coding_tool_ids,
    coding_system_prompt,
)
from mordecai.engineering.repo_intel import RepoIndex, build_index
from mordecai.engineering.routing import ProviderProfile, ProviderExecutionError, rule_based_profile
from mordecai.engineering.sandbox import ExecutionPolicy, SandboxRunner, SandboxDenied
from mordecai.engineering.task_manager import TaskRegistry
from mordecai.engineering.permissions import GlobalPermissions, TaskPermissions, effective_permissions
from mordecai.engineering.stop_switch import EngineeringStopSwitch
from mordecai.engineering.specialist_agents import build_specialist_identity
from mordecai.engineering.verification import (
    Level,
    VerificationRecord,
    VerificationResult,
    discover_project_verification,
    has_successful_task_verification,
)
from mordecai.engineering.snapshot_store import SnapshotStore, SnapshotError
from mordecai.engineering.workflow import (
    TaskState,
    transition_task,
    CodingTask, Evidence, Step, WorkflowError, generate_task_branch_name,
)
from mordecai.engineering.tool_registry import specialist_tools

TaskId = str


class TaskWorkflow(Protocol):
    def store_task(self, task: CodingTask) -> None: ...
    def get_task(self, task_id: TaskId) -> CodingTask | None: ...
    def update_task(self, task_id: TaskId, task: CodingTask) -> None: ...
    def mark_completed(self, task_id: TaskId) -> None: ...
    def mark_failed(self, task_id: TaskId) -> None: ...
    def mark_cancelled(self, task_id: TaskId) -> None: ...
    def record_error(self, task_id: TaskId, error: str) -> None: ...
    def record_event(self, task_id: TaskId, **kwargs: Any) -> Any: ...
    def get_task_events(self, task_id: TaskId) -> List[dict]: ...


@dataclass
class EngineeringService:
    repo_index: RepoIndex
    sandbox: SandboxRunner
    policy: ExecutionPolicy
    workflow: TaskWorkflow
    workspace: Path
    profile: ProviderProfile = field(default_factory=rule_based_profile)
    specialist_profiles: Dict[str, ProviderProfile] = field(default_factory=dict)
    api_key: str = ""
    allow_file_writes: bool = False
    allow_commands: bool = False
    allow_paid_models: bool = False
    stop_switch: EngineeringStopSwitch | None = None

    def __post_init__(self) -> None:
        self.workspace = Path(self.workspace).resolve()
        self._idempotency: Dict[str, str] = {}

    def create_task(self, goal: str, *, repair_mode: bool = False, idempotency_key: str | None = None,
                    title: str | None = None, branch_name: str | None = None,
                    max_duration_seconds: int = 300, keep_alive: bool = False,
                    agent_session_id: str | None = None,
                    permissions: TaskPermissions | None = None) -> TaskId:
        goal = goal.strip()
        if not goal:
            raise WorkflowError("engineering goal must not be empty")
        if idempotency_key and idempotency_key in self._idempotency:
            return self._idempotency[idempotency_key]
        if idempotency_key:
            for existing_id in self.workflow.list_tasks() if hasattr(self.workflow, "list_tasks") else []:
                existing = self.workflow.get_task(existing_id)
                if existing and existing.idempotency_key == idempotency_key:
                    self._idempotency[idempotency_key] = existing.task_id
                    return existing.task_id
        if max_duration_seconds < 30 or max_duration_seconds > 18_000:
            raise WorkflowError("max_duration_seconds must be between 30 and 18000")
        task_id = uuid.uuid4().hex
        task_title = (title or goal).strip().replace("\n", " ")[:80]
        branch = (branch_name or generate_task_branch_name(task_id, goal, repair_mode)).strip()
        if not re.fullmatch(r"[a-z0-9][a-z0-9-/]*-[A-Za-z0-9]{6}", branch):
            raise WorkflowError("branch_name must use lowercase-safe task branch format")
        requested_permissions = permissions or TaskPermissions()
        global_permissions = GlobalPermissions(
            allow_file_writes=self.allow_file_writes,
            allow_commands=self.allow_commands,
            allow_paid_models=self.allow_paid_models,
        )
        effective = effective_permissions(global_permissions, requested_permissions)
        task = CodingTask(task_id=task_id, goal=goal, repair_mode=repair_mode, steps=[],
                          title=task_title, branch_name=branch,
                          permissions=effective,
                          idempotency_key=idempotency_key or "",
                          max_duration_seconds=max_duration_seconds, keep_alive=keep_alive,
                          agent_session_id=agent_session_id or task_id)
        if repair_mode:
            task.plan_repair(goal)
        else:
            task.add_step("inspect", "Inspect the repository and identify relevant files", "repository_analyst")
            task.add_step("implement", "Perform the bounded implementation changes", "developer")
            task.add_step("verify", "Run independent verification and inspect the result", "verifier")
        self.workflow.store_task(task)
        if idempotency_key:
            self._idempotency[idempotency_key] = task_id
        return task_id

    async def run_task(self, task_id: TaskId, *, allow_paid: bool = False) -> Dict[str, Any]:
        if self.stop_switch and self.stop_switch.is_stopped():
            return {"status": "blocked", "task_id": task_id, "error": "engineering execution stopped by operator"}
        task = self.workflow.get_task(task_id)
        if task is None:
            raise WorkflowError(f"Task {task_id} not found")
        task.sync_legacy_state()
        if task.status == "completed":
            return {"status": "completed", "task_id": task_id, "result": task.summary()}
        if task.status == "cancelled":
            return {"status": "cancelled", "task_id": task_id}
        if task.status == "failed":
            return {"status": "failed", "task_id": task_id}
        if task.status == "blocked":
            return {"status": "blocked", "task_id": task_id}
        if task.state == TaskState.PAUSED:
            task.resume()
            self.workflow.update_task(task_id, task)
        if task.status not in {"active", "ready", "running", "paused"}:
            if task.status == "failed":
                return {"status": "failed", "task_id": task_id}

        if task.state == TaskState.CREATED:
            transition_task(self.workflow, task, TaskState.QUEUED, "operator", "task queued")
            transition_task(self.workflow, task, TaskState.INSPECTING, "operator", "repository inspection started")
            transition_task(self.workflow, task, TaskState.PLANNING, "operator", "implementation planning started")
        elif task.state == TaskState.QUEUED:
            transition_task(self.workflow, task, TaskState.INSPECTING, "operator", "repository inspection started")
            transition_task(self.workflow, task, TaskState.PLANNING, "operator", "implementation planning started")
        elif task.state == TaskState.INSPECTING:
            transition_task(self.workflow, task, TaskState.PLANNING, "operator", "implementation planning started")
        transition_task(self.workflow, task, TaskState.EXECUTING, "operator", "task execution started")
        task.set_progress(5, "task started")
        now = time.time()
        if task.started_at is None:
            task.started_at = now
        if task.deadline_at is None:
            task.deadline_at = task.started_at + task.max_duration_seconds
        self.workflow.update_task(task_id, task)
        while True:
            if time.time() > float(task.deadline_at or 0):
                transition_task(self.workflow, task, TaskState.BLOCKED, "operator", "task duration limit reached")
                task.set_progress(task.progress, "task duration limit reached")
                self.workflow.record_error(task_id, f"task exceeded max_duration_seconds={task.max_duration_seconds}")
                return {"status": "blocked", "task_id": task_id,
                        "error": f"task exceeded max_duration_seconds={task.max_duration_seconds}",
                        "result": task.summary()}
            step = task.next_pending()
            if step is None:
                gate = task.commit_gate()
                if gate["allowed"]:
                    verification = self.verify_task(task_id)
                    if verification:
                        transition_task(self.workflow, task, TaskState.COMPLETED, "verifier", "independent verification passed")
                        task.set_progress(100, "verification passed")
                        self.workflow.mark_completed(task_id)
                        self.workflow.record_event(task_id, result="verification passed", finished=True)
                        return {"status": "completed", "task_id": task_id, "result": task.summary()}
                    transition_task(self.workflow, task, TaskState.FAILED, "verifier", "independent verification failed")
                    task.set_progress(task.progress, "independent verification failed")
                    self.workflow.mark_failed(task_id)
                    return {"status": "failed", "task_id": task_id, "error": "independent verification failed"}
                transition_task(self.workflow, task, TaskState.BLOCKED, "operator", "; ".join(gate["blockers"]))
                self.workflow.record_error(task_id, "; ".join(gate["blockers"]))
                return {"status": "blocked", "task_id": task_id, "error": "; ".join(gate["blockers"])}

            if step.attempts >= task.max_attempts:
                task.block(step.step_id, "operator", "attempt budget exhausted")
                transition_task(self.workflow, task, TaskState.BLOCKED, "operator", f"step {step.step_id} exceeded attempt budget")
                self.workflow.record_error(task_id, f"step {step.step_id} exceeded attempt budget")
                return {"status": "blocked", "task_id": task_id, "error": f"step {step.step_id} exceeded attempt budget"}

            step.attempts += 1
            step.status = "in_progress"
            step_index = task.steps.index(step)
            task.set_progress(min(90, 10 + int(70 * (step_index + 1) / max(1, len(task.steps)))),
                              f"started {step.step_id}")
            effective_permissions_for_task = task.permissions
            role_tools = available_coding_tool_ids(
                specialist_tools(step.role),
                effective_permissions_for_task,
            )
            self.workflow.update_task(task_id, task)
            selected_profile = self.specialist_profiles.get(step.role, self.profile)
            specialist_identity = build_specialist_identity(
                step.role,
                provider=selected_profile.name,
                model=selected_profile.model or selected_profile.name,
                tool_permissions=role_tools,
            )
            loop = CodingAgentLoop(
                self.workspace,
                allow_file_writes=effective_permissions_for_task.allow_file_writes,
                sandbox_policy=self.policy,
                index=self.repo_index,
                audit_path=Path(self.policy.workspace) / ".mordecai" / "engineering-audit.jsonl",
                snapshots_dir=Path(self.policy.workspace) / ".mordecai" / "engineering-snapshots" / task_id,
                allowed_tools=role_tools,
                permissions=effective_permissions_for_task,
                stop_check=self.stop_switch.is_stopped if self.stop_switch else None,
            )
            try:
                result = loop.run(
                    selected_profile,
                    [
                        {"role": "system", "content": coding_system_prompt(self.workspace)},
                        {"role": "user", "content": f"Task: {task.goal}\nStep: {step.title}"},
                    ],
                    api_key=self.api_key,
                    allow_paid=allow_paid and effective_permissions_for_task.allow_paid_models,
                    max_steps=8,
                )
            except ProviderExecutionError as exc:
                task.block(step.step_id, step.role, f"provider error: {exc.classification}: {exc.detail}")
                transition_task(self.workflow, task, TaskState.BLOCKED, step.role, f"provider error: {exc.classification}: {exc.detail}")
                self.workflow.record_error(task_id, f"provider {exc.classification}: {exc.detail}")
                return {"status": "blocked", "task_id": task_id, "error": f"provider {exc.classification}: {exc.detail}", "result": task.summary()}
            except Exception as exc:
                task.block(step.step_id, step.role, f"execution error: {type(exc).__name__}: {exc}")
                transition_task(self.workflow, task, TaskState.BLOCKED, step.role, f"execution error: {type(exc).__name__}: {exc}")
                self.workflow.record_error(task_id, f"{type(exc).__name__}: {exc}")
                return {"status": "blocked", "task_id": task_id, "error": str(exc), "result": task.summary()}

            evidence_kind = "manual_observation"
            if step.repair_stage in {"reproduce", "root_cause"}:
                evidence_kind = "reproduction"
            elif step.repair_stage in {"targeted_tests", "regression_tests", "regression_test"}:
                evidence_kind = "test_execution"
            elif step.repair_stage == "static_security":
                evidence_kind = "static_analysis"
            elif step.repair_stage == "diff_review":
                evidence_kind = "diff"

            task.attach_evidence(step.step_id, Evidence(
                kind=evidence_kind,
                summary=f"coding agent completed {step.step_id} as {specialist_identity.identity_id}",
                detail=result.content,
            ), step.role)
            for tool_event in result.tool_log:
                self.workflow.record_event(
                    task_id,
                    step_id=step.step_id,
                    specialist_identity=specialist_identity.identity_id,
                    tool=str(tool_event.get("tool")),
                    result="tool succeeded" if tool_event.get("ok") else "tool failed",
                    finished=bool(tool_event.get("ok") and step.repair_stage == "diff_review"),
                )
            task.complete(step.step_id, step.role, require_evidence=True)
            self.workflow.update_task(task_id, task)

            if not result.finished:
                transition_task(self.workflow, task, TaskState.BLOCKED, "operator", "coding agent reached bounded step limit")
                self.workflow.record_error(task_id, "coding agent reached bounded step limit without a final answer")
                return {"status": "blocked", "task_id": task_id, "error": "coding agent reached bounded step limit without a final answer", "result": task.summary()}

    def pause_task(self, task_id: TaskId) -> Dict[str, Any]:
        task = self.workflow.get_task(task_id)
        if task is None:
            raise WorkflowError(f"Task {task_id} not found")
        for step in task.steps:
            if step.status == "in_progress":
                step.status = "pending"
        transition_task(self.workflow, task, TaskState.PAUSED, "operator", "task paused")
        task.paused_at = time.time()
        self.workflow.update_task(task_id, task)
        self.workflow.record_event(task_id, result="paused")
        return {"status": "paused", "task_id": task_id}

    async def resume_task(self, task_id: TaskId) -> Dict[str, Any]:
        task = self.workflow.get_task(task_id)
        if task is None:
            raise WorkflowError(f"Task {task_id} not found")
        if task.status not in {"paused", "failed", "blocked"}:
            raise WorkflowError(f"Task {task_id} cannot resume from {task.status}")
        task.resume()
        task.paused_at = None
        self.workflow.update_task(task_id, task)
        self.workflow.record_event(task_id, result="resumed")
        return await self.run_task(task_id)

    def fork_task(self, task_id: TaskId, *, goal: str | None = None) -> TaskId:
        task = self.workflow.get_task(task_id)
        if task is None:
            raise WorkflowError(f"Task {task_id} not found")
        fork_id = uuid.uuid4().hex
        forked = task.fork(fork_id, goal=goal)
        self.workflow.store_task(forked)
        self.workflow.record_event(fork_id, result="forked task created")
        return fork_id

    def _snapshot_dir(self, task_id: TaskId) -> Path:
        return (self.workspace / ".mordecai" / "engineering-snapshots" / task_id).resolve()

    def get_task_modifications(self, task_id: TaskId) -> List[dict]:
        task = self.workflow.get_task(task_id)
        if task is None:
            raise WorkflowError(f"Task {task_id} not found")
        store = SnapshotStore(self.workspace, self._snapshot_dir(task_id))
        modifications: list[dict] = []
        for item in store.inspect(task_id):
            original = item.get("original") or {}
            applied = item.get("applied") or {}
            modifications.append({
                "path": str(item["relative_path"]),
                "existed": bool(original.get("existed_before")),
                "original_sha256": str(original.get("original_sha256") or ""),
                "latest_written_sha256": str(applied.get("latest_written_sha256") or ""),
            })
        return modifications

    def rollback_file(self, task_id: TaskId, file: str) -> Dict[str, Any]:
        task = self.workflow.get_task(task_id)
        if task is None:
            raise WorkflowError(f"Task {task_id} not found")
        rel = file.replace("\\", "/").strip().lstrip("./")
        if not rel:
            raise WorkflowError("rollback file is required")
        store = SnapshotStore(self.workspace, self._snapshot_dir(task_id))
        try:
            store.rollback_file(task_id, rel)
        except SnapshotError as exc:
            raise WorkflowError(str(exc))
        self.workflow.record_event(task_id, step_id="rollback", tool="durable-snapshot", result=f"rolled back {rel}", finished=True)
        return {"task_id": task_id, "file": rel, "rolled_back": True}

    def rollback_task(self, task_id: TaskId) -> Dict[str, Any]:
        modifications = self.get_task_modifications(task_id)
        rolled_back: list[str] = []
        for modification in modifications:
            if "path" not in modification:
                continue
            result = self.rollback_file(task_id, modification["path"])
            if result.get("rolled_back"):
                rolled_back.append(modification["path"])
        return {"task_id": task_id, "rolled_back": rolled_back}

    def engineering_stop_status(self) -> Dict[str, Any]:
        if not self.stop_switch:
            return {"stopped": False}
        return self.stop_switch.status()

    def engineering_stop(self, reason: str = "operator stop") -> Dict[str, Any]:
        if not self.stop_switch:
            return {"stopped": True, "reason": "stop switch unavailable"}
        return self.stop_switch.activate(reason)

    def engineering_resume(self) -> Dict[str, Any]:
        if not self.stop_switch:
            return {"stopped": False}
        return self.stop_switch.clear()

    def cancel_task(self, task_id: TaskId) -> Dict[str, Any]:
        task = self.workflow.get_task(task_id)
        if task is None:
            raise WorkflowError(f"Task {task_id} not found")
        self.workflow.mark_cancelled(task_id)
        return {"status": "cancelled", "task_id": task_id}

    def get_task(self, task_id: TaskId) -> CodingTask:
        task = self.workflow.get_task(task_id)
        if task is None:
            raise WorkflowError(f"Task {task_id} not found")
        return task

    def list_tasks(self, status: str | None = None) -> List[dict]:
        if hasattr(self.workflow, "list_tasks"):
            task_ids = self.workflow.list_tasks(status=status)
            return [self.workflow.get_task(task_id).summary() for task_id in task_ids if self.workflow.get_task(task_id) is not None]
        return []

    def get_task_events(self, task_id: TaskId) -> List[dict]:
        if self.workflow.get_task(task_id) is None:
            raise WorkflowError(f"Task {task_id} not found")
        return self.workflow.get_task_events(task_id)

    def verify_task_structured(self, task_id: TaskId) -> VerificationResult:
        task = self.workflow.get_task(task_id)
        if task is None:
            raise WorkflowError(f"Task {task_id} not found")
        passed = self.verify_task(task_id) and has_successful_task_verification(
            task_id, task.verification_records
        )
        checks = [
            {"name": record.name, "passed": record.passed}
            for record in task.verification_records
        ]
        evidence = [record.to_dict() for record in task.verification_records]
        blockers = [] if passed else ["independent verification failed or project verification blocked"]
        return VerificationResult(
            task_id=task_id,
            status="passed" if passed else "blocked",
            passed=passed,
            checks=checks,
            evidence=evidence,
            blockers=blockers,
            verifier_identity="verifier",
        )

    def verify_task(self, task_id: TaskId) -> bool:
        task = self.workflow.get_task(task_id)
        if task is None:
            raise WorkflowError(f"Task {task_id} not found")
        if task.state == TaskState.CREATED:
            transition_task(self.workflow, task, TaskState.QUEUED, "verifier", "verification queued")
            transition_task(self.workflow, task, TaskState.INSPECTING, "verifier", "verification inspection")
        if task.state == TaskState.INSPECTING:
            transition_task(self.workflow, task, TaskState.PLANNING, "verifier", "verification planning")
        transition_task(self.workflow, task, TaskState.VERIFYING, "verifier", "verification started")
        task.verification_records.clear()
        self.workflow.update_task(task_id, task)
        verification_commands = discover_project_verification(self.workspace)
        if not verification_commands:
            transition_task(self.workflow, task, TaskState.BLOCKED, "verifier", "no supported project verification adapter")
            self.workflow.record_error(task_id, "verification blocked: no supported project verification adapter detected")
            return False

        all_passed = True
        for name, argv in verification_commands:
            started_at = time.time()
            level = (
                Level.SYNTAX if name.endswith("syntax")
                else Level.EXECUTION if "test" in name
                else Level.BUILD
            )
            try:
                result = self.sandbox.run(argv)
            except (SandboxDenied, OSError) as exc:
                task.record_verification(VerificationRecord(
                    level=level,
                    name=name,
                    passed=False,
                    detail=f"{type(exc).__name__}: {exc}",
                    task_id=task_id,
                    command=list(argv),
                    started_at=started_at,
                    ended_at=time.time(),
                    timeout_status=False,
                    redacted_errors=str(exc),
                    executor_identity="verifier",
                    environment={"platform": sys.platform, "python": sys.version.split()[0]},
                ))
                self.workflow.update_task(task_id, task)
                transition_task(self.workflow, task, TaskState.BLOCKED, "verifier", f"verification blocked for {name}: {exc}")
                self.workflow.record_error(task_id, f"verification blocked for {name}: {exc}")
                all_passed = False
                break

            passed = result.exit_code == 0 and not result.timed_out
            all_passed = all_passed and passed
            ended_at = time.time()
            detail = (
                f"{name} exit={result.exit_code} timed_out={result.timed_out} "
                f"stdout={result.stdout[:1000]!r} stderr={result.stderr[:400]!r}"
            )
            task.record_verification(VerificationRecord(
                level=level,
                name=name,
                passed=passed,
                detail=detail,
                task_id=task_id,
                command=list(argv),
                exit_code=result.exit_code,
                started_at=started_at,
                ended_at=ended_at,
                timeout_status=result.timed_out,
                captured_output=result.stdout,
                redacted_errors=result.stderr,
                executor_identity="verifier",
                environment={"platform": sys.platform, "python": sys.version.split()[0]},
            ))
            if task.steps:
                verifier_step = next((s for s in reversed(task.steps) if s.role == "verifier"), task.steps[-1])
                kind = "test_execution" if level == Level.EXECUTION else "build"
                task.attach_evidence(verifier_step.step_id, Evidence(
                    kind=kind,
                    summary=f"Project verification: {name}",
                    detail=detail,
                ), "verifier")
            self.workflow.record_event(
                task_id,
                step_id="verification",
                tool=" ".join(argv),
                result=detail,
                finished=passed,
                error=None if passed else detail,
            )
            self.workflow.update_task(task_id, task)

        return all_passed


def build_engineering_service(workspace: Path, state_dir: Path, policy: ExecutionPolicy,
                              profile: ProviderProfile | None = None,
                              api_key: str = "", allow_file_writes: bool = False,
                              allow_commands: bool = False,
                              allow_paid_models: bool = False,
                              specialist_profiles: Dict[str, ProviderProfile] | None = None) -> EngineeringService:
    workspace = workspace.resolve()
    index, _ = build_index(workspace)
    registry = TaskRegistry(checkpoint_dir=state_dir / "engineering-checkpoints")
    return EngineeringService(
        repo_index=index,
        sandbox=SandboxRunner(policy, audit_path=state_dir / "engineering-audit.jsonl"),
        policy=policy,
        workflow=registry,
        workspace=workspace,
        profile=profile or rule_based_profile(),
        api_key=api_key,
        allow_file_writes=allow_file_writes,
        allow_commands=allow_commands,
        allow_paid_models=allow_paid_models,
        specialist_profiles=dict(specialist_profiles or {}),
        stop_switch=EngineeringStopSwitch(state_dir),
    )
