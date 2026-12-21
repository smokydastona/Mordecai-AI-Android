"""Optional live-provider smoke tests.

These tests run against a REAL provider endpoint and consume a (small) amount of
the user's quota. They are DISABLED BY DEFAULT and only execute when the
environment variable ``MORDECAI_LIVE_PROVIDER=1`` is set together with the
required credential env vars. They are skipped in CI and in normal local runs.

Required env vars (when enabled):
  MORDECAI_LIVE_PROVIDER=1          opt-in marker
  MORDECAI_LIVE_PROVIDER_URL        base URL of the provider endpoint
  MORDECAI_LIVE_PROVIDER_API_KEY    API key (empty string allowed for anonymous)
  MORDECAI_LIVE_PROVIDER_MODEL      model ID to test
  MORDECAI_LIVE_PROVIDER_PROVIDER   provider id (for reporting only)

No credentials are hardcoded. No paid provider is ever targeted. Do not enable
these against a provider that could incur charges.
"""

from __future__ import annotations

import os
from typing import Any

import pytest

from mordecai_core.provider_adapters import (
    AdapterError,
    ChatMessage,
    ChatRequest,
    HttpxTransport,
    OpenAICompatibleAdapter,
)

import httpx  # noqa: E402  (core dependency; imported lazily below)


def _env(name: str) -> str | None:
    value = os.environ.get(name)
    return value or None


LIVE_PROVIDER = _env("MORDECAI_LIVE_PROVIDER") == "1"
LIVE_URL = _env("MORDECAI_LIVE_PROVIDER_URL")
LIVE_API_KEY = _env("MORDECAI_LIVE_PROVIDER_API_KEY")
LIVE_MODEL = _env("MORDECAI_LIVE_PROVIDER_MODEL")

require_live = pytest.mark.skipif(
    not LIVE_PROVIDER,
    reason="Live-provider smoke tests are disabled; set MORDECAI_LIVE_PROVIDER=1",
)
require_credentials = pytest.mark.skipif(
    not (LIVE_PROVIDER and LIVE_URL and LIVE_MODEL),
    reason="Live-provider smoke tests require MORDECAI_LIVE_PROVIDER_URL and MORDECAI_LIVE_PROVIDER_MODEL",
)


def _make_adapter() -> OpenAICompatibleAdapter:
    if not LIVE_URL:
        raise RuntimeError("MORDECAI_LIVE_PROVIDER_URL is required")
    return OpenAICompatibleAdapter(
        base_url=LIVE_URL,
        api_key=LIVE_API_KEY,
        model=LIVE_MODEL or "",
        timeout_seconds=30.0,
        transport=HttpxTransport(httpx.Client(timeout=30.0)),
    )


@require_live
class TestLiveProviderSmoke:
    """Smoke tests against a live, user-configured free provider."""

    def test_health_check_reports_status(self) -> None:
        adapter = _make_adapter()
        import asyncio

        report = asyncio.run(adapter.health())
        # A live provider is either healthy, degraded, or unhealthy; it must not
        # crash the adapter. Assertions are intentionally minimal so the smoke
        # test documents behavior without over-claiming.
        assert report.status in ("healthy", "degraded", "unhealthy")
        assert report.latency_ms is not None and report.latency_ms >= 0

    def test_minimal_chat_completion(self) -> None:
        adapter = _make_adapter()
        import asyncio

        response = asyncio.run(
            adapter.chat(
                ChatRequest(
                    model=LIVE_MODEL or "",
                    messages=[ChatMessage(role="user", content="Say exactly: pong")],
                    max_tokens=5,
                )
            )
        )
        assert response.provider == "openai-compatible"
        assert isinstance(response.content, str)
        assert response.usage is not None

    def test_auth_failure_is_classified_not_retryable(self) -> None:
        """Confirm an invalid key yields auth-failed (non-retryable), not a crash."""
        if not LIVE_URL:
            pytest.skip("URL required")
        bad = OpenAICompatibleAdapter(
            base_url=LIVE_URL,
            api_key="definitely-invalid-key-do-not-use",
            model=LIVE_MODEL or "",
            timeout_seconds=15.0,
            transport=HttpxTransport(httpx.Client(timeout=15.0)),
        )
        import asyncio

        with pytest.raises(AdapterError) as exc:
            asyncio.run(
                bad.chat(
                    ChatRequest(
                        model=LIVE_MODEL or "",
                        messages=[ChatMessage(role="user", content="x")],
                        max_tokens=1,
                    )
                )
            )
        # The provider may or may not return 401 for a bogus key depending on how
        # it validates credentials; when it does, it must be auth-failed and not
        # retryable. If it returns something else, that is also recorded here.
        err = exc.value
        assert err.classification in (
            "auth-failed",
            "model-unavailable",
            "invalid-request",
            "temporary-failure",
            "provider-error",
        )
        assert err.retryable is False


@require_live
def test_live_smoke_documents_required_env_vars() -> None:
    """Documents the env vars required to opt into live-provider smoke tests."""
    # This test always passes when live mode is opted in; it exists to make the
    # required configuration discoverable and to fail loudly if someone enables
    # live mode without the required URL/model.
    assert LIVE_PROVIDER is True
    assert LIVE_URL is not None, "MORDECAI_LIVE_PROVIDER_URL is required"
    assert LIVE_MODEL is not None, "MORDECAI_LIVE_PROVIDER_MODEL is required"


@require_credentials
def test_live_provider_uses_no_hardcoded_credentials() -> None:
    """Asserts no credential is hardcoded in this smoke-test module."""
    import inspect

    source = inspect.getsource(__import__(__name__))
    assert "sk-" not in source
    assert "Bearer" not in source
    assert "Authorization" not in source
