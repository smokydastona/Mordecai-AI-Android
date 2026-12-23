import importlib.util
import json
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
PLUGIN_ROOT = ROOT / "mordecai-plugin"


def _load_server_module():
    path = PLUGIN_ROOT / "mcp" / "server.py"
    spec = importlib.util.spec_from_file_location("mordecai_mcp_lifecycle_test", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_plugin_lifecycle_manifest_matches_server_and_release():
    manifest = json.loads((PLUGIN_ROOT / "plugin.json").read_text(encoding="utf-8"))
    release = json.loads((PLUGIN_ROOT / "release-metadata.json").read_text(encoding="utf-8"))
    server = _load_server_module()

    assert manifest["name"] == "mordecai-plugin"
    assert manifest["version"] == server.SERVER_VERSION == release["version"]
    assert release["acceptanceStatus"] == "BLOCKED"
    assert release["approvalControls"]["installedPluginMutationAllowed"] is False


def test_mcp_registry_schema_and_dispatch_are_aligned():
    server = _load_server_module()
    assert server.PROTOCOL_VERSION == "2024-11-05"
    # Legacy aliases remain callable but are not duplicated in tools/list.
    assert set(server.TOOLS) - {"mordecai_get_file_changes"} == {tool["name"] for tool in server.TOOLS_LIST}

    for tool in server.TOOLS_LIST:
        schema = tool["inputSchema"]
        assert schema["type"] == "object"
        assert schema["additionalProperties"] is False

        name = tool["name"]
        response = server._handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": {"unexpected": True}}})
        if name not in server.TOOLS:
            pytest.fail(f"listed MCP tool missing from registry: {name}")
        if server.TOOL_DEFINITIONS[name].get("properties"):
            payload = json.loads(response["result"]["content"][0]["text"])
            assert payload["status"] == "error"


def test_cve_lookup_forwards_only_explicit_online_opt_in(monkeypatch):
    server = _load_server_module()
    paths = []
    monkeypatch.setattr(server, "_backend_json_tool", lambda _name, _args, _method, path: paths.append(path))
    server.tool_vulnerability_cve_lookup({"cve_id": "CVE-2020-1234"})
    server.tool_vulnerability_cve_lookup({"cve_id": "CVE-2020-1234", "opt_in": True})
    assert paths == [
        "/api/android/vulnerability/cve/CVE-2020-1234",
        "/api/android/vulnerability/cve/CVE-2020-1234?opt_in=true",
    ]


def test_smali_context_tool_forwards_read_only_request(monkeypatch):
    server = _load_server_module()
    captured = []
    monkeypatch.setattr(server, "_backend_json_tool", lambda *args: captured.append(args))
    server.tool_apktool_method_context({
        "project": "decoded", "smali_file": "smali/Example.smali", "signature": "run()V",
    })
    assert captured[0][2:] == (
        "POST", "/api/android/apktool/method-context",
        {"project": "decoded", "smali_file": "smali/Example.smali", "signature": "run()V"},
    )


def test_secret_redaction_and_explicit_blocked_state():
    server = _load_server_module()
    redacted = server._redact({"api_key": "SUPERSECRET", "nested": {"password": "also-secret"}, "visible": "ok"})
    assert redacted["api_key"] == "***REDACTED***"
    assert redacted["nested"]["password"] == "***REDACTED***"

    blocked = server._envelope("mordecai_health", "blocked", "backend unreachable", {"evidence": "closed port"})
    assert blocked["status"] == "blocked"
    assert "verified" not in blocked.values()


def test_compatibility_record_never_claims_acceptance_or_mutation():
    record = json.loads((PLUGIN_ROOT / "upstream-compatibility.json").read_text(encoding="utf-8"))
    release = json.loads((PLUGIN_ROOT / "release-metadata.json").read_text(encoding="utf-8"))
    policy = json.loads((PLUGIN_ROOT / "lifecycle-policy.json").read_text(encoding="utf-8"))

    assert record["status"] == "BLOCKED"
    assert record["acceptedByPluginManager"] is False
    assert len(record["pinnedRevision"]) == 40
    assert record["pinnedRevision"] == release["sourceRevision"]
    assert release["approvalControls"]["installedPluginMutationAllowed"] is False
    assert policy["approvalPolicy"]["automaticAcceptanceClaimAllowed"] is False


def test_manifest_rejects_unknown_root_and_policy_approval_is_fail_closed():
    import scripts.validate_androidharness_plugin as lifecycle

    manifest = json.loads((PLUGIN_ROOT / "plugin.json").read_text(encoding="utf-8"))
    policy = json.loads((PLUGIN_ROOT / "lifecycle-policy.json").read_text(encoding="utf-8"))
    unknown = set(manifest).difference(set(policy["acceptedManifestRootKeys"]))
    assert not unknown

    result = lifecycle.validate()
    assert result["status"] == "verified"
    assert result["acceptanceStatus"] == "BLOCKED"
