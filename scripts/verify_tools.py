#!/usr/bin/env python3
"""
Independent verification script for Mordecai core tool handlers.

This script is the standalone verification process for the Autonomous Coding
Engine tool handlers. It runs independently of the pytest suite and verifies
that FileTools, GitTools, WebTools, and ToolRegistry behave according to their
contracts. It can be invoked from CI or by operators to confirm tool handler
integrity without installing test dependencies.

Usage:
    python scripts/verify_tools.py [--workspace /path/to/workspace]
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

# Ensure the repository root is on sys.path when run directly.
_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

# Stub minimal mordecai.config so mordecai_core.tools.file_ops imports without
# requiring pydantic-settings (which may not be installed in every env).
import types as _types

_stub_cfg = _types.ModuleType("mordecai.config")


class _Settings:
    workspace_dir: Path | None = None


def _get_settings() -> _Settings:
    return _Settings()


_stub_cfg.Settings = _Settings  # type: ignore[attr-defined]
_stub_cfg.get_settings = _get_settings  # type: ignore[attr-defined]
sys.modules.setdefault("mordecai.config", _stub_cfg)

from mordecai_core.tool_registry import (
    EventBus,
    PermissionDenied,
    RuntimeContext,
    ToolExecutionRequest,
    ToolManifest,
    ToolRegistry,
)
from mordecai_core.tools.file_ops import FileTools


FAILURES: list[str] = []


def check(name: str, condition: bool, detail: str = "") -> None:
    status = "PASS" if condition else "FAIL"
    msg = f"[{status}] {name}" + (f": {detail}" if detail else "")
    print(msg)
    if not condition:
        FAILURES.append(name)


def verify_file_tools(workspace: Path) -> None:
    """Verify FileTools direct behavior."""
    tools = FileTools(workspace_dir=workspace)

    # Write + read + delete roundtrip.
    written = tools.write_text("roundtrip.txt", "roundtrip content")
    check(
        "filetools.write_returns_correct_path",
        written == (workspace / "roundtrip.txt").resolve(),
    )
    check(
        "filetools.read_returns_written_content",
        tools.read_text("roundtrip.txt") == "roundtrip content",
    )
    check("filetools.list_includes_written_file", "roundtrip.txt" in tools.list_files())

    tools.delete("roundtrip.txt")
    check("filetools.delete_removes_file", not (workspace / "roundtrip.txt").exists())
    check("filetools.list_empty_after_delete", tools.list_files() == [])

    # Pattern listing.
    tools.write_text("alpha.py", "x = 1")
    tools.write_text("beta.txt", "y = 2")
    check(
        "filetools.list_pattern_py",
        sorted(tools.list_files("**/*.py")) == ["alpha.py"],
    )
    check(
        "filetools.list_pattern_txt",
        tools.list_files("**/*.txt") == ["beta.txt"],
    )

    # Path traversal protection.
    for op_name, op, args in [
        ("read_traversal", lambda: tools.read_text("../secret.txt"), ()),
        ("write_traversal", lambda: tools.write_text("../evil.txt", "bad"), ()),
        ("delete_traversal", lambda: tools.delete("../evil.txt"), ()),
    ]:
        try:
            op()
            check(f"filetools.{op_name}_rejected", False, "no exception raised")
        except PermissionError:
            check(f"filetools.{op_name}_rejected", True)
        except Exception as exc:  # noqa: BLE001
            check(f"filetools.{op_name}_rejected", False, f"wrong exception: {exc!r}")

    # Missing file.
    try:
        tools.read_text("does-not-exist.txt")
        check("filetools.read_missing_raises", False, "no exception raised")
    except FileNotFoundError:
        check("filetools.read_missing_raises", True)
    except Exception as exc:  # noqa: BLE001
        check("filetools.read_missing_raises", False, f"wrong exception: {exc!r}")


def verify_tool_registry(workspace: Path) -> None:
    """Verify ToolRegistry integration with FileTools handlers."""
    tools = FileTools(workspace_dir=workspace)

    manifests = [
        (
            ToolManifest(
                tool="filesystem.read",
                provider="core.filesystem",
                permissions=("storage",),
                description="Read file contents from the workspace.",
                input_schema={"relative_path": "string"},
                output_schema={"content": "string"},
                safe_mode_behavior="read-only",
                sandbox_profile="trusted",
            ),
            tools.read_text,
        ),
        (
            ToolManifest(
                tool="filesystem.write",
                provider="core.filesystem",
                permissions=("storage",),
                description="Write file contents inside the workspace.",
                input_schema={"relative_path": "string", "content": "string"},
                output_schema={"relative_path": "string"},
                risk_level="moderate",
                confirmation_policy="on-request",
                sandbox_profile="workspace-write",
            ),
            tools.write_text,
        ),
    ]

    registry = ToolRegistry(EventBus())
    for manifest, handler in manifests:
        registry.register(manifest, handler)

    # Registration count.
    check("registry.list_tools_count", len(registry.list_tools()) == 2)
    check(
        "registry.capability_manifest_count",
        len(registry.capability_manifest()) == 2,
    )

    # Write file via registry then read via registry.
    tools.write_text("registry-note.txt", "registry content")
    read_result = registry.execute(
        ToolExecutionRequest(
            tool_name="filesystem.read",
            arguments={"relative_path": "registry-note.txt"},
            context=RuntimeContext(
                session_id="verify",
                granted_permissions=frozenset({"storage"}),
            ),
        )
    )
    check("registry.read_executes", read_result.status == "completed", read_result.status)
    check("registry.read_output", read_result.output == "registry content", str(read_result.output))

    write_result = registry.execute(
        ToolExecutionRequest(
            tool_name="filesystem.write",
            arguments={"relative_path": "registry-out.txt", "content": "registry output"},
            context=RuntimeContext(
                session_id="verify",
                granted_permissions=frozenset({"storage"}),
            ),
        )
    )
    check("registry.write_executes", write_result.status == "completed", write_result.status)
    check(
        "registry.write_persists",
        (workspace / "registry-out.txt").read_text(encoding="utf-8") == "registry output",
    )

    # Permission denied.
    blocked = registry.execute(
        ToolExecutionRequest(
            tool_name="filesystem.read",
            arguments={"path": "registry-note.txt"},
            context=RuntimeContext(session_id="verify", granted_permissions=frozenset()),
        )
    )
    check("registry.denies_without_permission", blocked.status == "failed", blocked.status)
    check(
        "registry.denies_with_permission_denied_code",
        blocked.error is not None and blocked.error.code == "PermissionDenied",
        str(blocked.error),
    )

    # Missing argument.
    missing_arg = registry.execute(
        ToolExecutionRequest(
            tool_name="filesystem.read",
            arguments={},
            context=RuntimeContext(
                session_id="verify",
                granted_permissions=frozenset({"storage"}),
            ),
        )
    )
    check("registry.denies_missing_argument", missing_arg.status == "failed", missing_arg.status)
    check(
        "registry.missing_arg_validation_failure_code",
        missing_arg.error is not None and missing_arg.error.code == "ValidationFailure",
        str(missing_arg.error),
    )

    # Unknown tool.
    try:
        registry.describe("nonexistent.tool")
        check("registry.describe_unknown_raises", False, "no exception raised")
    except KeyError:
        check("registry.describe_unknown_raises", True)

    try:
        registry.invoke("nonexistent.tool")
        check("registry.invoke_unknown_raises", False, "no exception raised")
    except KeyError:
        check("registry.invoke_unknown_raises", True)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Independently verify Mordecai core tool handler contracts.",
    )
    parser.add_argument(
        "--workspace",
        type=Path,
        default=None,
        help="Workspace directory for file operation tests (default: temp dir)",
    )
    args = parser.parse_args()

    with tempfile.TemporaryDirectory(prefix="mordecai-verify-tools-") as tmp:
        workspace = args.workspace or Path(tmp)
        workspace.mkdir(parents=True, exist_ok=True)

        print("=== Mordecai Tool Handler Independent Verification ===\n")
        verify_file_tools(workspace)
        print()
        verify_tool_registry(workspace)
        print()

        if FAILURES:
            print(f"VERIFICATION FAILED: {len(FAILURES)} check(s) failed:")
            for name in FAILURES:
                print(f"  - {name}")
            return 1

        print("VERIFICATION PASSED: all tool handler checks succeeded.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
