import json
from pathlib import Path

from mordecai.plugin_runtime import PluginRuntime, WorkspaceTrust


def make_plugin(root: Path) -> None:
    root.mkdir()
    (root / "plugin.json").write_text(json.dumps({
        "name": "test-plugin",
        "version": "1.0.0",
        "description": "test",
        "instructions": [],
        "skills": [],
        "mcp": {"test-server": {"type": "stdio", "command": ["python3", "{plugin:root}/server.py"]}},
    }), encoding="utf-8")


def test_plugin_manifest_discovery_is_bounded(tmp_path: Path) -> None:
    make_plugin(tmp_path / "test-plugin")
    runtime = PluginRuntime([tmp_path])
    snapshot = runtime.discover()
    assert snapshot[0]["name"] == "test-plugin"
    assert snapshot[0]["mcp_servers"] == ["test-server"]


def test_workspace_trust_rejects_changed_plugin(tmp_path: Path) -> None:
    plugin = tmp_path / "plugin"
    make_plugin(plugin)
    trust = WorkspaceTrust(tmp_path / "trust.json")
    assert trust.approve(plugin)
    (plugin / "plugin.json").write_text("changed", encoding="utf-8")
    assert not trust.is_approved(plugin)


def test_plugin_activation_requires_trust(tmp_path: Path) -> None:
    make_plugin(tmp_path / "test-plugin")
    runtime = PluginRuntime([tmp_path])
    assert runtime.activate("test-plugin") is None


def test_mcp_server_config_is_path_and_protocol_bound(tmp_path: Path) -> None:
    plugin = tmp_path / "test-plugin"
    make_plugin(plugin)
    trust = WorkspaceTrust(tmp_path / "trust.json")
    assert trust.approve(plugin)
    runtime = PluginRuntime([tmp_path], trust=trust)
    manifest = runtime.activate("test-plugin")
    assert manifest is not None

    resolved = runtime.resolve_mcp_command(manifest, "test-server")
    assert resolved is not None
    command, cwd = resolved
    assert command == ["python3", str((plugin / "server.py").resolve())]
    assert cwd == plugin


def test_plugin_activation_succeeds_after_approval(tmp_path: Path) -> None:
    plugin = tmp_path / "test-plugin"
    make_plugin(plugin)
    trust = WorkspaceTrust(tmp_path / "trust.json")
    assert trust.approve(plugin)
    runtime = PluginRuntime([tmp_path], trust=trust)
    activated = runtime.activate("test-plugin")
    assert activated is not None
    assert activated.name == "test-plugin"
