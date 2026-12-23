"""Phase 6 — Model-to-tool execution interface.

Validates structured tool-call requests before execution, enforces permissions
and approval gates, supports bounded retries, and emits stable audit records.

This layer sits between a model's generated tool calls and the existing
:class:`mordecai_core.tool_registry.ToolRegistry`. It never executes raw
free-form text as a tool call; every call must validate against the registered
tool's JSON-schema contract first.

Key guarantees:
- Invalid or unregistered tool calls are rejected with structured errors.
- Permission and approval checks run before any handler executes.
- Tool timeouts and max_retries are honored from the tool manifest.
- Every execution produces an audit record (via the registry's recorder).
- Failures return structured ``ToolExecutionError`` objects, never raw
  exceptions leaking to the model.
"""

from __future__ import annotations

import asyncio
import time
import uuid
from dataclasses import dataclass, field
from typing import Any


def _validate_json_schema(instance: Any, schema: dict[str, Any]) -> list[str]:
    """Minimal JSON Schema validator for the subset Mordecai tool schemas use.

    Supports: type, properties, required, additionalProperties, items,
    minLength, maxLength, minimum, maximum, enum, const.

    Returns a list of human-readable error strings (empty when valid).
    """
    errors: list[str] = []
    _validate_schema_node(instance, schema, "$root", errors)
    return errors


def _validate_schema_node(
    instance: Any,
    schema: dict[str, Any],
    path: str,
    errors: list[str],
) -> None:
    schema_type = schema.get("type")
    if schema_type is not None:
        if not _type_matches(instance, schema_type):
            errors.append(f"{path}: expected type {schema_type}, got {_type_name(instance)}")
            return  # can't descend meaningfully

    if "enum" in schema and instance not in schema["enum"]:
        errors.append(f"{path}: value {instance!r} not in enum {schema['enum']}")
    if "const" in schema and instance != schema["const"]:
        errors.append(f"{path}: value {instance!r} != const {schema['const']!r}")

    if schema_type == "object" and isinstance(instance, dict):
        required = schema.get("required", [])
        for key in required:
            if key not in instance:
                errors.append(f"{path}.{key}: required property missing")
        props = schema.get("properties", {})
        for key, value in instance.items():
            if key in props:
                _validate_schema_node(value, props[key], f"{path}.{key}", errors)
            else:
                if schema.get("additionalProperties") is False:
                    errors.append(f"{path}.{key}: additional property not allowed")
    elif schema_type == "array" and isinstance(instance, list):
        items_schema = schema.get("items")
        if items_schema is not None:
            for idx, item in enumerate(instance):
                _validate_schema_node(item, items_schema, f"{path}[{idx}]", errors)
    elif schema_type == "string" and isinstance(instance, str):
        if "minLength" in schema and len(instance) < schema["minLength"]:
            errors.append(f"{path}: string shorter than minLength {schema['minLength']}")
        if "maxLength" in schema and len(instance) > schema["maxLength"]:
            errors.append(f"{path}: string longer than maxLength {schema['maxLength']}")
    elif schema_type in ("integer", "number") and isinstance(instance, (int, float)):
        if "minimum" in schema and instance < schema["minimum"]:
            errors.append(f"{path}: value below minimum {schema['minimum']}")
        if "maximum" in schema and instance > schema["maximum"]:
            errors.append(f"{path}: value above maximum {schema['maximum']}")


def _type_name(value: Any) -> str:
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    return type(value).__name__


def _type_matches(value: Any, schema_type: str) -> bool:
    if schema_type == "string":
        return isinstance(value, str)
    if schema_type == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if schema_type == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if schema_type == "boolean":
        return isinstance(value, bool)
    if schema_type == "array":
        return isinstance(value, list)
    if schema_type == "object":
        return isinstance(value, dict)
    if schema_type == "null":
        return value is None
    return True


def _validate_tool_arguments(arguments: dict[str, Any], schema: dict[str, Any]) -> list[str]:
    """Validate both JSON Schema and Mordecai's legacy flat schema format."""
    if any(key in schema for key in ("type", "properties", "required", "additionalProperties")):
        return _validate_json_schema(arguments, schema)
    errors: list[str] = []
    for name, expected in schema.items():
        if name not in arguments:
            errors.append(f"$root.{name}: required property missing")
            continue
        expected_type = {
            "string": "string",
            "integer": "integer",
            "number": "number",
            "boolean": "boolean",
            "array": "array",
            "object": "object",
        }.get(str(expected))
        if expected_type and not _type_matches(arguments[name], expected_type):
            errors.append(f"$root.{name}: expected type {expected_type}, got {_type_name(arguments[name])}")
    for name in sorted(set(arguments) - set(schema)):
        if schema:
            errors.append(f"$root.{name}: additional property not allowed")
    return errors


