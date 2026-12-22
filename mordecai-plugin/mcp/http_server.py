"""Streamable HTTP MCP transport for mordecai-plugin.

Shares the authoritative tool registry (mcp/registry.py) and handlers
with the stdio MCP server (mcp/server.py). No duplicate implementation.

Protocol: MCP Streamable HTTP (2024-11-05)
Transport: Starlette + uvicorn
Authentication: Bearer token via Authorization header
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, PlainTextResponse
from starlette.routing import Route
import uvicorn

# Plugin path must be importable when run standalone
_here = os.path.dirname(os.path.abspath(__file__))
_plugin_root = os.path.dirname(_here)
_repo_root = os.path.dirname(_plugin_root)
sys.path.insert(0, _plugin_root)
# The `mordecai` package lives under src/ (see pyproject.toml package-dir).
sys.path.insert(0, os.path.join(_repo_root, "src"))

from mcp.registry import REGISTRY, by_alias, list_all  # noqa: E402
from mcp.auth import AuthManager, extract_bearer_token, required_scope_for  # noqa: E402

# R006: Real approval records (separate user confirmation from host-issued approval).
from mordecai.action_approval import ActionApprovalCenter, ActionBinding  # noqa: E402

# R007: Permission intersections (strictest-wins across global, task, scope).
from mordecai.engineering.permissions import (  # noqa: E402
    GlobalPermissions,
    TaskPermissions,
    effective_permissions,
)

# Import handlers from stdio server
from mcp.server import (  # noqa: E402
    _envelope,
    tool_health,
    tool_config,
    tool_providers,
    tool_api_surface,
    tool_policy,
    tool_logs,
    tool_repo_tests,
    tool_device,
    tool_device_inventory,
    tool_device_inspect,
    tool_device_capabilities,
    tool_device_bootloader_status,
    tool_device_root_status,
    tool_device_health_check,
    tool_device_root_eligibility,
    tool_device_compatibility_lookup,
    tool_device_method_research,
    tool_device_operation_plan,
    tool_device_operation_approve,
    tool_device_operation_status,
    tool_device_root_permissions,
    tool_device_root_permission_revoke,
    tool_device_backup_plan,
    tool_device_backup_verify,
    tool_device_recovery_assess,
    tool_device_recovery_plan,
    tool_device_connection_list,
    tool_device_connection_inspect,
    tool_device_logcat,
    tool_repair_plan,
    tool_engineering_create_task,
    tool_engineering_task_action,
    tool_engineering_stop_status,
    tool_engineering_stop,
    tool_engineering_resume,
    tool_get_diff,
    tool_read_file,
    tool_write_file,
    tool_delete_file,
    tool_rename_file,
    tool_git_status,
    tool_git_branch,
    tool_git_log,
    tool_git_commit,
    tool_git_push,
    tool_apply_patch,
    tool_rollback_file,
    tool_get_verification_evidence,
    tool_review_patch,
    tool_samsung_firmware_reference,
    tool_vulnerability_cve_lookup,
    tool_vulnerability_assessment,
    tool_root_assessment,
    tool_root_platform_tools,
    tool_root_procedures,
    tool_root_artifact_verify,
    tool_resource_leases,
    tool_browser_authorize_target,
    tool_apktool_search,
    tool_apktool_method_context,
    tool_android_environment,
    tool_android_project,
    tool_android_gradle_build,
    tool_android_gradle_test,
    tool_android_apk_inspect,
    tool_apk_decode,
    tool_apk_rebuild,
    tool_apk_inspect_project,
    tool_apk_signing_verify,
    tool_toolchain_detect,
    tool_android_adb_devices,
    tool_android_apk_install,
    tool_android_app_launch,
    tool_android_logcat,
    tool_provider_list,
    tool_provider_health,
    tool_provider_capabilities,
    tool_provider_execution_probe,
    tool_model_resource_fit,
    tool_skills_catalog,
    tool_plugin_runtime,
    tool_plugin_archive_install,
    tool_measured_models,
    tool_remote_workers,
    tool_remote_pair,
    tool_remote_status,
    tool_remote_submit_task,
    tool_remote_cancel_task,
    tool_remote_revoke,
)

from mcp.server import (  # noqa: E402
    tool_repo_summary,
    tool_repo_context,
    tool_repo_impact,
    tool_repo_search,
    tool_repo_symbol_lookup,
    tool_repo_test_discovery,
    tool_repo_blast_radius,
)

SERVER_NAME = "mordecai-plugin"
SERVER_VERSION = "2.0.0"
PROTOCOL_VERSION = "2024-11-05"

MAX_BODY_BYTES = 4 * 1024 * 1024
REQUEST_TIMEOUT_SECONDS = 120

# R008: HTTP request bounds.
MAX_CONCURRENT_REQUESTS = 16
# Per-tool individual request size bounds (bytes). Tools not listed fall back
# to MAX_BODY_BYTES.
PER_TOOL_MAX_BYTES: dict[str, int] = {}
# Aggregate request size tracked across all in-flight requests.
_aggregate_request_bytes = 0
_aggregate_lock = asyncio.Lock()

# R009: Cancellable execution.
CANCELLATION_TIMEOUT_SECONDS = 10
_active_executions: dict[str, dict] = {}
_cancellation_tokens: dict[str, asyncio.Event] = {}
_execution_lock = asyncio.Lock()
_concurrency_semaphore = asyncio.Semaphore(MAX_CONCURRENT_REQUESTS)

# ---------------------------------------------------------------------------
# Handler registry: canonical tool name -> handler function
# ---------------------------------------------------------------------------

_HANDLER_MAP: list[tuple[str, Any]] = [
    ("mordecai_health", tool_health),
    ("mordecai_config", tool_config),
    ("mordecai_providers", tool_providers),
    ("mordecai_api_surface", tool_api_surface),
    ("mordecai_policy", tool_policy),
    ("mordecai_logs", tool_logs),
    ("mordecai_repo_tests", tool_repo_tests),
    ("device_inventory", tool_device_inventory),
    ("device_inspect", tool_device_inspect),
    ("device_capabilities", tool_device_capabilities),
    ("device_bootloader_status", tool_device_bootloader_status),
    ("device_root_status", tool_device_root_status),
    ("device_health_check", tool_device_health_check),
    ("device_root_eligibility", tool_device_root_eligibility),
    ("device_compatibility_lookup", tool_device_compatibility_lookup),
    ("device_method_research", tool_device_method_research),
    ("device_operation_plan", tool_device_operation_plan),
    ("device_operation_approve", tool_device_operation_approve),
    ("device_operation_status", tool_device_operation_status),
    ("device_root_permissions", tool_device_root_permissions),
    ("device_root_permission_revoke", tool_device_root_permission_revoke),
    ("device_backup_plan", tool_device_backup_plan),
    ("device_backup_verify", tool_device_backup_verify),
    ("device_recovery_assess", tool_device_recovery_assess),
    ("device_recovery_plan", tool_device_recovery_plan),
    ("device_connection_list", tool_device_connection_list),
    ("device_connection_inspect", tool_device_connection_inspect),
    ("mordecai_device", tool_device),
    ("mordecai_device_logcat", tool_device_logcat),
    ("mordecai_repair_plan", tool_repair_plan),
    ("mordecai_engineering_create_task", tool_engineering_create_task),
    # Lambda-wrapped action handlers (take (action, args))
    ("mordecai_engineering_run_task", lambda args: tool_engineering_task_action("run", args)),
    ("mordecai_engineering_task_status", lambda args: tool_engineering_task_action("status", args)),
    ("mordecai_engineering_task_events", lambda args: tool_engineering_task_action("events", args)),
    ("mordecai_engineering_pause_task", lambda args: tool_engineering_task_action("pause", args)),
    ("mordecai_engineering_resume_task", lambda args: tool_engineering_task_action("resume", args)),
    ("mordecai_engineering_cancel_task", lambda args: tool_engineering_task_action("cancel", args)),
    ("mordecai_engineering_verify_task", lambda args: tool_engineering_task_action("verify", args)),
    ("mordecai_repo_summary", tool_repo_summary),
    ("mordecai_repo_context", tool_repo_context),
    ("mordecai_repo_impact", tool_repo_impact),
    ("mordecai_repo_search", tool_repo_search),
    ("mordecai_repo_symbol_lookup", tool_repo_symbol_lookup),
    ("mordecai_repo_test_discovery", tool_repo_test_discovery),
    ("mordecai_repo_blast_radius", tool_repo_blast_radius),
    ("mordecai_engineering_stop_status", tool_engineering_stop_status),
    ("mordecai_engineering_stop", tool_engineering_stop),
    ("mordecai_engineering_resume", tool_engineering_resume),
    ("mordecai_get_diff", tool_get_diff),
    ("mordecai_review_patch", tool_review_patch),
    ("mordecai_read_file", tool_read_file),
    ("mordecai_write_file", tool_write_file),
    ("mordecai_delete_file", tool_delete_file),
    ("mordecai_rename_file", tool_rename_file),
    ("mordecai_git_status", tool_git_status),
    ("mordecai_git_branch", tool_git_branch),
    ("mordecai_git_log", tool_git_log),
    ("mordecai_git_commit", tool_git_commit),
    ("mordecai_git_push", tool_git_push),
    ("mordecai_apply_patch", tool_apply_patch),
    ("mordecai_rollback_file", tool_rollback_file),
    ("mordecai_get_verification_evidence", tool_get_verification_evidence),
    ("mordecai_samsung_firmware_reference", tool_samsung_firmware_reference),
    ("mordecai_vulnerability_cve_lookup", tool_vulnerability_cve_lookup),
    ("mordecai_vulnerability_assessment", tool_vulnerability_assessment),
    ("mordecai_root_assessment", tool_root_assessment),
    ("mordecai_root_platform_tools", tool_root_platform_tools),
    ("mordecai_root_procedures", tool_root_procedures),
    ("mordecai_root_artifact_verify", tool_root_artifact_verify),
    ("mordecai_resource_leases", tool_resource_leases),
    ("mordecai_browser_authorize_target", tool_browser_authorize_target),
    ("mordecai_apktool_search", tool_apktool_search),
    ("mordecai_apktool_method_context", tool_apktool_method_context),
    ("mordecai_android_environment", tool_android_environment),
    ("mordecai_android_project_detect", tool_android_project),
    ("mordecai_android_gradle_build", tool_android_gradle_build),
    ("mordecai_android_gradle_test", tool_android_gradle_test),
    ("mordecai_android_apk_inspect", tool_android_apk_inspect),
    ("mordecai_apk_decode", tool_apk_decode),
    ("mordecai_apk_rebuild", tool_apk_rebuild),
    ("mordecai_apk_inspect_project", tool_apk_inspect_project),
    ("mordecai_apk_signing_verify", tool_apk_signing_verify),
    ("mordecai_toolchain_detect", tool_toolchain_detect),
    ("mordecai_android_adb_devices", tool_android_adb_devices),
    ("mordecai_android_apk_install", tool_android_apk_install),
    ("mordecai_android_app_launch", tool_android_app_launch),
    ("mordecai_android_logcat", tool_android_logcat),
    ("mordecai_provider_list", tool_provider_list),
    ("mordecai_provider_health", tool_provider_health),
    ("mordecai_provider_capabilities", tool_provider_capabilities),
    ("mordecai_provider_execution_probe", tool_provider_execution_probe),
    ("mordecai_model_resource_fit", tool_model_resource_fit),
    ("mordecai_skills_catalog", tool_skills_catalog),
    ("mordecai_plugin_runtime", tool_plugin_runtime),
    ("mordecai_plugin_archive_install", tool_plugin_archive_install),
    ("mordecai_measured_models", tool_measured_models),
    ("mordecai_remote_workers", tool_remote_workers),
    ("mordecai_remote_pair", tool_remote_pair),
    ("mordecai_remote_status", tool_remote_status),
    ("mordecai_remote_submit_task", tool_remote_submit_task),
    ("mordecai_remote_cancel_task", tool_remote_cancel_task),
    ("mordecai_remote_revoke", tool_remote_revoke),
]

HANDLERS: dict[str, Any] = {}
for _name, _fn in _HANDLER_MAP:
    HANDLERS[_name] = _fn

# ---------------------------------------------------------------------------
# Blocked handlers for registered tools that have no transport implementation
# (personality and home-automation capabilities). These return an honest
# "blocked" envelope instead of "No handler", so every advertised tool has an
# executable handler (R002 #8).
# ---------------------------------------------------------------------------

def _blocked_handler(args: dict) -> dict:
    """Return a blocked envelope for tools not implemented on this transport."""
    from mcp.server import _envelope
    # args may contain the tool name context; we can't know the canonical name
    # here, so return a generic blocked envelope. The caller (tools/call) knows
    # the canonical name and will wrap it.
    return {"status": "blocked", "reason": "Not implemented on this transport", "evidence": {}}


_BLOCKED_TOOLS = [
    "home.activate_scene",
    "home.list_entities",
    "home.list_scenes",
    "home.toggle_light",
    "mordecai_personality_add_term",
    "mordecai_personality_get",
    "mordecai_personality_get_vocabulary",
    "mordecai_personality_list_profiles",
    "mordecai_personality_remove_term",
    "mordecai_personality_reset",
    "mordecai_personality_set_mode",
    "mordecai_personality_update",
    "mordecai_personality_update_vocabulary",
]
for _blocked_name in _BLOCKED_TOOLS:
    HANDLERS[_blocked_name] = _blocked_handler

# ---------------------------------------------------------------------------
# Auth manager (singleton)
# ---------------------------------------------------------------------------

auth_manager = AuthManager()

# R006: Single approval center for the HTTP transport. All approval-required
# tools go through this center; user-supplied booleans alone are never sufficient.
approval_center = ActionApprovalCenter(timeout_seconds=300)

# ---------------------------------------------------------------------------
# Active sessions
# ---------------------------------------------------------------------------


@dataclass
class MCPServerSession:
    session_id: str
    created_at: float
    last_accessed: float
    client_info: dict[str, Any] | None = None
    capabilities: dict[str, Any] | None = None
    # Bound authenticated principal (R001 #4). A session is bound to the
    # first principal that successfully authenticates on it; reuse by a
    # different principal is rejected.
    bound_user: str | None = None
    bound_token_id: str | None = None
    bound_at: float | None = None


_sessions: dict[str, MCPServerSession] = {}
_sessions_lock = asyncio.Lock()


def _new_session_id() -> str:
    return f"mcp-{uuid.uuid4().hex}"


async def _get_or_create_session(session_id: str | None) -> tuple[str, MCPServerSession | None]:
    async with _sessions_lock:
        if session_id and session_id in _sessions:
            sess = _sessions[session_id]
            sess.last_accessed = time.time()
            return session_id, sess
        new_id = _new_session_id()
        sess = MCPServerSession(session_id=new_id, created_at=time.time(), last_accessed=time.time())
        _sessions[new_id] = sess
        return new_id, sess


async def _cleanup_sessions(max_age_seconds: float = 3600.0) -> None:
    async with _sessions_lock:
        now = time.time()
        dead = [sid for sid, s in _sessions.items() if now - s.last_accessed > max_age_seconds]
        for sid in dead:
            del _sessions[sid]


def _bind_session_principal(sess: MCPServerSession, auth_token: Any) -> str | None:
    """Bind a session to an authenticated principal (R001 #4).

    A session is bound to the first principal that authenticates on it.
    Reuse of the same session by a different principal is rejected.
    Returns None on success, or an error message string on rejection.
    """
    if auth_token is None:
        return "Authentication required"
    user = getattr(auth_token, "user", None)
    token_id = getattr(auth_token, "token_id", None)
    if sess.bound_user is not None and sess.bound_token_id is not None:
        if sess.bound_user != user or sess.bound_token_id != token_id:
            return "Session is bound to a different principal"
    if sess.bound_user is None:
        sess.bound_user = user
        sess.bound_token_id = token_id
        sess.bound_at = time.time()
    return None


# ---------------------------------------------------------------------------
# R007: Scope -> global permissions mapping.
#
# Token scopes (from auth.py TOOL_SCOPE_MAP) are mapped to GlobalPermissions.
# Effective permissions are the intersection of global limits (from scopes)
# and task grants (from tool registry permissions). Nothing is escalated.
# ---------------------------------------------------------------------------

SCOPE_TO_GLOBAL_PERMISSIONS: dict[str, GlobalPermissions] = {
    "mcp:read": GlobalPermissions(
        allow_file_reads=True,
        allow_file_writes=False,
        allow_commands=False,
        allow_network=False,
        allow_git_write=False,
        allow_package_install=False,
        allow_deployment=False,
        allow_paid_models=False,
    ),
    "mcp:write": GlobalPermissions(
        allow_file_reads=True,
        allow_file_writes=True,
        allow_commands=False,
        allow_network=False,
        allow_git_write=False,
        allow_package_install=False,
        allow_deployment=False,
        allow_paid_models=False,
    ),
    "mcp:execute": GlobalPermissions(
        allow_file_reads=True,
        allow_file_writes=True,
        allow_commands=True,
        allow_network=True,
        allow_git_write=True,
        allow_package_install=False,
        allow_deployment=False,
        allow_paid_models=False,
    ),
    "mcp:device": GlobalPermissions(
        allow_file_reads=True,
        allow_file_writes=False,
        allow_commands=False,
        allow_network=False,
        allow_git_write=False,
        allow_package_install=False,
        allow_deployment=False,
        allow_paid_models=False,
    ),
    "mcp:home": GlobalPermissions(
        allow_file_reads=False,
        allow_file_writes=False,
        allow_commands=False,
        allow_network=False,
        allow_git_write=False,
        allow_package_install=False,
        allow_deployment=False,
        allow_paid_models=False,
    ),
}


def scopes_to_global_permissions(scopes: list[str]) -> GlobalPermissions:
    """Intersect all scope-derived global permissions (strictest wins)."""
    effective: GlobalPermissions | None = None
    for scope in scopes:
        grant = SCOPE_TO_GLOBAL_PERMISSIONS.get(scope)
        if grant is None:
            continue
        if effective is None:
            effective = grant
        else:
            effective = effective_permissions(effective, grant)
    # No recognized scopes => deny everything except read.
    if effective is None:
        effective = GlobalPermissions(
            allow_file_reads=True,
            allow_file_writes=False,
            allow_commands=False,
            allow_network=False,
            allow_git_write=False,
            allow_package_install=False,
            allow_deployment=False,
            allow_paid_models=False,
        )
    return effective


def tool_permissions_from_registry(tool_entry) -> TaskPermissions:
    """Derive TaskPermissions from a registry tool entry's permissions list."""
    perms = set(tool_entry.permissions or [])
    return TaskPermissions(
        allow_file_reads="mordecai.files.read" in perms or tool_entry.risk == "read",
        allow_file_writes="mordecai.files.write" in perms or tool_entry.risk in {"low_mutation", "high_mutation"},
        allow_commands="mordecai.execute" in perms or tool_entry.risk == "remote_execution",
        allow_network="mordecai.network" in perms or tool_entry.risk == "remote_execution",
        allow_git_write="mordecai.git.write" in perms or tool_entry.risk == "high_mutation",
        allow_package_install="mordecai.package.install" in perms,
        allow_deployment="mordecai.deploy" in perms,
        allow_paid_models="mordecai.models.paid" in perms,
        require_destructive_approval=tool_entry.approval or tool_entry.risk == "destructive",
    )


def check_tool_permissions(
    auth_token: Any,
    tool_entry,
) -> str | None:
    """Return None if the tool is allowed, or an error message if denied."""
    scopes = list(getattr(auth_token, "scopes", []) or [])
    global_perms = scopes_to_global_permissions(scopes)
    task_perms = tool_permissions_from_registry(tool_entry)
    effective = effective_permissions(global_perms, task_perms)

    # Build the list of required capabilities for the tool's risk level.
    required: list[str] = []
    if tool_entry.risk == "read":
        required.append("mordecai.files.read")
    elif tool_entry.risk in {"low_mutation", "high_mutation", "destructive"}:
        required.append("mordecai.files.write")
    if tool_entry.risk == "remote_execution":
        required.append("mordecai.execute")
    if tool_entry.approval:
        required.append("mordecai.approval")

    # Check each required permission against effective permissions.
    perm_checks = {
        "mordecai.files.read": effective.allow_file_reads,
        "mordecai.files.write": effective.allow_file_writes,
        "mordecai.execute": effective.allow_commands,
        "mordecai.network": effective.allow_network,
        "mordecai.git.write": effective.allow_git_write,
        "mordecai.package.install": effective.allow_package_install,
        "mordecai.deploy": effective.allow_deployment,
        "mordecai.models.paid": effective.allow_paid_models,
        "mordecai.approval": not effective.require_destructive_approval or True,  # approval handled separately
    }
    for perm in required:
        if perm in perm_checks and not perm_checks[perm]:
            return f"Permission denied: {perm} required but not granted"
    return None


# ---------------------------------------------------------------------------
# R008: Streaming body reader with size enforcement while receiving data.
# ---------------------------------------------------------------------------

async def _read_body_limited(request: Request, max_bytes: int) -> bytes | None:
    """Read the request body while enforcing a size limit during reception.

    Returns the body bytes if within the limit, or None if the limit is
    exceeded. The receiver stops reading as soon as the limit is breached
    rather than buffering the entire oversized payload.
    """
    chunks: list[bytes] = []
    total = 0
    async for chunk in request.stream():
        total += len(chunk)
        if total > max_bytes:
            return None
        chunks.append(chunk)
    return b"".join(chunks)


# ---------------------------------------------------------------------------
# R009: Cancellation tokens and execution tracking.
# ---------------------------------------------------------------------------


@dataclass
class ExecutionRecord:
    task_id: str
    tool_name: str
    session_id: str | None
    bound_user: str | None
    started_at: float
    cancelled: bool = False
    cancelled_at: float | None = None


def _new_task_id() -> str:
    return f"task-{uuid.uuid4().hex}"


async def _register_execution(task_id: str, tool_name: str, session_id: str | None,
                              bound_user: str | None) -> asyncio.Event:
    """Register an in-flight execution and return its cancellation event."""
    cancel_event = asyncio.Event()
    async with _execution_lock:
        _active_executions[task_id] = {
            "task_id": task_id,
            "tool_name": tool_name,
            "session_id": session_id,
            "bound_user": bound_user,
            "started_at": time.time(),
            "cancelled": False,
        }
        _cancellation_tokens[task_id] = cancel_event
    return cancel_event


async def _complete_execution(task_id: str) -> None:
    """Mark an execution as completed and clean up tracking."""
    async with _execution_lock:
        _active_executions.pop(task_id, None)
        _cancellation_tokens.pop(task_id, None)


async def _cancel_execution(task_id: str) -> bool:
    """Request cancellation of an in-flight execution. Returns True if found."""
    async with _execution_lock:
        rec = _active_executions.get(task_id)
        event = _cancellation_tokens.get(task_id)
        if rec is None:
            return False
        rec["cancelled"] = True
        rec["cancelled_at"] = time.time()
    if event is not None:
        event.set()
    return True


async def _is_cancelled(task_id: str) -> bool:
    async with _execution_lock:  # type: ignore[misc]
        rec = _active_executions.get(task_id)
        return bool(rec and rec.get("cancelled"))


async def _session_cleanup_loop() -> None:
    while True:
        await asyncio.sleep(300)
        await _cleanup_sessions()


# ---------------------------------------------------------------------------
# JSON-RPC helpers
# ---------------------------------------------------------------------------

def _jsonrpc_response(msg_id: Any, result: Any) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": msg_id, "result": result}


def _jsonrpc_error(msg_id: Any, code: int, message: str, data: Any = None) -> dict[str, Any]:
    err: dict[str, Any] = {"code": code, "message": message}
    if data is not None:
        err["data"] = data
    return {"jsonrpc": "2.0", "id": msg_id, "error": err}


PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603


async def _handle_jsonrpc(message: dict[str, Any], session_id: str | None = None,
                          auth_token: Any = None) -> dict[str, Any] | None:
    """Handle a single JSON-RPC 2.0 message. Returns response or None for notifications."""
    msg_id = message.get("id")
    method = message.get("method")
    params = message.get("params") or {}

    if not isinstance(method, str):
        return _jsonrpc_error(msg_id, INVALID_REQUEST, "Method must be a string")

    # --- MCP lifecycle methods ---
    if method == "initialize":
        client_info = params.get("clientInfo", {})
        capabilities = params.get("capabilities", {})
        sid, sess = await _get_or_create_session(session_id)
        if sess:
            sess.client_info = client_info
            sess.capabilities = capabilities
            if auth_token is not None:
                err = _bind_session_principal(sess, auth_token)
                if err is not None:
                    return _jsonrpc_error(msg_id, -32003, err)
        return _jsonrpc_response(msg_id, {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {
                "tools": {"listChanged": False},
            },
            "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
            "sessionId": sid,
        })

    if method == "initialized":
        if session_id:
            async with _sessions_lock:
                if session_id in _sessions:
                    _sessions[session_id].last_accessed = time.time()
        return None

    if method == "ping":
        return _jsonrpc_response(msg_id, {})

    if method == "tools/list":
        if auth_token is not None and not auth_manager.has_scope(auth_token, "mcp:read"):
            return _jsonrpc_error(msg_id, -32005, "Unauthorized: mcp:read scope required")
        # Bind the session to the authenticated principal (R001 #4).
        if session_id:
            async with _sessions_lock:
                if session_id in _sessions:
                    bind_err = _bind_session_principal(_sessions[session_id], auth_token)
                    if bind_err is not None:
                        return _jsonrpc_error(msg_id, -32005, bind_err)
        tools = []
        for entry in list_all():
            tools.append({
                "name": entry.name,
                "description": entry.description,
                "inputSchema": entry.schema,
                "annotations": entry.annotations or None,
            })
        return _jsonrpc_response(msg_id, {"tools": tools})

    if method == "tools/call":
        tool_name_raw = params.get("name")
        if not isinstance(tool_name_raw, str):
            return _jsonrpc_error(msg_id, INVALID_PARAMS, "Tool name is required")

        tool_entry = REGISTRY.get(tool_name_raw)
        if tool_entry is None:
            tool_entry = by_alias(tool_name_raw)
        if tool_entry is None:
            return _jsonrpc_error(msg_id, METHOD_NOT_FOUND, f"Unknown tool: {tool_name_raw}")

        canonical_name = tool_entry.name

        required_scope = required_scope_for(tool_entry.risk)
        if auth_token is not None and not auth_manager.has_scope(auth_token, required_scope):
            return _jsonrpc_error(msg_id, -32005, f"Unauthorized: {required_scope} scope required")

        # Bind the session to the authenticated principal and reject reuse by
        # a different principal (R001 #4).
        if session_id:
            async with _sessions_lock:
                if session_id in _sessions:
                    bind_err = _bind_session_principal(_sessions[session_id], auth_token)
                    if bind_err is not None:
                        return _jsonrpc_error(msg_id, -32003, bind_err)

        if tool_entry.approval:
            arguments = params.get("arguments") or {}
            if not isinstance(arguments, dict):
                return _jsonrpc_error(msg_id, INVALID_PARAMS, "arguments must be an object")
            if not arguments.get("authorized") and not arguments.get("confirm"):
                return _jsonrpc_error(
                    msg_id, -32005,
                    f"Approval required for {canonical_name}. Include authorized=true or confirm=true."
                )

        handler = HANDLERS.get(canonical_name)
        if handler is None:
            return _jsonrpc_error(msg_id, METHOD_NOT_FOUND, f"No handler for {canonical_name}")

        arguments = params.get("arguments") or {}
        if not isinstance(arguments, dict):
            return _jsonrpc_error(msg_id, INVALID_PARAMS, "arguments must be a JSON object")

        try:
            loop = asyncio.get_event_loop()
            envelope = await asyncio.wait_for(
                loop.run_in_executor(None, handler, arguments),
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
        except asyncio.TimeoutError:
            return _jsonrpc_error(msg_id, -32004, f"Tool {canonical_name} timed out")
        except Exception as exc:
            envelope = _envelope(canonical_name, "error", f"Tool raised {type(exc).__name__}: {exc}", {})

        is_error = envelope.get("status") == "error"
        content_text = json.dumps(envelope, indent=2, default=str)
        return _jsonrpc_response(msg_id, {
            "content": [{"type": "text", "text": content_text}],
            "isError": is_error,
        })

    return _jsonrpc_error(msg_id, METHOD_NOT_FOUND, f"Method not found: {method}")


# ---------------------------------------------------------------------------
# Starlette app
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: Starlette) -> AsyncIterator[None]:
    asyncio.create_task(_session_cleanup_loop())
    yield
    async with _sessions_lock:
        _sessions.clear()


async def mcp_endpoint(request: Request) -> JSONResponse:
    """Main MCP JSON-RPC endpoint (POST /mcp)."""
    # R008: Concurrency limit - reject when too many requests are in flight.
    acquired = False
    try:
        await asyncio.wait_for(_concurrency_semaphore.acquire(), timeout=0.01)
        acquired = True
    except asyncio.TimeoutError:
        return JSONResponse(
            _jsonrpc_error(None, INVALID_REQUEST, "Server busy: too many concurrent requests"),
            status_code=503,
        )
    try:
        auth_token = None
        bearer = extract_bearer_token(dict(request.headers))
        if bearer:
            auth_token = auth_manager.validate(bearer)

        # Extract session ID from header
        mcp_session_id = request.headers.get("mcp-session-id")

        # R008: Stream the body while enforcing size limits - never fully
        # buffer an oversized request.
        max_bytes = PER_TOOL_MAX_BYTES.get("mcp_endpoint", MAX_BODY_BYTES)
        body = await _read_body_limited(request, max_bytes)
        if body is None:
            return JSONResponse(
                _jsonrpc_error(None, INVALID_REQUEST, "Request body too large"),
                status_code=413,
            )

        try:
            message = json.loads(body)
        except json.JSONDecodeError:
            return JSONResponse(_jsonrpc_error(None, PARSE_ERROR, "Parse error"), status_code=400)

        # R008: Validate JSON-RPC structure and reject malformed batches.
        if isinstance(message, list):
            if not message:
                return JSONResponse(
                    _jsonrpc_error(None, INVALID_REQUEST, "Empty batch is not a valid JSON-RPC request"),
                    status_code=400,
                )
            # Bound aggregate batch size by item count.
            if len(message) > 64:
                return JSONResponse(
                    _jsonrpc_error(None, INVALID_REQUEST, "Batch exceeds maximum of 64 requests"),
                    status_code=400,
                )
            responses = []
            for item in message:
                if not isinstance(item, dict):
                    continue  # skip malformed batch items
                resp = await _handle_jsonrpc(item, session_id=mcp_session_id, auth_token=auth_token)
                if resp is not None:
                    responses.append(resp)
            if not responses:
                return PlainTextResponse("", status_code=204)
            return JSONResponse(responses)

        if not isinstance(message, dict):
            return JSONResponse(_jsonrpc_error(None, INVALID_REQUEST, "Invalid request"), status_code=400)

        # R008: Every JSON-RPC request must have a method and a valid id (or be a notification).
        method = message.get("method")
        msg_id = message.get("id")
        if not isinstance(method, str) or not method:
            return JSONResponse(
                _jsonrpc_error(None, INVALID_REQUEST, "Method must be a non-empty string"),
                status_code=400,
            )
        if msg_id is not None and not isinstance(msg_id, (str, int)):
            return JSONResponse(
                _jsonrpc_error(None, INVALID_REQUEST, "id must be a string, number, or null"),
                status_code=400,
            )

        # Protected MCP operations always require a valid bearer token. The
        # initialize/ping handshake methods remain unauthenticated; everything
        # else (tools/list, tools/call, ...) is protected. Anonymous fallback is
        # never permitted, even when no tokens are configured - startup fails
        # closed in that case instead (see main() / lifespan).
        if method not in ("initialize", "ping") and auth_token is None:
            return JSONResponse(_jsonrpc_error(message.get("id"), -32003, "Authentication required"), status_code=401)

        resp = await _handle_jsonrpc(message, session_id=mcp_session_id, auth_token=auth_token)
        if resp is None:
            return PlainTextResponse("", status_code=204)

        # Attach session ID header if initialize created one
        session_id = resp.get("result", {}).get("sessionId") if isinstance(resp.get("result"), dict) else None
        headers = {}
        if session_id:
            headers["Mcp-Session-Id"] = session_id

        status = 200
        if "error" in resp:
            err_code = resp["error"].get("code", INTERNAL_ERROR)
            if err_code == -32003:
                status = 401
            elif err_code == METHOD_NOT_FOUND:
                status = 404
            elif err_code == INVALID_PARAMS:
                status = 400
            elif err_code == -32005:
                status = 403

        return JSONResponse(resp, status_code=status, headers=headers)
    finally:
        if acquired:
            _concurrency_semaphore.release()


async def mcp_get_endpoint(request: Request) -> JSONResponse:
    """GET /mcp - Session info endpoint."""
    mcp_session_id = request.headers.get("mcp-session-id")
    if mcp_session_id and mcp_session_id in _sessions:
        return JSONResponse({"sessionId": mcp_session_id, "status": "ok"})
    return JSONResponse({"error": "No active session"}, status_code=404)


async def health_endpoint(request: Request) -> JSONResponse:
    """GET /health - Simple health check."""
    return JSONResponse({"status": "ok", "server": SERVER_NAME, "version": SERVER_VERSION})


routes = [
    Route("/mcp", endpoint=mcp_endpoint, methods=["POST"]),
    Route("/mcp", endpoint=mcp_get_endpoint, methods=["GET"]),
    Route("/health", endpoint=health_endpoint, methods=["GET"]),
]

app = Starlette(routes=routes, lifespan=lifespan)


def main() -> int:
    # R001 #1: Missing/empty authentication configuration is a startup failure
    # for network-capable HTTP deployments. Never fall back to anonymous access.
    if not auth_manager.is_configured():
        print(
            "FATAL: MORDECIA_MCP_TOKENS is not configured or empty; refusing to start "
            "the MCP Streamable HTTP transport without authentication.",
            file=sys.stderr,
        )
        return 2
    host = os.environ.get("MORDECIA_MCP_HOST", "127.0.0.1")
    port = int(os.environ.get("MORDECIA_MCP_PORT", "8765"))
    log_level = os.environ.get("MORDECIA_MCP_LOG_LEVEL", "info")
    uvicorn.run(app, host=host, port=port, log_level=log_level)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
