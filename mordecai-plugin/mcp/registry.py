"""Authoritative, transport-independent MCP tool registry.

This module is the single source of truth for every tool the
``mordecai-plugin`` MCP server exposes. Both the stdio transport
(``server.py``) and the Streamable HTTP transport (ChatGPT compatibility,
added later) build from this same registry: one canonical name per tool,
backward-compatible aliases, input schemas, handler references, permission
and risk metadata, and MCP tool annotations.

Nothing here is transport-specific. Handlers are wired in at build time
through a resolver callback so this module never imports the stdio server
and can be reused by any transport.

Result contract (every envelope):
  tool        - canonical tool name
  status      - verified | blocked | error | partial | approval_required | not_run
  summary     - human-readable one-line summary
  checked_at  - ISO-8601 UTC timestamp
  evidence    - structured, verbatim evidence from the underlying operation
  issues      - list of honest limitations / problems
  task_id     - present when the operation is tied to a persistent task

"verified" is used ONLY when the underlying check actually ran and produced
evidence. "blocked" means it could not run; blocked is never a pass.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Callable

VALID_STATUSES = {"verified", "blocked", "error", "partial", "approval_required", "not_run"}

RISK_LOW = "low"
RISK_MEDIUM = "medium"
RISK_HIGH = "high"
RISK_CRITICAL = "critical"

CONFIRM_NEVER = "never"
CONFIRM_ALWAYS = "always"

HOST_ANDROIDHARNESS = "androidharness"
HOST_GENERIC = "generic"
HOST_CHATGPT = "chatgpt"
HOST_CODEX = "codex"

ALL_HOSTS = (HOST_ANDROIDHARNESS, HOST_GENERIC, HOST_CHATGPT, HOST_CODEX)


def _now() -> str:
    return datetime.now(UTC).isoformat()


@dataclass
class Tool:
    """One registered MCP tool with full metadata."""

    name: str
    aliases: list[str] = field(default_factory=list)
    description: str = ""
    input_schema: dict = field(default_factory=dict)
    handler: Callable | None = None
    permissions: tuple[str, ...] = ()
    risk_level: str = RISK_LOW
    confirmation_policy: str = CONFIRM_NEVER
    read_only: bool = True
    destructive: bool = False
    idempotent: bool = True
    network_facing: bool = False
    host_compatible: tuple[str, ...] = ALL_HOSTS
    annotation_title: str | None = None

    @property
    def annotations(self) -> dict:
        """MCP tool annotations, never misleading about mutating operations."""
        ann: dict[str, object] = {}
        if self.annotation_title:
            ann["title"] = self.annotation_title
        if self.read_only:
            ann["readOnlyHint"] = True
        if self.destructive:
            ann["destructiveHint"] = True
        if self.idempotent:
            ann["idempotentHint"] = True
        if self.network_facing:
            ann["openWorldHint"] = True
        return ann

    def envelope(self, status: str, summary: str, evidence: dict, issues: list | None = None,
                 task_id: str | None = None) -> dict:
        """Build a structured result envelope honoring the result contract."""
        if status not in VALID_STATUSES:
            status = "error"
        env: dict = {
            "tool": self.name,
            "status": status,
            "checked_at": _now(),
            "summary": summary,
            "evidence": evidence,
            "issues": issues or [],
        }
        if task_id:
            env["task_id"] = task_id
        return env


class ToolRegistry:
    """Registry resolving canonical names and backward-compatible aliases."""

    def __init__(self) -> None:
        self._by_name: dict[str, Tool] = {}
        self._by_alias: dict[str, str] = {}

    def register(self, tool: Tool) -> None:
        self._by_name[tool.name] = tool
        for alias in tool.aliases:
            # First registration wins for an alias; aliases must be unique.
            self._by_alias.setdefault(alias, tool.name)

    def get(self, name: str) -> tuple[Tool | None, bool]:
        """Return (tool, is_alias) for a canonical name or alias.

        ``is_alias`` is True when ``name`` was a backward-compatible alias.
        """
        tool = self._by_name.get(name)
        if tool is not None:
            return tool, False
        canonical = self._by_alias.get(name)
        if canonical is not None:
            return self._by_name[canonical], True
        return None, False

    def has(self, name: str) -> bool:
        tool, _ = self.get(name)
        return tool is not None

    def canonical(self, name: str) -> str | None:
        tool, is_alias = self.get(name)
        if tool is None:
            return None
        return tool.name if not is_alias else tool.name

    def list_for_mcp(self) -> list[Tool]:
        """Canonical tools only, for MCP ``tools/list`` (aliases resolved at call time)."""
        return list(self._by_name.values())

    def names(self) -> list[str]:
        return sorted(self._by_name)


# ---------------------------------------------------------------------------
# Schema helpers
# ---------------------------------------------------------------------------

def _obj(properties: dict, required: list[str] | None = None) -> dict:
    return {"type": "object", "properties": properties,
            "required": required or [], "additionalProperties": False}


_empty = _obj({})
_diagnostic_repo = _obj({
    "repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096},
    "limit": {"type": "integer", "minimum": 1, "maximum": 100},
})


# ---------------------------------------------------------------------------
# Tool metadata: (canonical, aliases, description, schema, permissions, risk,
#                 confirm, read_only, destructive, idempotent, network_facing,
#                 hosts, annotation_title)
# ---------------------------------------------------------------------------

_TOOL_SPECS: list[tuple] = [
    # ---- Diagnostics (read-only, network-facing to backend) ----
    ("mordecai_health", [], "GET /health on the Mordecai backend. Verified ONLY if HTTP 200 with status=ok; unreachable => blocked.",
     _empty, (), RISK_LOW, CONFIRM_NEVER, True, False, True, True,
     "mordecai_health"),
    ("mordecai_config", [], "GET /api/status + /api/runtime/capabilities (secret-looking keys redacted). Reports runtime config exactly as served.",
     _empty, (), RISK_LOW, CONFIRM_NEVER, True, False, True, True,
     "mordecai_config"),
    ("mordecai_providers", [], "GET provider-health, provider-registry, local-models, voice engines. Registration snapshots verbatim — NOT proof of live inference.",
     _empty, (), RISK_LOW, CONFIRM_NEVER, True, False, True, True,
     "mordecai_providers"),
    ("mordecai_api_surface", [], "GET /openapi.json and enumerate every operation the LIVE backend serves.",
     _empty, (), RISK_LOW, CONFIRM_NEVER, True, False, True, True,
     "mordecai_api_surface"),
    ("mordecai_policy", [], "GET /api/policy/audits (+report counts). Optional probe=true executes a real loopback /api/fetch that must be DENIED by SSRF policy.",
     _obj({"probe": {"type": "boolean"}, "limit": {"type": "integer", "minimum": 1, "maximum": 100}}),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, True, "mordecai_policy"),
    ("mordecai_logs", [], "GET /api/events, /api/proxy/logs, /api/runtime/latency — recent entries verbatim.",
     _empty, (), RISK_LOW, CONFIRM_NEVER, True, False, True, True,
     "mordecai_logs"),
    ("mordecai_repo_tests", [], "Local repo: git HEAD/branch/dirty, compileall (CI dirs), pytest --collect-only, optional test_docs_sync run. Missing deps => explicit evidence, not a pass.",
     _obj({"repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096}, "run_docs_tests": {"type": "boolean"}}),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, False,
     "mordecai_repo_tests"),
    ("mordecai_repair_plan", [], "Runs the decisive checks itself and emits evidence-cited repair recommendations. Unmeasured areas are listed as insufficient evidence — never guessed.",
     _obj({"repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096}}),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, False,
     "mordecai_repair_plan"),

    # ---- Device engineering ----
    ("mordecai_device", [], "This device: getprop values, /proc/meminfo head, pm presence for ai.mordecai.shell, debug APK search + aapt2 badging when an APK exists.",
     _obj({"repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096}}),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, False,
     "mordecai_device"),
    ("mordecai_device_logcat", [], "Bounded logcat retrieval from the connected device's main buffer (logcat -d -t N). Honestly blocked if logcat is unavailable on this device.",
     _obj({"lines": {"type": "integer", "minimum": 1, "maximum": 500}, "package": {"type": "string", "minLength": 1, "maxLength": 128}}),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, False,
     "mordecai_device_logcat"),
    ("mordecai_device_inventory", ["device_inventory"], "Structured device inventory record: manufacturer, model, codename, API level, build fingerprint, bootloader, battery, storage, kernel, package presence. Read-only, no backend required.",
     _empty, (), RISK_LOW, CONFIRM_NEVER, True, False, True, True,
     "device_inventory"),
    ("mordecai_device_inspect", ["device_inspect"], "Detailed read-only device inspection: identity, runtime state, memory, battery, storage, kernel, package presence.",
     _obj({"repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096}}),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, True,
     "device_inspect"),
    ("mordecai_device_capabilities", ["device_capabilities"], "Read-only capability detection: which device-control commands (getprop, pm, logcat, df, uname, sysfs) actually work on this host/device.",
     _empty, (), RISK_LOW, CONFIRM_NEVER, True, False, True, True,
     "device_capabilities"),
    ("mordecai_device_bootloader_status", ["device_bootloader_status"], "Read-only bootloader state: bootloader version, OEM unlock support, ro.secure, ro.debuggable. Never attempts to unlock or modify.",
     _empty, (), RISK_LOW, CONFIRM_NEVER, True, False, True, True,
     "device_bootloader_status"),
    ("mordecai_device_root_status", ["device_root_status"], "Read-only root status: uid, su binary presence, Magisk markers. Verified root only when uid=0; never attempts to obtain root.",
     _empty, (), RISK_LOW, CONFIRM_NEVER, True, False, True, True,
     "device_root_status"),
    ("mordecai_device_health_check", ["device_health_check"], "Device-side health check: getprop/pm/logcat responsiveness, Mordecai app installation, no backend required.",
     _empty, (), RISK_LOW, CONFIRM_NEVER, True, False, True, True,
     "device_health_check"),
    ("mordecai_device_root_eligibility", ["device_root_eligibility"], "Root feasibility assessment via the Mordecai backend (/api/android/root/assessment). Blocked when backend unreachable; never infers eligibility locally.",
     _obj({"model": {"type": "string", "maxLength": 256}, "codename": {"type": "string", "maxLength": 128}, "fingerprint": {"type": "string", "maxLength": 512}}),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, True,
     "device_root_eligibility"),
    ("mordecai_device_compatibility_lookup", ["device_compatibility_lookup"], "Local device compatibility registry lookup. Matches model, codename, fingerprint, or API level; reports UNKNOWN when no entry matches.",
     _obj({"model": {"type": "string", "maxLength": 256}, "codename": {"type": "string", "maxLength": 128}, "fingerprint": {"type": "string", "maxLength": 512}, "api_level": {"type": "integer", "minimum": 1, "maximum": 99}}),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, True,
     "device_compatibility_lookup"),
    ("mordecai_device_method_research", ["device_method_research"], "Rooting method research via the Mordecai backend (/api/android/root/procedures). Blocked when backend unreachable; never fabricates methods.",
     _obj({"model": {"type": "string", "maxLength": 256}, "codename": {"type": "string", "maxLength": 128}, "fingerprint": {"type": "string", "maxLength": 512}}),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, True,
     "device_method_research"),
    ("mordecai_device_operation_plan", ["device_operation_plan"], "Generate a human-readable operation plan for a proposed device action. Calls GET /api/android/operation/plan. Returns blocked when backend unreachable — never fabricates plans or approvals.",
     _obj({"operation": {"type": "string", "minLength": 1, "maxLength": 256}, "device_serial": {"type": "string", "maxLength": 128}, "reason": {"type": "string", "maxLength": 2000}}, ["operation"]),
     (), RISK_MEDIUM, CONFIRM_NEVER, True, False, True, True,
     "device_operation_plan"),
    ("mordecai_device_operation_approve", ["device_operation_approve"], "Approve or reject a pending device operation via POST /api/android/operation/approve. Requires explicit authorized=true.",
     _obj({"task_id": {"type": "string", "minLength": 1, "maxLength": 128}, "approved": {"type": "boolean"}, "reason": {"type": "string", "maxLength": 1000}}, ["task_id", "approved"]),
     ("android",), RISK_HIGH, CONFIRM_ALWAYS, False, True, False, True,
     "device_operation_approve"),
    ("mordecai_device_operation_status", ["device_operation_status"], "Get current status of an existing device operation via GET /api/android/operation/status.",
     _empty, (), RISK_LOW, CONFIRM_NEVER, True, False, True, True,
     "device_operation_status"),
    ("mordecai_device_root_permissions", ["device_root_permissions"], "List root-management permissions for the selected device via GET /api/android/root/permissions.",
     _empty, (), RISK_LOW, CONFIRM_NEVER, True, False, True, True,
     "device_root_permissions"),
    ("mordecai_device_root_permission_revoke", ["device_root_permission_revoke"], "Revoke a root permission for an application on the selected device via POST /api/android/root/permission/revoke. Requires authorized=true.",
     _obj({"package_name": {"type": "string", "minLength": 1, "maxLength": 256}, "device_serial": {"type": "string", "maxLength": 128}, "authorized": {"type": "boolean"}}, ["authorized"]),
     ("android",), RISK_HIGH, CONFIRM_ALWAYS, False, True, False, True,
     "device_root_permission_revoke"),
    ("mordecai_device_backup_plan", ["device_backup_plan"], "Build a backup plan for the selected device via GET /api/android/backup/plan. Never claims a backup is complete.",
     _empty, (), RISK_LOW, CONFIRM_NEVER, True, False, True, True,
     "device_backup_plan"),
    ("mordecai_device_backup_verify", ["device_backup_verify"], "Verify a backup artifact hash/path after creation via POST /api/android/backup/verify. Requires authorized=true.",
     _obj({"artifact_path": {"type": "string", "minLength": 1, "maxLength": 4096}, "sha256": {"type": "string", "minLength": 64, "maxLength": 64, "pattern": "^[0-9A-Fa-f]{64}$"}, "authorized": {"type": "boolean"}}, ["authorized"]),
     ("android",), RISK_MEDIUM, CONFIRM_ALWAYS, False, True, False, True,
     "device_backup_verify"),
    ("mordecai_device_recovery_assess", ["device_recovery_assess"], "Assess recovery feasibility for a device in a boot-failure state via GET /api/android/recovery/assess.",
     _empty, (), RISK_LOW, CONFIRM_NEVER, True, False, True, True,
     "device_recovery_assess"),
    ("mordecai_device_recovery_plan", ["device_recovery_plan"], "Generate a supported recovery plan for a matched device/firmware combo via GET /api/android/recovery/plan.",
     _empty, (), RISK_LOW, CONFIRM_NEVER, True, False, True, True,
     "device_recovery_plan"),
    ("mordecai_device_connection_list", ["device_connection_list"], "List connected Android devices (USB ADB, fastboot, network). Read-only.",
     _empty, (), RISK_LOW, CONFIRM_NEVER, True, False, True, True,
     "device_connection_list"),
    ("mordecai_device_connection_inspect", ["device_connection_inspect"], "Inspect a single connection by serial number via GET /api/android/connection/inspect.",
     _obj({"device_serial": {"type": "string", "minLength": 1, "maxLength": 128}}, ["device_serial"]),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, True,
     "device_connection_inspect"),

    # ---- Coding & repository intelligence ----
    ("mordecai_repo_summary", [], "Retrieve repository index summary from Mordecai.",
     _empty, (), RISK_LOW, CONFIRM_NEVER, True, False, True, False,
     "mordecai_repo_summary"),
    ("mordecai_repo_context", [], "Retrieve budgeted repository context for a task.",
     _obj({"task": {"type": "string", "minLength": 1, "maxLength": 12000}, "budget": {"type": "integer", "minimum": 500, "maximum": 60000}, "seed": {"type": "array", "items": {"type": "string", "maxLength": 4096}, "maxItems": 100}}, ["task"]),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, False,
     "mordecai_repo_context"),
    ("mordecai_repo_impact", [], "Retrieve transitive change impact and mapped tests for a file.",
     _obj({"file": {"type": "string", "minLength": 1, "maxLength": 4096}}, ["file"]),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, False,
     "mordecai_repo_impact"),
    ("mordecai_repo_search", [], "Search the located Mordecai checkout with bounded regex matches.",
     _obj({"pattern": {"type": "string", "minLength": 1, "maxLength": 4000}, "repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096}, "limit": {"type": "integer", "minimum": 1, "maximum": 100}}, ["pattern"]),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, False,
     "mordecai_repo_search"),
    ("mordecai_repo_symbol_lookup", [], "Lookup a bounded repository symbol/text match.",
     _obj({"symbol": {"type": "string", "minLength": 1, "maxLength": 4000}, "repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096}, "limit": {"type": "integer", "minimum": 1, "maximum": 100}}, ["symbol"]),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, False,
     "mordecai_repo_symbol_lookup"),
    ("mordecai_repo_test_discovery", [], "Discover test_*.py modules in the located checkout.",
     _obj({"repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096}}),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, False,
     "mordecai_repo_test_discovery"),
    ("mordecai_repo_blast_radius", [], "Retrieve a best-effort reverse-dependency blast radius with citations and heuristic confidence.",
     _obj({"file": {"type": "string", "minLength": 1, "maxLength": 4096}, "max_depth": {"type": "integer", "minimum": 1, "maximum": 20}, "visit_limit": {"type": "integer", "minimum": 1, "maximum": 1000}}, ["file"]),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, False,
     "mordecai_repo_blast_radius"),

    # ---- Stop switch ----
    ("mordecai_engineering_stop_status", [], "Retrieve the global engineering execution stop-switch status.",
     _empty, (), RISK_LOW, CONFIRM_NEVER, True, False, True, False,
     "mordecai_engineering_stop_status"),
    ("mordecai_engineering_stop", [], "Activate the global engineering execution stop switch only when confirmed=true.",
     _obj({"confirmed": {"type": "boolean"}, "reason": {"type": "string", "minLength": 1, "maxLength": 1000}}, ["confirmed"]),
     (), RISK_CRITICAL, CONFIRM_ALWAYS, False, True, False, False,
     "mordecai_engineering_stop"),
    ("mordecai_engineering_resume", [], "Clear the global engineering stop switch only when confirmed=true.",
     _obj({"confirmed": {"type": "boolean"}}, ["confirmed"]),
     (), RISK_CRITICAL, CONFIRM_ALWAYS, False, True, False, False,
     "mordecai_engineering_resume"),

    # ---- Diff / file / patch ----
    ("mordecai_get_diff", [], "Retrieve the local git working-tree diff.",
     _obj({"repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096}}),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, False,
     "mordecai_get_diff"),
    ("mordecai_get_file_changes", [], "Retrieve working-tree file changes and diff output.",
     _obj({"repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096}}),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, False,
     "mordecai_get_file_changes"),
    ("mordecai_review_patch", [], "Retrieve a diff for human review; no patch is applied.",
     _obj({"repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096}}),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, False,
     "mordecai_review_patch"),
    ("mordecai_read_file", [], "Read a file from the workspace (UTF-8, bounded size).",
     _obj({"path": {"type": "string", "minLength": 1, "maxLength": 4096}, "repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096}}, ["path"]),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, False,
     "mordecai_read_file"),
    ("mordecai_write_file", [], "Create or modify a file in the workspace. Requires authorized=true.",
     _obj({"path": {"type": "string", "minLength": 1, "maxLength": 4096}, "content": {"type": "string"}, "authorized": {"type": "boolean"}, "repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096}}, ["path", "content", "authorized"]),
     (), RISK_HIGH, CONFIRM_ALWAYS, False, True, False, False,
     "mordecai_write_file"),
    ("mordecai_delete_file", [], "Delete a file from the workspace. Requires authorized=true.",
     _obj({"path": {"type": "string", "minLength": 1, "maxLength": 4096}, "authorized": {"type": "boolean"}, "repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096}}, ["path", "authorized"]),
     (), RISK_CRITICAL, CONFIRM_ALWAYS, False, True, False, False,
     "mordecai_delete_file"),
    ("mordecai_rename_file", [], "Rename a file within the workspace. Requires authorized=true.",
     _obj({"source": {"type": "string", "minLength": 1, "maxLength": 4096}, "destination": {"type": "string", "minLength": 1, "maxLength": 4096}, "authorized": {"type": "boolean"}, "repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096}}, ["source", "destination", "authorized"]),
     (), RISK_HIGH, CONFIRM_ALWAYS, False, True, False, False,
     "mordecai_rename_file"),

    # ---- Git ----
    ("mordecai_git_status", [], "Git working-tree status, branch, remote, and ahead/behind.",
     _obj({"repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096}}),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, False,
     "mordecai_git_status"),
    ("mordecai_git_branch", [], "Git branch list, current branch, and remotes.",
     _obj({"repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096}}),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, False,
     "mordecai_git_branch"),
    ("mordecai_git_log", [], "Git commit history with hash, subject, author, date.",
     _obj({"repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096}, "limit": {"type": "integer", "minimum": 1, "maximum": 1000}}),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, False,
     "mordecai_git_log"),
    ("mordecai_git_commit", [], "Stage and commit changes. Requires authorized=true. Never force-push by default.",
     _obj({"message": {"type": "string", "minLength": 1, "maxLength": 10000}, "authorized": {"type": "boolean"}, "repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096}}, ["message", "authorized"]),
     (), RISK_HIGH, CONFIRM_ALWAYS, False, True, False, False,
     "mordecai_git_commit"),
    ("mordecai_git_push", [], "Push to a remote. Requires authorized=true. Never force-push by default.",
     _obj({"remote": {"type": "string", "minLength": 1, "maxLength": 128}, "branch": {"type": "string", "minLength": 1, "maxLength": 128}, "authorized": {"type": "boolean"}, "repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096}}, ["authorized"]),
     (), RISK_HIGH, CONFIRM_ALWAYS, False, True, False, False,
     "mordecai_git_push"),

    # ---- Engineering tasks ----
    ("mordecai_engineering_create_task", [], "Create a persistent Mordecai engineering task through the authenticated backend API.",
     _obj({"goal": {"type": "string", "minLength": 1, "maxLength": 12000}, "repair_mode": {"type": "boolean"}, "idempotency_key": {"type": "string", "minLength": 1, "maxLength": 128}, "title": {"type": "string", "maxLength": 80}, "branch_name": {"type": "string", "minLength": 3, "maxLength": 80}, "max_duration_seconds": {"type": "integer", "minimum": 30, "maximum": 18000}, "keep_alive": {"type": "boolean"}, "agent_session_id": {"type": "string", "minLength": 1, "maxLength": 128}, "allow_file_writes": {"type": "boolean"}, "allow_commands": {"type": "boolean"}, "allow_network": {"type": "boolean"}, "allow_git_write": {"type": "boolean"}, "allow_package_install": {"type": "boolean"}, "allow_deployment": {"type": "boolean"}, "allow_paid_models": {"type": "boolean"}}, ["goal"]),
     (), RISK_HIGH, CONFIRM_ALWAYS, False, True, False, False,
     "mordecai_engineering_create_task"),
    ("mordecai_engineering_run_task", [], "Run a persistent engineering task through the backend. Requires authorized=true.",
     _obj({"task_id": {"type": "string", "minLength": 1, "maxLength": 128}, "allow_paid": {"type": "boolean"}}, ["task_id"]),
     (), RISK_HIGH, CONFIRM_ALWAYS, False, True, False, False,
     "mordecai_engineering_run_task"),
    ("mordecai_engineering_task_status", [], "Retrieve persisted engineering task status.",
     _obj({"task_id": {"type": "string", "minLength": 1, "maxLength": 128}}, ["task_id"]),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, False,
     "mordecai_engineering_task_status"),
    ("mordecai_engineering_task_events", [], "Retrieve persisted engineering task events.",
     _obj({"task_id": {"type": "string", "minLength": 1, "maxLength": 128}}, ["task_id"]),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, False,
     "mordecai_engineering_task_events"),
    ("mordecai_engineering_pause_task", [], "Pause a persisted engineering task. Requires authorized=true.",
     _obj({"task_id": {"type": "string", "minLength": 1, "maxLength": 128}, "authorized": {"type": "boolean"}}, ["task_id", "authorized"]),
     (), RISK_MEDIUM, CONFIRM_ALWAYS, False, True, False, False,
     "mordecai_engineering_pause_task"),
    ("mordecai_engineering_resume_task", [], "Resume a persisted engineering task. Requires authorized=true.",
     _obj({"task_id": {"type": "string", "minLength": 1, "maxLength": 128}, "authorized": {"type": "boolean"}}, ["task_id", "authorized"]),
     (), RISK_MEDIUM, CONFIRM_ALWAYS, False, True, False, False,
     "mordecai_engineering_resume_task"),
    ("mordecai_engineering_cancel_task", [], "Cancel a persisted engineering task. Requires authorized=true.",
     _obj({"task_id": {"type": "string", "minLength": 1, "maxLength": 128}, "authorized": {"type": "boolean"}}, ["task_id", "authorized"]),
     (), RISK_MEDIUM, CONFIRM_ALWAYS, False, True, False, False,
     "mordecai_engineering_cancel_task"),
    ("mordecai_engineering_verify_task", [], "Execute the backend verification gate for a task.",
     _obj({"task_id": {"type": "string", "minLength": 1, "maxLength": 128}}, ["task_id"]),
     (), RISK_MEDIUM, CONFIRM_NEVER, False, True, False, False,
     "mordecai_engineering_verify_task"),
    ("mordecai_apply_patch", [], "Apply a unified diff patch. Requires authorized=true.",
     _obj({"patch": {"type": "string", "minLength": 1}, "authorized": {"type": "boolean"}, "repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096}}, ["patch", "authorized"]),
     (), RISK_HIGH, CONFIRM_ALWAYS, False, True, False, False,
     "mordecai_apply_patch"),
    ("mordecai_rollback_file", [], "Rollback one durable task snapshot through the authorized backend route.",
     _obj({"task_id": {"type": "string", "minLength": 1, "maxLength": 128}, "authorized": {"type": "boolean"}}, ["task_id", "authorized"]),
     (), RISK_HIGH, CONFIRM_ALWAYS, False, True, False, False,
     "mordecai_rollback_file"),
    ("mordecai_get_verification_evidence", [], "Retrieve task verification event evidence.",
     _obj({"task_id": {"type": "string", "minLength": 1, "maxLength": 128}}, ["task_id"]),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, False,
     "mordecai_get_verification_evidence"),

    # ---- Security & research ----
    ("mordecai_samsung_firmware_reference", [], "Perform read-only Samsung model/build reference lookup; no exploit or firmware operation.",
     _obj({"model": {"type": "string", "minLength": 1, "maxLength": 32}, "incremental_build": {"type": "string", "minLength": 1, "maxLength": 64}, "repository": {"type": "string", "minLength": 1, "maxLength": 128}}),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, False,
     "mordecai_samsung_firmware_reference"),
    ("mordecai_vulnerability_cve_lookup", [], "Perform opt-in read-only public NVD CVE lookup through backend policy; no exploitability or payload claim.",
     _obj({"cve_id": {"type": "string", "minLength": 5, "maxLength": 64, "pattern": "^CVE-[0-9]{4}-[0-9]{4,}$"}, "opt_in": {"type": "boolean", "description": "Explicitly permit this online NVD lookup."}}, ["cve_id"]),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, True,
     "mordecai_vulnerability_cve_lookup"),
    ("mordecai_vulnerability_assessment", [], "Assess exact-device advisory applicability without claiming exploitability.",
     _obj({"device_profile": {"type": "object"}, "advisories": {"type": "array", "items": {"type": "object"}}, }, ["device_profile"]),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, False,
     "mordecai_vulnerability_assessment"),
    ("mordecai_root_assessment", [], "Perform read-only root and recovery assessment through the backend.",
     _empty, (), RISK_LOW, CONFIRM_NEVER, True, False, True, True,
     "mordecai_root_assessment"),
    ("mordecai_root_platform_tools", [], "Discover adb/fastboot availability and connected fastboot serials; no mutation.",
     _empty, (), RISK_LOW, CONFIRM_NEVER, True, False, True, False,
     "mordecai_root_platform_tools"),
    ("mordecai_root_procedures", [], "Retrieve the exact root and unlock procedure registry; disabled procedures remain blocked.",
     _empty, (), RISK_LOW, CONFIRM_NEVER, True, False, True, True,
     "mordecai_root_procedures"),
    ("mordecai_root_artifact_verify", [], "Verify a staged firmware or boot artifact against an explicit SHA-256; no flashing.",
     _obj({"artifact_path": {"type": "string", "minLength": 1, "maxLength": 4096}, "sha256": {"type": "string", "minLength": 64, "maxLength": 64, "pattern": "^[0-9A-Fa-f]{64}$"}}, ["artifact_path", "sha256"]),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, False,
     "mordecai_root_artifact_verify"),
    ("mordecai_resource_leases", [], "Retrieve active terminal/browser/APK/debugger resource leases.",
     _empty, (), RISK_LOW, CONFIRM_NEVER, True, False, True, False,
     "mordecai_resource_leases"),
    ("mordecai_browser_authorize_target", [], "Validate a browser page/file target against an explicit origin or file scope.",
     _obj({"url": {"type": "string", "minLength": 1, "maxLength": 4096}, "target_type": {"type": "string", "enum": ["page"]}, "allowed_origins": {"type": "array", "items": {"type": "string", "maxLength": 2048}}, "allowed_file_paths": {"type": "array", "items": {"type": "string", "maxLength": 4096}}}, ["url", "target_type"]),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, True,
     "mordecai_browser_authorize_target"),

    # ---- Android & APK ----
    ("mordecai_android_environment", [], "Inspect JDK, Android SDK, Gradle wrapper and local tool availability through the backend.",
     _empty, (), RISK_LOW, CONFIRM_NEVER, True, False, True, True,
     "mordecai_android_environment"),
    ("mordecai_android_project_detect", [], "Detect Android Gradle project metadata through the backend.",
     _empty, (), RISK_LOW, CONFIRM_NEVER, True, False, True, True,
     "mordecai_android_project_detect"),
    ("mordecai_android_gradle_build", [], "Execute an authorized Android shell debug Gradle build and return actual command evidence.",
     _obj({"authorized": {"type": "boolean"}, "timeout_seconds": {"type": "integer", "minimum": 30, "maximum": 3600}}),
     (), RISK_HIGH, CONFIRM_ALWAYS, False, True, False, True,
     "mordecai_android_gradle_build"),
    ("mordecai_android_gradle_test", [], "Execute an authorized Android shell unit test task and return actual command evidence.",
     _obj({"authorized": {"type": "boolean"}, "timeout_seconds": {"type": "integer", "minimum": 30, "maximum": 3600}}),
     (), RISK_HIGH, CONFIRM_ALWAYS, False, True, False, True,
     "mordecai_android_gradle_test"),
    ("mordecai_android_adb_devices", [], "List authorized adb devices and their serial state through the backend.",
     _empty, (), RISK_LOW, CONFIRM_NEVER, True, False, True, True,
     "mordecai_android_adb_devices"),
    ("mordecai_android_apk_inspect", [], "Inspect an APK using available aapt2 and return actual command evidence.",
     _obj({"apk_path": {"type": "string", "minLength": 1, "maxLength": 4096}}, ["apk_path"]),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, True,
     "mordecai_android_apk_inspect"),
    ("mordecai_apk_decode", [], "Decode an APK using apktool. Requires authorized=true.",
     _obj({"apk_path": {"type": "string", "minLength": 1, "maxLength": 4096}, "output": {"type": "string", "minLength": 1, "maxLength": 4096}, "authorized": {"type": "boolean"}}, ["apk_path", "output", "authorized"]),
     (), RISK_HIGH, CONFIRM_ALWAYS, False, True, False, True,
     "mordecai_apk_decode"),
    ("mordecai_apk_rebuild", [], "Rebuild a decoded APK project using apktool. Requires authorized=true.",
     _obj({"project": {"type": "string", "minLength": 1, "maxLength": 4096}, "authorized": {"type": "boolean"}}, ["project", "authorized"]),
     (), RISK_HIGH, CONFIRM_ALWAYS, False, True, False, True,
     "mordecai_apk_rebuild"),
    ("mordecai_apk_inspect_project", [], "Inspect a decoded apktool project directory.",
     _obj({"project": {"type": "string", "minLength": 1, "maxLength": 4096}}, ["project"]),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, True,
     "mordecai_apk_inspect_project"),
    ("mordecai_apk_signing_verify", [], "Verify an APK artifact against an explicit SHA-256 through the backend artifact verifier.",
     _obj({"artifact_path": {"type": "string", "minLength": 1, "maxLength": 4096}, "sha256": {"type": "string", "minLength": 64, "maxLength": 64, "pattern": "^[0-9A-Fa-f]{64}$"}}, ["artifact_path", "sha256"]),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, True,
     "mordecai_apk_signing_verify"),
    ("mordecai_android_apk_install", [], "Install an authorized APK on an authorized adb target.",
     _obj({"authorized": {"type": "boolean"}, "apk_path": {"type": "string", "minLength": 1, "maxLength": 4096}, "serial": {"type": "string", "minLength": 1, "maxLength": 128}}, ["authorized", "apk_path"]),
     (), RISK_CRITICAL, CONFIRM_ALWAYS, False, True, False, True,
     "mordecai_android_apk_install"),
    ("mordecai_android_app_launch", [], "Launch an authorized Android package on an authorized adb target.",
     _obj({"authorized": {"type": "boolean"}, "package": {"type": "string", "minLength": 1, "maxLength": 256}, "serial": {"type": "string", "minLength": 1, "maxLength": 128}}, ["authorized", "package"]),
     (), RISK_HIGH, CONFIRM_ALWAYS, False, True, False, True,
     "mordecai_android_app_launch"),
    ("mordecai_android_logcat", [], "Retrieve bounded adb logcat output; package filtering is optional.",
     _obj({"serial": {"type": "string", "minLength": 1, "maxLength": 128}, "lines": {"type": "integer", "minimum": 1, "maximum": 5000}, "package": {"type": "string", "minLength": 1, "maxLength": 256}}),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, True,
     "mordecai_android_logcat"),
    ("mordecai_apktool_search", [], "Search a decoded workspace-confined apktool project without arbitrary shell execution.",
     _obj({"project": {"type": "string", "minLength": 1, "maxLength": 4096}, "pattern": {"type": "string", "minLength": 1, "maxLength": 1000}, "offset": {"type": "integer", "minimum": 0, "maximum": 1000000}, "count": {"type": "integer", "minimum": 0, "maximum": 10000}}, ["project", "pattern"]),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, False,
     "mordecai_apktool_search"),
    ("mordecai_apktool_method_context", [], "Read bounded Smali method context and invocation evidence without executing or modifying it.",
     _obj({"project": {"type": "string", "minLength": 1, "maxLength": 4096}, "smali_file": {"type": "string", "minLength": 1, "maxLength": 4096}, "signature": {"type": "string", "minLength": 1, "maxLength": 512}}, ["project", "smali_file", "signature"]),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, False,
     "mordecai_apktool_method_context"),
    ("mordecai_toolchain_detect", [], "Detect available development toolchains on the local system (JDK, Gradle, Python, Node, Flutter, Rust, Go, C/C++, Git, Android tools).",
     _obj({"repo_dir": {"type": "string", "minLength": 1, "maxLength": 4096}}),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, True,
     "mordecai_toolchain_detect"),

    # ---- Providers & models ----
    ("mordecai_provider_list", [], "Retrieve the live provider inventory and routing profiles.",
     _empty, (), RISK_LOW, CONFIRM_NEVER, True, False, True, True,
     "mordecai_provider_list"),
    ("mordecai_provider_health", [], "Retrieve provider health snapshots; registration is not inference proof.",
     _empty, (), RISK_LOW, CONFIRM_NEVER, True, False, True, True,
     "mordecai_provider_health"),
    ("mordecai_provider_capabilities", [], "Retrieve backend capability metadata.",
     _empty, (), RISK_LOW, CONFIRM_NEVER, True, False, True, True,
     "mordecai_provider_capabilities"),
    ("mordecai_provider_execution_probe", [], "Execute a real provider probe only with authorized=true.",
     _obj({"message": {"type": "string", "minLength": 1, "maxLength": 4000}, "authorized": {"type": "boolean"}, "allow_paid": {"type": "boolean"}}),
     (), RISK_MEDIUM, CONFIRM_ALWAYS, False, True, False, True,
     "mordecai_provider_execution_probe"),
    ("mordecai_model_resource_fit", [], "Retrieve local-model resource metadata for fit assessment.",
     _obj({"model": {"type": "string", "minLength": 1, "maxLength": 4000}}, ["model"]),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, False,
     "mordecai_model_resource_fit"),
    ("mordecai_measured_models", [], "Probe configured provider model endpoints; never report registration as inference.",
     _empty, (), RISK_LOW, CONFIRM_NEVER, True, False, True, True,
     "mordecai_measured_models"),

    # ---- Plugin & workers ----
    ("mordecai_skills_catalog", [], "Retrieve discovered enabled skills from bundled, user and project roots.",
     _empty, (), RISK_LOW, CONFIRM_NEVER, True, False, True, False,
     "mordecai_skills_catalog"),
    ("mordecai_plugin_runtime", [], "Retrieve hash-pinned local plugin discovery and approval state.",
     _empty, (), RISK_LOW, CONFIRM_NEVER, True, False, True, False,
     "mordecai_plugin_runtime"),
    ("mordecai_plugin_archive_install", [], "Install a workspace-contained ZIP plugin archive only with explicit authorization.",
     _obj({"authorized": {"type": "boolean"}, "archive_path": {"type": "string", "minLength": 1, "maxLength": 4096}}, ["authorized", "archive_path"]),
     (), RISK_HIGH, CONFIRM_ALWAYS, False, True, False, False,
     "mordecai_plugin_archive_install"),
    ("mordecai_remote_workers", [], "Discover loopback/LAN Mordecai workers without pairing or executing tasks.",
     _obj({"broadcast_port": {"type": "integer", "minimum": 1024, "maximum": 65535}, "timeout_s": {"type": "number", "minimum": 0.1, "maximum": 10.0}}),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, True,
     "mordecai_remote_workers"),
    ("mordecai_remote_pair", [], "Pair a loopback or pinned HTTPS Mordecai worker only with explicit authorization.",
     _obj({"base_url": {"type": "string", "minLength": 1, "maxLength": 2048}, "pairing_secret": {"type": "string", "minLength": 1, "maxLength": 4096}, "certificate_fingerprint": {"type": "string", "minLength": 40, "maxLength": 128}, "authorized": {"type": "boolean"}}, ["base_url", "pairing_secret"]),
     (), RISK_HIGH, CONFIRM_ALWAYS, False, True, False, True,
     "mordecai_remote_pair"),
    ("mordecai_remote_status", [], "Retrieve status for an owned remote engineering task.",
     _obj({"task_id": {"type": "string", "minLength": 1, "maxLength": 128}}, ["task_id"]),
     (), RISK_LOW, CONFIRM_NEVER, True, False, True, True,
     "mordecai_remote_status"),
    ("mordecai_remote_submit_task", [], "Submit an engineering task to a paired worker with idempotency support.",
     _obj({"host_id": {"type": "string", "minLength": 1, "maxLength": 128}, "goal": {"type": "string", "minLength": 1, "maxLength": 12000}, "idempotency_key": {"type": "string", "minLength": 1, "maxLength": 128}, "authorized": {"type": "boolean"}}, ["host_id", "goal", "authorized"]),
     (), RISK_HIGH, CONFIRM_ALWAYS, False, True, False, True,
     "mordecai_remote_submit_task"),
    ("mordecai_remote_cancel_task", [], "Cancel an owned remote task only with explicit authorization.",
     _obj({"task_id": {"type": "string", "minLength": 1, "maxLength": 128}, "authorized": {"type": "boolean"}}, ["authorized", "task_id"]),
     (), RISK_MEDIUM, CONFIRM_ALWAYS, False, True, False, True,
     "mordecai_remote_cancel_task"),
    ("mordecai_remote_revoke", [], "Revoke a paired worker only with explicit authorization.",
     _obj({"worker_id": {"type": "string", "minLength": 1, "maxLength": 128}, "authorized": {"type": "boolean"}}, ["authorized", "worker_id"]),
     (), RISK_HIGH, CONFIRM_ALWAYS, False, True, False, True,
     "mordecai_remote_revoke"),
]


def build_registry(resolve_handler: Callable[[str], Callable | None]) -> ToolRegistry:
    """Build and populate the authoritative registry.

    ``resolve_handler(name)`` returns the handler function for a canonical
    tool name, or None. This keeps the registry transport-agnostic.
    """
    registry = ToolRegistry()
    for spec in _TOOL_SPECS:
        (canonical, aliases, description, schema, permissions, risk,
         confirm, read_only, destructive, idempotent, network_facing,
         title) = spec

        def _make_tool(name: str, tool_aliases: list[str]) -> Tool:
            return Tool(
                name=name,
                aliases=tool_aliases,
                description=description,
                input_schema=schema,
                handler=resolve_handler(name),
                permissions=permissions,
                risk_level=risk,
                confirmation_policy=confirm,
                read_only=read_only,
                destructive=destructive,
                idempotent=idempotent,
                network_facing=network_facing,
                host_compatible=ALL_HOSTS,
                annotation_title=title,
            )

        registry.register(_make_tool(canonical, list(aliases)))
        # Backward-compatible aliases: each older name remains a first-class
        # entry in tools/list and resolves to the same handler at call time.
        for alias in aliases:
            registry.register(_make_tool(alias, []))
    return registry
