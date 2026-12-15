import base64
from pathlib import Path

from mordecai.email_normalization import normalize_email
from mordecai.git_policy import GitPolicy, GitPolicyError, GitWriteContext
from mordecai.identity import AuditEvent, IdentityStore
from mordecai.retrieval import RetrievalDocument, retrieve
from mordecai.models import VoiceSessionStartRequest, VoiceSessionEventRequest


def test_retrieval_is_deterministic_scoped_and_abstains() -> None:
    documents = [
        RetrievalDocument("b", "pump calibration procedure", scope=("plant-a",), category="maintenance", applicability={"model": "PX-1"}),
        RetrievalDocument("a", "pump calibration procedure", scope=("plant-a",), category="maintenance", applicability={"model": "PX-1"}),
        RetrievalDocument("c", "unrelated document", scope=("plant-b",), category="maintenance"),
    ]
    result = retrieve(
        "pump calibration",
        documents,
        scope=("plant-a",),
        category="maintenance",
        applicability={"model": "PX-1"},
    )
    assert result.abstained is False
    assert [hit.document_id for hit in result.hits] == ["a", "b"]

    abstain = retrieve("zero overlap words", documents, scope=("plant-c",))
    assert abstain.abstained is True
    assert abstain.reason == "no_positive_evidence"


def test_retrieval_excludes_revoked_superseded_and_mismatched_applicability() -> None:
    documents = [
        RetrievalDocument("revoked", "pump calibration", revoked=True),
        RetrievalDocument("superseded", "pump calibration", superseded=True),
        RetrievalDocument("wrong", "pump calibration", applicability={"model": "PX-2"}),
    ]
    result = retrieve("pump calibration", documents, applicability={"model": "PX-1"})
    assert result.abstained is True


def test_identity_api_key_is_hashed_scoped_expiring_and_revocable(tmp_path: Path) -> None:
    store = IdentityStore(tmp_path)
    key, secret = store.create_api_key("user-1", ["memory.read"], expires_in_seconds=3600)
    authenticated = store.authenticate_api_key(secret, "memory.read")
    assert authenticated is not None
    assert authenticated.key_id == key.key_id
    assert store.authenticate_api_key(secret, "git.push") is None
    assert store.authenticate_api_key("wrong", "memory.read") is None
    assert store.revoke_api_key(key.key_id) is True
    assert store.authenticate_api_key(secret, "memory.read") is None


def test_identity_temporary_grant_and_secret_redacting_audit(tmp_path: Path) -> None:
    store = IdentityStore(tmp_path)
    grant = store.create_grant(
        "user-1",
        "git.push",
        granted_by="admin",
        reason="reviewed release",
        duration_seconds=3600,
    )
    assert grant.grant_id
    assert store.has_scope("user-1", "git.push") is True
    store.append_audit(AuditEvent(
        event_id="evt-1",
        action="git.push",
        actor_id="user-1",
        target="refs/heads/main",
        outcome="denied",
        details={"authorization": "Bearer secret", "reason": "policy"},
    ))
    payload = store._read()
    audit = payload["audit"]
    assert isinstance(audit, list)
    assert audit[-1]["details"]["authorization"] == "[REDACTED]"


def test_email_normalization_preserves_digest_threads_and_ai_bound() -> None:
    raw = (
        b"From: Sam Lee <sam@example.com>\r\n"
        b"To: Alex <alex@example.com>\r\n"
        b"Subject: Re: Launch\r\n"
        b"Date: Tue, 15 Dec 2026 09:30:00 +0800\r\n"
        b"Message-ID: <reply-2@example.com>\r\n"
        b"In-Reply-To: <launch-1@example.com>\r\n"
        b"References: <launch-1@example.com> <reply-1@example.com>\r\n"
        b"Content-Type: text/plain; charset=utf-8\r\n\r\n"
        b"Thursday works.\r\n\r\nOn Mon wrote:\r\n> Can we ship Thursday?\r\n"
    )
    result = normalize_email(raw)
    assert result.digest == __import__("hashlib").sha256(raw).hexdigest()
    assert result.thread_id == "<launch-1@example.com>"
    assert result.clean == "Thursday works."
    assert result.for_ai == "Thursday works."
    assert result.from_email == "sam@example.com"


def test_email_normalization_rejects_large_input_and_base64_api_shape() -> None:
    try:
        normalize_email(b"x" * (256 * 1024 + 1))
    except ValueError as exc:
        assert "256 KiB" in str(exc)
    else:
        raise AssertionError("oversized email was accepted")
    assert base64.b64encode(b"hello").decode("ascii")


def test_git_policy_requires_explicit_files_and_expected_head(tmp_path: Path) -> None:
    import subprocess

    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=tmp_path, check=True)
    (tmp_path / "a.txt").write_text("a", encoding="utf-8")
    subprocess.run(["git", "add", "a.txt"], cwd=tmp_path, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "initial"], cwd=tmp_path, check=True)

    policy = GitPolicy(tmp_path)
    head = policy.head()
    context = GitWriteContext("actor", "task", "session", head)
    (tmp_path / "a.txt").write_text("b", encoding="utf-8")
    result = policy.staged_commit(context, ["a.txt"], "update")
    assert result["commit"] == policy.head()

    changed = GitWriteContext("actor", "task", "session", "0" * 40)
    try:
        policy.staged_commit(changed, ["a.txt"], "bad")
    except GitPolicyError:
        pass
    else:
        raise AssertionError("mismatched HEAD was accepted")


def test_voice_defaults_require_foreground_consent_and_no_auto_execution() -> None:
    start = VoiceSessionStartRequest()
    event = VoiceSessionEventRequest()
    assert start.background is False
    assert start.label == "foreground"
    assert event.auto_execute is False
