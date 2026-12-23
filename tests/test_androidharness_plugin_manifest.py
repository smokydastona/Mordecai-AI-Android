import json
import re
from pathlib import Path


PLUGIN_ROOT = Path(__file__).resolve().parents[1] / "mordecai-plugin"


def test_androidharness_plugin_manifest_has_supported_shape():
    manifest = json.loads((PLUGIN_ROOT / "plugin.json").read_text(encoding="utf-8"))

    assert re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", manifest["name"])
    assert re.fullmatch(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?", manifest["version"])
    assert not {"format", "bundle", "mcpServer"}.intersection(manifest)

    assert manifest.get("skills") or manifest.get("instructions") or manifest.get("mcp") or manifest.get("hooks")
    if manifest.get("instructions"):
        assert all((PLUGIN_ROOT / path).is_file() for path in manifest["instructions"])
    if manifest.get("skills"):
        assert all((PLUGIN_ROOT / path).is_dir() for path in manifest["skills"])

    mcp = manifest.get("mcp") or {}
    assert mcp
    for server_name, server in mcp.items():
        assert re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,31}", server_name)
        assert server["type"] in {"local", "remote", "stdio", "http", "sse"}
        if server["type"] in {"local", "stdio"}:
            command = server["command"]
            assert isinstance(command, list) and command
        if server["type"] in {"remote", "http", "sse"}:
            assert server["url"].startswith(("http://", "https://"))


def test_androidharness_specialist_skills_exist():
    skills = PLUGIN_ROOT / "skills"
    required = {
        "mordecai-architect", "mordecai-coding", "mordecai-debugging",
        "mordecai-testing", "mordecai-security", "mordecai-performance",
        "mordecai-android-development", "mordecai-linux-development",
        "mordecai-repository-intelligence", "mordecai-provider-management",
        "mordecai-release-engineering", "mordecai-diagnostics",
    }
    actual = {path.name for path in skills.iterdir() if path.is_dir()}
    assert required.issubset(actual)
    assert all((skills / name / "SKILL.md").is_file() for name in required)
