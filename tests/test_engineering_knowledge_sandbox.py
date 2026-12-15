"""Phases 5-6: SQLite knowledge store + secure execution sandbox."""
import sys

import pytest

PY = sys.executable  # portable: "python3" does not exist on Windows runners

from mordecai.engineering.knowledge import KnowledgeStore, hash_vector, cosine
from mordecai.engineering.sandbox import (
    ExecutionPolicy, SandboxDenied, SandboxRunner, build_namespaced_argv, build_nsjail_argv,
    isolation_status, discover_execution_backend, redact,
)


def test_knowledge_add_search_dedup(tmp_path):
    store = KnowledgeStore(tmp_path / "mem.sqlite3")
    rec, created = store.add("Mordecai policy engine blocks tap swipe type actions",
                             category="policy", project="mordecai", source="docs")
    assert created
    dup, created2 = store.add("Mordecai policy engine blocks tap/swipe/type actions!",
                              category="policy", project="mordecai")
    assert created2 is False and dup.record_id == rec.record_id
    store.add("Piper voice uses en_GB alan medium model", category="voice", project="mordecai")
    hits = store.search("policy engine forbidden actions", project="mordecai")
    assert hits and hits[0]["record"]["category"] == "policy"
    assert hits[0]["record"]["source"] == "docs"  # provenance preserved
    store.close()


def test_knowledge_ttl_prune_and_delete(tmp_path):
    store = KnowledgeStore(tmp_path / "mem.sqlite3")
    temp, _ = store.add("short lived note", ttl_seconds=10, now=1000.0)
    pinned, _ = store.add("pinned note", pinned=True, ttl_seconds=10, now=1000.0)
    assert store.prune_expired(now=2000.0) == 1  # pinned exempt
    assert store.delete(pinned.record_id) is True
    assert store.count() == 0
    store.close()


def test_knowledge_deduplication_does_not_cross_project_boundaries(tmp_path):
    store = KnowledgeStore(tmp_path / "mem.sqlite3")
    first, first_created = store.add("Device recovery guide", project="alpha", source="alpha-source")
    second, second_created = store.add("Device recovery guide", project="beta", source="beta-source")
    duplicate, duplicate_created = store.add("DEVICE recovery guide!", project="beta")

    assert first_created and second_created
    assert first.record_id != second.record_id
    assert duplicate_created is False and duplicate.record_id == second.record_id
    hits = store.search("recovery guide", project="beta")
    assert [item["record"]["source"] for item in hits] == ["beta-source"]
    assert hits[0]["matched_tokens"] == ["guide", "recovery"]
    store.close()


def test_knowledge_empty_project_filter_is_not_global(tmp_path):
    store = KnowledgeStore(tmp_path / "mem.sqlite3")
    store.add("shared device report", project="", category="")
    store.add("other device report", project="other")

    assert [item["record"]["project"] for item in store.search("device report", project="")] == [""]
    assert [item["project"] for item in store.export(project="")] == [""]
    assert [item["record"]["category"] for item in store.search("device report", category="")] == [""]
    assert len(store.search("device report")) == 2
    assert len(store.export()) == 2
    store.close()


def test_knowledge_legacy_hash_deduplicates_only_within_its_project(tmp_path):
    import hashlib

    store = KnowledgeStore(tmp_path / "mem.sqlite3")
    old, _ = store.add("legacy device evidence", project="alpha")
    legacy_hash = hashlib.sha256(b"legacy device evidence").hexdigest()
    store._conn.execute("UPDATE memory SET content_hash = ? WHERE record_id = ?", (legacy_hash, old.record_id))
    store._conn.commit()

    same, same_created = store.add("Legacy device evidence!", project="alpha")
    other, other_created = store.add("legacy device evidence", project="beta")
    assert not same_created and same.record_id == old.record_id
    assert other_created and other.record_id != old.record_id
    store.close()


def test_hash_vector_cosine_self_is_one():
    v = hash_vector("repository intelligence indexing")
    assert abs(cosine(v, v) - 1.0) < 1e-9


def test_windows_system_environment_is_preserved(monkeypatch, tmp_path):
    monkeypatch.setenv("SYSTEMROOT", "C:\\Windows")
    monkeypatch.setenv("TEMP", "C:\\Temp")
    monkeypatch.setenv("API_SECRET", "do-not-pass")
    policy = ExecutionPolicy(workspace=tmp_path, network_allowed=False,
                             use_namespace_isolation=False)
    env = SandboxRunner(policy).build_env()
    assert env["SYSTEMROOT"] == "C:\\Windows"
    assert env["TEMP"] == "C:\\Temp"
    assert "API_SECRET" not in env


def test_sandbox_allows_allowlisted_and_redacts(tmp_path):
    (tmp_path / "hello.txt").write_text("hi\n", encoding="utf-8")
    runner = SandboxRunner(ExecutionPolicy(workspace=tmp_path))
    result = runner.run([PY, "-c", "print('api_key=supersecretvalue123')"])
    assert result.exit_code == 0
    assert "supersecretvalue123" not in result.stdout
    assert "[REDACTED]" in result.stdout


