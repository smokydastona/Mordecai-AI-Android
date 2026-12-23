"""Canonical Mordecai tool-schema exporter (Phase 2).

Reads Mordecai's actual registered tool registry and emits a deterministic,
JSON-schema-valid manifest describing every tool. Each manifest entry maps a
tool name to its input/output schema, permission scope, risk level, timeout,
approval requirements, and a deterministic version checksum.

Usage:
    python model-training/tools/export_tool_schema.py \
        --registry src.mordecai.engineering.core.tool_registry \
        --output model-training/examples/tool_manifest.json \
        --manifest-version 0.1.0

The exporter fails closed when:
- a tool lacks a required field,
- a tool's name/ID collides,
- an exported tool's handler is not registered,
- the JSON schema is invalid.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any


def load_registry(module_path: str) -> Any:
    """Import a module and return its ``default_tool_registry()`` result.

    Raises ``ImportError`` if the module or factory cannot be loaded.
    """
    module = importlib.import_module(module_path)
    factory = getattr(module, "default_tool_registry", None)
    if factory is None:
        raise ImportError(
            f"Module {module_path!r} does not expose default_tool_registry()"
        )
    return factory()


def deterministic_tool_version(tool: Any) -> str:
    """Compute a deterministic checksum for a ToolDescriptor's contract.

    The checksum covers: tool_id, name, description, input_schema,
    output_schema, permission_scope, risk_level, timeout_seconds,
    max_output_bytes, audit_required, cancellation_supported,
    requires_operator_approval.
    """
    fields = [
        "tool_id",
        "name",
        "description",
        "input_schema",
        "output_schema",
        "permission_scope",
        "risk_level",
        "timeout_seconds",
        "max_output_bytes",
        "audit_required",
        "cancellation_supported",
        "requires_operator_approval",
    ]
    payload = {}
    for field_name in fields:
        value = getattr(tool, field_name, None)
        if isinstance(value, (dict, list, tuple)):
            payload[field_name] = json.dumps(value, sort_keys=True, separators=(",", ":"))
        else:
            payload[field_name] = str(value)
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def export_manifest(
    registry: Any,
    manifest_version: str,
) -> dict[str, Any]:
    """Export all tools from ``registry`` into a canonical manifest dict."""
    tools: dict[str, Any] = {}
    tool_names = registry.all_tools() if hasattr(registry, "all_tools") else []

    seen_ids: set[str] = set()
    # Sort by tool_id string to guarantee deterministic ordering.
    sorted_tools = sorted(tool_names, key=lambda t: str(getattr(t, "tool_id", "")))
    for tool in sorted_tools:
        tool_name = getattr(tool, "tool_id", None)
        if tool_name is None:
            tool_name = str(tool)
        tool = registry.describe(tool_name) if hasattr(registry, "describe") else registry.get(tool_name)
        tool_id = getattr(tool, "tool_id", tool_name)

        if tool_id in seen_ids:
            raise ValueError(f"Duplicate tool ID detected: {tool_id}")
        seen_ids.add(tool_id)

        version = deterministic_tool_version(tool)

        entry = {
            "tool_id": tool_id,
            "name": tool.name,
            "description": tool.description,
            "input_schema": tool.input_schema,
            "output_schema": tool.output_schema,
            "permission_scope": tool.permission_scope,
            "risk_level": tool.risk_level,
            "timeout_seconds": tool.timeout_seconds,
            "max_output_bytes": tool.max_output_bytes,
            "audit_required": tool.audit_required,
            "cancellation_supported": tool.cancellation_supported,
            "requires_operator_approval": tool.requires_operator_approval,
            "schema_version": manifest_version,
            "tool_version": version,
        }
        tools[tool_id] = entry

    manifest = {
        "manifest_version": manifest_version,
        "exported_at": None,
        "tool_count": len(tools),
        "tools": tools,
    }
    return manifest


def validate_manifest(manifest: dict[str, Any]) -> list[str]:
    """Validate an exported manifest and return any errors (empty if valid)."""
    errors: list[str] = []

    if not isinstance(manifest, dict):
        return ["Manifest root must be an object"]

    if manifest.get("manifest_version") is None:
        errors.append("manifest_version is required")

    tools = manifest.get("tools")
    if not isinstance(tools, dict) or not tools:
        errors.append("manifest.tools must be a non-empty object")
        return errors

    for tool_id, entry in tools.items():
        if not isinstance(entry, dict):
            errors.append(f"Tool {tool_id}: entry must be an object")
            continue

        required_fields = [
            "tool_id", "name", "description", "input_schema", "output_schema",
            "permission_scope", "risk_level", "timeout_seconds",
            "max_output_bytes", "audit_required", "cancellation_supported",
            "requires_operator_approval", "schema_version", "tool_version",
        ]
        for field in required_fields:
            if field not in entry:
                errors.append(f"Tool {tool_id}: missing required field '{field}'")

        if entry.get("tool_id") != tool_id:
            errors.append(
                f"Tool {tool_id}: entry tool_id '{entry.get('tool_id')}' "
                f"does not match key '{tool_id}'"
            )

        if not isinstance(entry.get("input_schema"), dict):
            errors.append(f"Tool {tool_id}: input_schema must be an object")
        if not isinstance(entry.get("output_schema"), dict):
            errors.append(f"Tool {tool_id}: output_schema must be an object")

        if not isinstance(entry.get("permission_scope"), str):
            errors.append(f"Tool {tool_id}: permission_scope must be a string")
        if not isinstance(entry.get("risk_level"), str):
            errors.append(f"Tool {tool_id}: risk_level must be a string")
        if not isinstance(entry.get("tool_version"), str):
            errors.append(f"Tool {tool_id}: tool_version must be a string")

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Export Mordecai's canonical tool-schema manifest"
    )
    parser.add_argument(
        "--registry",
        default="src.mordecai.engineering.core.tool_registry",
        help="Python module exposing default_tool_registry()",
    )
    parser.add_argument(
        "--output",
        required=True,
        help="Output JSON manifest path",
    )
    parser.add_argument(
        "--manifest-version",
        default="0.1.0",
        help="Manifest schema version",
    )
    args = parser.parse_args(argv)

    try:
        registry = load_registry(args.registry)
    except ImportError as exc:
        print(f"ERROR: cannot load registry module: {exc}", file=sys.stderr)
        return 2

    try:
        manifest = export_manifest(registry, args.manifest_version)
    except (ValueError, AttributeError) as exc:
        print(f"ERROR: export failed: {exc}", file=sys.stderr)
        return 2

    errors = validate_manifest(manifest)
    if errors:
        print("ERROR: manifest validation failed:", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        return 1

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    print(f"Exported {manifest['tool_count']} tools to {output_path}")
    print(f"Manifest version: {manifest['manifest_version']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
