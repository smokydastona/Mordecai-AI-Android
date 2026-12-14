from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


class WorkerAuthError(RuntimeError):
    pass


@dataclass(frozen=True)
class WorkerIdentity:
    worker_id: str
    public_key_fingerprint: str
    platform: str
    capabilities: tuple[str, ...]


@dataclass(frozen=True)
class PairingGrant:
    worker_id: str
    scopes: tuple[str, ...]
    expires_at: float
    token_id: str


class WorkerAuthStore:
    def __init__(self, state_dir: Path, master_secret: bytes | None = None) -> None:
        self.state_dir = state_dir.resolve()
        self.state_dir.mkdir(parents=True, exist_ok=True)
        secret_path = self.state_dir / "worker-auth.key"
        if master_secret is not None:
            secret = master_secret
        elif secret_path.is_file():
            secret = base64.b64decode(secret_path.read_bytes())
        else:
            secret = secrets.token_bytes(32)
            tmp = secret_path.with_name(secret_path.name + ".tmp")
            tmp.write_bytes(base64.b64encode(secret))
            tmp.replace(secret_path)
        self.secret = secret
        self.grants_path = self.state_dir / "worker-grants.json"
        self.nonces_path = self.state_dir / "worker-nonces.json"
        self.revoked_path = self.state_dir / "worker-revoked.json"
        self.pairing_challenges_path = self.state_dir / "worker-pairing-challenges.json"

    def _load(self, path: Path, default: dict) -> dict:
        if not path.is_file():
            return default
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
            return value if isinstance(value, dict) else default
        except (OSError, json.JSONDecodeError):
            raise WorkerAuthError(f"corrupt worker auth state: {path.name}")

    def _save(self, path: Path, value: dict) -> None:
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps(value, sort_keys=True), encoding="utf-8")
        tmp.replace(path)

    def create_pairing_challenge(self, worker_id: str, ttl_seconds: int = 300) -> str:
        if not worker_id or any(ch in worker_id for ch in "/\\\n\r\x00"):
            raise WorkerAuthError("invalid worker_id")
        challenge = secrets.token_urlsafe(32)
        challenges = self._load(self.pairing_challenges_path, {})
        challenges[worker_id] = {
            "challenge": challenge,
            "expires_at": time.time() + max(30, ttl_seconds),
            "consumed": False,
        }
        self._save(self.pairing_challenges_path, challenges)
        return challenge

    def verify_pairing_challenge(self, worker_id: str, challenge: str,
                                 response: str, pairing_secret: str,
                                 now: float | None = None) -> bool:
        now = time.time() if now is None else now
        challenges = self._load(self.pairing_challenges_path, {})
        record = challenges.get(worker_id)
        if not record or record.get("consumed"):
            raise WorkerAuthError("pairing challenge not found or already used")
        if float(record.get("expires_at", 0)) <= now:
            raise WorkerAuthError("pairing challenge expired")
        expected_challenge = str(record.get("challenge") or "")
        if not hmac.compare_digest(challenge, expected_challenge):
            raise WorkerAuthError("pairing challenge mismatch")
        payload = f"{worker_id}.{challenge}".encode("utf-8")
        expected_response = hmac.new(pairing_secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(response, expected_response):
            raise WorkerAuthError("pairing response mismatch")
        record["consumed"] = True
        challenges[worker_id] = record
        self._save(self.pairing_challenges_path, challenges)
        return True

    def pair(self, identity: WorkerIdentity, scopes: Iterable[str], ttl_seconds: int = 3600) -> PairingGrant:
        if not identity.worker_id or any(ch in identity.worker_id for ch in "/\\\n\r\x00"):
            raise WorkerAuthError("invalid worker_id")
        granted = tuple(sorted(set(scopes)))
        if not granted:
            raise WorkerAuthError("at least one scope is required")
        now = time.time()
        token_id = secrets.token_urlsafe(18)
        grant = PairingGrant(identity.worker_id, granted, now + max(60, ttl_seconds), token_id)
        grants = self._load(self.grants_path, {})
        grants[identity.worker_id] = {
            "worker_id": identity.worker_id,
            "public_key_fingerprint": identity.public_key_fingerprint,
            "platform": identity.platform,
            "capabilities": list(identity.capabilities),
            "scopes": list(grant.scopes),
            "expires_at": grant.expires_at,
            "token_id": grant.token_id,
        }
        self._save(self.grants_path, grants)
        return grant

    def issue_token(self, grant: PairingGrant) -> str:
        payload = f"{grant.worker_id}.{grant.token_id}.{int(grant.expires_at)}"
        signature = hmac.new(self.secret, payload.encode("utf-8"), hashlib.sha256).hexdigest()
        return base64.urlsafe_b64encode(f"{payload}.{signature}".encode("utf-8")).decode("ascii").rstrip("=")

    def verify_token(self, token: str, required_scope: str, nonce: str,
                     now: float | None = None) -> WorkerIdentity:
        now = time.time() if now is None else now
        try:
            padded = token + "=" * (-len(token) % 4)
            raw = base64.urlsafe_b64decode(padded).decode("utf-8")
            payload, signature = raw.rsplit(".", 1)
            worker_id, token_id, expires_text = payload.rsplit(".", 2)
            expires_at = float(expires_text)
        except (ValueError, UnicodeDecodeError) as exc:
            raise WorkerAuthError("invalid worker token") from exc
        expected = hmac.new(self.secret, payload.encode("utf-8"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, expected):
            raise WorkerAuthError("invalid worker token signature")

        grants = self._load(self.grants_path, {})
        revoked = self._load(self.revoked_path, {})
        grant = grants.get(worker_id)
        if not grant or grant.get("token_id") != token_id:
            raise WorkerAuthError("worker grant not found")
        if worker_id in revoked:
            raise WorkerAuthError("worker revoked")
        if expires_at <= now or float(grant.get("expires_at", 0)) <= now:
            raise WorkerAuthError("worker token expired")
        if required_scope not in tuple(grant.get("scopes", ())):
            raise WorkerAuthError("worker scope denied")

        nonce = nonce.strip()
        if not nonce or len(nonce) > 128:
            raise WorkerAuthError("invalid nonce")
        seen = self._load(self.nonces_path, {})
        if nonce in seen:
            raise WorkerAuthError("nonce replay rejected")
        seen[nonce] = {"worker_id": worker_id, "seen_at": now}
        self._save(self.nonces_path, seen)

        return WorkerIdentity(worker_id=worker_id,
                              public_key_fingerprint=str(grant.get("public_key_fingerprint") or ""),
                              platform=str(grant.get("platform") or ""),
                              capabilities=tuple(grant.get("capabilities", ())))

    def revoke(self, worker_id: str) -> None:
        revoked = self._load(self.revoked_path, {})
        revoked[worker_id] = {"revoked_at": time.time()}
        self._save(self.revoked_path, revoked)
