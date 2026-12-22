"""Authentication and authorization for the Streamable HTTP MCP transport.

Supports bearer-token authentication for controlled private deployments.
Tokens are loaded from MORDECIA_MCP_TOKENS environment variable as a
JSON object mapping token_id -> {"token": str, "scopes": [str], "user": str}.

Never embeds secrets in the plugin manifest. Never returns secrets through
tool output.
"""

from __future__ import annotations

import json
import os
import re
import secrets
import time
from dataclasses import dataclass, field
from typing import Any


@dataclass
class AuthToken:
    token_id: str
    token: str
    scopes: list[str]
    user: str
    created_at: float
    expires_at: float | None = None
    revoked: bool = False


class AuthManager:
    """Manages MCP bearer tokens with scopes, rotation and revocation."""

    def __init__(self) -> None:
        self._tokens: dict[str, AuthToken] = {}
        self._token_hashes: dict[str, str] = {}  # hashed token -> token_id
        self._load_from_env()

    # ------------------------------------------------------------------
    # Loading
    # ------------------------------------------------------------------
    def _load_from_env(self) -> None:
        raw = os.environ.get("MORDECIA_MCP_TOKENS", "")
        if not raw:
            return
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"MORDECIA_MCP_TOKENS contains malformed JSON: {exc}") from exc
        if not isinstance(data, dict):
            raise ValueError("MORDECIA_MCP_TOKENS must decode to a JSON object")
        now = time.time()
        for token_id, entry in data.items():
            if not isinstance(entry, dict):
                raise ValueError(f"MORDECIA_MCP_TOKENS entry {token_id!r} must be a JSON object")
            token = entry.get("token")
            if not token or not isinstance(token, str):
                raise ValueError(f"MORDECIA_MCP_TOKENS entry {token_id!r} has an invalid token")
            scopes = entry.get("scopes", [])
            if not isinstance(scopes, list) or not all(isinstance(s, str) for s in scopes):
                raise ValueError(f"MORDECIA_MCP_TOKENS entry {token_id!r} has malformed scopes")
            user = entry.get("user", "unknown")
            if not isinstance(user, str):
                raise ValueError(f"MORDECIA_MCP_TOKENS entry {token_id!r} has an invalid user")
            expires_at = entry.get("expires_at")
            if expires_at is not None:
                if isinstance(expires_at, bool) or not isinstance(expires_at, (int, float)):
                    raise ValueError(f"MORDECIA_MCP_TOKENS entry {token_id!r} has an invalid expires_at")
            self._tokens[token_id] = AuthToken(
                token_id=token_id,
                token=token,
                scopes=list(scopes),
                user=user,
                created_at=now,
                expires_at=expires_at,
            )
            self._token_hashes[_sha256(token)] = token_id

    def is_configured(self) -> bool:
        """Return True only when at least one bearer token has been loaded.

        Missing or empty authentication configuration must never result in
        anonymous access; callers treat False as a startup failure for
        network-capable HTTP deployments.
        """
        return bool(self._tokens)

    # ------------------------------------------------------------------
    # Token validation
    # ------------------------------------------------------------------
    def validate(self, bearer_token: str | None) -> AuthToken | None:
        """Validate a bearer token. Returns the AuthToken or None."""
        if not bearer_token:
            return None
        token_id = self._token_hashes.get(_sha256(bearer_token))
        if token_id is None:
            return None
        tok = self._tokens.get(token_id)
        if tok is None or tok.revoked:
            return None
        if tok.expires_at is not None and time.time() > tok.expires_at:
            return None
        return tok

    def has_scope(self, tok: AuthToken | None, scope: str) -> bool:
        if tok is None:
            return False
        return scope in tok.scopes or "mcp:admin" in tok.scopes

    # ------------------------------------------------------------------
    # Token management (admin operations)
    # ------------------------------------------------------------------
    def create_token(self, token_id: str, token: str | None, scopes: list[str], user: str,
                     ttl_seconds: int | None = None) -> AuthToken:
        now = time.time()
        if token is None:
            token = secrets.token_urlsafe(32)
        expires_at = None
        if ttl_seconds is not None:
            expires_at = now + ttl_seconds
        tok = AuthToken(
            token_id=token_id,
            token=token,
            scopes=list(scopes),
            user=user,
            created_at=now,
            expires_at=expires_at,
        )
        self._tokens[token_id] = tok
        self._token_hashes[_sha256(tok.token)] = token_id
        return tok

    def revoke(self, token_id: str) -> bool:
        tok = self._tokens.get(token_id)
        if tok is None:
            return False
        tok.revoked = True
        return True

    def list_tokens(self) -> list[dict[str, Any]]:
        """Return token metadata without exposing raw token values."""
        return [
            {
                "token_id": tok.token_id,
                "user": tok.user,
                "scopes": tok.scopes,
                "created_at": tok.created_at,
                "expires_at": tok.expires_at,
                "revoked": tok.revoked,
            }
            for tok in self._tokens.values()
        ]

    def rotate(self, token_id: str, new_token: str | None = None,
               ttl_seconds: int | None = None) -> AuthToken | None:
        tok = self._tokens.get(token_id)
        if tok is None:
            return None
        old_hash = _sha256(tok.token)
        self._token_hashes.pop(old_hash, None)
        tok.token = new_token if new_token is not None else secrets.token_urlsafe(32)
        tok.created_at = time.time()
        if ttl_seconds is not None:
            tok.expires_at = tok.created_at + ttl_seconds
        self._token_hashes[_sha256(tok.token)] = token_id
        return tok


def _sha256(value: str) -> str:
    import hashlib
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Bearer token extraction from HTTP headers
# ---------------------------------------------------------------------------

BEARER_RE = re.compile(r"^Bearer\s+(.+)$", re.I)


def extract_bearer_token(headers: dict[str, str]) -> str | None:
    auth = headers.get("authorization") or headers.get("Authorization")
    if not auth:
        return None
    match = BEARER_RE.match(auth.strip())
    if not match:
        return None
    return match.group(1)


# ---------------------------------------------------------------------------
# Permission / scope mapping for tool risk categories
# ---------------------------------------------------------------------------

TOOL_SCOPE_MAP: dict[str, str] = {
    "read": "mcp:read",
    "low_mutation": "mcp:write",
    "high_mutation": "mcp:write",
    "destructive": "mcp:write",
    "remote_execution": "mcp:execute",
    "device_operation": "mcp:device",
    "home_automation": "mcp:home",
}


def required_scope_for(risk: str) -> str:
    return TOOL_SCOPE_MAP.get(risk, "mcp:read")


__all__ = ["AuthManager", "AuthToken", "extract_bearer_token", "required_scope_for"]
