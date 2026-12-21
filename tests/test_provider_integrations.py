"""Offline verification tests for GitHub Models and Cloudflare Workers AI integration.

Uses deterministic mock HTTP transports; no network or external provider. These
tests verify that the OpenAI-compatible adapter works with the documented
GitHub Models and Cloudflare base URLs, that credentials are redacted, and that
error classification applies to both providers.
"""

from __future__ import annotations

import asyncio
import json as _json

import pytest

from mordecai_core.provider_adapters import (
    AdapterError,
    ChatMessage,
    ChatRequest,
    ChatResponse,
    OpenAICompatibleAdapter,
    StreamChunk,
    Usage,
    http_error_to_adapter_error,
)
from mordecai_core.provider_integrations import (
    cloudflare_workers_ai_base_url,
    validate_provider_base_url,
)


class FakeTransport:
    def __init__(self, responses: dict) -> None:
        self.responses = responses
        self.calls: list = []

    async def request(self, method, url, *, headers=None, content=None, timeout_seconds=30.0):
        self.calls.append({"method": method, "url": url, "headers": headers, "content": content})
        key = (method.upper(), url)
        if key not in self.responses:
            raise AdapterError("temporary-failure", f"no mock for {key}")
        return self.responses[key]

    async def stream(self, method, url, *, headers=None, content=None, timeout_seconds=30.0):
        self.calls.append({"method": method, "url": url, "headers": headers, "content": content, "stream": True})
        key = (method.upper(), url)
        if key not in self.responses:
            raise AdapterError("temporary-failure", f"no mock for {key}")
        status, headers, body = self.responses[key]
        for line in body.splitlines():
            yield status, headers, line


def github_chat_response(content: str = "hello", model: str = "gpt-4o") -> tuple:
    body = {
        "id": "chatcmpl-1",
        "object": "chat.completion",
        "model": model,
        "choices": [
            {"index": 0, "message": {"role": "assistant", "content": content}, "finish_reason": "stop"}
        ],
        "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
    }
    return 200, {"Content-Type": "application/json"}, _json.dumps(body)


def github_models_response() -> tuple:
    body = {
        "object": "list",
        "data": [
            {"id": "gpt-4o", "context_window": 128000},
            {"id": "gpt-4o-mini", "context_window": 128000},
        ],
    }
    return 200, {"Content-Type": "application/json"}, _json.dumps(body)


# ---------------------------------------------------------------------------
# GitHub Models
# ---------------------------------------------------------------------------


def test_github_models_chat_maps_headers_and_payload():
    base_url = "https://models.github.ai/inference"
    transport = FakeTransport({("POST", base_url + "/chat/completions"): github_chat_response()})
    adapter = OpenAICompatibleAdapter(base_url=base_url, api_key="ghp_test", model="gpt-4o", transport=transport)
    response = asyncio.run(
        adapter.chat(
            ChatRequest(
                model="gpt-4o",
                messages=[ChatMessage(role="user", content="hello")],
            )
        )
    )
    assert isinstance(response, ChatResponse)
    assert response.content == "hello"
    assert response.provider == "openai-compatible"
    assert response.usage is not None and response.usage.total_tokens == 15

    call = transport.calls[0]
    val = call["headers"].get("Authorization")
    assert call["method"] == "POST"
    assert call["url"] == base_url + "/chat/completions"
    # The real key is sent over the wire for authentication (correct behavior).
    # Credential redaction happens at the logging/diagnostic layer, not on the
    # request itself, and never appears in error details or diagnostics.
    assert val == "Bearer ghp_test"


def test_github_models_model_listing():
    base_url = "https://models.github.ai/inference"
    transport = FakeTransport({("GET", base_url + "/models"): github_models_response()})
    adapter = OpenAICompatibleAdapter(base_url=base_url, transport=transport)
    models = asyncio.run(adapter.list_models())
    assert len(models) == 2
    assert models[0].model_id == "gpt-4o"
    assert models[0].context_window == 128000


def test_github_models_health_healthy():
    base_url = "https://models.github.ai/inference"
    transport = FakeTransport({("GET", base_url + "/models"): (200, {}, '{"data":[{"id":"gpt-4o"}]}')})
    adapter = OpenAICompatibleAdapter(base_url=base_url, transport=transport)
    report = asyncio.run(adapter.health())
    assert report.status == "healthy"


def test_github_models_auth_failed_not_retryable():
    base_url = "https://models.github.ai/inference"
    transport = FakeTransport({
        ("POST", base_url + "/chat/completions"): (401, {}, '{"error":{"message":"invalid token"}}')
    })
    adapter = OpenAICompatibleAdapter(base_url=base_url, api_key="ghp_test", transport=transport)
    with pytest.raises(AdapterError) as exc:
        asyncio.run(
            adapter.chat(ChatRequest(model="gpt-4o", messages=[ChatMessage(role="user", content="hi")]))
        )
    assert exc.value.classification == "auth-failed"
    assert exc.value.retryable is False
    assert "ghp_test" not in exc.value.detail


def test_github_models_rate_limits_honor_retry_after():
    base_url = "https://models.github.ai/inference"
    transport = FakeTransport({
        ("POST", base_url + "/chat/completions"): (429, {"Retry-After": "10"}, '{"error":{"message":"rate limit"}}')
    })
    adapter = OpenAICompatibleAdapter(base_url=base_url, api_key="ghp_test", transport=transport)
    with pytest.raises(AdapterError) as exc:
        asyncio.run(
            adapter.chat(ChatRequest(model="gpt-4o", messages=[ChatMessage(role="user", content="hi")]))
        )
    assert exc.value.classification == "rate-limited"
    assert exc.value.retryable is True
    assert exc.value.retry_after == 10.0


