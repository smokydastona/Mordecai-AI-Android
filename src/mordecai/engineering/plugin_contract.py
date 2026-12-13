"""Phase 9 -- AndroidHarness Mordecai plugin contract checks.

Mission rule: "Every advertised tool must have a real implementation and
an executable test." This validator encodes that contract against a
plain manifest dict (name -> {implementation: callable/bool, tests:
[int], permissions: [...], risk: read|write|execute|network|destructive}).
It is deliberately manifest-driven; ``manifest_from_mcp_tools`` adapts
the live in-repo bundle (``androidharness-mordecai-plugin/mcp/server.py``
``TOOLS`` registry) into a manifest so CI validates the real tools.
Also provides the secret-redaction + SSRF checks the existing backend
policy already enforces, as reusable pure functions (single source of
truth for the pattern, exercised by tests here).
"""
from __future__ import annotations

import ipaddress
import re
from urllib.parse import urlparse

TOOL_RISKS = {"read", "write", "execute", "network", "destructive"}
REQUIRED_TOOL_FIELDS = ("implementation", "tests", "risk", "permissions")

_SECRET_RX = re.compile(
    r"(?i)(api[_-]?key|api[_-]?token|access[_-]?token|auth[_-]?token|secret|token|password|passwd|authorization|bearer|cookie)\s*[:=]\s*\S+"
    r"|sk-[A-Za-z0-9_-]{8,}|ghp_[A-Za-z0-9]{8,}|github_pat_[A-Za-z0-9_]{8,}")


def redact_secrets(text: str) -> str:
    def _sub(m: re.Match) -> str:
        token = m.group(0)
        for sep in ("=", ":"):
            if sep in token:
                return token.split(sep, 1)[0] + sep + "[REDACTED]"
        return "[REDACTED]"
    return _SECRET_RX.sub(_sub, text or "")


def ssrf_verdict(url: str, *, allowed_hosts: set[str] | None = None) -> dict:
    """Bounded-response SSRF guard: scheme allowlist, no credentials in URL,
    no private/loopback/link-local hosts unless explicitly allowlisted."""
    parsed = urlparse(url or "")
    reasons: list[str] = []
    if parsed.scheme not in {"https", "http"}:
        reasons.append(f"scheme not http(s): {parsed.scheme!r}")
    if parsed.username or parsed.password:
        reasons.append("credentials embedded in URL")
    host = (parsed.hostname or "").lower()
    if not host:
        reasons.append("missing host")
    if allowed_hosts is not None and host not in allowed_hosts:
        reasons.append(f"host {host!r} not in allowlist")
    if host in {"localhost"} or host.endswith(".local") or host.endswith(".internal"):
        reasons.append("loopback/internal hostname denied")
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            if allowed_hosts is None or host not in allowed_hosts:
                reasons.append(f"non-public IP host denied: {host}")
    except ValueError:
        pass
    return {"allowed": not reasons, "host": host, "reasons": reasons}


def validate_plugin_manifest(manifest: dict) -> list[str]:
    """manifest: {tool_name: {implementation, tests, risk, permissions}}."""
    errors: list[str] = []
    if not isinstance(manifest, dict) or not manifest:
        return ["plugin manifest is empty or not a mapping"]
    for name, spec in sorted(manifest.items()):
        if not isinstance(spec, dict):
            errors.append(f"{name}: spec must be a mapping")
            continue
        for f in REQUIRED_TOOL_FIELDS:
            if f not in spec:
                errors.append(f"{name}: missing required field {f!r}")
        impl = spec.get("implementation")
        if impl is None or impl is False:
            errors.append(f"{name}: advertised tool has no real implementation")
        tests = spec.get("tests")
        if not tests:
            errors.append(f"{name}: no executable tests declared")
        risk = spec.get("risk")
        if risk is not None and risk not in TOOL_RISKS:
            errors.append(f"{name}: unknown risk {risk!r} (expected {sorted(TOOL_RISKS)})")
        if risk == "destructive" and not spec.get("requires_approval"):
            errors.append(f"{name}: destructive tool must declare requires_approval=true")
        perms = spec.get("permissions")
        if perms is not None and not isinstance(perms, (list, tuple, set)):
            errors.append(f"{name}: permissions must be a list")
    return errors


def manifest_from_mcp_tools(tools: dict, *, tests: list[str],
                            risk: str = "read", permissions: list[str] | None = None) -> dict:
    """Adapt an MCP server TOOLS registry {name: (callable, description)|callable}
    into contract-manifest form. A tool counts as implemented only if its
    registry entry resolves to a callable."""
    manifest: dict[str, dict] = {}
    for name, entry in tools.items():
        fn = entry[0] if isinstance(entry, (tuple, list)) else entry
        manifest[name] = {
            "implementation": fn if callable(fn) else None,
            "tests": list(tests),
            "risk": risk,
            "permissions": list(permissions or ["read-only diagnostics"]),
        }
    return manifest


def plugin_health(manifest: dict, *, tool_results: dict[str, str] | None = None) -> dict:
    errors = validate_plugin_manifest(manifest)
    results = tool_results or {}
    return {
        "healthy": not errors and all(v == "ok" for v in results.values()),
        "contract_errors": errors,
        "tools": sorted(manifest.keys()) if isinstance(manifest, dict) else [],
        "tool_results": results,
        "note": "Checks the manifest contract for the Mordecai diagnostics plugin bundle.",
    }
