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
  personality: dict - personality configuration schema for the tool (optional)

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
    personality: dict[str, Any] = field(default_factory=dict)

    def is_deprecated(self) -> bool:
        return self.annotations.get("deprecated", False)


# ---------------------------------------------------------------------------
# Tool registry: canonical name -> ToolEntry
# ---------------------------------------------------------------------------

REGISTRY: dict[str, ToolEntry] = {}

# Planned capabilities remain documented but are not advertised until a real
# handler exists in the plugin and backend. This prevents placeholder tools
# from reaching the model while retaining migration visibility.
DISABLED_TOOL_NAMES = frozenset({
    "home.activate_scene", "home.list_entities", "home.list_scenes", "home.toggle_light",
    "mordecai_personality_add_term", "mordecai_personality_get",
    "mordecai_personality_get_vocabulary", "mordecai_personality_list_profiles",
    "mordecai_personality_remove_term", "mordecai_personality_reset",
    "mordecai_personality_set_mode", "mordecai_personality_update",
    "mordecai_personality_update_vocabulary",
})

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
    return sorted(
        (tool for tool in REGISTRY.values() if tool.name not in DISABLED_TOOL_NAMES),
        key=lambda t: t.name,
    )


def sync_schemas(schemas: dict[str, dict[str, Any]]) -> None:
    """Bind transport schemas into the shared registry before serving requests.

    The stdio implementation still owns legacy handler validation definitions;
    this function makes the loaded registry the single schema surface consumed
    by both transports and keeps drift observable in the manifest audit.
    """
    for name, schema in schemas.items():
        entry = REGISTRY.get(name)
        if entry is not None:
            entry.schema = schema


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
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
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
    description="Local repo: git HEAD/branch/dirty, compileall (CI dirs), pytest --collect-only, optional test_docs_sync run. Missing deps => explicit evidence, not a pass.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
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
    schema={"type": "object", "properties": {"artifact_path": {"type": "string", "minLength": 1, "maxLength": 4096}, "sha256": {"type": "string", "minLength": 64, "maxLength": 64, "pattern": "^[0-9A-Fa-f]{64}$"}}, "required": ["artifact_path", "sha256"], "additionalProperties": False},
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
    annotations=_annotations(title="App Launch", readOnlyHint=True, idempotentHint=True),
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
    annotations=_annotations(title="Provider Execution Probe", destructiveHint=True),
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
    name="mordecai_plugin_manifest_audit",
    aliases=[],
    description="Compare registry-backed tool availability and schemas across the plugin transport implementation.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.plugin.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Plugin Manifest Audit", readOnlyHint=True, idempotentHint=True),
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
    annotations=_annotations(title="Plugin Archive Install", destructiveHint=True),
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
    annotations=_annotations(title="Remote Pair", destructiveHint=True),
))

register(ToolEntry(
    name="mordecai_remote_status",
    aliases=[],
    description="Retrieve status for an owned remote engineering task.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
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
    annotations=_annotations(title="Remote Submit Task", readOnlyHint=True, idempotentHint=True),
))

register(ToolEntry(
    name="mordecai_remote_cancel_task",
    aliases=[],
    description="Cancel an owned remote task only with explicit authorization.",
    schema={"type": "object", "properties": {"authorized": {"type": "boolean"}, "task_id": {"type": "string", "minLength": 1, "maxLength": 128}}, "required": ["authorized", "task_id"], "additionalProperties": False},
    permissions=["mordecai.remote_write"],
    risk="high_mutation",
    approval=True,
    read_only=False,
    host_compatible=False,
    annotations=_annotations(title="Remote Cancel Task", destructiveHint=True),
))