from mordecai_core.tool_registry import (
    RuntimeContext,
    ToolExecutionError,
    ToolExecutionFailure,
    ToolExecutionRequest,
    ToolExecutionResult,
    ToolManifest,
    ToolRegistry,
    ToolTimeout,
    ToolCancelled,
    ToolValidationFailure,
)


class JSONSchemaValidationError(Exception):
    """Raised when arguments fail JSON-schema validation."""
    def __init__(self, message: str, details: dict[str, Any] | None = None):
        super().__init__(message)
        self.details = details or {}


@dataclass(frozen=True, slots=True)
class ToolCallRequest:
    """A structured tool-call request produced by a model."""
    tool_name: str
    arguments: dict[str, Any]
    request_id: str | None = None
    timeout_seconds: float | None = None
    max_retries: int | None = None


@dataclass(frozen=True, slots=True)
class ToolCallResult:
    """Result of executing a model tool call."""
    tool_name: str
    request_id: str
    ok: bool
    output: Any | None = None
    error: ToolExecutionError | None = None
    attempts: int = 1
    duration_ms: float = 0.0


class ToolExecutionInterface:
    """Validates and executes structured model tool calls through a registry.

    Parameters
    ----------
    registry:
        The :class:`ToolRegistry` providing manifests and handlers.
    context:
        The :class:`RuntimeContext` with granted permissions for this session.
    require_approval_tool_ids:
        Set of tool IDs that require explicit operator approval before
        execution. If a tool is in this set and not pre-approved, it is
        rejected.
    pre_approved_tool_ids:
        Set of tool IDs already approved by the operator for this session.
    """

    def __init__(
        self,
        registry: ToolRegistry,
        context: RuntimeContext,
        *,
        require_approval_tool_ids: frozenset[str] | None = None,
        pre_approved_tool_ids: frozenset[str] | None = None,
    ) -> None:
        self._registry = registry
        self._context = context
        self._require_approval = require_approval_tool_ids or frozenset()
        self._pre_approved = pre_approved_tool_ids or frozenset()

    def validate(self, call: ToolCallRequest) -> ToolExecutionError | None:
        """Validate a tool call without executing it.

        Returns ``None`` when the call is valid, or a
        :class:`ToolExecutionError` describing why it is invalid.
        """
        # Unknown tool.
        try:
            manifest = self._registry.describe(call.tool_name)
        except KeyError:
            return ToolExecutionError(
                code="tool_not_found",
                message=f"Tool {call.tool_name!r} is not registered.",
                retryable=False,
                details={"tool": call.tool_name},
            )
        except Exception as exc:  # pragma: no cover - defensive
            return ToolExecutionError(
                code="tool_lookup_failed",
                message=f"Could not resolve tool {call.tool_name!r}: {exc}",
                retryable=False,
                details={"tool": call.tool_name},
            )

        # Permission check: the tool's required scope must be granted.
        required_permissions = manifest.permissions
        if required_permissions:
            granted = set(self._context.granted_permissions)
            missing = [p for p in required_permissions if p not in granted]
            if missing:
                return ToolExecutionError(
                    code="permission_denied",
                    message=(
                        f"Tool {call.tool_name!r} requires permissions "
                        f"{missing}, which are not granted."
                    ),
                    retryable=False,
                    details={
                        "tool": call.tool_name,
                        "required_permissions": list(required_permissions),
                        "granted_permissions": sorted(granted),
                    },
                )

        # Approval gate.
        if call.tool_name in self._require_approval and call.tool_name not in self._pre_approved:
            return ToolExecutionError(
                code="approval_required",
                message=(
                    f"Tool {call.tool_name!r} requires operator approval "
                    f"before execution."
                ),
                retryable=False,
                details={"tool": call.tool_name},
            )

        # Validate arguments against the input JSON schema.
        input_schema = manifest.input_schema or {"type": "object", "properties": {}}
        schema_errors = _validate_tool_arguments(call.arguments, input_schema)
        if schema_errors:
            return ToolExecutionError(
                code="invalid_arguments",
                message=f"Tool {call.tool_name!r} arguments are invalid: {'; '.join(schema_errors)}",
                retryable=False,
                details={
                    "tool": call.tool_name,
                    "schema_errors": schema_errors,
                },
            )

        return None

    async def execute(self, call: ToolCallRequest) -> ToolCallResult:
        """Validate and execute a single tool call with bounded retries.

        Returns a :class:`ToolCallResult` containing either the output or a
        structured error. Never raises for expected failure modes.
        """
        request_id = call.request_id or str(uuid.uuid4())
        start = time.monotonic()

        # Up-front validation.
        validation_error = self.validate(call)
        if validation_error is not None:
            return ToolCallResult(
                tool_name=call.tool_name,
                request_id=request_id,
                ok=False,
                error=validation_error,
                attempts=1,
                duration_ms=(time.monotonic() - start) * 1000,
            )

        manifest = self._registry.describe(call.tool_name)
        timeout = (
            call.timeout_seconds
            if call.timeout_seconds is not None
            else manifest.default_timeout_seconds
        )
        max_retries = (
            call.max_retries
            if call.max_retries is not None
            else manifest.default_max_retries
        )

        last_error: ToolExecutionError | None = None
        attempts = 0

        for attempt in range(1, max_retries + 2):
            attempts = attempt
            try:
                result = self._registry.execute(
                    ToolExecutionRequest(
                        tool_name=call.tool_name,
                        arguments=dict(call.arguments),
                        context=self._context,
                        execution_id=request_id,
                        timeout_seconds=timeout,
                        max_retries=0,  # retries handled here
                    )
                )
                return ToolCallResult(
                    tool_name=call.tool_name,
                    request_id=request_id,
                    ok=result.status == "completed",
                    output=result.output,
                    error=result.error,
                    attempts=attempts,
                    duration_ms=(time.monotonic() - start) * 1000,
                )
            except ToolCancelled as exc:
                return ToolCallResult(
                    tool_name=call.tool_name,
                    request_id=request_id,
                    ok=False,
                    error=ToolExecutionError(
                        code="cancelled",
                        message=str(exc),
                        retryable=False,
                        details={"tool": call.tool_name, "attempt": attempt},
                    ),
                    attempts=attempts,
                    duration_ms=(time.monotonic() - start) * 1000,
                )
            except ToolTimeout as exc:
                last_error = ToolExecutionError(
                    code="timeout",
                    message=str(exc),
                    retryable=attempt < max_retries + 1,
                    details={
                        "tool": call.tool_name,
                        "attempt": attempt,
                        "timeout_seconds": timeout,
                    },
                )
                if attempt >= max_retries + 1:
                    break
                continue
            except ToolValidationFailure as exc:
                return ToolCallResult(
                    tool_name=call.tool_name,
                    request_id=request_id,
                    ok=False,
                    error=ToolExecutionError(
                        code="validation_failure",
                        message=str(exc),
                        retryable=False,
                        details={"tool": call.tool_name, "attempt": attempt},
                    ),
                    attempts=attempts,
                    duration_ms=(time.monotonic() - start) * 1000,
                )
            except ToolExecutionFailure as exc:
                last_error = ToolExecutionError(
                    code="execution_failure",
                    message=str(exc),
                    retryable=attempt < max_retries + 1,
                    details={"tool": call.tool_name, "attempt": attempt},
                )
                if attempt >= max_retries + 1:
                    break
                # Brief backoff before retry.
                await asyncio.sleep(min(0.1 * attempt, 1.0))
                continue
            except Exception as exc:  # pragma: no cover - defensive
                last_error = ToolExecutionError(
                    code="unexpected_error",
                    message=f"Unexpected error executing {call.tool_name!r}: {exc}",
                    retryable=False,
                    details={"tool": call.tool_name, "attempt": attempt},
                )
                break

        return ToolCallResult(
            tool_name=call.tool_name,
            request_id=request_id,
            ok=False,
            error=last_error,
            attempts=attempts,
            duration_ms=(time.monotonic() - start) * 1000,
        )

    async def execute_many(
        self, calls: list[ToolCallRequest]
    ) -> list[ToolCallResult]:
        """Execute multiple tool calls concurrently, preserving order."""
        return await asyncio.gather(*[self.execute(call) for call in calls])

    def describe_allowed_tools(self) -> dict[str, ToolManifest]:
        """Return manifests for all tools this session is allowed to call."""
        allowed: dict[str, ToolManifest] = {}
        for manifest in self._registry.list_tools():
            tool_name = manifest.tool
            required_permissions = manifest.permissions
            if required_permissions:
                granted = set(self._context.granted_permissions)
                if any(p not in granted for p in required_permissions):
                    continue
            if tool_name in self._require_approval and tool_name not in self._pre_approved:
                continue
            allowed[tool_name] = manifest
        return allowed


def tool_call_from_json(payload: dict[str, Any]) -> ToolCallRequest:
    """Parse a raw model-generated JSON object into a ToolCallRequest.

    Raises ValueError if the payload is missing required fields or has the
    wrong shape. This is the single entry point for converting model output
    into validated tool calls.
    """
    if not isinstance(payload, dict):
        raise ValueError("Tool call must be a JSON object")
    tool_name = payload.get("tool")
    if not isinstance(tool_name, str) or not tool_name:
        raise ValueError("Tool call missing 'tool' string")
    arguments = payload.get("arguments", {})
    if not isinstance(arguments, dict):
        raise ValueError("Tool call 'arguments' must be an object")
    return ToolCallRequest(
        tool_name=tool_name,
        arguments=arguments,
        request_id=payload.get("request_id"),
        timeout_seconds=payload.get("timeout_seconds"),
        max_retries=payload.get("max_retries"),
    )
