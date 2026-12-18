"""Dedicated tests for Mordecai core tool handlers.

These tests exercise FileTools directly and through the ToolRegistry,
independent of the general pytest suite. They form the independent
verification process for the Autonomous Coding Engine tool handlers.

Note: `mordecai_core.tools.file_ops` imports `mordecai.config.get_settings`
at module import time, which requires pydantic-settings. Since that package
may not be installed in every environment, we stub a minimal `mordecai.config`
module here so FileTools can be constructed directly with a workspace_dir
and tested without the full Settings subsystem.
"""

from __future__ import annotations

import sys
import types
from pathlib import Path

import pytest

# --- Stub minimal mordecai.config so mordecai_core.tools.file_ops imports ---
_stub = types.ModuleType("mordecai.config")


class _Settings:
    workspace_dir: Path | None = None


def get_settings() -> _Settings:
    return _Settings()


_stub.Settings = _Settings  # type: ignore[attr-defined]
_stub.get_settings = get_settings  # type: ignore[attr-defined]
sys.modules.setdefault("mordecai.config", _stub)
# ---------------------------------------------------------------------------

from mordecai_core.events import EventBus
from mordecai_core.tool_registry import (
    PermissionDenied,
    RuntimeContext,
    ToolExecutionRequest,
    ToolManifest,
    ToolRegistry,
    ToolValidationFailure,
)
from mordecai_core.tools.file_ops import FileTools


# ---------------------------------------------------------------------------
# FileTools direct tests
# ---------------------------------------------------------------------------

def test_file_tools_write_read_delete_roundtrip(tmp_path: Path):
    tools = FileTools(workspace_dir=tmp_path)

    written = tools.write_text("hello.txt", "hello world")
    assert written == tmp_path / "hello.txt"
    assert written.read_text(encoding="utf-8") == "hello world"

    content = tools.read_text("hello.txt")
    assert content == "hello world"

    files = tools.list_files()
    assert "hello.txt" in files

    tools.delete("hello.txt")
    assert not (tmp_path / "hello.txt").exists()
    assert tools.list_files() == []


def test_file_tools_list_with_pattern(tmp_path: Path):
    tools = FileTools(workspace_dir=tmp_path)
    tools.write_text("a.py", "x = 1")
    tools.write_text("b.txt", "y = 2")
    tools.write_text("sub/c.py", "z = 3")

    py_files = tools.list_files("**/*.py")
    assert sorted(py_files) == ["a.py", "sub/c.py"]

    txt_files = tools.list_files("**/*.txt")
    assert txt_files == ["b.txt"]


def test_file_tools_rejects_path_traversal(tmp_path: Path):
    tools = FileTools(workspace_dir=tmp_path)

    with pytest.raises(PermissionError):
        tools.read_text("../secret.txt")

    with pytest.raises(PermissionError):
        tools.write_text("../evil.txt", "bad")

    with pytest.raises(PermissionError):
        tools.delete("../evil.txt")


def test_file_tools_read_missing_file_raises(tmp_path: Path):
    tools = FileTools(workspace_dir=tmp_path)
    with pytest.raises(FileNotFoundError):
        tools.read_text("does-not-exist.txt")


# ---------------------------------------------------------------------------
# ToolRegistry integration with FileTools handlers
# ---------------------------------------------------------------------------

def _file_tools_manifests(workspace_dir: Path) -> list[tuple[ToolManifest, object]]:
    tools = FileTools(workspace_dir=workspace_dir)
    return [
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


def test_tool_registry_executes_file_read(tmp_path: Path):
    registry = ToolRegistry(EventBus())
    for manifest, handler in _file_tools_manifests(tmp_path):
        registry.register(manifest, handler)

    tools = FileTools(workspace_dir=tmp_path)
    tools.write_text("note.txt", "registry read test")

    result = registry.execute(
        ToolExecutionRequest(
            tool_name="filesystem.read",
            arguments={"relative_path": "note.txt"},
            context=RuntimeContext(
                session_id="test",
                granted_permissions=frozenset({"storage"}),
            ),
        )
    )

    assert result.status == "completed"
    assert result.output == "registry read test"


def test_tool_registry_executes_file_write(tmp_path: Path):
    registry = ToolRegistry(EventBus())
    for manifest, handler in _file_tools_manifests(tmp_path):
        registry.register(manifest, handler)

    result = registry.execute(
        ToolExecutionRequest(
            tool_name="filesystem.write",
            arguments={"relative_path": "registry.txt", "content": "registry write test"},
            context=RuntimeContext(
                session_id="test",
                granted_permissions=frozenset({"storage"}),
            ),
        )
    )

    assert result.status == "completed"
    assert result.output == tmp_path / "registry.txt"
    assert (tmp_path / "registry.txt").read_text(encoding="utf-8") == "registry write test"


def test_tool_registry_denies_without_storage_permission(tmp_path: Path):
    registry = ToolRegistry(EventBus())
    for manifest, handler in _file_tools_manifests(tmp_path):
        registry.register(manifest, handler)

    result = registry.execute(
        ToolExecutionRequest(
            tool_name="filesystem.read",
            arguments={"path": "note.txt"},
            context=RuntimeContext(
                session_id="test",
                granted_permissions=frozenset(),
            ),
        )
    )

    assert result.status == "failed"
    assert result.error is not None
    assert result.error.code == "PermissionDenied"


def test_tool_registry_denies_missing_argument(tmp_path: Path):
    registry = ToolRegistry(EventBus())
    for manifest, handler in _file_tools_manifests(tmp_path):
        registry.register(manifest, handler)

    result = registry.execute(
        ToolExecutionRequest(
            tool_name="filesystem.read",
            arguments={},
            context=RuntimeContext(
                session_id="test",
                granted_permissions=frozenset({"storage"}),
            ),
        )
    )

    assert result.status == "failed"
    assert result.error is not None
    assert result.error.code == "ValidationFailure"


def test_tool_registry_capability_manifest(tmp_path: Path):
    registry = ToolRegistry(EventBus())
    for manifest, handler in _file_tools_manifests(tmp_path):
        registry.register(manifest, handler)

    caps = registry.capability_manifest()
    assert len(caps) == 2
    tool_names = {c["tool"] for c in caps}
    assert tool_names == {"filesystem.read", "filesystem.write"}

    read_cap = next(c for c in caps if c["tool"] == "filesystem.read")
    assert read_cap["safe_mode_behavior"] == "read-only"
    assert read_cap["sandbox_profile"] == "trusted"
    assert read_cap["confirmation_policy"] == "never"

    write_cap = next(c for c in caps if c["tool"] == "filesystem.write")
    assert write_cap["risk_level"] == "moderate"
    assert write_cap["confirmation_policy"] == "on-request"
    assert write_cap["sandbox_profile"] == "workspace-write"


def test_tool_registry_describe_unknown_tool_raises(tmp_path: Path):
    registry = ToolRegistry(EventBus())
    with pytest.raises(KeyError):
        registry.describe("nonexistent.tool")


def test_tool_registry_invoke_without_register_raises(tmp_path: Path):
    registry = ToolRegistry(EventBus())
    with pytest.raises(KeyError):
        registry.invoke("nonexistent.tool")


# ---------------------------------------------------------------------------
# ToolExecutionFailure types
# ---------------------------------------------------------------------------

def test_tool_execution_failure_types():
    err = ToolValidationFailure("something failed", details={"k": "v"})
    assert err.code == "ValidationFailure"
    assert err.message == "something failed"
    assert err.details == {"k": "v"}

    perm = PermissionDenied("no access", details={"missing": ["storage"]})
    assert perm.code == "PermissionDenied"