register(ToolEntry(
    name="mordecai_remote_revoke",
    aliases=[],
    description="Revoke a paired worker only with explicit authorization.",
    schema={"type": "object", "properties": {"authorized": {"type": "boolean"}, "worker_id": {"type": "string", "minLength": 1, "maxLength": 128}}, "required": ["authorized", "worker_id"], "additionalProperties": False},
    permissions=["mordecai.remote_write"],
    risk="high_mutation",
    approval=True,
    read_only=False,
    host_compatible=False,
    annotations=_annotations(title="Remote Revoke", destructiveHint=True),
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
    annotations=_annotations(title="Activate Scene", destructiveHint=True),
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
    personality={
        "profile": {"type": "string", "enum": ["mordecai", "morticia"]},
        "settings": {
            "type": "object",
            "properties": {
                "sass": {"type": "integer", "minimum": 0, "maximum": 10},
                "sarcasm": {"type": "integer", "minimum": 0, "maximum": 10},
                "humour": {"type": "integer", "minimum": 0, "maximum": 10},
                "warmth": {"type": "integer", "minimum": 0, "maximum": 10},
                "directness": {"type": "integer", "minimum": 0, "maximum": 10},
                "formality": {"type": "integer", "minimum": 0, "maximum": 10},
                "profanity": {"type": "boolean"},
                "profanity_intensity": {"type": "string", "enum": ["mild", "moderate", "strong", "strongest"]},
                "catchphrase_frequency": {"type": "integer", "minimum": 0, "maximum": 10},
                "response_length": {"type": "string", "enum": ["concise", "conversational", "verbose"]},
                "task_seriousness": {"type": "string", "enum": ["suppressed", "moderate", "strong"]},
                "voice_expressiveness": {"type": "string", "enum": ["minimal", "moderate", "animated"]}
            },
            "required": ["profile"]
        },
        "vocabulary": {
            "type": "object",
            "properties": {
                "enabled": {"type": "boolean"},
                "intensity": {"type": "string", "enum": ["mild", "moderate", "strong", "strongest"]},
                "global_disabled": {"type": "boolean"},
                "entries": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "term": {"type": "string", "minLength": 1, "maxLength": 128},
                            "type": {"type": "string", "enum": ["word", "phrase"]},
                            "enabled": {"type": "boolean"},
                            "category": {"type": "string", "minLength": 1, "maxLength": 32}
                        },
                        "required": ["term", "type", "enabled", "category"]
                    }
                },
                "custom_phrases": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "term": {"type": "string", "minLength": 1, "maxLength": 128},
                            "enabled": {"type": "boolean"}
                        },
                        "required": ["term", "enabled"]
                    }
                },
                "blocked_terms": {
                    "type": "array",
                    "items": {
                        "type": "string",
                        "minLength": 1,
                        "maxLength": 128
                    }
                }
            },
            "required": ["enabled", "profile"]
        }
    }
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
    personality={
        "profile": {"type": "string", "enum": ["mordecai", "morticia"]},
        "settings": {
            "type": "object",
            "properties": {
                "sass": {"type": "integer", "minimum": 0, "maximum": 10},
                "sarcasm": {"type": "integer", "minimum": 0, "maximum": 10},
                "humour": {"type": "integer", "minimum": 0, "maximum": 10},
                "warmth": {"type": "integer", "minimum": 0, "maximum": 10},
                "directness": {"type": "integer", "minimum": 0, "maximum": 10},
                "formality": {"type": "integer", "minimum": 0, "maximum": 10},
                "profanity": {"type": "boolean"},
                "profanity_intensity": {"type": "string", "enum": ["mild", "moderate", "strong", "strongest"]},
                "catchphrase_frequency": {"type": "integer", "minimum": 0, "maximum": 10},
                "response_length": {"type": "string", "enum": ["concise", "conversational", "verbose"]},
                "task_seriousness": {"type": "string", "enum": ["suppressed", "moderate", "strong"]},
                "voice_expressiveness": {"type": "string", "enum": ["minimal", "moderate", "animated"]}
            },
            "required": ["profile"]
        }
    }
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
    annotations=_annotations(title="Personality Update", readOnlyHint=True, idempotentHint=True),
    personality={
        "profile": {"type": "string", "enum": ["mordecai", "morticia"]},
        "settings": {
            "type": "object",
            "properties": {
                "sass": {"type": "integer", "minimum": 0, "maximum": 10},
                "sarcasm": {"type": "integer", "minimum": 0, "maximum": 10},
                "humour": {"type": "integer", "minimum": 0, "maximum": 10},
                "warmth": {"type": "integer", "minimum": 0, "maximum": 10},
                "directness": {"type": "integer", "minimum": 0, "maximum": 10},
                "formality": {"type": "integer", "minimum": 0, "maximum": 10},
                "profanity": {"type": "boolean"},
                "profanity_intensity": {"type": "string", "enum": ["mild", "moderate", "strong", "strongest"]},
                "catchphrase_frequency": {"type": "integer", "minimum": 0, "maximum": 10},
                "response_length": {"type": "string", "enum": ["concise", "conversational", "verbose"]},
                "task_seriousness": {"type": "string", "enum": ["suppressed", "moderate", "strong"]},
                "voice_expressiveness": {"type": "string", "enum": ["minimal", "moderate", "animated"]}
            },
            "required": ["profile", "settings"]
        }
    }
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
    annotations=_annotations(title="Personality Set Mode", readOnlyHint=True, idempotentHint=True),
    personality={
        "profile": {"type": "string", "enum": ["mordecai", "morticia"]},
        "mode": {"type": "string", "minLength": 1, "maxLength": 64}
    }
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
    personality={
        "profile": {"type": "string", "enum": ["mordecai", "morticia"]}
    }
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
    annotations=_annotations(title="Personality Update Vocabulary", readOnlyHint=True, idempotentHint=True),
    personality={
        "profile": {"type": "string", "enum": ["mordecai", "morticia"]},
        "vocabulary": {
            "type": "object",
            "properties": {
                "enabled": {"type": "boolean"},
                "intensity": {"type": "string", "enum": ["mild", "moderate", "strong", "strongest"]},
                "global_disabled": {"type": "boolean"},
                "entries": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "term": {"type": "string", "minLength": 1, "maxLength": 128},
                            "type": {"type": "string", "enum": ["word", "phrase"]},
                            "enabled": {"type": "boolean"},
                            "category": {"type": "string", "minLength": 1, "maxLength": 32}
                        },
                        "required": ["term", "type", "enabled", "category"]
                    }
                },
                "custom_phrases": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "term": {"type": "string", "minLength": 1, "maxLength": 128},
                            "enabled": {"type": "boolean"}
                        },
                        "required": ["term", "enabled"]
                    }
                },
                "blocked_terms": {
                    "type": "array",
                    "items": {
                        "type": "string",
                        "minLength": 1,
                        "maxLength": 128
                    }
                }
            },
            "required": ["profile", "vocabulary"]
        }
    }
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
    annotations=_annotations(title="Personality Add Term", readOnlyHint=True, idempotentHint=True),
    personality={
        "profile": {"type": "string", "enum": ["mordecai", "morticia"]},
        "term": {"type": "string", "minLength": 1, "maxLength": 128},
        "type": {"type": "string", "enum": ["word", "phrase"]},
        "category": {"type": "string", "minLength": 1, "maxLength": 32},
        "enabled": {"type": "boolean"}
    }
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
    annotations=_annotations(title="Personality Remove Term", readOnlyHint=True, idempotentHint=True),
    personality={
        "profile": {"type": "string", "enum": ["mordecai", "morticia"]},
        "term": {"type": "string", "minLength": 1, "maxLength": 128}
    }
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
    annotations=_annotations(title="Personality Reset", readOnlyHint=True, idempotentHint=True),
    personality={
        "profile": {"type": "string", "enum": ["mordecai", "morticia"]},
        "preset": {"type": "string", "minLength": 1, "maxLength": 64}
    }
))


