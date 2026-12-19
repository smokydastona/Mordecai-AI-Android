"""
ToolRegistry – typed, validated tool registry for the coding‑agent tool
ecosystem (Part D2).

Each tool declares:
  * Unique identifier
  * Input schema
  * Output schema
  * Permission scope (READ | ANALYZE | WRITE | EXECUTE | BUILD | DEVICE |
    NETWORK | GIT_COMMIT | GIT_PUSH | DESTRUCTIVE)
  * Risk level (low | medium | high | critical)
  * Timeout (seconds)
  * Maximum output size (bytes)
  * Audit requirements (boolean / description)
  * Cancellation behaviour (supported | unsupported)
  * Whether explicit operator approval is required

No model‑generated arbitrary Python / shell / executable code may bypass
the registered execution policy.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


PermissionScope = str  # one of READ | ANALYZE | WRITE | EXECUTE | BUILD | DEVICE | NETWORK | GIT_COMMIT | GIT_PUSH | DESTRUCTIVE


@dataclass(frozen=True)
class ToolDescriptor:
    """Describes a single registered tool."""
    tool_id: str
    name: str
    description: str
    input_schema: Dict[str, Any]
    output_schema: Dict[str, Any]
    permission_scope: PermissionScope
    risk_level: str  # low | medium | high | critical
    timeout_seconds: int
    max_output_bytes: int
    audit_required: bool
    cancellation_supported: bool
    requires_operator_approval: bool


@dataclass
class ToolRegistry:
    """Registry mapping tool IDs to ToolDescriptor objects."""

    _tools: Dict[str, ToolDescriptor] = field(default_factory=dict)

    def register(self, descriptor: ToolDescriptor) -> None:
        if descriptor.tool_id in self._tools:
            raise KeyError(f"Tool {descriptor.tool_id} already registered")
        self._tools[descriptor.tool_id] = descriptor

    def get(self, tool_id: str) -> ToolDescriptor | None:
        return self._tools.get(tool_id)

    def all_tools(self) -> List[ToolDescriptor]:
        return list(self._tools.values())

    def __contains__(self, tool_id: str) -> bool:
        return tool_id in self._tools

    def provider_tools(self, tool_ids: Iterable[str] | None = None) -> list[dict]:
        """Return provider schemas, optionally restricted to registered IDs."""
        tools: list[dict] = []
        descriptors = (
            self._tools.values()
            if tool_ids is None
            else (self._tools.get(tool_id) for tool_id in tool_ids)
        )
        for descriptor in descriptors:
            if descriptor is None:
                raise KeyError("requested provider schema for an unregistered tool")
            tools.append({
                "type": "function",
                "function": {
                    "name": descriptor.tool_id,
                    "description": descriptor.description,
                    "parameters": descriptor.input_schema,
                },
            })
        return tools


READ_TOOL_IDS = frozenset({
    "repository_tree", "list_files", "read_file", "read_multiple_files",
    "search_files", "find_symbol", "find_references", "get_file_metadata",
    "get_diff", "git_status", "git_diff", "git_log", "git_branch",
    "detect_project_type", "inspect_dependencies", "inspect_build_failure",
    "inspect_test_failure", "get_execution_capabilities", "get_task_status",
    "repository_context", "documentation_search",
})

WRITE_TOOL_IDS = frozenset({
    "create_directory", "create_file", "write_file", "edit_file",
    "apply_patch", "delete_file", "rollback_file", "git_checkout",
    "git_create_branch", "git_commit",
})


def authorize_tool(tool_id: str, permissions: Any) -> None:
    if tool_id in READ_TOOL_IDS and not getattr(permissions, "allow_file_reads", False):
        raise PermissionError("File reading is not authorized (allow_file_reads=False)")
    if tool_id in WRITE_TOOL_IDS and not getattr(permissions, "allow_file_writes", False):
        raise PermissionError("File modification is not authorized (allow_file_writes=False)")
    if tool_id == "run_command" and not getattr(permissions, "allow_commands", False):
        raise PermissionError("Command execution is not authorized (allow_commands=False)")


SPECIALIST_TOOLSETS: dict[str, tuple[str, ...]] = {
    "architect": ("repository_tree", "list_files", "read_file", "read_multiple_files",
                  "search_files", "find_symbol", "find_references", "get_file_metadata",
                  "repository_context", "documentation_search", "get_diff",
                  "git_status", "git_diff", "git_log", "git_branch",
                  "get_execution_capabilities"),
    "repository_analyst": ("repository_tree", "list_files", "read_file", "read_multiple_files",
                           "search_files", "find_symbol", "find_references", "get_file_metadata",
                           "repository_context", "documentation_search", "detect_project_type",
                           "inspect_dependencies", "get_diff", "git_status", "git_diff",
                           "git_log", "git_branch"),
    "developer": ("repository_tree", "list_files", "read_file", "read_multiple_files",
                  "search_files", "find_symbol", "find_references", "get_file_metadata", "create_file",
                  "repository_context", "documentation_search", "write_file", "edit_file",
                  "apply_patch", "delete_file",
                  "get_diff", "git_status", "git_diff", "git_log", "git_branch",
                  "rollback_file", "run_command", "run_tests",
                  "run_linter", "run_type_checker", "run_build"),
    "debugger": ("repository_tree", "list_files", "read_file", "search_files",
                 "find_symbol", "find_references", "run_command", "run_tests",
                 "inspect_build_failure", "inspect_test_failure", "analyze_crash", "get_diff"),
    "test_engineer": ("repository_tree", "list_files", "read_file", "search_files",
                      "find_symbol", "run_command", "run_tests", "run_linter",
                      "run_type_checker", "run_build", "inspect_test_failure", "get_diff"),
    "security_reviewer": ("repository_tree", "list_files", "read_file", "search_files",
                          "find_symbol", "find_references", "inspect_dependencies",
                          "documentation_search", "get_diff", "run_linter"),
    "performance_engineer": ("repository_tree", "list_files", "read_file", "search_files",
                             "run_command", "run_tests", "run_build", "get_diff"),
    "android_engineer": ("repository_tree", "list_files", "read_file", "search_files",
                         "find_symbol", "run_command", "run_tests", "run_build",
                         "inspect_build_failure", "get_diff"),
    "linux_engineer": ("repository_tree", "list_files", "read_file", "search_files",
                       "find_symbol", "run_command", "run_tests", "run_build",
                       "inspect_build_failure", "get_diff"),
    "documentation_engineer": ("repository_tree", "list_files", "read_file", "search_files",
                               "documentation_search", "create_file", "write_file",
                               "edit_file", "get_diff"),
    "verifier": ("repository_tree", "list_files", "read_file", "read_multiple_files",
                 "search_files", "find_symbol", "find_references", "get_file_metadata",
                 "repository_context", "documentation_search", "run_command", "run_tests",
                 "run_linter", "run_type_checker", "run_build",
                 "inspect_build_failure", "inspect_test_failure", "get_diff",
                 "git_status", "git_diff", "git_log", "git_branch",
                 "get_execution_capabilities", "get_task_status"),
    "operator": ("get_diff", "get_task_status", "cancel_task", "rollback_file"),
}


def specialist_tools(role: str) -> tuple[str, ...]:
    try:
        return SPECIALIST_TOOLSETS[role]
    except KeyError as exc:
        raise KeyError(f"unknown specialist role {role!r}") from exc


# --------------------------------------------------------------------------- #
# Build the registry with all required D2 tools.
# --------------------------------------------------------------------------- #

def default_tool_registry() -> ToolRegistry:
    registry = ToolRegistry()

    # READ‑only tools
    registry.register(ToolDescriptor(
        tool_id="read_file",
        name="Read File",
        description="Bounded text and source inspection inside the workspace.",
        input_schema={"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]},
        output_schema={"type": "object", "properties": {
            "path": {"type": "string"},
            "text": {"type": "string"},
            "truncated": {"type": "boolean"},
        }},
        permission_scope="READ",
        risk_level="low",
        timeout_seconds=30,
        max_output_bytes=20_000,
        audit_required=True,
        cancellation_supported=False,
        requires_operator_approval=False,
    ))

    registry.register(ToolDescriptor(
        tool_id="search_files",
        name="Search Files",
        description="Regex and literal repository search.",
        input_schema={"type": "object", "properties": {"pattern": {"type": "string"}}, "required": ["pattern"]},
        output_schema={"type": "object", "properties": {
            "pattern": {"type": "string"},
            "hits": {"type": "array"},
        }},
        permission_scope="READ",
        risk_level="low",
        timeout_seconds=30,
        max_output_bytes=10_000,
        audit_required=True,
        cancellation_supported=True,
        requires_operator_approval=False,
    ))

    registry.register(ToolDescriptor(
        tool_id="list_files",
        name="List Files",
        description="Workspace tree exploration.",
        input_schema={"type": "object", "properties": {"path": {"type": "string"}}},
        output_schema={"type": "object", "properties": {
            "path": {"type": "string"},
            "files": {"type": "array", "items": {"type": "string"}},
            "truncated": {"type": "boolean"},
        }},
        permission_scope="READ",
        risk_level="low",
        timeout_seconds=30,
        max_output_bytes=10_000,
        audit_required=True,
        cancellation_supported=False,
        requires_operator_approval=False,
    ))

    registry.register(ToolDescriptor(
        tool_id="repository_context",
        name="Repository Context",
        description="Retrieve relevant source context within a bounded character budget.",
        input_schema={"type": "object", "properties": {
            "query": {"type": "string", "minLength": 1, "maxLength": 500},
            "budget_chars": {"type": "integer", "minimum": 1_000, "maximum": 12_000},
        }, "required": ["query"]},
        output_schema={"type": "object", "properties": {
            "query": {"type": "string"},
            "context": {"type": "array", "items": {"type": "object", "properties": {
                "file": {"type": "string"},
                "score": {"type": "integer"},
                "chars": {"type": "integer"},
                "symbols": {"type": "array", "items": {"type": "string"}},
                "text_truncated": {"type": "boolean"},
                "text": {"type": "string"},
                "citation": {"type": "string"},
            }}},
        }},
        permission_scope="READ",
        risk_level="low",
        timeout_seconds=60,
        max_output_bytes=50_000,
        audit_required=True,
        cancellation_supported=False,
        requires_operator_approval=False,
    ))

    registry.register(ToolDescriptor(
        tool_id="inspect_dependencies",
        name="Inspect Dependencies",
        description="Inspect bounded PEP 621, npm package.json, and requirements.txt manifests.",
        input_schema={"type": "object", "properties": {
            "package": {"type": "string", "minLength": 1, "maxLength": 200},
        }},
        output_schema={"type": "object", "properties": {
            "package": {"type": ["string", "null"]},
            "dependencies": {"type": "array", "items": {"type": "object", "properties": {
                "name": {"type": "string"},
                "requirement": {"type": "string"},
                "requirement_truncated": {"type": "boolean"},
                "source": {"type": "string"},
                "group": {"type": "string"},
            }}},
            "dependency_count": {"type": "integer"},
            "manifests": {"type": "array", "items": {"type": "object"}},
            "unsupported_manifests": {"type": "array", "items": {"type": "object"}},
            "unresolved_entries": {"type": "array", "items": {"type": "object"}},
            "truncated": {"type": "boolean"},
        }},
        permission_scope="READ",
        risk_level="low",
        timeout_seconds=30,
        max_output_bytes=24_000,
        audit_required=True,
        cancellation_supported=False,
        requires_operator_approval=False,
    ))

    registry.register(ToolDescriptor(
        tool_id="documentation_search",
        name="Documentation Search",
        description="Case-insensitive literal search over bounded project documentation files.",
        input_schema={"type": "object", "properties": {
            "query": {"type": "string", "minLength": 1, "maxLength": 200},
        }, "required": ["query"]},
        output_schema={"type": "object", "properties": {
            "query": {"type": "string"},
            "results": {"type": "array", "items": {"type": "object", "properties": {
                "file": {"type": "string"},
                "line": {"type": "integer"},
                "text": {"type": "string"},
            }}},
            "files_scanned": {"type": "integer"},
            "truncated": {"type": "boolean"},
        }},
        permission_scope="READ",
        risk_level="low",
        timeout_seconds=30,
        max_output_bytes=20_000,
        audit_required=True,
        cancellation_supported=False,
        requires_operator_approval=False,
    ))

    # WRITE tools
    registry.register(ToolDescriptor(
        tool_id="write_file",
        name="Write File",
        description="Controlled file creation and updates.",
        input_schema={"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}}, "required": ["path", "content"]},
        output_schema={"type": "object", "properties": {
            "path": {"type": "string"},
            "bytes_written": {"type": "integer"},
            "snapshot_dir": {"type": "string"},
        }},
        permission_scope="WRITE",
        risk_level="medium",
        timeout_seconds=60,
        max_output_bytes=100_000,
        audit_required=True,
        cancellation_supported=False,
        requires_operator_approval=False,
    ))

    registry.register(ToolDescriptor(
        tool_id="apply_patch",
        name="Apply Patch",
        description="Context‑checked patch application.",
        input_schema={"type": "object", "properties": {"patch": {"type": "string"}}},
        output_schema={"type": "object", "properties": {"applied": {"type": "boolean"}}},
        permission_scope="WRITE",
        risk_level="medium",
        timeout_seconds=60,
        max_output_bytes=20_000,
        audit_required=True,
        cancellation_supported=False,
        requires_operator_approval=True,
    ))

    registry.register(ToolDescriptor(
        tool_id="patch_preview",
        name="Patch Preview",
        description="Preview patch before applying.",
        input_schema={"type": "object", "properties": {"patch": {"type": "string"}}},
        output_schema={"type": "object", "properties": {"preview": {"type": "string"}}},
        permission_scope="READ",
        risk_level="low",
        timeout_seconds=30,
        max_output_bytes=20_000,
        audit_required=True,
        cancellation_supported=False,
        requires_operator_approval=False,
    ))

    registry.register(ToolDescriptor(
        tool_id="delete_file",
        name="Delete File",
        description="Explicitly approved deletion.",
        input_schema={"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]},
        output_schema={"type": "object", "properties": {
            "path": {"type": "string"},
            "deleted": {"type": "boolean"},
        }},
        permission_scope="DESTRUCTIVE",
        risk_level="high",
        timeout_seconds=30,
        max_output_bytes=5_000,
        audit_required=True,
        cancellation_supported=False,
        requires_operator_approval=True,
    ))

    # EXECUTE tools
    registry.register(ToolDescriptor(
        tool_id="run_command",
        name="Run Command",
        description="Sandboxed argv execution.",
        input_schema={"type": "object", "properties": {"argv": {"type": "array", "items": {"type": "string"}}}, "required": ["argv"]},
        output_schema={"type": "object", "properties": {
            "argv": {"type": "array", "items": {"type": "string"}},
            "stdout": {"type": "string"},
            "stderr": {"type": "string"},
            "exit_code": {"type": "integer"},
            "timed_out": {"type": "boolean"},
        }},
        permission_scope="EXECUTE",
        risk_level="high",
        timeout_seconds=120,
        max_output_bytes=50_000,
        audit_required=True,
        cancellation_supported=True,
        requires_operator_approval=True,
    ))

    registry.register(ToolDescriptor(
        tool_id="run_tests",
        name="Run Tests",
        description="Targeted and full test execution.",
        input_schema={"type": "object", "properties": {"test_paths": {"type": "array"}, "timeout": {"type": "integer"}}},
        output_schema={"type": "object", "properties": {"passed": {"type": "boolean"}, "failures": {"type": "array"}}},
        permission_scope="EXECUTE",
        risk_level="medium",
        timeout_seconds=300,
        max_output_bytes=50_000,
        audit_required=True,
        cancellation_supported=True,
        requires_operator_approval=True,
    ))

    registry.register(ToolDescriptor(
        tool_id="run_linter",
        name="Run Linter",
        description="Static analysis.",
        input_schema={"type": "object", "properties": {"paths": {"type": "array"}}},
        output_schema={"type": "object", "properties": {"issues": {"type": "array"}}},
        permission_scope="ANALYZE",
        risk_level="low",
        timeout_seconds=120,
        max_output_bytes=30_000,
        audit_required=True,
        cancellation_supported=False,
        requires_operator_approval=False,
    ))

    registry.register(ToolDescriptor(
        tool_id="run_build",
        name="Run Build",
        description="Platform‑specific build.",
        input_schema={"type": "object", "properties": {"build_system": {"type": "string"}, "target": {"type": "string"}}},
        output_schema={"type": "object", "properties": {"success": {"type": "boolean"}, "artifacts": {"type": "array"}}},
        permission_scope="BUILD",
        risk_level="high",
        timeout_seconds=600,
        max_output_bytes=50_000,
        audit_required=True,
        cancellation_supported=True,
        requires_operator_approval=True,
    ))

    registry.register(ToolDescriptor(
        tool_id="benchmark",
        name="Benchmark",
        description="Measured performance testing.",
        input_schema={"type": "object", "properties": {"target": {"type": "string"}, "runs": {"type": "integer"}}},
        output_schema={"type": "object", "properties": {"metrics": {"type": "object"}}},
        permission_scope="EXECUTE",
        risk_level="low",
        timeout_seconds=120,
        max_output_bytes=20_000,
        audit_required=True,
        cancellation_supported=True,
        requires_operator_approval=False,
    ))

    registry.register(ToolDescriptor(
        tool_id="inspect_errors",
        name="Inspect Errors",
        description="Structured failure analysis.",
        input_schema={"type": "object", "properties": {"error_output": {"type": "string"}}},
        output_schema={"type": "object", "properties": {"root_cause": {"type": "string"}, "affected_files": {"type": "array"}}},
        permission_scope="READ",
        risk_level="low",
        timeout_seconds=30,
        max_output_bytes=10_000,
        audit_required=True,
        cancellation_supported=False,
        requires_operator_approval=False,
    ))

    registry.register(ToolDescriptor(
        tool_id="change_impact",
        name="Change Impact",
        description="Affected dependency and test analysis.",
        input_schema={"type": "object", "properties": {"changed_files": {"type": "array"}}},
        output_schema={"type": "object", "properties": {"affected_tests": {"type": "array"}, "affected_symbols": {"type": "array"}}},
        permission_scope="READ",
        risk_level="low",
        timeout_seconds=60,
        max_output_bytes=10_000,
        audit_required=True,
        cancellation_supported=False,
        requires_operator_approval=False,
    ))

    registry.register(ToolDescriptor(
        tool_id="verify_change",
        name="Verify Change",
        description="Independent verification.",
        input_schema={"type": "object", "properties": {"diff": {"type": "string"}}},
        output_schema={"type": "object", "properties": {"verified": {"type": "boolean"}, "evidence": {"type": "string"}}},
        permission_scope="READ",
        risk_level="medium",
        timeout_seconds=60,
        max_output_bytes=20_000,
        audit_required=True,
        cancellation_supported=False,
        requires_operator_approval=False,
    ))

    registry.register(ToolDescriptor(
        tool_id="create_checkpoint",
        name="Create Checkpoint",
        description="Durable task checkpoint.",
        input_schema={"type": "object", "properties": {"task_id": {"type": "string"}, "payload": {"type": "object"}}},
        output_schema={"type": "object", "properties": {"checkpoint_id": {"type": "string"}}},
        permission_scope="WRITE",
        risk_level="low",
        timeout_seconds=30,
        max_output_bytes=5_000,
        audit_required=True,
        cancellation_supported=False,
        requires_operator_approval=False,
    ))

    registry.register(ToolDescriptor(
        tool_id="restore_checkpoint",
        name="Restore Checkpoint",
        description="Recover interrupted work.",
        input_schema={"type": "object", "properties": {"checkpoint_id": {"type": "string"}}},
        output_schema={"type": "object", "properties": {"restored": {"type": "boolean"}, "task": {"type": "object"}}},
        permission_scope="READ",
        risk_level="low",
        timeout_seconds=30,
        max_output_bytes=10_000,
        audit_required=True,
        cancellation_supported=False,
        requires_operator_approval=False,
    ))

    # GIT tools
    registry.register(ToolDescriptor(
        tool_id="git_status",
        name="Git Status",
        description="Read-only, bounded working-tree status and branch summary.",
        input_schema={"type": "object", "properties": {}},
        output_schema={"type": "object", "properties": {
            "branch_status": {"type": "string"},
            "entries": {"type": "array", "items": {"type": "string"}},
            "dirty": {"type": "boolean"},
            "truncated": {"type": "boolean"},
        }},
        permission_scope="READ",
        risk_level="low",
        timeout_seconds=10,
        max_output_bytes=12_000,
        audit_required=True,
        cancellation_supported=False,
        requires_operator_approval=False,
    ))

    registry.register(ToolDescriptor(
        tool_id="git_diff",
        name="Git Diff",
        description="Read-only, bounded diff of staged and unstaged changes from HEAD.",
        input_schema={"type": "object", "properties": {}},
        output_schema={"type": "object", "properties": {
            "diff": {"type": "string"},
            "truncated": {"type": "boolean"},
        }},
        permission_scope="READ",
        risk_level="low",
        timeout_seconds=10,
        max_output_bytes=8_000,
        audit_required=True,
        cancellation_supported=False,
        requires_operator_approval=False,
    ))

    registry.register(ToolDescriptor(
        tool_id="git_log",
        name="Git Log",
        description="Read-only, bounded summary of up to 20 recent commits.",
        input_schema={"type": "object", "properties": {}},
        output_schema={"type": "object", "properties": {
            "commits": {"type": "array", "items": {"type": "string"}},
            "truncated": {"type": "boolean"},
        }},
        permission_scope="READ",
        risk_level="low",
        timeout_seconds=10,
        max_output_bytes=12_000,
        audit_required=True,
        cancellation_supported=False,
        requires_operator_approval=False,
    ))

    registry.register(ToolDescriptor(
        tool_id="git_branch",
        name="Git Branch",
        description="Read-only, bounded list of local branches.",
        input_schema={"type": "object", "properties": {}},
        output_schema={"type": "object", "properties": {
            "branches": {"type": "array", "items": {"type": "string"}},
            "truncated": {"type": "boolean"},
        }},
        permission_scope="READ",
        risk_level="low",
        timeout_seconds=10,
        max_output_bytes=8_000,
        audit_required=True,
        cancellation_supported=False,
        requires_operator_approval=False,
    ))

    registry.register(ToolDescriptor(
        tool_id="git_commit",
        name="Git Commit",
        description="Authorized commit.",
        input_schema={"type": "object", "properties": {"message": {"type": "string"}, "files": {"type": "array"}}},
        output_schema={"type": "object", "properties": {"commit_hash": {"type": "string"}}},
        permission_scope="GIT_COMMIT",
        risk_level="high",
        timeout_seconds=30,
        max_output_bytes=5_000,
        audit_required=True,
        cancellation_supported=False,
        requires_operator_approval=True,
    ))

    input_schemas = {
        "repository_tree": {
            "type": "object",
            "properties": {"path": {"type": "string"}},
        },
        "read_multiple_files": {
            "type": "object",
            "properties": {
                "paths": {
                    "type": "array",
                    "items": {"type": "string"},
                    "minItems": 1,
                    "maxItems": 5,
                },
            },
            "required": ["paths"],
        },
        "create_file": {
            "type": "object",
            "properties": {"path": {"type": "string"}, "content": {"type": "string"}},
            "required": ["path", "content"],
        },
        "find_symbol": {
            "type": "object",
            "properties": {"name": {"type": "string"}},
            "required": ["name"],
        },
        "find_references": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "maxLength": 200},
                "limit": {"type": "integer", "minimum": 1, "maximum": 100},
            },
            "required": ["name"],
        },
        "get_file_metadata": {
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": ["path"],
        },
        "detect_project_type": {
            "type": "object",
            "properties": {"path": {"type": "string"}},
        },
        "get_execution_capabilities": {
            "type": "object",
            "properties": {},
        },
        "get_diff": {
            "type": "object",
            "properties": {"path": {"type": "string"}},
        },
        "rollback_file": {
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": ["path"],
        },
    }

    tool_descriptions = {
        "repository_tree": "List workspace files recursively, optionally starting at a confined directory.",
        "read_multiple_files": "Read up to five confined text files, with each result capped at 4,000 characters.",
        "find_references": "Find literal text references in indexed workspace files; regex metacharacters are treated literally.",
        "get_file_metadata": "Return the size and extension of one confined workspace file.",
        "detect_project_type": "Detect common project manifests in the workspace or a confined subdirectory.",
        "get_execution_capabilities": "Report the current sandbox and host isolation capabilities without executing commands.",
    }

    output_schemas = {
        "repository_tree": {"type": "object", "properties": {
            "path": {"type": "string"},
            "files": {"type": "array", "items": {"type": "string"}},
            "truncated": {"type": "boolean"},
        }},
        "read_multiple_files": {"type": "object", "properties": {
            "files": {"type": "array", "items": {"type": "object", "properties": {
                "path": {"type": "string"},
                "text": {"type": "string"},
                "truncated": {"type": "boolean"},
            }}},
        }},
        "find_references": {"type": "object", "properties": {
            "name": {"type": "string"},
            "references": {"type": "array"},
        }},
        "get_file_metadata": {"type": "object", "properties": {
            "path": {"type": "string"},
            "size_bytes": {"type": "integer"},
            "extension": {"type": "string"},
        }},
        "detect_project_type": {"type": "object", "properties": {
            "path": {"type": "string"},
            "project_types": {"type": "array", "items": {"type": "string"}},
            "manifests": {"type": "array", "items": {"type": "string"}},
        }},
        "get_execution_capabilities": {"type": "object", "properties": {
            "tools": {"type": "object"},
            "namespace_isolation_available": {"type": "boolean"},
            "platform": {"type": "string"},
            "strong_isolation_available": {"type": "boolean"},
            "note": {"type": "string"},
        }},
        "create_file": {"type": "object", "properties": {
            "path": {"type": "string"},
            "bytes_written": {"type": "integer"},
            "snapshot_dir": {"type": "string"},
        }},
        "find_symbol": {"type": "object", "properties": {
            "name": {"type": "string"},
            "symbols": {"type": "array"},
        }},
        "get_diff": {"type": "object", "properties": {
            "diff": {"type": "string"},
            "changed_files": {"type": "integer"},
        }},
        "rollback_file": {"type": "object", "properties": {
            "path": {"type": "string"},
            "rolled_back": {"type": "boolean"},
        }},
    }

    for tool_id, scope, risk, timeout, approval in (
        ("repository_tree", "READ", "low", 30, False),
        ("read_multiple_files", "READ", "low", 30, False),
        ("find_symbol", "READ", "low", 30, False),
        ("find_references", "READ", "low", 30, False),
        ("get_file_metadata", "READ", "low", 30, False),
        ("create_directory", "WRITE", "medium", 30, False),
        ("create_file", "WRITE", "medium", 30, False),
        ("edit_file", "WRITE", "medium", 60, False),
        ("get_diff", "READ", "low", 30, False),
        ("rollback_file", "WRITE", "high", 60, True),
        ("git_status", "READ", "low", 30, False),
        ("git_diff", "READ", "low", 30, False),
        ("git_log", "READ", "low", 30, False),
        ("git_branch", "READ", "low", 30, False),
        ("git_checkout", "WRITE", "high", 60, True),
        ("git_create_branch", "WRITE", "medium", 60, True),
        ("git_commit", "WRITE", "high", 60, True),
        ("detect_project_type", "READ", "low", 30, False),
        ("inspect_build_failure", "READ", "low", 30, False),
        ("inspect_test_failure", "READ", "low", 30, False),
        ("analyze_crash", "READ", "low", 30, False),
        ("get_execution_capabilities", "READ", "low", 30, False),
        ("get_task_status", "READ", "low", 30, False),
        ("cancel_task", "DESTRUCTIVE", "high", 30, True),
    ):
        if tool_id not in registry:
            registry.register(ToolDescriptor(
                tool_id=tool_id,
                name=tool_id.replace("_", " ").title(),
                description=tool_descriptions.get(
                    tool_id, f"Mordecai coding-engine tool: {tool_id}"),
                input_schema=input_schemas.get(tool_id, {"type": "object", "properties": {}}),
                output_schema=output_schemas.get(
                    tool_id, {"type": "object", "properties": {}}),
                permission_scope=scope,
                risk_level=risk,
                timeout_seconds=timeout,
                max_output_bytes=20_000,
                audit_required=True,
                cancellation_supported=True,
                requires_operator_approval=approval,
            ))

    return registry


if __name__ == "__main__":
    reg = default_tool_registry()
    print(f"Registered {len(reg.all_tools())} tools")
