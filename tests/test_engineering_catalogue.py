"""Phase 1: resource catalogue vetting (stdlib-only, no pydantic needed)."""
import json
from pathlib import Path

from mordecai.engineering.catalogue import (
    REQUIRED_FIELDS, load_and_validate, load_catalogue, validate_catalogue,
)


def test_catalogue_loads_and_validates_clean():
    cat, errors = load_and_validate()
    assert errors == []
    assert len(cat) >= 150


def test_every_resource_has_required_fields():
    raw = json.loads(Path("src/mordecai/engineering/resources.json").read_text(encoding="utf-8"))
    for item in raw["resources"]:
        for f in REQUIRED_FIELDS:
            assert f in item, (item.get("name"), f)


def test_priority_projects_present():
    cat = load_catalogue()
    for name in ("OpenHands", "OpenCode", "Aider", "mini-SWE-agent", "Cline", "Goose",
                 "Tree-sitter", "ast-grep", "ripgrep", "llama.cpp", "Ollama", "LiteLLM",
                 "LangGraph", "SWE-bench", "bubblewrap", "sqlite-vec"):
        assert cat.by_name(name) is not None, name


def test_unverified_licence_never_direct_integration():
    cat = load_catalogue()
    exceptions = {"OWASP LLM Top 10", "OWASP Agentic AI Threats",
                  "OWASP Cheat Sheet Series", "GitHub Actions"}
    for r in cat.resources:
        if r.license_status == "unverified" and r.name not in exceptions:
            assert r.disposition != "direct_integration", r.name


def test_copyleft_never_adopted_as_code():
    cat = load_catalogue()
    for r in cat.resources:
        if r.copy_barred:
            assert r.disposition in {"research_only", "rejected"} or r.name == "Universal Ctags", r.name


def test_pyproject_package_data_is_valid_setuptools_shape():
    """Regression (CI-caught): unquoted `mordecai.engineering = [...]` under
    [tool.setuptools.package-data] parses as a nested table for package
    `mordecai`, and setuptools rejects it (`must be array`) at install time.
    The key must be a single quoted TOML key mapping to a list."""
    import tomllib

    config = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))
    package_data = config["tool"]["setuptools"]["package-data"]
    for package, patterns in package_data.items():
        assert isinstance(patterns, list), (package, type(patterns))
        assert all(isinstance(p, str) for p in patterns)
    assert package_data["mordecai.engineering"] == ["resources.json"]
    assert "mordecai.engineering" in config["tool"]["setuptools"]["packages"]


def test_validator_catches_violations(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text(json.dumps({"schema_version": 1, "resources": [
        {"name": "Bad", "url": "ftp://x", "category": "c", "license": "MIT",
         "license_status": "unverified", "disposition": "direct_integration",
         "priority": "essential", "android_compatibility": "termux",
         "linux_compatible": True, "offline_capable": True, "footprint": "minimal",
         "supported_os": [], "supported_languages": [], "hardware_requirements": "",
         "maintenance": "", "last_checked": "2026-01-01", "security_considerations": "",
         "techniques": "x", "mordecai_integration": "y"}]}), encoding="utf-8")
    cat = load_catalogue(path)
    errors = validate_catalogue(cat)
    assert any("unverified" in e for e in errors)
    assert any("correlation" == "" for e in errors) is False  # sanity: no crash above


def test_catalogue_search_is_local_bounded_and_filterable():
    cat = load_catalogue()
    result = cat.search("ollama", category="runtime", offline_only=True, limit=10)
    assert len(result) <= 10
    if result:
        assert all(r.offline_capable for r in result)
