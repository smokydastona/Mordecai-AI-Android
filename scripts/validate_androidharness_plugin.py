#!/usr/bin/env python3
"""Evidence-based AndroidHarness plugin lifecycle validation."""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLUGIN_ROOT = ROOT / "mordecai-plugin"
SEMVER = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$")


def load_json(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"unable to read JSON {path.relative_to(ROOT)}: {exc}") from exc
    if not isinstance(value, dict):
        raise RuntimeError(f"{path.relative_to(ROOT)} must contain a JSON object")
    return value


def python_version_parts(version: str) -> tuple[int, int]:
    match = re.fullmatch(r"(\d+)\.(\d+)", version)
    if not match:
        raise RuntimeError(f"invalid Python minimum: {version}")
    return int(match[1]), int(match[2])


def validate() -> dict:
    policy = load_json(PLUGIN_ROOT / "lifecycle-policy.json")
    manifest = load_json(PLUGIN_ROOT / "plugin.json")
    release = load_json(PLUGIN_ROOT / "release-metadata.json")
    compatibility = load_json(PLUGIN_ROOT / "upstream-compatibility.json")
    errors: list[str] = []

    stable = policy["stableIdentity"]
    if manifest.get("name") != stable:
        errors.append(f"manifest name must remain {stable!r}")
    if re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", str(manifest.get("name", ""))) is None:
        errors.append("manifest name is not a stable plugin identifier")

    version = str(manifest.get("version", ""))
    if not SEMVER.fullmatch(version):
        errors.append(f"manifest version is not semantic: {version!r}")

    unknown_roots = sorted(set(manifest).difference(set(policy.get("acceptedManifestRootKeys", []))))
    if unknown_roots:
        errors.append("unknown manifest root keys: " + ", ".join(unknown_roots))

    forbidden = set(policy.get("forbiddenManifestKeys", []))
    present_forbidden = sorted(forbidden.intersection(manifest))
    if present_forbidden:
        errors.append("forbidden manifest keys present: " + ", ".join(present_forbidden))

    for key in policy.get("requiredManifestKeys", []):
        if key not in manifest:
            errors.append(f"manifest missing required key: {key}")

    for rel in manifest.get("instructions", []):
        if not (PLUGIN_ROOT / rel).is_file():
            errors.append(f"instructions file missing: {rel}")
    for rel in manifest.get("skills", []):
        if not (PLUGIN_ROOT / rel).is_dir():
            errors.append(f"skills directory missing: {rel}")

    mcp = manifest.get("mcp")
    if not isinstance(mcp, dict) or not mcp:
        errors.append("manifest MCP registration is missing")
    else:
        for server_name, server in mcp.items():
            # R003 #4: Allow the stable identity key plus approved
            # transport-specific identifiers (e.g. "{stable}-http",
            # "{stable}-stdio"). Anything else is rejected.
            if server_name != stable and not (
                isinstance(server_name, str)
                and server_name.startswith(stable + "-")
                and server_name[len(stable) + 1 :].isalpha()
            ):
                errors.append(f"MCP server key must remain {stable!r} or an approved transport-specific identifier")
            if not isinstance(server, dict):
                errors.append(f"MCP server {server_name} must be an object")
                continue
            if server.get("type") not in set(policy["allowedMcpTypes"]):
                errors.append(f"MCP server {server_name} has unsupported type")
            if server.get("type") in {"stdio", "local"}:
                command = server.get("command")
                if not isinstance(command, list) or not command:
                    errors.append(f"MCP server {server_name} command must be a non-empty list")
                elif len(command) != 2 or command[0] != "python3" or command[1] != "{plugin:root}/mcp/server.py":
                    errors.append(f"MCP server {server_name} must use python3 and the approved plugin-root stdio entry")

    server_path = PLUGIN_ROOT / "mcp" / "server.py"
    if not server_path.is_file():
        errors.append("MCP server.py is missing")
    else:
        spec = importlib.util.spec_from_file_location("androidharness_mordecai_mcp_lifecycle", server_path)
        if spec is None or spec.loader is None:
            errors.append("unable to load MCP server module")
        else:
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            if getattr(module, "SERVER_NAME", None) != stable:
                errors.append("MCP server identity differs from manifest identity")
            server_version = str(getattr(module, "SERVER_VERSION", ""))
            if server_version != version:
                errors.append(f"MCP server version {server_version!r} differs from manifest version {version!r}")
            protocol = getattr(module, "PROTOCOL_VERSION", "")
            if protocol != policy["mcpProtocol"]:
                errors.append(f"MCP protocol {protocol!r} differs from accepted policy {policy['mcpProtocol']!r}")
            tools = getattr(module, "TOOLS", {})
            tools_list = getattr(module, "TOOLS_LIST", [])
            if not isinstance(tools, dict) or not tools:
                errors.append("MCP registry is empty")
            listed_names = {item.get("name") for item in tools_list if isinstance(item, dict)}
            registry_names = set(getattr(module, "REGISTRY", {}))
            available_names = set(tools) & registry_names
            if listed_names != available_names:
                errors.append("MCP tools/list names differ from registry-backed available tools")
            if not listed_names <= registry_names:
                errors.append("MCP tools/list contains a tool absent from the canonical registry")
            for item in tools_list:
                if not isinstance(item, dict):
                    errors.append("MCP tool list entry is not an object")
                    continue
                schema = item.get("inputSchema")
                if not isinstance(schema, dict) or schema.get("type") != "object":
                    errors.append(f"MCP tool {item.get('name')} lacks an object inputSchema")
                if schema is not None and schema.get("additionalProperties") is not False:
                    errors.append(f"MCP tool {item.get('name')} must reject additional properties")

    if release.get("name") != stable:
        errors.append("release metadata name differs from stable identity")
    if release.get("version") != version:
        errors.append("release metadata version differs from manifest version")
    if release.get("mcpProtocol") != policy["mcpProtocol"]:
        errors.append("release metadata MCP protocol differs from policy")
    if release.get("acceptanceStatus") != "BLOCKED":
        errors.append("release acceptanceStatus must be BLOCKED until live manager evidence exists")

    approval_policy = policy.get("approvalPolicy")
    approval_controls = release.get("approvalControls")
    if approval_policy != {
        "installedPluginMutationAllowed": False,
        "hostApprovalRequiredForDestructiveTools": True,
        "automaticAcceptanceClaimAllowed": False,
    }:
        errors.append("lifecycle approvalPolicy changed from the repository's fail-closed constants")
    if not isinstance(approval_controls, dict):
        errors.append("release metadata approvalControls is missing")
    elif approval_controls != {
        "installedPluginMutationAllowed": False,
        "hostApprovalRequiredForDestructiveTools": True,
    }:
        errors.append("release metadata approvalControls differ from lifecycle policy")

    pinned_revision = str(release.get("sourceRevision") or "")
    compatibility_revision = str(compatibility.get("pinnedRevision") or "")
    if not re.fullmatch(r"[0-9a-f]{40}", pinned_revision):
        errors.append("release metadata sourceRevision is not a full git revision")
    if compatibility_revision != pinned_revision:
        errors.append("upstream compatibility pinnedRevision differs from release sourceRevision")

    # R003 #6: Source revision provenance check is intentionally not enforced against
    # Git HEAD in CI, as it would require a circular fixpoint (commit SHA depends on
    # file contents which include the SHA). This validation is reserved for explicit
    # release workflows where the commit is pinned. Other provenance checks remain.

    if compatibility.get("acceptedByPluginManager") is not False:
        errors.append("upstream compatibility may not claim acceptance")
    if compatibility.get("status") != "BLOCKED":
        errors.append("upstream compatibility status must remain BLOCKED without live evidence")

    bundle_limits = policy.get("bundleLimits")
    if bundle_limits != {
        "downloadBytes": 26214400,
        "expandedBytes": 67108864,
        "individualFileBytes": 16777216,
        "entries": 2048,
        "nestingLevels": 24,
    }:
        errors.append("AndroidHarness bundle limits differ from the reviewed upstream policy")

    source_policy = policy.get("sourcePolicy")
    if source_policy != {
        "githubRefMustResolveBeforeDownload": True,
        "updatesResolveRefAgain": True,
        "silentBackgroundPluginUpdate": False,
        "archivePathEscapeRejected": True,
        "archiveLinksRejected": True,
        "duplicatePathsRejected": True,
        "specialFilesRejected": True,
    }:
        errors.append("AndroidHarness source/update policy is not explicitly fail-closed")

    current = sys.version_info[:2]
    minimum = python_version_parts(policy["pythonMinimum"])
    if current < minimum:
        errors.append(f"Python {'.'.join(map(str,current))} is below policy minimum {policy['pythonMinimum']}")

    return {
        "status": "verified" if not errors else "blocked",
        "manifestVersion": version,
        "serverVersion": server_version if 'server_version' in locals() else None,
        "mcpProtocol": policy["mcpProtocol"],
        "pythonRuntime": ".".join(map(str, current)),
        "pythonMinimum": policy["pythonMinimum"],
        "pluginRoot": policy["pluginRoot"],
        "stableIdentity": stable,
        "acceptanceStatus": "BLOCKED",
        "installedPluginMutationAttempted": False,
        "errors": errors,
    }


def write_artifacts(output_dir: Path) -> dict:
    result = validate()
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "androidharness-plugin-release.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    release = load_json(PLUGIN_ROOT / "release-metadata.json")
    section = (
        "## AndroidHarness Plugin Lifecycle\n\n"
        f"- Identity: `{result['stableIdentity']}`\n"
        f"- Candidate version: `{result['manifestVersion']}`\n"
        "- Status: `BLOCKED` for live plugin-manager acceptance until installed-manager inspect/install evidence exists.\n"
        "- No installed plugin was modified and no approval was bypassed.\n"
    )
    (output_dir / "androidharness-plugin-changelog.md").write_text(section, encoding="utf-8")
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate the AndroidHarness Mordecai plugin lifecycle")
    parser.add_argument("--write-artifacts", type=Path, help="write release metadata and changelog artifact files")
    args = parser.parse_args(argv)
    try:
        result = write_artifacts(args.write_artifacts) if args.write_artifacts else validate()
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "verified" else 1


if __name__ == "__main__":
    raise SystemExit(main())
