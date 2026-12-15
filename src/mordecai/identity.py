from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import threading
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Iterable


def _now() -> datetime:
    return datetime.now(UTC)


def _canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str).encode("utf-8")


@dataclass(frozen=True)
class ScopedApiKey:
    key_id: str
    prefix: str
    secret_hash: str
    principal_id: str
    scopes: tuple[str, ...]
    expires_at: datetime | None
    revoked_at: datetime | None = None
    last_used_at: datetime | None = None


@dataclass(frozen=True)
class TemporaryGrant:
    grant_id: str
    principal_id: str
    scope: str
    starts_at: datetime
    expires_at: datetime
    granted_by: str
    reason: str
    revoked_at: datetime | None = None


@dataclass(frozen=True)
class AuditEvent:
    event_id: str
    action: str
    actor_id: str
    target: str
    outcome: str
    reason: str = ""
    request_id: str = ""
    task_id: str = ""
    details: dict[str, object] | None = None
    created_at: datetime | None = None


class IdentityStore:
    def __init__(self, state_dir: Path) -> None:
        self.state_dir = state_dir
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.path = state_dir / "identity.json"
        self._lock = threading.RLock()
        if not self.path.exists():
            self._write({"api_keys": {}, "grants": {}, "audit": []})

    def _read(self) -> dict[str, object]:
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise RuntimeError("identity state is corrupt") from exc

    def _write(self, payload: dict[str, object]) -> None:
        temp = self.path.with_suffix(".tmp")
        temp.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
        temp.replace(self.path)

    def create_api_key(
        self,
        principal_id: str,
        scopes: Iterable[str],
        *,
        expires_in_seconds: int | None = None,
    ) -> tuple[ScopedApiKey, str]:
        secret = "mdk_" + secrets.token_urlsafe(32)
        key_id = "key_" + secrets.token_hex(8)
        prefix = secret[:12]
        secret_hash = hashlib.sha256(secret.encode("utf-8")).hexdigest()
        expires_at = _now() + timedelta(seconds=expires_in_seconds) if expires_in_seconds else None
        key = ScopedApiKey(key_id, prefix, secret_hash, principal_id, tuple(sorted(set(scopes))), expires_at)
        with self._lock:
            payload = self._read()
            api_keys = payload["api_keys"]
            assert isinstance(api_keys, dict)
            api_keys[key_id] = {
                "key_id": key_id,
                "prefix": prefix,
                "secret_hash": secret_hash,
                "principal_id": principal_id,
                "scopes": list(key.scopes),
                "expires_at": expires_at.isoformat() if expires_at else None,
                "revoked_at": None,
                "last_used_at": None,
            }
            self._write(payload)
        return key, secret

    def authenticate_api_key(self, secret: str, required_scope: str) -> ScopedApiKey | None:
        secret = secret.strip()
        if not secret:
            return None
        digest = hashlib.sha256(secret.encode("utf-8")).hexdigest()
        now = _now()
        with self._lock:
            payload = self._read()
            api_keys = payload["api_keys"]
            assert isinstance(api_keys, dict)
            for item in api_keys.values():
                if not hmac.compare_digest(str(item.get("secret_hash") or ""), digest):
                    continue
                if item.get("revoked_at"):
                    return None
                expires_at = item.get("expires_at")
                if expires_at and now >= datetime.fromisoformat(str(expires_at)):
                    return None
                scopes = tuple(str(scope) for scope in item.get("scopes") or [])
                if required_scope not in scopes:
                    return None
                item["last_used_at"] = now.isoformat()
                self._write(payload)
                return ScopedApiKey(
                    key_id=str(item["key_id"]),
                    prefix=str(item["prefix"]),
                    secret_hash=str(item["secret_hash"]),
                    principal_id=str(item["principal_id"]),
                    scopes=scopes,
                    expires_at=datetime.fromisoformat(str(expires_at)) if expires_at else None,
                    revoked_at=None,
                    last_used_at=now,
                )
        return None

    def revoke_api_key(self, key_id: str) -> bool:
        with self._lock:
            payload = self._read()
            api_keys = payload["api_keys"]
            assert isinstance(api_keys, dict)
            item = api_keys.get(key_id)
            if not item or item.get("revoked_at"):
                return False
            item["revoked_at"] = _now().isoformat()
            self._write(payload)
            return True

    def create_grant(
        self,
        principal_id: str,
        scope: str,
        *,
        granted_by: str,
        reason: str,
        duration_seconds: int,
    ) -> TemporaryGrant:
        now = _now()
        grant = TemporaryGrant(
            grant_id="grant_" + secrets.token_hex(8),
            principal_id=principal_id,
            scope=scope,
            starts_at=now,
            expires_at=now + timedelta(seconds=duration_seconds),
            granted_by=granted_by,
            reason=reason,
        )
        with self._lock:
            payload = self._read()
            grants = payload["grants"]
            assert isinstance(grants, dict)
            grants[grant.grant_id] = {
                "grant_id": grant.grant_id,
                "principal_id": principal_id,
                "scope": scope,
                "starts_at": grant.starts_at.isoformat(),
                "expires_at": grant.expires_at.isoformat(),
                "granted_by": granted_by,
                "reason": reason,
                "revoked_at": None,
            }
            self._write(payload)
        return grant

    def has_scope(self, principal_id: str, scope: str) -> bool:
        now = _now()
        with self._lock:
            payload = self._read()
            for item in (payload["grants"] or {}).values():
                if item.get("principal_id") != principal_id or item.get("scope") != scope:
                    continue
                if item.get("revoked_at"):
                    continue
                start = datetime.fromisoformat(str(item["starts_at"]))
                expiry = datetime.fromisoformat(str(item["expires_at"]))
                if start <= now < expiry:
                    return True
        return False

    def append_audit(self, event: AuditEvent) -> None:
        details = json.loads(json.dumps(event.details or {}, default=str))
        sensitive = ("password", "secret", "token", "api_key", "authorization", "recovery", "totp", "cookie")

        def redact(value: object) -> object:
            if isinstance(value, dict):
                return {
                    str(key): "[REDACTED]" if any(marker in str(key).lower() for marker in sensitive) else redact(item)
                    for key, item in value.items()
                }
            if isinstance(value, list):
                return [redact(item) for item in value]
            return value

        record = {
            "event_id": event.event_id,
            "action": event.action,
            "actor_id": event.actor_id,
            "target": event.target,
            "outcome": event.outcome,
            "reason": event.reason,
            "request_id": event.request_id,
            "task_id": event.task_id,
            "details": redact(details),
            "created_at": (event.created_at or _now()).isoformat(),
        }
        with self._lock:
            payload = self._read()
            audit = payload["audit"]
            assert isinstance(audit, list)
            audit.append(record)
            del audit[:-max(500, len(audit))]
            self._write(payload)