def test_sandbox_truncation_flag_only_marks_output_over_the_limit(tmp_path):
    runner = SandboxRunner(
        ExecutionPolicy(workspace=tmp_path, max_stdout_chars=64),
    )
    short = runner.run([PY, "-c", "print('ok')"])
    assert short.exit_code == 0
    assert short.stdout.strip() == "ok"
    assert short.truncated is False

    long = runner.run([PY, "-c", "print('x' * 100)"])
    assert long.exit_code == 0
    assert len(long.stdout) == 64
    assert long.truncated is True


def test_sandbox_denies_non_allowlisted_and_escape(tmp_path):
    runner = SandboxRunner(ExecutionPolicy(workspace=tmp_path))
    with pytest.raises(SandboxDenied):
        runner.run(["rm", "-rf", "/"])
    with pytest.raises(SandboxDenied):
        runner.run(["cat", "../outside.txt"])
    with pytest.raises(SandboxDenied):
        runner.run(["python3", "-c", "print(1)"], network=True)
    with pytest.raises(SandboxDenied):
        runner.run(["sh", "-c", "echo hi; rm x"])


def test_required_namespace_isolation_denies_missing_bwrap(tmp_path, monkeypatch):
    import mordecai.engineering.sandbox as sandbox_mod

    monkeypatch.setattr(sandbox_mod.shutil, "which", lambda _name: None)
    policy = ExecutionPolicy(workspace=tmp_path, use_namespace_isolation=True)
    runner = SandboxRunner(policy)
    with pytest.raises(SandboxDenied, match="bubblewrap not found"):
        runner.run([PY, "-c", "print('isolated')"])


def test_sandbox_timeout_and_audit(tmp_path):
    audit = tmp_path / "audit.jsonl"
    runner = SandboxRunner(
        ExecutionPolicy(workspace=tmp_path, timeout_seconds=2), audit_path=audit)
    result = runner.run([PY, "-c", "import time; time.sleep(10)"])
    assert result.timed_out is True
    assert audit.exists() and "ran" in audit.read_text(encoding="utf-8")


def test_sandbox_module_survives_missing_resource_module(tmp_path):
    """Regression (Windows CI): `import resource` at module top-level made
    collection fail on Windows. Reloading with resource blocked must work,
    and validation must not depend on it."""
    import importlib
    import sys as _sys

    import mordecai.engineering.sandbox as sandbox_mod

    saved = _sys.modules.get("resource")
    _sys.modules["resource"] = None  # causes `import resource` to raise ImportError
    try:
        reloaded = importlib.reload(sandbox_mod)
        assert reloaded.resource is None
        runner = reloaded.SandboxRunner(reloaded.ExecutionPolicy(workspace=tmp_path))
        assert runner.validate_argv([PY, "-c", "pass"]) == []
        # Windows interpreter basename must match the "python" allowlist entry
        assert runner.validate_argv(["python.exe", "-c", "pass"]) == []
    finally:
        if saved is not None:
            _sys.modules["resource"] = saved
        else:
            _sys.modules.pop("resource", None)
        importlib.reload(sandbox_mod)


def test_backend_discovery_reports_authoritative_name(tmp_path, monkeypatch):
    import mordecai.engineering.sandbox as sandbox_mod

    policy = ExecutionPolicy(workspace=tmp_path)
    runner = SandboxRunner(policy)
    capabilities = runner.capabilities()
    assert capabilities.backend_name in {
        "restricted-fallback", "bubblewrap", "nsjail", "windows-restricted", "termux-restricted"
    }

    monkeypatch.setattr(sandbox_mod.shutil, "which", lambda name: "/usr/bin/bwrap" if name == "bwrap" else None)
    strict = ExecutionPolicy(workspace=tmp_path, use_namespace_isolation=True)
    strict_runner = SandboxRunner(strict)
    assert strict_runner.capabilities().backend_name == "bubblewrap"


def test_redact_patterns():
    assert "hunter2" not in redact("password=hunter2")
    assert "sk-abc123xyz999" not in redact("key sk-abc123xyz999 end")


def test_isolation_status_is_honest_dict():
    status = isolation_status()
    assert "tools" in status and "namespace_isolation_available" in status
    assert "strong_isolation_available" in status
    assert status["strong_isolation_available"] is False
    assert isinstance(status["note"], str) and status["note"]


def test_unimplemented_namespace_tools_do_not_report_runnable_backend(monkeypatch):
    import mordecai.engineering.sandbox as sandbox_mod

    monkeypatch.setattr(
        sandbox_mod.shutil, "which",
        lambda name: "/usr/bin/unshare" if name == "unshare" else None,
    )
    status = isolation_status()
    assert status["tools"]["unshare"]
    assert status["namespace_isolation_available"] is False


