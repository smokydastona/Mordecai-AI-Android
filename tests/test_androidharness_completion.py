from pathlib import Path

from mordecai.plugin_runtime import PluginRuntime, WorkspaceTrust


def test_plugin_archive_install_requires_explicit_approval(tmp_path: Path) -> None:
    archive = tmp_path / "plugin.zip"
    archive.write_bytes(b"not-a-real-zip")
    trust = WorkspaceTrust(tmp_path / "trust.json")
    runtime = PluginRuntime([tmp_path], trust=trust)

    result = runtime.install_archive(archive, approved=False)
    assert result["status"] == "approval_required"


def test_plugin_archive_install_accepts_complete_top_level_plugin(tmp_path: Path) -> None:
    import json
    import zipfile

    archive = tmp_path / "plugin.zip"
    with zipfile.ZipFile(archive, "w") as bundle:
        bundle.writestr("test-plugin/plugin.json", json.dumps({
            "name": "test-plugin",
            "version": "1.0.0",
            "description": "test",
            "instructions": [],
            "skills": [],
            "mcp": {},
        }))
    trust = WorkspaceTrust(tmp_path / "trust.json")
    runtime = PluginRuntime([tmp_path], trust=trust)

    result = runtime.install_archive(archive, approved=True)
    assert result["status"] == "installed_pending_activation"
    assert (tmp_path / "test-plugin" / "plugin.json").is_file()


def test_plugin_archive_install_rejects_archive_traversal(tmp_path: Path) -> None:
    import zipfile

    archive = tmp_path / "plugin.zip"
    with zipfile.ZipFile(archive, "w") as bundle:
        bundle.writestr("../escape/plugin.json", "{}")
    trust = WorkspaceTrust(tmp_path / "trust.json")
    runtime = PluginRuntime([tmp_path], trust=trust)

    result = runtime.install_archive(archive, approved=True)
    assert result["status"] == "blocked"
    assert not (tmp_path / "escape").exists()
