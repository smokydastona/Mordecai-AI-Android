import base64
import hashlib
import hmac

import pytest

from mordecai.engineering.worker_auth import (
    PairingGrant,
    WorkerAuthError,
    WorkerAuthStore,
    WorkerIdentity,
)


def test_worker_pair_issue_scope_expiry_and_revoke(tmp_path):
    store = WorkerAuthStore(tmp_path / "worker", master_secret=b"test-master-secret")
    identity = WorkerIdentity("worker-1", "fingerprint-1", "linux", ("python", "git"))
    grant = store.pair(identity, ("task.run", "task.read"), ttl_seconds=60)
    token = store.issue_token(grant)

    verified = store.verify_token(token, "task.run", "nonce-1", now=grant.expires_at - 1)
    assert verified.worker_id == "worker-1"

    with pytest.raises(WorkerAuthError, match="nonce replay"):
        store.verify_token(token, "task.run", "nonce-1", now=grant.expires_at - 1)
    with pytest.raises(WorkerAuthError, match="scope denied"):
        store.verify_token(token, "task.admin", "nonce-2", now=grant.expires_at - 1)

    store.revoke("worker-1")
    with pytest.raises(WorkerAuthError, match="revoked"):
        store.verify_token(token, "task.run", "nonce-3", now=grant.expires_at - 1)


def test_pairing_challenge_is_one_time_and_requires_secret(tmp_path):
    store = WorkerAuthStore(tmp_path / "worker", master_secret=b"test-master-secret")
    challenge = store.create_pairing_challenge("worker-1", ttl_seconds=60)
    response = hmac.new(
        b"pair-secret",
        f"worker-1.{challenge}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    assert store.verify_pairing_challenge("worker-1", challenge, response, "pair-secret") is True
    with pytest.raises(WorkerAuthError, match="already used"):
        store.verify_pairing_challenge("worker-1", challenge, response, "pair-secret")

    wrong_challenge = store.create_pairing_challenge("worker-2", ttl_seconds=60)
    wrong_response = hmac.new(
        b"wrong-secret",
        f"worker-2.{wrong_challenge}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    with pytest.raises(WorkerAuthError, match="response mismatch"):
        store.verify_pairing_challenge("worker-2", wrong_challenge, wrong_response, "pair-secret")


def test_worker_token_expiry_and_wrong_signature(tmp_path):
    store = WorkerAuthStore(tmp_path / "worker", master_secret=b"test-master-secret")
    grant = store.pair(WorkerIdentity("worker-1", "fp", "linux", ("python",)),
                       ("task.read",), ttl_seconds=60)
    token = store.issue_token(grant)

    with pytest.raises(WorkerAuthError, match="expired"):
        store.verify_token(token, "task.read", "nonce-expired", now=grant.expires_at + 1)

    padded = token + "=" * (-len(token) % 4)
    raw = base64.urlsafe_b64decode(padded).decode("utf-8")
    payload, signature = raw.rsplit(".", 1)
    signature = ("A" if signature[0] != "A" else "B") + signature[1:]
    tampered = base64.urlsafe_b64encode(f"{payload}.{signature}".encode("utf-8")).decode("ascii").rstrip("=")
    with pytest.raises(WorkerAuthError, match="signature"):
        store.verify_token(tampered, "task.read", "nonce-tamper", now=grant.expires_at - 1)