def test_bubblewrap_does_not_claim_process_namespace_without_one(tmp_path, monkeypatch):
    import mordecai.engineering.sandbox as sandbox_mod

    monkeypatch.setattr(sandbox_mod.shutil, "which", lambda name: "/usr/bin/bwrap" if name == "bwrap" else None)
    runner = SandboxRunner(ExecutionPolicy(workspace=tmp_path, use_namespace_isolation=True))
    assert "--unshare-pid" not in build_namespaced_argv(tmp_path, ["python"], network_allowed=False)
    assert runner.capabilities().process_isolation is False


def test_nsjail_network_namespace_matches_requested_access(tmp_path):
    isolated = build_nsjail_argv(tmp_path, ["python", "-c", "pass"], network_allowed=False)
    connected = build_nsjail_argv(tmp_path, ["python", "-c", "pass"], network_allowed=True)
    assert "--disable_clone_newnet" not in isolated
    assert "--disable_clone_newnet" in connected


@pytest.mark.parametrize("backend", ["bwrap", "nsjail"])
@pytest.mark.parametrize("requested_network", [False, True])
def test_namespace_uses_per_command_network_request(tmp_path, monkeypatch, backend, requested_network):
    import mordecai.engineering.sandbox as sandbox_mod

    class Captured(Exception):
        pass

    received = []

    def capture_builder(workspace, argv, *, network_allowed, workdir):
        received.append(network_allowed)
        raise Captured

    monkeypatch.setattr(sandbox_mod.shutil, "which", lambda name: name if name == backend else None)
    builder = "build_namespaced_argv" if backend == "bwrap" else "build_nsjail_argv"
    monkeypatch.setattr(sandbox_mod, builder, capture_builder)
    runner = SandboxRunner(ExecutionPolicy(
        workspace=tmp_path, network_allowed=True, use_namespace_isolation=True,
    ))
    with pytest.raises(Captured):
        runner.run(["python", "-c", "pass"], network=requested_network)
    assert received == [requested_network]


def test_bubblewrap_does_not_claim_strong_filesystem_isolation(tmp_path, monkeypatch):
    import mordecai.engineering.sandbox as sandbox_mod

    monkeypatch.setattr(sandbox_mod.shutil, "which", lambda name: "/usr/bin/bwrap" if name == "bwrap" else None)
    runner = SandboxRunner(
        ExecutionPolicy(workspace=tmp_path, use_namespace_isolation=True, require_strong_isolation=True)
    )

    assert runner.capabilities().backend_name == "bubblewrap"
    assert runner.capabilities().strongly_isolated is False


def test_require_strong_isolation_denies_restricted_fallback(tmp_path, monkeypatch):
    import mordecai.engineering.sandbox as sandbox_mod

    monkeypatch.setattr(sandbox_mod.shutil, "which", lambda _name: None)
    policy = ExecutionPolicy(
        workspace=tmp_path,
        use_namespace_isolation=False,
        require_strong_isolation=True,
    )
    runner = SandboxRunner(policy)
    assert runner.capabilities().strongly_isolated is False
    with pytest.raises(Exception, match="strong isolation required"):
        runner.run([PY, "-c", "print('blocked')"])


def test_execution_capabilities_expose_machine_readable_truth(tmp_path):
    runner = SandboxRunner(ExecutionPolicy(workspace=tmp_path))
    report = runner.capabilities().to_dict()
    assert report["backend_name"] in {
        "restricted-fallback", "bubblewrap", "nsjail",
        "windows-restricted", "termux-restricted",
    }
    assert isinstance(report["strongly_isolated"], bool)


def test_flag_equals_path_escape_is_denied(tmp_path):
    runner = SandboxRunner(ExecutionPolicy(workspace=tmp_path, allowed_commands=frozenset({"tool"})))
    assert runner.validate_argv(["tool", "--out=../escape.txt"]) != []
    assert runner.validate_argv(["tool", "--out=inside/../ok.txt"]) == []
    assert runner.validate_argv(["tool", ".."]) != []
    assert runner.validate_argv(["tool", "-I../escape"]) != []


def test_audit_log_redacts_argv_secrets(tmp_path):
    audit = tmp_path / "audit.jsonl"
    runner = SandboxRunner(ExecutionPolicy(workspace=tmp_path), audit_path=audit)
    # NOTE: an earlier test reloads the sandbox module, so the raised class
    # may not be identical to the imported SandboxDenied; assert on the
    # audit record instead of exception identity.
    try:
        runner.run(["not-allowlisted", "api_key=supersecretvalue"])
    except Exception:
        pass
    text = audit.read_text(encoding="utf-8")
    assert "supersecretvalue" not in text
    assert "[REDACTED]" in text


def test_bwrap_argv_builder_shapes_invocation(tmp_path):
    wrapped = build_namespaced_argv(tmp_path, ["ls"], network_allowed=False)
    assert wrapped[0] == "bwrap"
    assert "--unshare-net" in wrapped
    assert wrapped[-2:] == ["--", "ls"]
    open_wrapped = build_namespaced_argv(tmp_path, ["ls"], network_allowed=True)
    assert "--unshare-net" not in open_wrapped
