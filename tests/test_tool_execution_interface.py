from __future__ import annotations

import asyncio

from mordecai_core.tool_execution import ToolCallRequest, ToolExecutionInterface, tool_call_from_json
from mordecai_core.tool_registry import RuntimeContext, ToolManifest, ToolRegistry


def _registry(handler=None, *, permissions=(), input_schema=None):
    registry = ToolRegistry()
    registry.register(
        ToolManifest(
            tool="echo",
            permissions=permissions,
            description="Echo text",
            input_schema=input_schema or {"text": "string"},
        ),
        handler or (lambda text: text),
    )
    return registry


def test_tool_call_json_requires_structured_tool_name():
    assert tool_call_from_json({"tool": "echo", "arguments": {"text": "ok"}}).tool_name == "echo"
    try:
        tool_call_from_json({"arguments": {}})
    except ValueError as exc:
        assert "tool" in str(exc)
    else:
        raise AssertionError("missing tool name must be rejected")


def test_interface_rejects_unknown_and_invalid_arguments():
    interface = ToolExecutionInterface(_registry(), RuntimeContext(session_id="s"))
    assert interface.validate(ToolCallRequest("missing", {})).code == "tool_not_found"
    assert interface.validate(ToolCallRequest("echo", {})).code == "invalid_arguments"
    assert interface.validate(ToolCallRequest("echo", {"text": 3})).code == "invalid_arguments"


def test_interface_enforces_permissions_and_approval():
    denied = ToolExecutionInterface(
        _registry(permissions=("WRITE",)), RuntimeContext(session_id="s")
    )
    assert denied.validate(ToolCallRequest("echo", {"text": "ok"})).code == "permission_denied"

    approved = ToolExecutionInterface(
        _registry(),
        RuntimeContext(session_id="s"),
        require_approval_tool_ids=frozenset({"echo"}),
    )
    assert approved.validate(ToolCallRequest("echo", {"text": "ok"})).code == "approval_required"


def test_interface_executes_valid_call_and_preserves_request_id():
    interface = ToolExecutionInterface(_registry(), RuntimeContext(session_id="s"))
    result = asyncio.run(interface.execute(ToolCallRequest("echo", {"text": "ok"}, request_id="req-1")))
    assert result.ok is True
    assert result.output == "ok"
    assert result.request_id == "req-1"
    assert result.attempts == 1


def test_interface_accepts_json_schema_input():
    interface = ToolExecutionInterface(
        _registry(input_schema={
            "type": "object",
            "properties": {"text": {"type": "string", "minLength": 1}},
            "required": ["text"],
        }),
        RuntimeContext(session_id="s"),
    )
    assert interface.validate(ToolCallRequest("echo", {"text": "ok"})) is None
    assert interface.validate(ToolCallRequest("echo", {"text": ""})).code == "invalid_arguments"
