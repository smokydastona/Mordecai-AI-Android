"""Tests for mordecai_core.security.

Deterministic tests; no network or external provider.
"""

import pytest

from mordecai_core.security import (
    redact_headers,
    redact_text,
    validate_provider_url,
    ProviderDataFlow,
    NetworkPolicy,
    sanitize_for_export,
)


# ---------------------------------------------------------------------------
# Credential redaction tests
# ---------------------------------------------------------------------------


def test_redact_headers_authorization():
    headers = {
        "Authorization": "Bearer sk-secret123",
        "X-Api-Key": "key-abc",
        "Content-Type": "application/json",
        "User-Agent": "Mordecai/0.1",
    }
    redacted = redact_headers(headers)
    assert redacted["Authorization"] == "[redacted]"
    assert redacted["X-Api-Key"] == "[redacted]"
    assert redacted["Content-Type"] == "application/json"
    assert redacted["User-Agent"] == "Mordecai/0.1"
    assert headers["Authorization"] == "Bearer sk-secret123"


def test_redact_text():
    assert redact_text("my key is sk-secret123 here", ["sk-secret123"]) == "my key is [REDACTED] here"
    assert redact_text("no secrets here", ["sk-secret123"]) == "no secrets here"
    assert redact_text("key: sk-secret123 and sk-secret123", ["sk-secret123"]) == "key: [REDACTED] and [REDACTED]"
    assert redact_text("", []) == ""


# ---------------------------------------------------------------------------
# URL validation tests
# ---------------------------------------------------------------------------


def test_validate_https_url():
    assert validate_provider_url("https://api.example.com/v1") == "https://api.example.com/v1"


def test_validate_http_external_rejected():
    with pytest.raises(ValueError, match="insecure HTTP"):
        validate_provider_url("http://api.example.com/v1")


def test_validate_http_local_allowed_with_private():
    assert validate_provider_url("http://127.0.0.1:11434", allow_private=True, require_https=False) == "http://127.0.0.1:11434"


def test_validate_private_without_allow_rejected():
    with pytest.raises(ValueError, match="private/loopback"):
        validate_provider_url("https://127.0.0.1:11434")


def test_validate_unsafe_scheme():
    with pytest.raises(ValueError, match="unsafe URL scheme"):
        validate_provider_url("file:///etc/passwd")
    with pytest.raises(ValueError, match="unsafe URL scheme"):
        validate_provider_url("javascript:alert(1)")
    with pytest.raises(ValueError, match="unsafe URL scheme"):
        validate_provider_url("ws://evil.com/socket")


def test_validate_missing_host():
    with pytest.raises(ValueError, match="no host"):
        validate_provider_url("https://")


def test_validate_empty_url():
    with pytest.raises(ValueError, match="required"):
        validate_provider_url("")


# ---------------------------------------------------------------------------
# ProviderDataFlow tests
# ---------------------------------------------------------------------------


def test_data_flow_warning_external():
    flow = ProviderDataFlow(
        provider_id="example-provider",
        sends_conversation_content=True,
        sends_code=True,
        sends_system_prompt=True,
        sends_user_message=True,
        sends_metadata=True,
        requires_auth=True,
        privacy_policy_url="https://example.com/privacy",
        terms_of_service_url="https://example.com/tos",
        data_retention_notes="Data retained for 30 days",
        local_only=False,
    )
    warning = flow.warning_message()
    assert warning is not None
    assert "example-provider" in warning
    assert "source code" in warning
    assert "conversation content" in warning


def test_data_flow_no_warning_local():
    flow = ProviderDataFlow(
        provider_id="ollama-local",
        sends_conversation_content=True,
        sends_code=True,
        sends_system_prompt=False,
        sends_user_message=True,
        sends_metadata=True,
        requires_auth=False,
        privacy_policy_url=None,
        terms_of_service_url=None,
        data_retention_notes="Data stays on device",
        local_only=True,
    )
    assert flow.warning_message() is None


# ---------------------------------------------------------------------------
# NetworkPolicy tests
# ---------------------------------------------------------------------------


def test_network_policy_local_only_blocks_external():
    policy = NetworkPolicy(local_only=True)
    assert policy.can_reach_external("https://api.example.com/v1") is False
    assert policy.can_reach_external("http://127.0.0.1:11434") is False


def test_network_policy_allows_external():
    policy = NetworkPolicy(local_only=False)
    assert policy.can_reach_external("https://api.example.com/v1") is True


def test_network_policy_blocks_private_without_insecure_local():
    policy = NetworkPolicy(local_only=False, allow_insecure_local=False)
    assert policy.can_reach_external("http://127.0.0.1:11434") is False


def test_network_policy_allows_private_with_insecure_local():
    policy = NetworkPolicy(local_only=False, allow_insecure_local=True)
    assert policy.can_reach_external("http://127.0.0.1:11434") is True


def test_network_policy_domain_allowlist():
    policy = NetworkPolicy(
        local_only=False,
        allowed_external_domains=frozenset({"api.example.com"}),
    )
    assert policy.can_reach_external("https://api.example.com/v1") is True
    assert policy.can_reach_external("https://evil.com/v1") is False


def test_network_policy_requires_https_external():
    policy = NetworkPolicy(local_only=False)
    assert policy.requires_https("https://api.example.com/v1") is True


def test_network_policy_https_not_required_local_insecure():
    policy = NetworkPolicy(local_only=False, allow_insecure_local=True)
    assert policy.requires_https("http://127.0.0.1:11434") is False


# ---------------------------------------------------------------------------
# Sanitize for export tests
# ---------------------------------------------------------------------------


def test_sanitize_for_export_redacts_secrets():
    data = {
        "provider": "example",
        "api_key": "sk-secret123",
        "Authorization": "Bearer token-abc",
        "config": {
            "x-api-key": "key-xyz",
            "safe_field": "visible",
        },
        "notes": "hello world",
    }
    sanitized = sanitize_for_export(data)
    assert sanitized["api_key"] == "[REDACTED]"
    assert sanitized["Authorization"] == "[REDACTED]"
    assert sanitized["config"]["x-api-key"] == "[REDACTED]"
    assert sanitized["config"]["safe_field"] == "visible"
    assert sanitized["notes"] == "hello world"
    assert sanitized["provider"] == "example"


def test_sanitize_for_export_nested_list():
    data = {"items": [{"api_key": "secret1"}, {"api_key": "secret2"}]}
    sanitized = sanitize_for_export(data)
    assert sanitized["items"][0]["api_key"] == "[REDACTED]"
    assert sanitized["items"][1]["api_key"] == "[REDACTED]"