# ===========================================================================
# Git / source control (mutation tools require approval where destructive)
# ===========================================================================
register(ToolEntry(
    name="mordecai_git_status",
    aliases=["git_status"],
    description="Read-only git status: branch, dirty state, staged/unstaged changes for a local checkout.",
    schema={"type": "object", "properties": {"repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096}}, "required": [], "additionalProperties": False},
    permissions=["mordecai.git.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Git Status", readOnlyHint=True, idempotentHint=True),
))
register(ToolEntry(
    name="mordecai_git_branch",
    aliases=["git_branch"],
    description="Read-only git branch listing for a local checkout.",
    schema={"type": "object", "properties": {"repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096}}, "required": [], "additionalProperties": False},
    permissions=["mordecai.git.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Git Branch", readOnlyHint=True, idempotentHint=True),
))
register(ToolEntry(
    name="mordecai_git_log",
    aliases=["git_log"],
    description="Read-only git commit history for a local checkout, bounded by limit.",
    schema={"type": "object", "properties": {"limit": {"type": "integer", "minimum": 1, "maximum": 200}, "repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096}}, "required": [], "additionalProperties": False},
    permissions=["mordecai.git.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Git Log", readOnlyHint=True, idempotentHint=True),
))
register(ToolEntry(
    name="mordecai_git_commit",
    aliases=["git_commit"],
    description="Create a git commit on a local checkout. Requires explicit authorization (authorized=true).",
    schema={"type": "object", "properties": {"message": {"type": "string", "minLength": 1, "maxLength": 2000}, "authorized": {"type": "boolean"}, "add_all": {"type": "boolean"}, "files": {"type": "array", "items": {"type": "string", "maxLength": 4096}, "maxItems": 100}, "repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096}}, "required": ["message", "authorized"], "additionalProperties": False},
    permissions=["mordecai.git.write"],
    risk="high_mutation",
    approval=True,
    read_only=False,
    host_compatible=True,
    annotations=_annotations(title="Git Commit", destructiveHint=False, idempotentHint=False),
))
register(ToolEntry(
    name="mordecai_git_push",
    aliases=["git_push"],
    description="Push git commits to a remote. Requires explicit authorization (authorized=true).",
    schema={"type": "object", "properties": {"authorized": {"type": "boolean"}, "remote": {"type": "string", "minLength": 1, "maxLength": 128}, "branch": {"type": "string", "minLength": 1, "maxLength": 128}, "force": {"type": "boolean"}, "repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096}}, "required": ["authorized"], "additionalProperties": False},
    permissions=["mordecai.git.write"],
    risk="high_mutation",
    approval=True,
    read_only=False,
    host_compatible=True,
    annotations=_annotations(title="Git Push", destructiveHint=False, idempotentHint=False),
))

# ===========================================================================
# File and patch operations
# ===========================================================================
register(ToolEntry(
    name="mordecai_get_diff",
    aliases=["git_diff", "mordecai_get_file_changes"],
    description="Read-only working-tree diff for a local checkout.",
    schema={"type": "object", "properties": {"repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096}}, "required": [], "additionalProperties": False},
    permissions=["mordecai.git.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Git Diff", readOnlyHint=True, idempotentHint=True),
))
register(ToolEntry(
    name="mordecai_read_file",
    aliases=["read_file"],
    description="Read a file from the workspace, path-confinement enforced, size and UTF-8 bounds applied.",
    schema={"type": "object", "properties": {"path": {"type": "string", "minLength": 1, "maxLength": 4096}, "repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096}}, "required": ["path"], "additionalProperties": False},
    permissions=["mordecai.files.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Read File", readOnlyHint=True, idempotentHint=True),
))
register(ToolEntry(
    name="mordecai_write_file",
    aliases=["write_file"],
    description="Create or modify a file in the workspace. Requires explicit authorization (authorized=true).",
    schema={"type": "object", "properties": {"path": {"type": "string", "minLength": 1, "maxLength": 4096}, "content": {"type": "string"}, "authorized": {"type": "boolean"}, "repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096}}, "required": ["path", "content", "authorized"], "additionalProperties": False},
    permissions=["mordecai.files.write"],
    risk="low_mutation",
    approval=False,
    read_only=False,
    host_compatible=True,
    annotations=_annotations(title="Write File", destructiveHint=False, idempotentHint=False),
))
register(ToolEntry(
    name="mordecai_delete_file",
    aliases=["delete_file"],
    description="Delete a file from the workspace. Destructive; requires explicit authorization (authorized=true).",
    schema={"type": "object", "properties": {"path": {"type": "string", "minLength": 1, "maxLength": 4096}, "authorized": {"type": "boolean"}, "repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096}}, "required": ["path", "authorized"], "additionalProperties": False},
    permissions=["mordecai.files.delete"],
    risk="destructive",
    approval=True,
    read_only=False,
    host_compatible=True,
    annotations=_annotations(title="Delete File", destructiveHint=True, idempotentHint=False),
))
register(ToolEntry(
    name="mordecai_rename_file",
    aliases=["rename_file"],
    description="Rename or move a file in the workspace. Requires explicit authorization (authorized=true).",
    schema={"type": "object", "properties": {"source": {"type": "string", "minLength": 1, "maxLength": 4096}, "destination": {"type": "string", "minLength": 1, "maxLength": 4096}, "authorized": {"type": "boolean"}, "repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096}}, "required": ["source", "destination", "authorized"], "additionalProperties": False},
    permissions=["mordecai.files.write"],
    risk="low_mutation",
    approval=False,
    read_only=False,
    host_compatible=True,
    annotations=_annotations(title="Rename File", destructiveHint=False, idempotentHint=False),
))
register(ToolEntry(
    name="mordecai_apply_patch",
    aliases=["apply_patch"],
    description="Apply a unified diff patch to the workspace. Requires explicit authorization (authorized=true).",
    schema={"type": "object", "properties": {"patch": {"type": "string", "minLength": 1}, "authorized": {"type": "boolean"}, "dry_run": {"type": "boolean"}, "repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096}}, "required": ["patch", "authorized"], "additionalProperties": False},
    permissions=["mordecai.files.write"],
    risk="high_mutation",
    approval=True,
    read_only=False,
    host_compatible=True,
    annotations=_annotations(title="Apply Patch", destructiveHint=False, idempotentHint=False),
))
register(ToolEntry(
    name="mordecai_rollback_file",
    aliases=["rollback_file"],
    description="Roll back a file to a previously captured state by task and file path. Requires explicit authorization.",
    schema={"type": "object", "properties": {"task_id": {"type": "string", "minLength": 1, "maxLength": 128}, "file": {"type": "string", "minLength": 1, "maxLength": 4096}}, "required": ["task_id", "file"], "additionalProperties": False},
    permissions=["mordecai.files.write"],
    risk="high_mutation",
    approval=True,
    read_only=False,
    host_compatible=True,
    annotations=_annotations(title="Rollback File", destructiveHint=False, idempotentHint=False),
))
register(ToolEntry(
    name="mordecai_get_verification_evidence",
    aliases=["get_verification_evidence"],
    description="Retrieve persisted verification evidence for a completed task.",
    schema={"type": "object", "properties": {"task_id": {"type": "string", "minLength": 1, "maxLength": 128}}, "required": ["task_id"], "additionalProperties": False},
    permissions=["mordecai.verification.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Verification Evidence", readOnlyHint=True, idempotentHint=True),
))
register(ToolEntry(
    name="mordecai_review_patch",
    aliases=["review_patch"],
    description="Review a proposed patch without applying it; reports safety and impact findings.",
    schema={"type": "object", "properties": {"repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096}}, "required": [], "additionalProperties": False},
    permissions=["mordecai.review.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Review Patch", readOnlyHint=True, idempotentHint=True),
))

# ===========================================================================
# Root / security / device-engineering helpers
# ===========================================================================
register(ToolEntry(
    name="mordecai_samsung_firmware_reference",
    aliases=["samsung_firmware_reference"],
    description="Read-only Samsung firmware reference lookup (model, incremental build, repository).",
    schema={"type": "object", "properties": {"model": {"type": "string", "minLength": 1, "maxLength": 32}, "incremental_build": {"type": "string", "minLength": 1, "maxLength": 64}, "repository": {"type": "string", "minLength": 1, "maxLength": 128}}, "required": [], "additionalProperties": False},
    permissions=["mordecai.root.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Samsung Firmware Reference", readOnlyHint=True, idempotentHint=True),
))
register(ToolEntry(
    name="mordecai_vulnerability_cve_lookup",
    aliases=["vulnerability_cve_lookup"],
    description="Look up a CVE advisory. Opt-in permits online NVD lookup.",
    schema={"type": "object", "properties": {"cve_id": {"type": "string", "minLength": 5, "maxLength": 64, "pattern": "^CVE-[0-9]{4}-[0-9]{4,}$"}, "opt_in": {"type": "boolean"}}, "required": ["cve_id"], "additionalProperties": False},
    permissions=["mordecai.security.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="CVE Lookup", readOnlyHint=True, idempotentHint=True),
))
register(ToolEntry(
    name="mordecai_vulnerability_assessment",
    aliases=["vulnerability_assessment"],
    description="Assess vulnerability advisories against a device profile.",
    schema={"type": "object", "properties": {"device_profile": {"type": "object"}, "advisories": {"type": "array", "items": {"type": "object"}}}, "required": ["device_profile"], "additionalProperties": False},
    permissions=["mordecai.security.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Vulnerability Assessment", readOnlyHint=True, idempotentHint=True),
))
register(ToolEntry(
    name="mordecai_root_assessment",
    aliases=["root_assessment"],
    description="Read-only root/security assessment of the host or connected device.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.root.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Root Assessment", readOnlyHint=True, idempotentHint=True),
))
register(ToolEntry(
    name="mordecai_root_platform_tools",
    aliases=["root_platform_tools"],
    description="Read-only inventory of root-related platform tools present on the host.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.root.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Root Platform Tools", readOnlyHint=True, idempotentHint=True),
))
register(ToolEntry(
    name="mordecai_root_procedures",
    aliases=["root_procedures"],
    description="Read-only documentation of available root procedures; never executes them.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.root.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Root Procedures", readOnlyHint=True, idempotentHint=True),
))
register(ToolEntry(
    name="mordecai_root_artifact_verify",
    aliases=["root_artifact_verify"],
    description="Verify a root artifact's SHA-256 against an expected digest.",
    schema={"type": "object", "properties": {"artifact_path": {"type": "string", "minLength": 1, "maxLength": 4096}, "sha256": {"type": "string", "minLength": 64, "maxLength": 64, "pattern": "^[0-9A-Fa-f]{64}$"}}, "required": ["artifact_path", "sha256"], "additionalProperties": False},
    permissions=["mordecai.root.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Root Artifact Verify", readOnlyHint=True, idempotentHint=True),
))
register(ToolEntry(
    name="mordecai_resource_leases",
    aliases=["resource_leases"],
    description="Read-only listing of active resource leases (processes, locks, allocations).",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.resource.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Resource Leases", readOnlyHint=True, idempotentHint=True),
))
register(ToolEntry(
    name="mordecai_browser_authorize_target",
    aliases=["browser_authorize_target"],
    description="Authorize a browsing target with scoped origins and file paths. Requires explicit authorization.",
    schema={"type": "object", "properties": {"url": {"type": "string", "minLength": 1, "maxLength": 4096}, "target_type": {"type": "string", "enum": ["page"]}, "allowed_origins": {"type": "array", "items": {"type": "string", "maxLength": 2048}}, "allowed_file_paths": {"type": "array", "items": {"type": "string", "maxLength": 4096}}}, "required": ["url", "target_type"], "additionalProperties": False},
    permissions=["mordecai.browser.write"],
    risk="low_mutation",
    approval=True,
    read_only=False,
    host_compatible=True,
    annotations=_annotations(title="Browser Authorize Target", destructiveHint=False, idempotentHint=False),
))

# ===========================================================================
# APK engineering
# ===========================================================================
register(ToolEntry(
    name="mordecai_apktool_search",
    aliases=["apktool_search"],
    description="Search an APK project via apktool for resources, classes and methods.",
    schema={"type": "object", "properties": {"project": {"type": "string", "minLength": 1, "maxLength": 4096}, "pattern": {"type": "string", "minLength": 1, "maxLength": 4000}, "offset": {"type": "integer", "minimum": 0, "maximum": 10000}, "count": {"type": "integer", "minimum": 1, "maximum": 1000}}, "required": ["project", "pattern"], "additionalProperties": False},
    permissions=["mordecai.apk.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="APKtool Search", readOnlyHint=True, idempotentHint=True),
))
register(ToolEntry(
    name="mordecai_apktool_method_context",
    aliases=["apktool_method_context"],
    description="Retrieve apktool method context for a smali file and signature.",
    schema={"type": "object", "properties": {"project": {"type": "string", "minLength": 1, "maxLength": 4096}, "smali_file": {"type": "string", "minLength": 1, "maxLength": 4096}, "signature": {"type": "string", "minLength": 1, "maxLength": 4000}}, "required": ["project", "smali_file", "signature"], "additionalProperties": False},
    permissions=["mordecai.apk.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="APKtool Method Context", readOnlyHint=True, idempotentHint=True),
))
register(ToolEntry(
    name="mordecai_android_environment",
    aliases=["android_environment"],
    description="Read-only Android environment detection (SDK, toolchains, connected devices).",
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
    aliases=["android_project_detect"],
    description="Detect an Android project and its Gradle configuration in a directory.",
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
    aliases=["android_gradle_build"],
    description="Run a Gradle build for an Android project. Requires explicit authorization (authorized=true).",
    schema={"type": "object", "properties": {"authorized": {"type": "boolean"}, "timeout_seconds": {"type": "integer", "minimum": 30, "maximum": 18000}}, "required": [], "additionalProperties": False},
    permissions=["mordecai.android.build"],
    risk="high_mutation",
    approval=False,
    read_only=False,
    host_compatible=True,
    annotations=_annotations(title="Android Gradle Build", destructiveHint=False, idempotentHint=False),
))
register(ToolEntry(
    name="mordecai_android_gradle_test",
    aliases=["android_gradle_test"],
    description="Run Android Gradle tests. Read-only verification of test outcomes.",
    schema={"type": "object", "properties": {"authorized": {"type": "boolean"}, "timeout_seconds": {"type": "integer", "minimum": 30, "maximum": 18000}}, "required": [], "additionalProperties": False},
    permissions=["mordecai.android.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Android Gradle Test", readOnlyHint=True, idempotentHint=True),
))
register(ToolEntry(
    name="mordecai_android_apk_inspect",
    aliases=["android_apk_inspect"],
    description="Inspect an APK file: package, permissions, signatures, SDK levels.",
    schema={"type": "object", "properties": {"apk_path": {"type": "string", "minLength": 1, "maxLength": 4096}}, "required": ["apk_path"], "additionalProperties": False},
    permissions=["mordecai.apk.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="APK Inspect", readOnlyHint=True, idempotentHint=True),
))
register(ToolEntry(
    name="mordecai_apk_build",
    aliases=["apk_build"],
    description="Build an authorized Android APK for any workspace project. Requires authorized=true; task must be an assemble/bundle Debug/Release Gradle task. Does not install tools or modify device state.",
    schema={"type": "object", "properties": {
        "project_dir": {"type": "string", "minLength": 1, "maxLength": 4096},
        "task": {"type": "string", "minLength": 1, "maxLength": 256},
        "authorized": {"type": "boolean"},
        "timeout_seconds": {"type": "integer", "minimum": 30, "maximum": 3600}
    }, "required": ["authorized"], "additionalProperties": False},
    permissions=["mordecai.apk.build"],
    risk="high_mutation",
    approval=True,
    read_only=False,
    host_compatible=True,
    annotations=_annotations(title="APK Build", destructiveHint=False, idempotentHint=False),
))

register(ToolEntry(
    name="mordecai_apk_decode",
    aliases=["apk_decode"],
    description="Decode an APK to a smali/resource project. Destructive-ish (writes output); requires explicit authorization (authorized=true).",
    schema={"type": "object", "properties": {"apk_path": {"type": "string", "minLength": 1, "maxLength": 4096}, "output": {"type": "string", "minLength": 1, "maxLength": 4096}, "authorized": {"type": "boolean"}}, "required": ["apk_path", "output", "authorized"], "additionalProperties": False},
    permissions=["mordecai.apk.write"],
    risk="low_mutation",
    approval=True,
    read_only=False,
    host_compatible=True,
    annotations=_annotations(title="APK Decode", destructiveHint=False, idempotentHint=False),
))
register(ToolEntry(
    name="mordecai_apk_rebuild",
    aliases=["apk_rebuild"],
    description="Rebuild a decoded APK project. Requires explicit authorization (authorized=true).",
    schema={"type": "object", "properties": {"project": {"type": "string", "minLength": 1, "maxLength": 4096}, "authorized": {"type": "boolean"}}, "required": ["project", "authorized"], "additionalProperties": False},
    permissions=["mordecai.apk.write"],
    risk="high_mutation",
    approval=True,
    read_only=False,
    host_compatible=True,
    annotations=_annotations(title="APK Rebuild", destructiveHint=False, idempotentHint=False),
))
register(ToolEntry(
    name="mordecai_apk_inspect_project",
    aliases=["apk_inspect_project"],
    description="Inspect a decoded APK project structure.",
    schema={"type": "object", "properties": {"project": {"type": "string", "minLength": 1, "maxLength": 4096}}, "required": ["project"], "additionalProperties": False},
    permissions=["mordecai.apk.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="APK Inspect Project", readOnlyHint=True, idempotentHint=True),
))
register(ToolEntry(
    name="mordecai_apk_signing_verify",
    aliases=["apk_signing_verify"],
    description="Verify APK signing certificate and SHA-256 digest.",
    schema={"type": "object", "properties": {"artifact_path": {"type": "string", "minLength": 1, "maxLength": 4096}, "sha256": {"type": "string", "minLength": 64, "maxLength": 64, "pattern": "^[0-9A-Fa-f]{64}$"}}, "required": ["artifact_path", "sha256"], "additionalProperties": False},
    permissions=["mordecai.apk.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="APK Signing Verify", readOnlyHint=True, idempotentHint=True),
))

# ===========================================================================
# Device engineering (mordecai_-prefixed canonical names for device tools)
# ===========================================================================
register(ToolEntry(
    name="mordecai_device",
    aliases=["device"],
    description="Host/device runtime summary: getprop, memory, package presence, APK discovery.",
    schema={"type": "object", "properties": {"repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096}}, "required": [], "additionalProperties": False},
    permissions=["mordecai.device.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Device", readOnlyHint=True, idempotentHint=True),
))
register(ToolEntry(
    name="mordecai_device_logcat",
    aliases=["device_logcat"],
    description="Bounded logcat retrieval from a connected device.",
    schema={"type": "object", "properties": {"device_serial": {"type": "string", "maxLength": 128}, "lines": {"type": "integer", "minimum": 1, "maximum": 2000}, "package": {"type": "string", "maxLength": 256}}, "required": [], "additionalProperties": False},
    permissions=["mordecai.device.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Device Logcat", readOnlyHint=True, idempotentHint=True),
))

# ===========================================================================
# Engineering task lifecycle (stop / resume / stop-status)
# ===========================================================================
register(ToolEntry(
    name="mordecai_engineering_stop",
    aliases=["engineering_stop"],
    description="Stop an owned engineering task. Requires explicit authorization (confirmed=true).",
    schema={"type": "object", "properties": {"confirmed": {"type": "boolean"}, "reason": {"type": "string", "minLength": 1, "maxLength": 1000}}, "required": ["confirmed"], "additionalProperties": False},
    permissions=["mordecai.engineering.write"],
    risk="high_mutation",
    approval=True,
    read_only=False,
    host_compatible=True,
    annotations=_annotations(title="Engineering Stop", destructiveHint=False, idempotentHint=False),
))
register(ToolEntry(
    name="mordecai_engineering_stop_status",
    aliases=["engineering_stop_status"],
    description="Read-only stop/status check for an engineering task.",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["mordecai.engineering.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=True,
    annotations=_annotations(title="Engineering Stop Status", readOnlyHint=True, idempotentHint=True),
))
register(ToolEntry(
    name="mordecai_engineering_resume",
    aliases=["engineering_resume"],
    description="Resume an owned engineering task. Requires explicit authorization (confirmed=true).",
    schema={"type": "object", "properties": {"confirmed": {"type": "boolean"}}, "required": ["confirmed"], "additionalProperties": False},
    permissions=["mordecai.engineering.write"],
    risk="high_mutation",
    approval=True,
    read_only=False,
    host_compatible=True,
    annotations=_annotations(title="Engineering Resume", destructiveHint=False, idempotentHint=False),
))

# --- Greenhouse controller (Solar-LORA-Greenhouse-Automation) ---
_register_read_only_greenhouse = _annotations(title="Greenhouse Read", readOnlyHint=True, idempotentHint=True)

register(ToolEntry(
    name="greenhouse.get_state",
    aliases=["mordecai_greenhouse_get_state"],
    description="Read the full greenhouse controller state snapshot (read-only).",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["greenhouse.controller.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_register_read_only_greenhouse,
))

register(ToolEntry(
    name="greenhouse.get_state_summary",
    aliases=["mordecai_greenhouse_get_state_summary"],
    description="Return a concise greenhouse state summary for dashboards (read-only).",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["greenhouse.controller.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_register_read_only_greenhouse,
))

register(ToolEntry(
    name="greenhouse.get_actuators",
    aliases=["mordecai_greenhouse_get_actuators"],
    description="Read current actuator state (vents, fans, lights) (read-only).",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["greenhouse.controller.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_register_read_only_greenhouse,
))

register(ToolEntry(
    name="greenhouse.get_manual_override",
    aliases=["mordecai_greenhouse_get_manual_override"],
    description="Check manual override status (read-only).",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["greenhouse.controller.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_register_read_only_greenhouse,
))

register(ToolEntry(
    name="greenhouse.get_climate_settings",
    aliases=["mordecai_greenhouse_get_climate_settings"],
    description="Read active climate threshold profile (read-only).",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["greenhouse.controller.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_register_read_only_greenhouse,
))

register(ToolEntry(
    name="greenhouse.get_wifi_scan",
    aliases=["mordecai_greenhouse_get_wifi_scan"],
    description="Scan nearby Wi-Fi APs for onboarding (read-only).",
    schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    permissions=["greenhouse.controller.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_register_read_only_greenhouse,
))

register(ToolEntry(
    name="greenhouse.set_mode",
    aliases=["mordecai_greenhouse_set_mode"],
    description="Set controller mode (AUTO, OPEN, CLOSED). Requires explicit confirmation and host authorization.",
    schema={"type": "object", "properties": {"mode": {"type": "string", "enum": ["AUTO", "OPEN", "CLOSED"]}, "confirm": {"type": "boolean"}}, "required": ["mode", "confirm"], "additionalProperties": False},
    permissions=["greenhouse.controller.write"],
    risk="home_automation",
    approval=True,
    read_only=False,
    host_compatible=False,
    annotations=_annotations(title="Greenhouse Set Mode", destructiveHint=True),
))

register(ToolEntry(
    name="greenhouse.set_manual_override",
    aliases=["mordecai_greenhouse_set_manual_override"],
    description="Enable or release manual output override. Requires explicit confirmation and host authorization.",
    schema={"type": "object", "properties": {"enabled": {"type": "boolean"}, "confirm": {"type": "boolean"}}, "required": ["enabled", "confirm"], "additionalProperties": False},
    permissions=["greenhouse.controller.write"],
    risk="home_automation",
    approval=True,
    read_only=False,
    host_compatible=False,
    annotations=_annotations(title="Greenhouse Set Manual Override", destructiveHint=True),
))

register(ToolEntry(
    name="greenhouse.set_climate_settings",
    aliases=["mordecai_greenhouse_set_climate_settings"],
    description="Save climate threshold override. Requires explicit confirmation and host authorization.",
    schema={"type": "object", "properties": {"profile": {"type": "object"}, "confirm": {"type": "boolean"}}, "required": ["profile", "confirm"], "additionalProperties": False},
    permissions=["greenhouse.controller.write"],
    risk="home_automation",
    approval=True,
    read_only=False,
    host_compatible=False,
    annotations=_annotations(title="Greenhouse Set Climate Settings", destructiveHint=True),
))

# --- Garden hive (read-only task aggregation) ---
for _name, _title, _description in (
    ("garden.hive_discover", "Garden Hive Discover", "Discover explicitly configured greenhouse hive nodes using read-only health checks."),
    ("garden.hive_collect_telemetry", "Garden Hive Telemetry", "Collect greenhouse telemetry from configured nodes without changing state."),
):
    register(ToolEntry(
        name=_name,
        aliases=["mordecai_" + _name.replace(".", "_")],
        description=_description,
        schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
        permissions=["garden.hive.read"],
        risk="read",
        approval=False,
        read_only=True,
        host_compatible=False,
        annotations=_annotations(title=_title, readOnlyHint=True, idempotentHint=True),
    ))

register(ToolEntry(
    name="garden.hive_submit_read_only_task",
    aliases=["mordecai_garden_hive_submit_read_only_task"],
    description="Run one allowlisted read-only task across configured greenhouse nodes.",
    schema={"type": "object", "properties": {"task_type": {"type": "string", "enum": ["collect_telemetry", "health_check", "service_status", "diagnostics"]}}, "required": ["task_type"], "additionalProperties": False},
    permissions=["garden.hive.read"],
    risk="read",
    approval=False,
    read_only=True,
    host_compatible=False,
    annotations=_annotations(title="Garden Hive Read-only Task", readOnlyHint=True, idempotentHint=True),
))
