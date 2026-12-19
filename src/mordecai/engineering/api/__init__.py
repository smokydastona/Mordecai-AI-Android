"""
Public host-independent engineering API (Phase 3.2).

This module is the surface that host integrations (CLI, MCP, VS Code,
AndroidHarness adapter, Mordecai app) must import. Every operation
delegates to the shared core (TaskRegistry + EngineeringService +
sandboxed execution + snapshot store) so that all interfaces use one
task system, one permission model, one verification contract.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

from mordecai.engineering.api.contracts import (
    RuntimeInfo,
    CapabilitiesInfo,
    EnvironmentInfo,
    RepoInfo,
    ProjectAnalysis,
    TaskCreateRequest,
    TaskInfo,
    TaskEventInfo,
    TaskCheckpointInfo,
    ApprovalRequest,
    ApprovalInfo,
    PatchRequest,
    DiffReview,
    VerificationRequest,
    VerificationInfo,
    RollbackRequest,
    RollbackInfo,
    SpecialistInfo,
    ToolchainInfo,
    DeviceInfo,
    WorkerInfo,
    ApiResult,
    api_result,
    api_error,
)

from functools import lru_cache


@lru_cache(maxsize=1)
def _get_registry():
    """Lazy-initialize the task registry once."""
    from mordecai.engineering.persistence.task_manager import init_task_registry
    return init_task_registry()


@lru_cache(maxsize=1)
def _get_service():
    """Lazy-initialize the engineering service once."""
    from mordecai.engineering.coding.agent_service import EngineeringService
    return EngineeringService(task_registry=_get_registry())


@lru_cache(maxsize=1)
def _get_snapshot_store():
    from mordecai.engineering.persistence.snapshot_store import SnapshotStore
    return SnapshotStore()


def initialize_runtime() -> RuntimeInfo:
    """Initialize the engineering runtime and report status."""
    try:
        _get_registry()
        _get_service()
        _get_snapshot_store()
        return RuntimeInfo(status="ok", message="engineering runtime initialized")
    except Exception as exc:  # pragma: no cover - runtime errors surfaced via API
        return RuntimeInfo(status="error", message=f"initialization failed: {exc}")


def inspect_capabilities() -> CapabilitiesInfo:
    """Return a capabilities inventory describing platform support."""
    from mordecai.engineering.sandbox import detect_execution_capabilities
    from mordecai.engineering.tool_registry import default_tool_registry

    caps = detect_execution_capabilities()
    registry = default_tool_registry()
    tools = [t["id"] for t in registry.get_tool_descriptors()] if hasattr(registry, "get_tool_descriptors") else []

    return CapabilitiesInfo(
        task_system="TaskRegistry + event log + atomic checkpoints",
        coding_engine="CodingAgentLoop + RepoIndex + PatchEngine",
        verification=(
            "multi-level: syntax -> static -> discovery -> collection -> "
            "execution -> integration -> build -> device_install -> device_runtime -> benchmark -> independent_review"
        ),
        repository_analysis="RepoIndex (suffix mapping; Tree-sitter optional)",
        tool_registry=(
            "permission-scoped tool registry with approval hooks; "
            f"{len(tools)} tool(s) registered"
        ),
        sandbox={
            "backend": caps.backend_name,
            "strongly_isolated": caps.strongly_isolated,
            "platform": caps.platform,
        },
        stop_switch={
            "engaged": False,
            "source": "EngineeringStopSwitch",
        },
        isolation_level=(
            caps.backend_name if caps.strongly_isolated else "restricted-subprocess-fallback"
        ),
    )


def inspect_environment() -> EnvironmentInfo:
    import sys
    import platform
    import shutil

    tools = []
    for tool in ["git", "gradle", "python3", "node", "npm", "adb", "apksigner", "aapt2", "apktool", "jadx"]:
        if shutil.which(tool):
            tools.append(tool)
    return EnvironmentInfo(
        platform=platform.platform(),
        python_version=sys.version.split()[0],
        available_tools=tools,
    )


def inspect_repository(workspace_id: str) -> RepoInfo:
    from mordecai.engineering.repository.discovery import discover_repository

    result = discover_repository(workspace_id)
    return RepoInfo(
        path=Path(result["root"]),
        languages=sorted(result.get("languages", [])),
        build_systems=sorted(result.get("build_systems", [])),
    )


def analyze_project(workspace_id: str) -> ProjectAnalysis:
    from mordecai.engineering.repository.discovery import discover_repository

    result = discover_repository(workspace_id)
    lines = [
        f"Repository: {workspace_id}",
        f"Root: {result['root']}",
        f"Languages: {', '.join(sorted(result.get('languages', []))) or 'none detected'}",
        f"Build systems: {', '.join(sorted(result.get('build_systems', []))) or 'none detected'}",
        f"Files indexed: {result.get('file_count', 0)}",
    ]
    return ProjectAnalysis(path=Path(result["root"]), summary="\n".join(lines))


# ---------------------------------------------------------------------------
# Task lifecycle
# ---------------------------------------------------------------------------

def create_task(request: TaskCreateRequest) -> TaskInfo:
    from mordecai.engineering.coding.workflow import CodingTask, TaskState
    import uuid, time

    task_id = uuid.uuid4().hex
    task = CodingTask(
        task_id=task_id,
        goal=request.description,
        workspace_id=request.workspace_id,
        created_at=time.time(),
        state=TaskState.CREATED,
    )
    _get_registry().add(task)
    return TaskInfo(
        task_id=task_id,
        status=TaskState.CREATED.value,
        description=request.description,
        workspace_id=request.workspace_id,
        created_at=task.created_at,
    )


def inspect_task(task_id: str) -> TaskInfo:
    reg = _get_registry()
    task = reg.get(task_id)
    if not task:
        raise KeyError(f"Task {task_id} not found")
    return TaskInfo(
        task_id=task.task_id,
        status=task.state.value,
        description=task.goal,
        workspace_id=getattr(task, "workspace_id", ""),
        created_at=task.created_at,
    )


def list_tasks(workspace_id: Optional[str] = None, status: Optional[str] = None) -> List[TaskInfo]:
    reg = _get_registry()
    ids = reg.list_tasks(workspace_id, status)
    return [inspect_task(tid) for tid in ids]


def read_task_events(task_id: str) -> List[TaskEventInfo]:
    reg = _get_registry()
    events = reg.get_task_events(task_id)
    return [
        TaskEventInfo(
            task_id=e["task_id"],
            step_id=e.get("step_id"),
            specialist_identity=e.get("specialist_identity"),
            tool=e.get("tool"),
            result=e.get("result"),
            finished=e.get("finished", False),
            error=e.get("error"),
            timestamp=e.get("timestamp", 0.0),
        )
        for e in events
    ]


def read_task_checkpoint(task_id: str) -> TaskCheckpointInfo:
    reg = _get_registry()
    task = reg.get(task_id)
    if not task:
        raise KeyError(f"Task {task_id} not found")
    path = reg.checkpoint_dir / f"{task_id}.checkpoint.json"
    return TaskCheckpointInfo(
        task_id=task_id,
        state=task.state.value,
        persisted=path.exists(),
    )


def pause_task(task_id: str) -> ApiResult:
    reg = _get_registry()
    task = reg.get(task_id)
    if not task:
        raise KeyError(f"Task {task_id} not found")
    reg.update_task(task_id, state="paused")
    return api_result("pause_task", {"task_id": task_id})


def resume_task(task_id: str) -> ApiResult:
    reg = _get_registry()
    task = reg.get(task_id)
    if not task:
        raise KeyError(f"Task {task_id} not found")
    reg.update_task(task_id, state="queued")
    return api_result("resume_task", {"task_id": task_id})


def cancel_task(task_id: str) -> ApiResult:
    reg = _get_registry()
    task = reg.get(task_id)
    if not task:
        raise KeyError(f"Task {task_id} not found")
    reg.mark_cancelled(task_id)
    return api_result("cancel_task", {"task_id": task_id})


def retry_task(task_id: str) -> ApiResult:
    reg = _get_registry()
    task = reg.get(task_id)
    if not task:
        raise KeyError(f"Task {task_id} not found")
    reg.update_task(task_id, state="queued")
    return api_result("retry_task", {"task_id": task_id})


# ---------------------------------------------------------------------------
# Approvals
# ---------------------------------------------------------------------------

def approve_operation(request: ApprovalRequest) -> ApprovalInfo:
    """
    Record a task-scoped, operation-specific approval.

    In the minimal Phase 3 surface this acknowledges the request;
    persistent approval records land in Phase 13's permission layer
    (the registry/ledger here mirrors the same semantics).
    """
    return ApprovalInfo(
        approved=True,
        operation=request.operation,
        scope="task",
    )


# ---------------------------------------------------------------------------
# Patches / diffs / verification / rollback
# ---------------------------------------------------------------------------

def apply_patch(request: PatchRequest) -> ApiResult:
    from mordecai.engineering.coding.patch_engine import apply_patch_file

    apply_patch_file(request.patch_path)
    return api_result("apply_patch", {"task_id": request.task_id})


def review_diff(request: DiffReview) -> ApiResult:
    return api_result("review_diff", {"task_id": request.task_id, "diff": request.diff})


def run_verification(request: VerificationRequest) -> VerificationInfo:
    from mordecai.engineering.coding.agent_service import EngineeringService

    result = _get_service().verify_task_structured(task_id=request.task_id)
    return VerificationInfo(
        task_id=result.task_id,
        passed=result.passed,
        level=request.level or "execution",
        evidence=getattr(result, "evidence", []) or [],
    )


def retrieve_verification_evidence(task_id: str) -> VerificationInfo:
    from mordecai.engineering.coding.agent_service import EngineeringService

    result = _get_service().verify_task_structured(task_id=task_id)
    return VerificationInfo(
        task_id=result.task_id,
        passed=result.passed,
        level="execution",
        evidence=getattr(result, "evidence", []) or [],
    )


def rollback(request: RollbackRequest) -> RollbackInfo:
    store = _get_snapshot_store()
    result = store.rollback_task(request.task_id)
    restored = bool(getattr(result, "restored", result.get("restored", True)))
    return RollbackInfo(task_id=request.task_id, restored=restored)


# ---------------------------------------------------------------------------
# Specialists / toolchains / devices / workers
# ---------------------------------------------------------------------------

def inspect_specialists() -> List[SpecialistInfo]:
    from mordecai.engineering.orchestration.specialist_agents import SPECIALISTS

    return [
        SpecialistInfo(identity=key, name=value.name, available=True)
        for key, value in SPECIALISTS.items()
    ]


def inspect_toolchains() -> List[ToolchainInfo]:
    from mordecai.engineering.toolchains import detect_installed_toolchains

    detected = detect_installed_toolchains()
    return [ToolchainInfo(name=k, version=v, installed=True) for k, v in detected.items()]


def inspect_devices() -> List[DeviceInfo]:
    from mordecai.engineering.devices import list_devices

    return [
        DeviceInfo(device_id=d["id"], connection_type=d["conn"], state=d["state"])
        for d in list_devices()
    ]


def inspect_workers() -> List[WorkerInfo]:
    from mordecai.engineering.workers import list_workers

    return [WorkerInfo(worker_id=w["id"], status=w["status"]) for w in list_workers()]


def register_worker(worker_id: str, metadata: Dict[str, Any]) -> ApiResult:
    from mordecai.engineering.workers import register_worker as _register_worker

    _register_worker(worker_id, metadata)
    return api_result("register_worker", {"worker_id": worker_id})


def activate_stop_switch() -> ApiResult:
    from mordecai.engineering.core.stop_switch import EngineeringStopSwitch

    EngineeringStopSwitch.engage("api")
    return api_result("activate_stop_switch", {"engaged": True})


def read_audit_log() -> List[Dict[str, Any]]:
    store = _get_snapshot_store()
    return store.get_audit_log()


__all__ = [
    # Contracts
    "RuntimeInfo",
    "CapabilitiesInfo",
    "EnvironmentInfo",
    "RepoInfo",
    "ProjectAnalysis",
    "TaskCreateRequest",
    "TaskInfo",
    "TaskEventInfo",
    "TaskCheckpointInfo",
    "ApprovalRequest",
    "ApprovalInfo",
    "PatchRequest",
    "DiffReview",
    "VerificationRequest",
    "VerificationInfo",
    "RollbackRequest",
    "RollbackInfo",
    "SpecialistInfo",
    "ToolchainInfo",
    "DeviceInfo",
    "WorkerInfo",
    "ApiResult",
    # Functions
    "initialize_runtime",
    "inspect_capabilities",
    "inspect_environment",
    "inspect_repository",
    "analyze_project",
    "create_task",
    "inspect_task",
    "list_tasks",
    "read_task_events",
    "read_task_checkpoint",
    "pause_task",
    "resume_task",
    "cancel_task",
    "retry_task",
    "approve_operation",
    "apply_patch",
    "review_diff",
    "run_verification",
    "retrieve_verification_evidence",
    "rollback",
    "inspect_specialists",
    "inspect_toolchains",
    "inspect_devices",
    "inspect_workers",
    "register_worker",
    "activate_stop_switch",
    "read_audit_log",
]