def test_github_models_streaming_yields_chunks():
    base_url = "https://models.github.ai/inference"
    sse_body = "\n".join(
        [
            'data: {"choices":[{"delta":{"content":"Hel"}}]}',
            'data: {"choices":[{"delta":{"content":"lo"}}]}',
            'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}',
            "data: [DONE]",
        ]
    )
    transport = FakeTransport({("POST", base_url + "/chat/completions"): (200, {}, sse_body)})
    adapter = OpenAICompatibleAdapter(base_url=base_url, transport=transport)
    chunks = []

    async def run():
        async for chunk in adapter.stream_chat(
            ChatRequest(model="gpt-4o", messages=[ChatMessage(role="user", content="hi")], stream=True)
        ):
            chunks.append(chunk)

    asyncio.run(run())
    assert chunks[0].content == "Hel"
    assert chunks[1].content == "lo"
    assert chunks[2].done is True


# ---------------------------------------------------------------------------
# Cloudflare Workers AI
# ---------------------------------------------------------------------------


def test_cloudflare_base_url_builder():
    url = cloudflare_workers_ai_base_url("abc123")
    assert url == "https://api.cloudflare.com/client/v4/accounts/abc123/ai/v1"
    # No trailing slash.
    assert not url.endswith("/")


def test_cloudflare_base_url_requires_account_id():
    with pytest.raises(ValueError):
        cloudflare_workers_ai_base_url("")
    with pytest.raises(ValueError):
        cloudflare_workers_ai_base_url("   ")


def test_cloudflare_chat_maps_headers_and_payload():
    account_id = "abc123"
    base_url = cloudflare_workers_ai_base_url(account_id)
    transport = FakeTransport({("POST", base_url + "/chat/completions"): github_chat_response()})
    adapter = OpenAICompatibleAdapter(
        base_url=base_url, api_key="cf_token_test", model="@cf/meta/llama-3.1-8b-instruct", transport=transport
    )
    response = asyncio.run(
        adapter.chat(
            ChatRequest(
                model="@cf/meta/llama-3.1-8b-instruct",
                messages=[ChatMessage(role="user", content="hello")],
            )
        )
    )
    assert isinstance(response, ChatResponse)
    assert response.content == "hello"
    assert response.provider == "openai-compatible"

    call = transport.calls[0]
    val = call["headers"].get("Authorization")
    assert call["method"] == "POST"
    assert call["url"] == base_url + "/chat/completions"
    assert val == "Bearer cf_token_test"


def test_cloudflare_model_listing():
    account_id = "abc123"
    base_url = cloudflare_workers_ai_base_url(account_id)
    transport = FakeTransport({("GET", base_url + "/models"): github_models_response()})
    adapter = OpenAICompatibleAdapter(base_url=base_url, transport=transport)
    models = asyncio.run(adapter.list_models())
    assert len(models) == 2


def test_cloudflare_auth_failed_not_retryable():
    account_id = "abc123"
    base_url = cloudflare_workers_ai_base_url(account_id)
    transport = FakeTransport({
        ("POST", base_url + "/chat/completions"): (401, {}, '{"error":{"message":"invalid token"}}')
    })
    adapter = OpenAICompatibleAdapter(base_url=base_url, api_key="cf_token_test", transport=transport)
    with pytest.raises(AdapterError) as exc:
        asyncio.run(
            adapter.chat(
                ChatRequest(
                    model="@cf/meta/llama-3.1-8b-instruct",
                    messages=[ChatMessage(role="user", content="hi")],
                )
            )
        )
    assert exc.value.classification == "auth-failed"
    assert exc.value.retryable is False
    assert "cf_token_test" not in exc.value.detail


# ---------------------------------------------------------------------------
# URL safety validation
# ---------------------------------------------------------------------------


def test_validate_provider_base_url_rejects_unsafe_schemes():
    for bad in ["ftp://example.com/v1", "file:///etc/passwd", "javascript:alert(1)", "ws://example.com/v1"]:
        with pytest.raises(ValueError):
            validate_provider_base_url(bad)


def test_validate_provider_base_url_rejects_private_address_without_authorization():
    with pytest.raises(ValueError):
        validate_provider_base_url("http://127.0.0.1:11434")
    # Explicit authorization allows private literal addresses.
    assert validate_provider_base_url("http://127.0.0.1:11434", allow_private=True) == "http://127.0.0.1:11434"


def test_validate_provider_base_url_accepts_public_https():
    assert validate_provider_base_url("https://models.github.ai/inference") == "https://models.github.ai/inference"
    assert (
        validate_provider_base_url("https://api.cloudflare.com/client/v4/accounts/abc123/ai/v1")
        == "https://api.cloudflare.com/client/v4/accounts/abc123/ai/v1"
    )


def test_error_taxonomy_applies_to_both_providers():
    cases = [
        (401, "auth-failed", False),
        (403, "auth-failed", False),
        (429, "rate-limited", True),
        (404, "model-unavailable", False),
        (500, "temporary-failure", True),
        (503, "temporary-failure", True),
    ]
    for status, classification, retryable in cases:
        err = http_error_to_adapter_error(status, "body", provider="github-models")
        assert err.classification == classification, status
        assert err.retryable == retryable, status
        err = http_error_to_adapter_error(status, "body", provider="cloudflare-workers-ai")
        assert err.classification == classification, status
