"""Shared transport-independent tool registry for mordecai-plugin.

Defines one authoritative tool registry used by both the stdio MCP server
(mcp/server.py) and the Streamable HTTP MCP server (mcp/http_server.py).

Each tool entry specifies:
  name          - canonical MCP tool name
  aliases       - backward-compatible names that resolve to this tool
  description   - human-readable description for tool-selection guidance
  schema        - JSON Schema input definition
  handler       - handler function reference (set by server modules)
  permissions   - list of required permission strings
  risk          - risk classification: read, low_mutation, high_mutation,
                  destructive, remote_execution, device_operation,
                  home_automation
  approval      - whether explicit host approval is required before execution
  read_only     - whether the tool performs no state changes
  host_compatible - True if the tool works outside AndroidHarness
  result_contract - list of result envelope fields guaranteed
  annotations   - MCP tool annotations (readOnlyHint, destructiveHint,
                  idempotentHint, title)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class ToolEntry:
    name: str
    aliases: list[str] = field(default_factory=list)
    description: str = ""
    schema: dict[str, Any] = field(default_factory=dict)
    handler: Callable | None = None
    permissions: list[str] = field(default_factory=list)
    risk: str = "read"
    approval: bool = False
    read_only: bool = True
    host_compatible: bool = True
    result_contract: list[str] = field(
        default_factory=lambda: ["tool", "status", "checked_at", "summary", "evidence", "issues"]
    )
    annotations: dict[str, Any] = field(default_factory=dict)

    def is_deprecated(self) -> bool:
        return self.annotations.get("deprecated", False)


# ---------------------------------------------------------------------------
# Tool registry: canonical name -> ToolEntry
# ---------------------------------------------------------------------------

REGISTRY: dict[str, ToolEntry] = {}


def register(tool: ToolEntry) -> None:
    REGISTRY[tool.name] = tool


def get(name: str) -> ToolEntry | None:
    return REGISTRY.get(name)


def by_alias(alias: str) -> ToolEntry | None:
    """Resolve a backward-compatible alias to its canonical ToolEntry."""
    for tool in REGISTRY.values():
        if alias in tool.aliases:
            return tool
    return None


def list_all() -> list[ToolEntry]:
    return sorted(REGISTRY.values(), key=lambda t: t.name)


# ---------------------------------------------------------------------------
# MCP tool annotation helpers
# ---------------------------------------------------------------------------

def _annotations(
    *,
    title: str | None = None,
    readOnlyHint: bool = False,
    destructiveHint: bool = False,
    idempotentHint: bool = False,
    deprecated: bool = False,
) -> dict[str, Any]:
    result: dict[str, Any] = {}
    if title is not None:
        result["title"] = title
    if readOnlyHint:
        result["readOnlyHint"] = True
    if destructiveHint:
        result["destructiveHint"] = True
    if idempotentHint:
        result["idempotentHint"] = True
    if deprecated:
        result["deprecated"] = True
    return result


# ===========================================================================
# Register all canonical tools. Handler references are populated by the
# server modules (stdio and HTTP both import this registry).
# ===========================================================================

# --- Diagnostics (read-only, host_compatible) ---
register(ToolEntry(
    name="mordecai_health",
    aliases=[],
    description="GET /health on the Mordecai backend. Verified ONLY if HTTP 200 with status=ok; unreachable => blocked.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.diagnostics.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Mordecai Health", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_config",
    aliases=[],
    description="GET /api/status + /api/runtime/capabilities (secret-looking keys redacted). Reports runtime config exactly as served.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.diagnostics.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Mordecai Config", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_providers",
    aliases=[],
    description="GET provider-health, provider-registry, local-models, voice engines. Registration snapshots verbatim — NOT proof of live inference.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.diagnostics.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Provider Inventory", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_api_surface",
    aliases=[],
    description="GET /openapi.json and enumerate every operation the LIVE backend serves.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.diagnostics.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="API Surface", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_policy",
    aliases=[],
    description="GET /api/policy/audits (+report counts). Optional probe=true executes a real loopback /api/fetch that SSRF policy must deny.",
    schema={"type": "object", "properties": {"probe": {"type": "boolean"}}, "required": [], "additionalProperties": False},
    permissions=["mordecai.diagnostics.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Policy Audits", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_logs",
    aliases=[],
    description="GET /api/events, /api/proxy/logs, /api/runtime/latency — recent entries verbatim.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.diagnostics.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Logs", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_repo_tests",
    aliases=[],
    description="Local repo: git HEAD/branch/dirty, compileall (CI dirs), pytest --collect-only, optional test_docs_sync run.",
    schema={"type": "object", "properties": {"repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096}, "limit": {"type": "integer", "minimum": 1, "maximum": 100}}, "required": [], "additionalProperties": False},
    permissions=["mordecai.diagnostics.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Repository Tests", readOnlyHint=True, idempotentHint=True),
))

# --- Device engineering ---
register(ToolEntry(
    name="device_inventory",
    aliases=["mordecai_device_inventory"],
    description="Structured device inventory record: manufacturer, model, codename, API level, build fingerprint, bootloader, battery, storage, kernel, package presence. Read-only, no backend required.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.device.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Device Inventory", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="device_inspect",
    aliases=["mordecai_device_inspect"],
    description="Detailed read-only device inspection: identity, runtime state, memory, battery, storage, kernel, package presence.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.device.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Device Inspect", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="device_capabilities",
    aliases=["mordecai_device_capabilities"],
    description="Read-only capability detection: which device-control commands actually work on this host/device.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.device.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Device Capabilities", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="device_bootloader_status",
    aliases=["mordecai_device_bootloader_status"],
    description="Read-only bootloader state: bootloader version, OEM unlock support, ro.secure, ro.debuggable. Never attempts to unlock or modify.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.device.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Bootloader Status", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="device_root_status",
    aliases=["mordecai_device_root_status"],
    description="Read-only root status: uid, su binary presence, Magisk markers. Verified root only when uid=0; never attempts to obtain root.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.device.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Root Status", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="device_health_check",
    aliases=["mordecai_device_health_check"],
    description="Device-side health check: getprop/pm/logcat responsiveness, Mordecai app installation, no backend required.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.device.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Device Health", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="device_root_eligibility",
    aliases=["mordecai_device_root_eligibility"],
    description="Root feasibility assessment via the Mordecai backend (/api/android/root/assessment). Blocked when backend unreachable; never infers eligibility locally.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.device.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_annotations(title="Root Eligibility", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="device_compatibility_lookup",
    aliases=["mordecai_device_compatibility_lookup"],
    description="Local device compatibility registry lookup. Matches model, codename, fingerprint, or API level; reports UNKNOWN when no entry matches.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.device.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Device Compatibility", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="device_method_research",
    aliases=["mordecai_device_method_research"],
    description="Rooting method research via the Mordecai backend (/api/android/root/procedures). Blocked when backend unreachable; never fabricates methods.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.device.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_annotations(title="Method Research", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="device_operation_plan",
    aliases=["mordecai_device_operation_plan"],
    description="Generate a human-readable operation plan for a proposed device action. Calls GET /api/android/operation/plan. Returns blocked when backend unreachable — never fabricates plans or approvals.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.device.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_annotations(title="Operation Plan", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="device_operation_approve",
    aliases=["mordecai_device_operation_approve"],
    description="Approve or reject a pending device operation via POST /api/android/operation/approve. Requires explicit authorized=true.",
    schema={"type": "object", "properties": {"authorized": {"type": "boolean"}, "operation_id": {"type": "string", "minLength": 1, "maxLength": 128}}, "required": ["authorized"], "additionalProperties": False},
    permissions=["mordecai.device.write"],
    risk="high_mutation",
    approval=True,
    read_only=False,
    host_compatible=False,
    annotations=_annotations(title="Approve Device Operation", destructiveHint=True),
))

register(ToolEntry(
    name="device_operation_status",
    aliases=["mordecai_device_operation_status"],
    description="Get current status of an existing device operation via GET /api/android/operation/status.",
    schema={"type": "object", "properties": {"operation_id": {"type": "string", "minLength": 1, "maxLength": 128}}, "required": ["operation_id"], "additionalProperties": False},
    permissions=["mordecai.device.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_annotations(title="Operation Status", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="device_root_permissions",
    aliases=["mordecai_device_root_permissions"],
    description="List root-management permissions for the selected device via GET /api/android/root/permissions.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.device.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_annotations(title="Root Permissions", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="device_root_permission_revoke",
    aliases=["mordecai_device_root_permission_revoke"],
    description="Revoke a root permission for an application on the selected device via POST /api/android/root/permission/revoke. Requires authorized=true.",
    schema={"type": "object", "properties": {"authorized": {"type": "boolean"}, "permission_id": {"type": "string", "minLength": 1, "maxLength": 128}}, "required": ["authorized"], "additionalProperties": False},
    permissions=["mordecai.device.write"],
    risk="high_mutation",
    approval=True,
    read_only=False,
    host_compatible=False,
    annotations=_annotations(title="Revoke Root Permission", destructiveHint=True),
))

register(ToolEntry(
    name="device_backup_plan",
    aliases=["mordecai_device_backup_plan"],
    description="Build a backup plan for the selected device via GET /api/android/backup/plan.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.device.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_annotations(title="Backup Plan", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="device_backup_verify",
    aliases=["mordecai_device_backup_verify"],
    description="Verify a backup artifact hash/path after creation via POST /api/android/backup/verify.",
    schema={"type": "object", "properties": {"artifact_path": {"type": "string", "minLength": 1, "maxLength": 4096}, "sha256": {"type": "string", "minLength": 64, "maxLength": 64, "pattern": "^[0-9A-Fa-f]{64}$"}, "authorized": {"type": "boolean"}}, "required": ["artifact_path", "sha256"], "additionalProperties": False},
    permissions=["mordecai.device.write"],
    risk="low_mutation",
    approval=False,
    read_only=False,
    host_compatible=False,
    annotations=_annotations(title="Backup Verify", idempotentHint=True),
))

register(ToolEntry(
    name="device_recovery_assess",
    aliases=["mordecai_device_recovery_assess"],
    description="Assess recovery feasibility for a device in a boot-failure state via GET /api/android/recovery/assess.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.device.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_annotations(title="Recovery Assessment", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="device_recovery_plan",
    aliases=["mordecai_device_recovery_plan"],
    description="Generate a supported recovery plan for a matched device/firmware combo via GET /api/android/recovery/plan.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.device.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_annotations(title="Recovery Plan", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="device_connection_list",
    aliases=["mordecai_device_connection_list"],
    description="List connected Android devices (USB ADB, fastboot, network). Read-only.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.device.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Device Connections", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="device_connection_inspect",
    aliases=["mordecai_device_connection_inspect"],
    description="Inspect a single connection by serial number via GET /api/android/connection/inspect.",
    schema={"type": "object", "properties": {"serial": {"type": "string", "minLength": 1, "maxLength": 128}}, "required": ["serial"], "additionalProperties": False},
    permissions=["mordecai.device.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_annotations(title="Connection Inspect", readOnlyHint=True, idempotentHint=True),
))

# --- Repair planning ---
register(ToolEntry(
    name="mordecai_repair_plan",
    aliases=[],
    description="Runs the decisive checks itself and emits evidence-cited repair recommendations. Unmeasured areas are listed as insufficient evidence — never guessed.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.diagnostics.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Repair Plan", readOnlyHint=True, idempotentHint=True),
))

# --- Engineering tasks ---
register(ToolEntry(
    name="mordecai_engineering_create_task",
    aliases=[],
    description="Create a persistent Mordecai engineering task through the authenticated backend API.",
    schema={"type": "object", "properties": {"task_type": {"type": "string", "minLength": 1, "maxLength": 64}, "description": {"type": "string", "minLength": 1, "maxLength": 4096}}, "required": ["task_type", "description"], "additionalProperties": False},
    permissions=["mordecai.engineering.write"],
    risk="low_mutation",
    approval=True,
    read_only=False,
    host_compatible=False,
    annotations=_annotations(title="Create Engineering Task"),
))

register(ToolEntry(
    name="mordecai_engineering_run_task",
    aliases=[],
    description="Run a persistent engineering task through the backend.",
    schema={"type": "object", "properties": {"task_id": {"type": "string", "minLength": 1, "maxLength": 128}, "authorized": {"type": "boolean"}}, "required": ["task_id", "authorized"], "additionalProperties": False},
    permissions=["mordecai.engineering.write"],
    risk="high_mutation",
    approval=True,
    read_only=False,
    host_compatible=False,
    annotations=_annotations(title="Run Engineering Task"),
))

register(ToolEntry(
    name="mordecai_engineering_task_status",
    aliases=[],
    description="Retrieve persisted engineering task status.",
    schema={"type": "object", "properties": {"task_id": {"type": "string", "minLength": 1, "maxLength": 128}}, "required": ["task_id"], "additionalProperties": False},
    permissions=["mordecai.engineering.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_annotations(title="Task Status", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_engineering_task_events",
    aliases=[],
    description="Retrieve persisted engineering task events.",
    schema={"type": "object", "properties": {"task_id": {"type": "string", "minLength": 1, "maxLength": 128}}, "required": ["task_id"], "additionalProperties": False},
    permissions=["mordecai.engineering.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_annotations(title="Task Events", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_engineering_pause_task",
    aliases=[],
    description="Pause a persisted engineering task.",
    schema={"type": "object", "properties": {"task_id": {"type": "string", "minLength": 1, "maxLength": 128}, "authorized": {"type": "boolean"}}, "required": ["task_id", "authorized"], "additionalProperties": False},
    permissions=["mordecai.engineering.write"],
    risk="low_mutation",
    approval=True,
    read_only=False,
    host_compatible=False,
    annotations=_annotations(title="Pause Engineering Task"),
))

register(ToolEntry(
    name="mordecai_engineering_resume_task",
    aliases=[],
    description="Resume a persisted engineering task.",
    schema={"type": "object", "properties": {"task_id": {"type": "string", "minLength": 1, "maxLength": 128}, "authorized": {"type": "boolean"}}, "required": ["task_id", "authorized"], "additionalProperties": False},
    permissions=["mordecai.engineering.write"],
    risk="low_mutation",
    approval=True,
    read_only=False,
    host_compatible=False,
    annotations=_annotations(title="Resume Engineering Task"),
))

register(ToolEntry(
    name="mordecai_engineering_cancel_task",
    aliases=[],
    description="Cancel a persisted engineering task.",
    schema={"type": "object", "properties": {"task_id": {"type": "string", "minLength": 1, "maxLength": 128}, "authorized": {"type": "boolean"}}, "required": ["task_id", "authorized"], "additionalProperties": False},
    permissions=["mordecai.engineering.write"],
    risk="low_mutation",
    approval=True,
    read_only=False,
    host_compatible=False,
    annotations=_annotations(title="Cancel Engineering Task"),
))

register(ToolEntry(
    name="mordecai_engineering_verify_task",
    aliases=[],
    description="Execute the backend verification gate for a task.",
    schema={"type": "object", "properties": {"task_id": {"type": "string", "minLength": 1, "maxLength": 128}, "authorized": {"type": "boolean"}}, "required": ["task_id", "authorized"], "additionalProperties": False},
    permissions=["mordecai.engineering.read"],
    risk="read",
    approval=True,
    read_only=True,
    host_compatible=False,
    annotations=_annotations(title="Verify Task", readOnlyHint=True, idempotentHint=True),
))

# --- Repository intelligence ---
register(ToolEntry(
    name="mordecai_repo_summary",
    aliases=[],
    description="Retrieve repository index summary from Mordecai.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.repository.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_annotations(title="Repository Summary", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_repo_context",
    aliases=[],
    description="Retrieve budgeted repository context for a task.",
    schema={"type": "object", "properties": {"path": {"type": "string", "minLength": 1, "maxLength": 4096}}, "required": [], "additionalProperties": False},
    permissions=["mordecai.repository.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_annotations(title="Repository Context", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_repo_impact",
    aliases=[],
    description="Retrieve transitive change impact and mapped tests for a file.",
    schema={"type": "object", "properties": {"file": {"type": "string", "minLength": 1, "maxLength": 4096}}, "required": ["file"], "additionalProperties": False},
    permissions=["mordecai.repository.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_annotations(title="Repository Impact", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_repo_search",
    aliases=[],
    description="Search the located Mordecai checkout with bounded regex matches.",
    schema={"type": "object", "properties": {"pattern": {"type": "string", "minLength": 1, "maxLength": 1000}, "limit": {"type": "integer", "minimum": 1, "maximum": 100}}, "required": ["pattern"], "additionalProperties": False},
    permissions=["mordecai.repository.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Repository Search", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_repo_symbol_lookup",
    aliases=[],
    description="Lookup a bounded repository symbol/text match.",
    schema={"type": "object", "properties": {"symbol": {"type": "string", "minLength": 1, "maxLength": 256}}, "required": ["symbol"], "additionalProperties": False},
    permissions=["mordecai.repository.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Symbol Lookup", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_repo_test_discovery",
    aliases=[],
    description="Discover test_*.py modules in the located checkout.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.repository.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Test Discovery", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_repo_blast_radius",
    aliases=[],
    description="Retrieve a best-effort reverse-dependency blast radius with citations and heuristic confidence.",
    schema={"type": "object", "properties": {"file": {"type": "string", "minLength": 1, "maxLength": 4096}}, "required": ["file"], "additionalProperties": False},
    permissions=["mordecai.repository.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_annotations(title="Blast Radius", readOnlyHint=True, idempotentHint=True),
))

# --- Engineering stop switch ---
register(ToolEntry(
    name="mordecai_engineering_stop_status",
    aliases=[],
    description="Retrieve the global engineering execution stop-switch status.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.engineering.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_annotations(title="Stop Switch Status", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_engineering_stop",
    aliases=[],
    description="Activate the global engineering execution stop switch only when confirmed=true.",
    schema={"type": "object", "properties": {"confirmed": {"type": "boolean"}}, "required": ["confirmed"], "additionalProperties": False},
    permissions=["mordecai.engineering.write"],
    risk="high_mutation",
    approval=True,
    read_only=False,
    host_compatible=False,
    annotations=_annotations(title="Engineering Stop", destructiveHint=True),
))

register(ToolEntry(
    name="mordecai_engineering_resume",
    aliases=[],
    description="Clear the global engineering stop switch only when confirmed=true.",
    schema={"type": "object", "properties": {"confirmed": {"type": "boolean"}}, "required": ["confirmed"], "additionalProperties": False},
    permissions=["mordecai.engineering.write"],
    risk="high_mutation",
    approval=True,
    read_only=False,
    host_compatible=False,
    annotations=_annotations(title="Engineering Resume"),
))

# --- File operations ---
register(ToolEntry(
    name="mordecai_get_diff",
    aliases=["mordecai_get_file_changes"],
    description="Retrieve the local git working-tree diff.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.repository.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Get Diff", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_review_patch",
    aliases=[],
    description="Retrieve a diff for human review; no patch is applied.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.repository.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Review Patch", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_read_file",
    aliases=[],
    description="Read a file from the workspace (UTF-8, bounded size).",
    schema={"type": "object", "properties": {"path": {"type": "string", "minLength": 1, "maxLength": 4096}}, "required": ["path"], "additionalProperties": False},
    permissions=["mordecai.repository.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Read File", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_write_file",
    aliases=[],
    description="Create or modify a file in the workspace. Requires authorized=true.",
    schema={"type": "object", "properties": {"path": {"type": "string", "minLength": 1, "maxLength": 4096}, "content": {"type": "string"}, "authorized": {"type": "boolean"}}, "required": ["path", "content", "authorized"], "additionalProperties": False},
    permissions=["mordecai.repository.write"],
    risk="low_mutation",
    approval=True,
    read_only=False,
    host_compatible=True,
    annotations=_annotations(title="Write File"),
))

register(ToolEntry(
    name="mordecai_delete_file",
    aliases=[],
    description="Delete a file from the workspace. Requires authorized=true.",
    schema={"type": "object", "properties": {"path": {"type": "string", "minLength": 1, "maxLength": 4096}, "authorized": {"type": "boolean"}}, "required": ["path", "authorized"], "additionalProperties": False},
    permissions=["mordecai.repository.write"],
    risk="destructive",
    approval=True,
    read_only=False,
    host_compatible=True,
    annotations=_annotations(title="Delete File", destructiveHint=True),
))

register(ToolEntry(
    name="mordecai_rename_file",
    aliases=[],
    description="Rename a file within the workspace. Requires authorized=true.",
    schema={"type": "object", "properties": {"source": {"type": "string", "minLength": 1, "maxLength": 4096}, "destination": {"type": "string", "minLength": 1, "maxLength": 4096}, "authorized": {"type": "boolean"}}, "required": ["source", "destination", "authorized"], "additionalProperties": False},
    permissions=["mordecai.repository.write"],
    risk="low_mutation",
    approval=True,
    read_only=False,
    host_compatible=True,
    annotations=_annotations(title="Rename File"),
))

# --- Git operations ---
register(ToolEntry(
    name="mordecai_git_status",
    aliases=[],
    description="Git working-tree status, branch, remote, and ahead/behind.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.git.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Git Status", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_git_branch",
    aliases=[],
    description="Git branch list, current branch, and remotes.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.git.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Git Branch", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_git_log",
    aliases=[],
    description="Git commit history with hash, subject, author, date.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.git.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Git Log", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_git_commit",
    aliases=[],
    description="Stage and commit changes. Requires authorized=true. Never force-push by default.",
    schema={"type": "object", "properties": {"message": {"type": "string", "minLength": 1, "maxLength": 1000}, "authorized": {"type": "boolean"}}, "required": ["message", "authorized"], "additionalProperties": False},
    permissions=["mordecai.git.write"],
    risk="high_mutation",
    approval=True,
    read_only=False,
    host_compatible=True,
    annotations=_annotations(title="Git Commit"),
))

register(ToolEntry(
    name="mordecai_git_push",
    aliases=[],
    description="Push to a remote. Requires authorized=true. Never force-push by default.",
    schema={"type": "object", "properties": {"authorized": {"type": "boolean"}, "remote": {"type": "string", "minLength": 1, "maxLength": 64}, "branch": {"type": "string", "minLength": 1, "maxLength": 128}}, "required": ["authorized"], "additionalProperties": False},
    permissions=["mordecai.git.write"],
    risk="high_mutation",
    approval=True,
    read_only=False,
    host_compatible=True,
    annotations=_annotations(title="Git Push"),
))

# --- Patch operations ---
register(ToolEntry(
    name="mordecai_apply_patch",
    aliases=[],
    description="Apply a unified diff patch. Requires authorized=true.",
    schema={"type": "object", "properties": {"patch": {"type": "string", "minLength": 1}, "authorized": {"type": "boolean"}}, "required": ["patch", "authorized"], "additionalProperties": False},
    permissions=["mordecai.repository.write"],
    risk="high_mutation",
    approval=True,
    read_only=False,
    host_compatible=True,
    annotations=_annotations(title="Apply Patch"),
))

register(ToolEntry(
    name="mordecai_rollback_file",
    aliases=[],
    description="Rollback one durable task snapshot through the authorized backend route.",
    schema={"type": "object", "properties": {"task_id": {"type": "string", "minLength": 1, "maxLength": 128}, "authorized": {"type": "boolean"}}, "required": ["task_id", "authorized"], "additionalProperties": False},
    permissions=["mordecai.repository.write"],
    risk="high_mutation",
    approval=True,
    read_only=False,
    host_compatible=False,
    annotations=_annotations(title="Rollback File", destructiveHint=True),
))

register(ToolEntry(
    name="mordecai_get_verification_evidence",
    aliases=[],
    description="Retrieve task verification event evidence.",
    schema={"type": "object", "properties": {"task_id": {"type": "string", "minLength": 1, "maxLength": 128}}, "required": ["task_id"], "additionalProperties": False},
    permissions=["mordecai.engineering.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_annotations(title="Verification Evidence", readOnlyHint=True, idempotentHint=True),
))

# --- Security & research ---
register(ToolEntry(
    name="mordecai_samsung_firmware_reference",
    aliases=[],
    description="Perform read-only Samsung model/build reference lookup; no exploit or firmware operation.",
    schema={"type": "object", "properties": {"model": {"type": "string", "minLength": 1, "maxLength": 32}, "incremental_build": {"type": "string", "minLength": 1, "maxLength": 64}, "repository": {"type": "string", "minLength": 1, "maxLength": 128}}, "required": [], "additionalProperties": False},
    permissions=["mordecai.security.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_annotations(title="Samsung Firmware Reference", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_vulnerability_cve_lookup",
    aliases=[],
    description="Perform opt-in read-only public NVD CVE lookup through backend policy; no exploitability or payload claim.",
    schema={"type": "object", "properties": {"cve_id": {"type": "string", "minLength": 5, "maxLength": 64, "pattern": "^CVE-[0-9]{4}-[0-9]{4,}$"}, "opt_in": {"type": "boolean", "description": "Explicitly permit this online NVD lookup."}}, "required": ["cve_id"], "additionalProperties": False},
    permissions=["mordecai.security.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_annotations(title="CVE Lookup", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_vulnerability_assessment",
    aliases=[],
    description="Assess exact-device advisory applicability without claiming exploitability.",
    schema={"type": "object", "properties": {"device_profile": {"type": "object"}, "advisories": {"type": "array", "items": {"type": "object"}}}, "required": ["device_profile"], "additionalProperties": False},
    permissions=["mordecai.security.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_annotations(title="Vulnerability Assessment", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_root_assessment",
    aliases=[],
    description="Perform read-only root and recovery assessment through the backend.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.security.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_annotations(title="Root Assessment", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_root_platform_tools",
    aliases=[],
    description="Discover adb/fastboot availability and connected fastboot serials; no mutation.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.security.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Root Platform Tools", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_root_procedures",
    aliases=[],
    description="Retrieve the exact root and unlock procedure registry; disabled procedures remain blocked.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.security.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_annotations(title="Root Procedures", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_root_artifact_verify",
    aliases=[],
    description="Verify a staged firmware or boot artifact against an explicit SHA-256; no flashing.",
    schema={"type": "object", "properties": {"artifact_path": {"type": "string", "minLength": 1, "maxLength": 4096}, "sha256": {"type": "string", "minLength": 64, "maxLength": 64, "pattern": "^[0-9A-Fa-f]{64}$"}}, "required": ["artifact_path", "sha256"], "additionalProperties": False},
    permissions=["mordecai.security.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_annotations(title="Root Artifact Verify", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_resource_leases",
    aliases=[],
    description="Retrieve active terminal/browser/APK/debugger resource leases.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.security.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_annotations(title="Resource Leases", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_browser_authorize_target",
    aliases=[],
    description="Validate a browser page/file target against an explicit origin or file scope.",
    schema={"type": "object", "properties": {"url": {"type": "string", "minLength": 1, "maxLength": 4096}, "target_type": {"type": "string", "enum": ["page"]}, "allowed_origins": {"type": "array", "items": {"type": "string", "maxLength": 2048}}, "allowed_file_paths": {"type": "array", "items": {"type": "string", "maxLength": 4096}}}, "required": ["url", "target_type"], "additionalProperties": False},
    permissions=["mordecai.security.write"],
    risk="low_mutation",
    approval=True,
    read_only=False,
    host_compatible=False,
    annotations=_annotations(title="Browser Authorize Target"),
))

# --- APK engineering ---
register(ToolEntry(
    name="mordecai_apktool_search",
    aliases=[],
    description="Search a decoded workspace-confined apktool project without arbitrary shell execution.",
    schema={"type": "object", "properties": {"project": {"type": "string", "minLength": 1, "maxLength": 4096}, "pattern": {"type": "string", "minLength": 1, "maxLength": 1000}, "offset": {"type": "integer", "minimum": 0, "maximum": 1000000}, "count": {"type": "integer", "minimum": 0, "maximum": 10000}}, "required": ["project", "pattern"], "additionalProperties": False},
    permissions=["mordecai.apk.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="APKTool Search", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_apktool_method_context",
    aliases=[],
    description="Read bounded Smali method context and invocation evidence without executing or modifying it.",
    schema={"type": "object", "properties": {"project": {"type": "string", "minLength": 1, "maxLength": 4096}, "smali_file": {"type": "string", "minLength": 1, "maxLength": 4096}, "signature": {"type": "string", "minLength": 1, "maxLength": 512}}, "required": ["project", "smali_file", "signature"], "additionalProperties": False},
    permissions=["mordecai.apk.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="APKTool Method Context", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_android_environment",
    aliases=[],
    description="Inspect JDK, Android SDK, Gradle wrapper and local tool availability through the backend.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.android.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Android Environment", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_android_project_detect",
    aliases=[],
    description="Detect Android Gradle project metadata through the backend.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.android.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Android Project Detect", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_android_gradle_build",
    aliases=[],
    description="Execute an authorized Android shell debug Gradle build and return actual command evidence.",
    schema={"type": "object", "properties": {"authorized": {"type": "boolean"}, "timeout_seconds": {"type": "integer", "minimum": 30, "maximum": 3600}}, "required": ["authorized"], "additionalProperties": False},
    permissions=["mordecai.android.write"],
    risk="high_mutation",
    approval=True,
    read_only=False,
    host_compatible=False,
    annotations=_annotations(title="Gradle Build"),
))

register(ToolEntry(
    name="mordecai_android_gradle_test",
    aliases=[],
    description="Execute an authorized Android shell unit test task and return actual command evidence.",
    schema={"type": "object", "properties": {"authorized": {"type": "boolean"}, "timeout_seconds": {"type": "integer", "minimum": 30, "maximum": 3600}}, "required": ["authorized"], "additionalProperties": False},
    permissions=["mordecai.android.write"],
    risk="high_mutation",
    approval=True,
    read_only=False,
    host_compatible=False,
    annotations=_annotations(title="Gradle Test"),
))

register(ToolEntry(
    name="mordecai_android_apk_inspect",
    aliases=[],
    description="Inspect an APK using available aapt2 and return actual command evidence.",
    schema={"type": "object", "properties": {"apk_path": {"type": "string", "minLength": 1, "maxLength": 4096}}, "required": ["apk_path"], "additionalProperties": False},
    permissions=["mordecai.apk.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="APK Inspect", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_apk_decode",
    aliases=[],
    description="Decode an APK using apktool. Requires authorized=true.",
    schema={"type": "object", "properties": {"apk_path": {"type": "string", "minLength": 1, "maxLength": 4096}, "output": {"type": "string", "minLength": 1, "maxLength": 4096}, "authorized": {"type": "boolean"}}, "required": ["apk_path", "output", "authorized"], "additionalProperties": False},
    permissions=["mordecai.apk.write"],
    risk="low_mutation",
    approval=True,
    read_only=False,
    host_compatible=True,
    annotations=_annotations(title="APK Decode"),
))

register(ToolEntry(
    name="mordecai_apk_rebuild",
    aliases=[],
    description="Rebuild a decoded APK project using apktool. Requires authorized=true.",
    schema={"type": "object", "properties": {"project": {"type": "string", "minLength": 1, "maxLength": 4096}, "output": {"type": "string", "minLength": 1, "maxLength": 4096}, "authorized": {"type": "boolean"}}, "required": ["project", "output", "authorized"], "additionalProperties": False},
    permissions=["mordecai.apk.write"],
    risk="low_mutation",
    approval=True,
    read_only=False,
    host_compatible=True,
    annotations=_annotations(title="APK Rebuild"),
))

register(ToolEntry(
    name="mordecai_apk_inspect_project",
    aliases=[],
    description="Inspect a decoded apktool project directory.",
    schema={"type": "object", "properties": {"project": {"type": "string", "minLength": 1, "maxLength": 4096}}, "required": ["project"], "additionalProperties": False},
    permissions=["mordecai.apk.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="APK Project Inspect", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_apk_signing_verify",
    aliases=[],
    description="Verify an APK artifact against an explicit SHA-256 through the backend artifact verifier.",
    schema={"type": "object", "properties": {"apk_path": {"type": "string", "minLength": 1, "maxLength": 4096}, "sha256": {"type": "string", "minLength": 64, "maxLength": 64, "pattern": "^[0-9A-Fa-f]{64}$"}}, "required": ["apk_path", "sha256"], "additionalProperties": False},
    permissions=["mordecai.apk.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_annotations(title="APK Signing Verify", readOnlyHint=True, idempotentHint=True),
))

# --- Toolchain ---
register(ToolEntry(
    name="mordecai_toolchain_detect",
    aliases=[],
    description="Detect available development toolchains on the local system (JDK, Gradle, Python, Node, Flutter, Rust, Go, C/C++, Git, Android tools).",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.diagnostics.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Toolchain Detect", readOnlyHint=True, idempotentHint=True),
))

# --- Android ADB/APK ---
register(ToolEntry(
    name="mordecai_android_adb_devices",
    aliases=[],
    description="List authorized adb devices and their serial state through the backend.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.android.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_annotations(title="ADB Devices", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_android_apk_install",
    aliases=[],
    description="Install an authorized APK on an authorized adb target.",
    schema={"type": "object", "properties": {"authorized": {"type": "boolean"}, "apk_path": {"type": "string", "minLength": 1, "maxLength": 4096}, "serial": {"type": "string", "minLength": 1, "maxLength": 128}}, "required": ["authorized", "apk_path"], "additionalProperties": False},
    permissions=["mordecai.android.write"],
    risk="high_mutation",
    approval=True,
    read_only=False,
    host_compatible=False,
    annotations=_annotations(title="APK Install", destructiveHint=True),
))

register(ToolEntry(
    name="mordecai_android_app_launch",
    aliases=[],
    description="Launch an authorized Android package on an authorized adb target.",
    schema={"type": "object", "properties": {"authorized": {"type": "boolean"}, "package": {"type": "string", "minLength": 1, "maxLength": 256}, "serial": {"type": "string", "minLength": 1, "maxLength": 128}}, "required": ["authorized", "package"], "additionalProperties": False},
    permissions=["mordecai.android.write"],
    risk="high_mutation",
    approval=True,
    read_only=False,
    host_compatible=False,
    annotations=_annotations(title="App Launch"),
))

register(ToolEntry(
    name="mordecai_android_logcat",
    aliases=[],
    description="Retrieve bounded adb logcat output; package filtering is optional.",
    schema={"type": "object", "properties": {"serial": {"type": "string", "minLength": 1, "maxLength": 128}, "lines": {"type": "integer", "minimum": 1, "maximum": 5000}, "package": {"type": "string", "minLength": 1, "maxLength": 256}}, "required": [], "additionalProperties": False},
    permissions=["mordecai.android.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_annotations(title="Android Logcat", readOnlyHint=True, idempotentHint=True),
))

# --- Providers ---
register(ToolEntry(
    name="mordecai_provider_list",
    aliases=[],
    description="Retrieve the live provider inventory and routing profiles.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.provider.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_annotations(title="Provider List", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_provider_health",
    aliases=[],
    description="Retrieve provider health snapshots; registration is not inference proof.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.provider.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_annotations(title="Provider Health", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_provider_capabilities",
    aliases=[],
    description="Retrieve backend capability metadata.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.provider.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_annotations(title="Provider Capabilities", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_provider_execution_probe",
    aliases=[],
    description="Execute a real provider probe only with authorized=true.",
    schema={"type": "object", "properties": {"provider": {"type": "string", "minLength": 1, "maxLength": 128}, "model": {"type": "string", "minLength": 1, "maxLength": 128}, "authorized": {"type": "boolean"}}, "required": ["provider", "model", "authorized"], "additionalProperties": False},
    permissions=["mordecai.provider.write"],
    risk="high_mutation",
    approval=True,
    read_only=False,
    host_compatible=False,
    annotations=_annotations(title="Provider Execution Probe"),
))

register(ToolEntry(
    name="mordecai_model_resource_fit",
    aliases=[],
    description="Retrieve local-model resource metadata for fit assessment.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.provider.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Model Resource Fit", readOnlyHint=True, idempotentHint=True),
))

# --- Plugin & workers ---
register(ToolEntry(
    name="mordecai_skills_catalog",
    aliases=[],
    description="Retrieve discovered enabled skills from bundled, user and project roots.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.plugin.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Skills Catalogue", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_plugin_runtime",
    aliases=[],
    description="Retrieve hash-pinned local plugin discovery and approval state.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.plugin.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Plugin Runtime", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_plugin_archive_install",
    aliases=[],
    description="Install a workspace-contained ZIP plugin archive only with explicit authorization.",
    schema={"type": "object", "properties": {"archive_path": {"type": "string", "minLength": 1, "maxLength": 4096}, "authorized": {"type": "boolean"}}, "required": ["archive_path", "authorized"], "additionalProperties": False},
    permissions=["mordecai.plugin.write"],
    risk="high_mutation",
    approval=True,
    read_only=False,
    host_compatible=True,
    annotations=_annotations(title="Plugin Archive Install"),
))

register(ToolEntry(
    name="mordecai_measured_models",
    aliases=[],
    description="Probe configured provider model endpoints; never report registration as inference.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.provider.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_annotations(title="Measured Models", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_remote_workers",
    aliases=[],
    description="Discover loopback/LAN Mordecai workers without pairing or executing tasks.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.remote.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_annotations(title="Remote Workers", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_remote_pair",
    aliases=[],
    description="Pair a loopback or pinned HTTPS Mordecai worker only with explicit authorization.",
    schema={"type": "object", "properties": {"authorized": {"type": "boolean"}, "worker_id": {"type": "string", "minLength": 1, "maxLength": 128}}, "required": ["authorized"], "additionalProperties": False},
    permissions=["mordecai.remote.write"],
    risk="high_mutation",
    approval=True,
    read_only=False,
    host_compatible=False,
    annotations=_annotations(title="Remote Pair"),
))

register(ToolEntry(
    name="mordecai_remote_status",
    aliases=[],
    description="Retrieve status for an owned remote engineering task.",
    schema={"type": "object", "properties": {"task_id": {"type": "string", "minLength": 1, "maxLength": 128}}, "required": ["task_id"], "additionalProperties": False},
    permissions=["mordecai.remote.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_annotations(title="Remote Status", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_remote_submit_task",
    aliases=[],
    description="Submit an engineering task to a paired worker with idempotency support.",
    schema={"type": "object", "properties": {"authorized": {"type": "boolean"}, "task_id": {"type": "string", "minLength": 1, "maxLength": 128}}, "required": ["authorized", "task_id"], "additionalProperties": False},
    permissions=["mordecai.remote.write"],
    risk="high_mutation",
    approval=True,
    read_only=False,
    host_compatible=False,
    annotations=_annotations(title="Remote Submit Task"),
))

register(ToolEntry(
    name="mordecai_remote_cancel_task",
    aliases=[],
    description="Cancel an owned remote task only with explicit authorization.",
    schema={"type": "object", "properties": {"authorized": {"type": "boolean"}, "task_id": {"type": "string", "minLength": 1, "maxLength": 128}}, "required": ["authorized", "task_id"], "additionalProperties": False},
    permissions=["mordecai.remote.write"],
    risk="high_mutation",
    approval=True,
    read_only=False,
    host_compatible=False,
    annotations=_annotations(title="Remote Cancel Task"),
))

register(ToolEntry(
    name="mordecai_remote_revoke",
    aliases=[],
    description="Revoke a paired worker only with explicit authorization.",
    schema={"type": "object", "properties": {"authorized": {"type": "boolean"}, "worker_id": {"type": "string", "minLength": 1, "maxLength": 128}}, "required": ["authorized", "worker_id"], "additionalProperties": False},
    permissions=["mordecai.remote.write"],
    risk="high_mutation",
    approval=True,
    read_only=False,
    host_compatible=False,
    annotations=_annotations(title="Remote Revoke"),
))

# --- Home automation ---
register(ToolEntry(
    name="home.list_entities",
    aliases=["mordecai_home_list_entities"],
    description="List allowlisted Home Assistant and Philips Hue entities. Read-only.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["home.automation.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_annotations(title="List Home Entities", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="home.list_scenes",
    aliases=["mordecai_home_list_scenes"],
    description="List allowlisted Home Assistant scenes and Philips Hue scenes. Read-only.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["home.automation.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_annotations(title="List Home Scenes", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="home.toggle_light",
    aliases=["mordecai_home_toggle_light"],
    description="Toggle an allowlisted light entity on or off. Requires explicit confirmation and host authorization.",
    schema={"type": "object", "properties": {"entity_id": {"type": "string", "minLength": 1, "maxLength": 256}, "confirm": {"type": "boolean"}}, "required": ["entity_id", "confirm"], "additionalProperties": False},
    permissions=["home.automation.write"],
    risk="home_automation",
    approval=True,
    read_only=False,
    host_compatible=False,
    annotations=_annotations(title="Toggle Light", destructiveHint=True),
))

register(ToolEntry(
    name="home.activate_scene",
    aliases=["mordecai_home_activate_scene"],
    description="Activate an allowlisted Home Assistant or Philips Hue scene. Requires explicit confirmation and host authorization.",
    schema={"type": "object", "properties": {"scene_id": {"type": "string", "minLength": 1, "maxLength": 256}, "confirm": {"type": "boolean"}}, "required": ["scene_id", "confirm"], "additionalProperties": False},
    permissions=["home.automation.write"],
    risk="home_automation",
    approval=True,
    read_only=False,
    host_compatible=False,
    annotations=_annotations(title="Activate Scene"),
))

# --- Personality tools ---
register(ToolEntry(
    name="mordecai_personality_get",
    aliases=[],
    description="Retrieve the current personality configuration for a character profile.",
    schema={"type": "object", "properties": {"profile": {"type": "string", "enum": ["mordecai", "morticia"]}}, "required": [], "additionalProperties": False},
    permissions=["mordecai.personality.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_annotations(title="Personality Get", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_personality_list_profiles",
    aliases=[],
    description="List available character profiles (mordecai, morticia).",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.personality.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_annotations(title="Personality List Profiles", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_personality_update",
    aliases=[],
    description="Update personality settings for a character profile.",
    schema={"type": "object", "properties": {"profile": {"type": "string", "enum": ["mordecai", "morticia"]}, "settings": {"type": "object"}}, "required": ["profile", "settings"], "additionalProperties": False},
    permissions=["mordecai.personality.write"],
    risk="low_mutation",
    approval=False,
    read_only=False,
    host_compatible=False,
    annotations=_annotations(title="Personality Update"),
))

register(ToolEntry(
    name="mordecai_personality_set_mode",
    aliases=[],
    description="Set the active personality mode for a character profile.",
    schema={"type": "object", "properties": {"profile": {"type": "string", "enum": ["mordecai", "morticia"]}, "mode": {"type": "string", "minLength": 1, "maxLength": 64}}, "required": ["profile", "mode"], "additionalProperties": False},
    permissions=["mordecai.personality.write"],
    risk="low_mutation",
    approval=False,
    read_only=False,
    host_compatible=False,
    annotations=_annotations(title="Personality Set Mode"),
))

register(ToolEntry(
    name="mordecai_personality_get_vocabulary",
    aliases=[],
    description="Retrieve the profanity vocabulary configuration for a character profile.",
    schema={"type": "object", "properties": {"profile": {"type": "string", "enum": ["mordecai", "morticia"]}}, "required": [], "additionalProperties": False},
    permissions=["mordecai.personality.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_annotations(title="Personality Get Vocabulary", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_personality_update_vocabulary",
    aliases=[],
    description="Update the profanity vocabulary configuration for a character profile.",
    schema={"type": "object", "properties": {"profile": {"type": "string", "enum": ["mordecai", "morticia"]}, "vocabulary": {"type": "object"}}, "required": ["profile", "vocabulary"], "additionalProperties": False},
    permissions=["mordecai.personality.write"],
    risk="low_mutation",
    approval=False,
    read_only=False,
    host_compatible=False,
    annotations=_annotations(title="Personality Update Vocabulary"),
))

register(ToolEntry(
    name="mordecai_personality_add_term",
    aliases=[],
    description="Add a custom word or phrase to a character's profanity vocabulary.",
    schema={"type": "object", "properties": {"profile": {"type": "string", "enum": ["mordecai", "morticia"]}, "term": {"type": "string", "minLength": 1, "maxLength": 128}, "type": {"type": "string", "enum": ["word", "phrase"]}, "category": {"type": "string", "minLength": 1, "maxLength": 32}, "enabled": {"type": "boolean"}}, "required": ["profile", "term", "type", "category", "enabled"], "additionalProperties": False},
    permissions=["mordecai.personality.write"],
    risk="low_mutation",
    approval=False,
    read_only=False,
    host_compatible=False,
    annotations=_annotations(title="Personality Add Term"),
))

register(ToolEntry(
    name="mordecai_personality_remove_term",
    aliases=[],
    description="Remove a term from a character's profanity vocabulary.",
    schema={"type": "object", "properties": {"profile": {"type": "string", "enum": ["mordecai", "morticia"]}, "term": {"type": "string", "minLength": 1, "maxLength": 128}}, "required": ["profile", "term"], "additionalProperties": False},
    permissions=["mordecai.personality.write"],
    risk="low_mutation",
    approval=False,
    read_only=False,
    host_compatible=False,
    annotations=_annotations(title="Personality Remove Term"),
))

register(ToolEntry(
    name="mordecai_personality_reset",
    aliases=[],
    description="Reset a character's personality configuration to a named preset.",
    schema={"type": "object", "properties": {"profile": {"type": "string", "enum": ["mordecai", "morticia"]}, "preset": {"type": "string", "minLength": 1, "maxLength": 64}}, "required": ["profile", "preset"], "additionalProperties": False},
    permissions=["mordecai.personality.write"],
    risk="low_mutation",
    approval=False,
    read_only=False,
    host_compatible=False,
    annotations=_annotations(title="Personality Reset"),
))

# ---------------------------------------------------------------------------
# Deprecated alias map: old short names -> canonical names
# These names existed pre-registry and are kept for backward compatibility.
# ---------------------------------------------------------------------------

DEPRECATED_ALIASES: dict[str, str] = {
    "device_inventory": "device_inventory",
    "device_inspect": "device_inspect",
    "device_capabilities": "device_capabilities",
    "device_bootloader_status": "device_bootloader_status",
    "device_root_status": "device_root_status",
}

__all__ = ["REGISTRY", "ToolEntry", "register", "get", "by_alias", "list_all", "DEPRECATED_ALIASES"]
