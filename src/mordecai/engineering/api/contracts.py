"""
Public API contracts (Phase 3.2).

These dataclasses describe the requests and responses of the stable
host-independent engineering public API. Interfaces (CLI, MCP,
VS Code, AndroidHarness adapter) consume these contracts without
depending on each other.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional


# ---------------------------------------------------------------------------
# Runtime / capability inspection
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class RuntimeInfo:
    """Result of initialize_runtime()."""

    status: str
    message: str


@dataclass(frozen=True)
class CapabilitiesInfo:
    task_system: str
    coding_engine: str
    verification: str
    repository_analysis: str
    tool_registry: str
    sandbox: Dict[str, Any]
    stop_switch: Dict[str, Any]
    isolation_level: str


@dataclass(frozen=True)
class EnvironmentInfo:
    platform: str
    python_version: str
    available_tools: List[str]


# ---------------------------------------------------------------------------
# Repository inspection / analysis
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class RepoInfo:
    path: Path
    languages: List[str]
    build_systems: List[str]


@dataclass(frozen=True)
class ProjectAnalysis:
    path: Path
    summary: str


# ---------------------------------------------------------------------------
# Tasks
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class TaskCreateRequest:
    workspace_id: str
    description: str
    priority: str = "normal"


@dataclass(frozen=True)
class TaskInfo:
    task_id: str
    status: str
    description: str
    workspace_id: str
    created_at: float


@dataclass(frozen=True)
class TaskEventInfo:
    task_id: str
    step_id: Optional[str]
    tool: Optional[str]
    result: Optional[str]
    finished: bool
    error: Optional[str]
    timestamp: float


@dataclass(frozen=True)
class TaskCheckpointInfo:
    task_id: str
    state: str
    persisted: bool


# ---------------------------------------------------------------------------
# Approvals / patches / diffs / verification / rollback
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ApprovalRequest:
    operation: str
    reason: str


@dataclass(frozen=True)
class ApprovalInfo:
    approved: bool
    operation: str
    scope: str


@dataclass(frozen=True)
class PatchRequest:
    task_id: str
    patch_path: Path


@dataclass(frozen=True)
class DiffReview:
    task_id: str
    diff: str


@dataclass(frozen=True)
class VerificationRequest:
    task_id: str
    level: Optional[str] = None


@dataclass(frozen=True)
class VerificationInfo:
    task_id: str
    passed: bool
    level: str
    evidence: List[Dict[str, Any]] = field(default_factory=list)


@dataclass(frozen=True)
class RollbackRequest:
    task_id: str


@dataclass(frozen=True)
class RollbackInfo:
    task_id: str
    restored: bool


# ---------------------------------------------------------------------------
# Specialists / toolchains / devices / workers
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class SpecialistInfo:
    identity: str
    name: str
    available: bool


@dataclass(frozen=True)
class ToolchainInfo:
    name: str
    version: Optional[str]
    installed: bool


@dataclass(frozen=True)
class DeviceInfo:
    device_id: str
    connection_type: str
    state: str


@dataclass(frozen=True)
class WorkerInfo:
    worker_id: str
    status: str


# ---------------------------------------------------------------------------
# Generic call result
# ---------------------------------------------------------------------------

@dataclass
class ApiResult:
    """Every public API operation returns this envelope."""

    request: str
    payload: Any = None
    ok: bool = True
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        if self.error is not None:
            return {"ok": False, "error": self.error, "request": self.request}
        return {"ok": True, "request": self.request, "payload": self.payload}


def api_result(request: str, payload: Any = None) -> ApiResult:
    return ApiResult(request=request, payload=payload)


def api_error(request: str, message: str) -> ApiResult:
    return ApiResult(request=request, payload=None, ok=False, error=message)
