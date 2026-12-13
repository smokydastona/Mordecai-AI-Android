"""Phases 5-6: SQLite knowledge store + secure execution sandbox."""
import pytest

from mordecai.engineering.knowledge import KnowledgeStore, hash_vector, cosine
from mordecai.engineering.sandbox import (
    ExecutionPolicy, SandboxDenied, SandboxRunner, isolation_status, redact,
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


def test_hash_vector_cosine_self_is_one():
    v = hash_vector("repository intelligence indexing")
    assert abs(cosine(v, v) - 1.0) < 1e-9


def test_sandbox_allows_allowlisted_and_redacts(tmp_path):
    (tmp_path / "hello.txt").write_text("hi\n", encoding="utf-8")
    runner = SandboxRunner(ExecutionPolicy(workspace=tmp_path))
    result = runner.run(["python3", "-c", "print('api_key=supersecretvalue123')"])
    assert result.exit_code == 0
    assert "supersecretvalue123" not in result.stdout
    assert "[REDACTED]" in result.stdout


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


def test_sandbox_timeout_and_audit(tmp_path):
    audit = tmp_path / "audit.jsonl"
    runner = SandboxRunner(
        ExecutionPolicy(workspace=tmp_path, timeout_seconds=2), audit_path=audit)
    result = runner.run(["python3", "-c", "import time; time.sleep(10)"])
    assert result.timed_out is True
    assert audit.exists() and "ran" in audit.read_text(encoding="utf-8")


def test_redact_patterns():
    assert "hunter2" not in redact("password=hunter2")
    assert "sk-abc123xyz999" not in redact("key sk-abc123xyz999 end")


def test_isolation_status_is_honest_dict():
    status = isolation_status()
    assert "tools" in status and "namespace_isolation_available" in status
    assert isinstance(status["note"], str) and status["note"]
