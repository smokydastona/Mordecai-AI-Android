"""Phases 7/9/10: verification levels, plugin contract, discovery."""
from datetime import UTC, datetime

import pytest

from mordecai.engineering.catalogue import load_catalogue
from mordecai.engineering.discovery import build_report, propose_experiments, staleness_days
from mordecai.engineering.plugin_contract import (
    plugin_health, redact_secrets, ssrf_verdict, validate_plugin_manifest,
)
from mordecai.engineering.verification import (
    Level, VerificationLevel, VerificationRecord, VerificationError, classify_pytest_output, require_level,
    run_benchmark, syntax_check_python, discover_project_verification,
    VerificationResult,
)

PASS_OUT = "collected 3 items\n\ntest_x.py ...\n== 3 passed in 0.42s ==\n"
FAIL_OUT = "collected 3 items\n== 1 failed, 2 passed in 0.42s ==\n"
COLLECT_OUT = "collected 3 items\n<Module test_x.py>\n  <Function test_a>\n"


def test_pytest_execution_classification():
    rec = classify_pytest_output(PASS_OUT, 0)
    assert rec.level is Level.EXECUTION and rec.passed is True
    assert rec.evidence["passed"] == 3
    bad = classify_pytest_output(FAIL_OUT, 1)
    assert bad.level is Level.EXECUTION and bad.passed is False
    assert bad.evidence["failed"] == 1


def test_collection_is_never_execution():
    rec = classify_pytest_output(COLLECT_OUT, 0)
    assert rec.level is Level.COLLECTION
    with pytest.raises(VerificationError):
        require_level(rec, Level.EXECUTION, "suite passes")


def test_java_native_and_gradle_verification_adapters(tmp_path):
    from mordecai.engineering.verification import (
        JavaVerificationAdapter,
        NativeBuildVerificationAdapter,
        GradleVerificationAdapter,
    )

    (tmp_path / "pom.xml").write_text("<project />", encoding="utf-8")
    assert JavaVerificationAdapter().detect(tmp_path)
    assert JavaVerificationAdapter().discover_commands(tmp_path) == [["mvn", "test"]]

    (tmp_path / "pom.xml").unlink()
    (tmp_path / "Makefile").write_text("test:\n\t@true\n", encoding="utf-8")
    assert NativeBuildVerificationAdapter().detect(tmp_path)
    assert NativeBuildVerificationAdapter().discover_commands(tmp_path) == [["make", "test"]]


def test_benchmark_and_regression():
    def ok():
        return True, "fine"

    def bad():
        return False, "broken"

    run = run_benchmark("mini", [{"id": "a", "check": ok}, {"id": "b", "check": bad},
                                  {"id": "c", "check": ok}])
    assert run.total == 3 and run.passed == 2
    assert run.pass_rate == 0.6667
    assert run.check_regression(0.5)["regressed"] is False
    assert run.check_regression(0.9)["regressed"] is True


def test_structured_verification_result_is_serializable():
    result = VerificationResult(
        task_id="task-1",
        status="passed",
        passed=True,
        checks=[{"name": "pytest", "passed": True}],
        evidence=[{"kind": "test_execution", "summary": "pytest"}],
        verifier_identity="verifier:pytest",
    )
    payload = result.to_dict()
    assert payload["task_id"] == "task-1"
    assert payload["passed"] is True


def test_verification_record_contains_complete_execution_evidence():
    record = VerificationRecord(
        level=Level.EXECUTION,
        name="pytest",
        passed=True,
        task_id="task-1",
        source_revision="2a64231",
        command=["python", "-m", "pytest", "-q"],
        exit_code=0,
        started_at=100.0,
        ended_at=101.5,
        timeout_status=False,
        captured_output="2 passed",
        redacted_errors="",
        executor_identity="verifier",
        environment={"platform": "test"},
    )
    payload = record.to_dict()
    assert payload["task_id"] == "task-1"
    assert payload["source_revision"] == "2a64231"
    assert payload["command"] == ["python", "-m", "pytest", "-q"]
    assert payload["exit_code"] == 0
    assert payload["timeout_status"] is False
    assert payload["executor_identity"] == "verifier"
    assert VerificationLevel.TEST_EXECUTION.value == "test_execution"


def test_provider_capability_contract_distinguishes_measured_from_declared():
    from mordecai.engineering.routing import openai_compatible_profile, provider_capability_contract

    profile = openai_compatible_profile(name="local-test", base_url="http://127.0.0.1:9/v1",
                                        model="test", local=True)
    declared = provider_capability_contract(profile, source="declared")
    measured = provider_capability_contract(profile, measured=True, source="probe")
    assert declared.measured is False
    assert measured.measured is True
    assert measured.to_dict()["provider"] == "local-test"


