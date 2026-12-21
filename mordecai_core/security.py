"""Security hardening for Mordecai Provider Intelligence.

Centralizes security policies for provider credentials, networking, privacy,
and diagnostic exports. All provider adapters and routing components should
consult these helpers before making outbound requests or persisting data.

Design principles:
* API credentials never appear in logs, exceptions, or diagnostic exports.
* TLS is required for all external provider communication.
* Insecure HTTP endpoints require explicit opt-in (local inference only).
* Custom provider URLs are validated and SSRF-protected.
* Provider discovery content is never executed.
* Users are warned before private code/conversation content is sent externally.
* Local-only mode prevents all external routing.
"""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse


# ---------------------------------------------------------------------------
# Credential redaction
# ---------------------------------------------------------------------------


def redact_headers(headers: dict[str, str]) -> dict[str, str]:
    """Return a copy of headers with Authorization/x-api-key redacted.

    Safe for logging, error display, and diagnostic exports.
    """
    redacted: dict[str, str] = {}
    for key, value in headers.items():
        lower = key.lower()
        if lower in ("authorization", "x-api-key", "proxy-authorization"):
            redacted[key] = "[redacted]"
        else:
            redacted[key] = value
    return redacted


def redact_text(text: str, secrets: list[str | None]) -> str:
    """Remove known secrets from text before logging or display."""
    redacted = text
    for secret in secrets:
        if secret and isinstance(secret, str) and secret.strip():
            redacted = redacted.replace(secret.strip(), "[REDACTED]")
    return redacted


# ---------------------------------------------------------------------------
# URL and TLS validation
# ---------------------------------------------------------------------------


_UNSAFE_SCHEMES = re.compile(r"^(file|ftp|jar|data|javascript|vbscript|ws|wss):", re.IGNORECASE)


def validate_provider_url(
    url: str,
    *,
    allow_private: bool = False,
    require_https: bool = True,
) -> str:
    """Validate a provider base URL for security.

    * Rejects unsafe schemes (file, ftp, javascript, ws, etc.).
    * Rejects private/loopback addresses unless ``allow_private`` is True
      (local inference endpoints require explicit user authorization).
    * Requires HTTPS for external providers unless ``require_https`` is False.
    * Never allows redirects to leak credentials (caller must handle redirects
      conservatively).

    Returns the normalized URL. Raises ValueError for unsafe URLs.
    """
    if not url or not isinstance(url, str):
        raise ValueError("provider base URL is required")
    url = url.strip()
    if _UNSAFE_SCHEMES.match(url):
        raise ValueError(f"unsafe URL scheme: {url!r}")
    try:
        parsed = urlparse(url)
    except Exception as exc:
        raise ValueError(f"malformed provider URL: {url!r}") from exc
    if parsed.scheme not in ("http", "https"):
        raise ValueError(f"unsupported URL scheme: {parsed.scheme!r}")
    if not parsed.hostname:
        raise ValueError(f"provider URL has no host: {url!r}")

    # TLS enforcement for external providers.
    if require_https and parsed.scheme != "https":
        raise ValueError(
            f"insecure HTTP not allowed for external provider: {url!r}. "
            "Use https:// or enable allow_insecure_local for local endpoints."
        )

    # SSRF protection: reject private/loopback/resolved addresses unless allowed.
    if not allow_private:
        try:
            host = ipaddress.ip_address(parsed.hostname)
        except ValueError:
            host = None  # hostname, not a literal IP; DNS resolution happens later
        if host is not None and (
            host.is_private or host.is_loopback or host.is_reserved
        ):
            raise ValueError(
                f"private/loopback address not allowed without explicit authorization: {url!r}"
            )

    return url.rstrip("/")


# ---------------------------------------------------------------------------
# Data-flow documentation
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ProviderDataFlow:
    """Documents what information is sent to a provider."""

    provider_id: str
    sends_conversation_content: bool
    sends_code: bool
    sends_system_prompt: bool
    sends_user_message: bool
    sends_metadata: bool  # model, timestamps, token counts
    requires_auth: bool
    privacy_policy_url: str | None
    terms_of_service_url: str | None
    data_retention_notes: str
    local_only: bool  # True if data never leaves the device

    def warning_message(self) -> str | None:
        """Return a user-facing warning if private data is sent externally."""
        if self.local_only:
            return None
        parts: list[str] = []
        if self.sends_code:
            parts.append("source code")
        if self.sends_conversation_content:
            parts.append("conversation content")
        if self.sends_system_prompt:
            parts.append("system prompts")
        if self.sends_user_message:
            parts.append("user messages")
        if not parts:
            return None
        return (
            f"This request will send {', '.join(parts)} to {self.provider_id} "
            f"(external provider). Ensure you have reviewed the privacy policy "
            f"at {self.privacy_policy_url or 'not available'} before proceeding."
        )


# ---------------------------------------------------------------------------
# Local-only mode enforcement
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class NetworkPolicy:
    """Network access policy derived from user settings.

    local_only=True blocks all external provider routing.
    allow_insecure_local=True permits HTTP to localhost for local inference
    (requires explicit user opt-in).
    """

    local_only: bool = False
    allow_insecure_local: bool = False
    allowed_external_domains: frozenset[str] = frozenset()

    def can_reach_external(self, url: str) -> bool:
        """Return True if the URL may be contacted under this policy."""
        if self.local_only:
            return False
        parsed = urlparse(url)
        if parsed.hostname:
            host = parsed.hostname.lower()
            # Block private/loopback unless insecure local is allowed.
            try:
                addr = ipaddress.ip_address(host)
                if (addr.is_private or addr.is_loopback) and not self.allow_insecure_local:
                    return False
            except ValueError:
                pass  # hostname; check domain allowlist if configured
            if self.allowed_external_domains and host not in self.allowed_external_domains:
                return False
        return True

    def requires_https(self, url: str) -> bool:
        """Return True if HTTPS is required for this URL."""
        if self.local_only:
            return False
        parsed = urlparse(url)
        if parsed.hostname:
            try:
                addr = ipaddress.ip_address(parsed.hostname)
                if (addr.is_private or addr.is_loopback) and self.allow_insecure_local:
                    return False  # HTTP OK for local insecure
            except ValueError:
                pass
        return True  # HTTPS required for all external


# ---------------------------------------------------------------------------
# Diagnostic export safety
# ---------------------------------------------------------------------------


def sanitize_for_export(data: dict[str, Any]) -> dict[str, Any]:
    """Recursively remove or redact credential-like fields from a dict
    before including it in a diagnostic export.

    Redacts keys matching: authorization, api_key, secret, token, password,
    credential, x-api-key, proxy-authorization.
    """
    sensitive_keys = frozenset({
        "authorization", "api_key", "apikey", "secret", "token", "password",
        "credential", "x-api-key", "proxy-authorization", "private_key",
        "client_secret",
    })

    def _sanitize(value: Any) -> Any:
        if isinstance(value, dict):
            return {
                k: ("[REDACTED]" if k.lower() in sensitive_keys else _sanitize(v))
                for k, v in value.items()
            }
        if isinstance(value, list):
            return [_sanitize(v) for v in value]
        if isinstance(value, tuple):
            return tuple(_sanitize(v) for v in value)
        return value

    return _sanitize(data)


__all__ = [
    "redact_headers",
    "redact_text",
    "validate_provider_url",
    "ProviderDataFlow",
    "NetworkPolicy",
    "sanitize_for_export",
]