def test_project_verification_adapters_detect_real_commands(tmp_path):
    (tmp_path / "pyproject.toml").write_text("[tool.pytest.ini_options]\n", encoding="utf-8")
    (tmp_path / "tests").mkdir()
    (tmp_path / "package.json").write_text("{}", encoding="utf-8")
    (tmp_path / "Cargo.toml").write_text("[package]\nname='demo'\n", encoding="utf-8")
    (tmp_path / "go.mod").write_text("module demo\n", encoding="utf-8")

    commands = discover_project_verification(tmp_path)
    names = {name for name, _ in commands}
    assert "python-syntax" in names
    assert "python-test" in names
    assert "javascript-test" in names
    assert "rust-test" in names
    assert "go-test" in names


def test_provider_profile_exposes_declared_capability_boundaries():
    from mordecai.engineering.routing import openai_compatible_profile

    profile = openai_compatible_profile(
        name="local-test",
        base_url="http://127.0.0.1:8000/v1",
        model="test",
        local=True,
        streaming=False,
        tool_calling=False,
    )
    snapshot = profile.to_dict()
    assert snapshot["local"] is True
    assert snapshot["paid"] is False
    assert snapshot["streaming"] is False
    assert snapshot["tool_calling"] is False


def test_syntax_check_levels():
    assert syntax_check_python("x = 1\n").passed is True
    assert syntax_check_python("x = (\n").passed is False


def test_plugin_contract_requires_implementation_and_tests():
    good = {"repo.index": {"implementation": "mordecai.engineering.repo_intel.build_index",
                           "tests": ["tests/test_engineering_repo_intel.py"],
                           "risk": "read", "permissions": ["workspace"]}}
    assert validate_plugin_manifest(good) == []
    assert plugin_health(good)["healthy"] is True
    bad = {"repo.index": {"implementation": None, "tests": [], "risk": "explode",
                          "permissions": []}}
    errors = validate_plugin_manifest(bad)
    assert any("no real implementation" in e for e in errors)
    assert any("no executable tests" in e for e in errors)
    destr = {"wipe": {"implementation": "x", "tests": ["t"], "risk": "destructive",
                      "permissions": []}}
    assert any("requires_approval" in e for e in validate_plugin_manifest(destr))


def test_ssrf_and_redaction():
    assert ssrf_verdict("https://api.github.com/repos/x/y")["allowed"] is True
    assert ssrf_verdict("http://169.254.169.254/latest/meta-data/")["allowed"] is False
    assert ssrf_verdict("http://localhost:8000/admin")["allowed"] is False
    out = redact_secrets("token=abc123supersecret and password: hunter2")
    assert "abc123supersecret" not in out and "hunter2" not in out


def test_live_plugin_bundle_satisfies_contract():
    """Phase 9: the in-repo diagnostics plugin's advertised tools must each
    resolve to a real callable and be covered by its executable self-tests."""
    import importlib.util
    from pathlib import Path as _P

    from mordecai.engineering.plugin_contract import manifest_from_mcp_tools

    server = _P("androidharness-mordecai-plugin/mcp/server.py")
    tests = _P("androidharness-mordecai-plugin/mcp/test_server.py")
    if not server.exists():
        import pytest as _pt
        _pt.skip("diagnostics plugin bundle not present in this checkout")
    spec = importlib.util.spec_from_file_location("mordecai_dx_server", server)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    manifest = manifest_from_mcp_tools(module.TOOLS, tests=[str(tests)])
    assert len(manifest) >= 9
    assert validate_plugin_manifest(manifest) == []
    assert plugin_health(manifest)["healthy"] is True


def test_discovery_proposes_never_promotes():
    cat = load_catalogue()
    proposals = propose_experiments(
        cat, remote_signals={"OpenHands": {"archived": True}},
        today=datetime(2027, 6, 1, tzinfo=UTC))
    assert proposals and all(p.auto_promote is False for p in proposals)
    hands = [p for p in proposals if p.resource == "OpenHands"]
    assert hands and "ARCHIVED" in hands[0].rationale
    report = build_report(cat, today=datetime(2026, 1, 15, tzinfo=UTC))
    assert report.stale_count == 0
    assert staleness_days(cat.by_name("OpenHands"), today=datetime(2026, 1, 2, tzinfo=UTC)) == 1
