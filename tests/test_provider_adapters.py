"""Tests for mordecai_core.provider_adapters.

Uses a deterministic mock HTTP transport; no network or external provider.
"""

from __future__ import annotations

import asyncio
from typing import Any

import pytest

from mordecai_core.provider_adapters import (
    AdapterCapabilities,
    AdapterError,
    AnthropicCompatibleAdapter,
    ChatMessage,
    ChatRequest,
    ChatResponse,
    EmbeddingRequest,
    HealthReport,
    HttpTransport,
    ModelReference,
    OpenAICompatibleAdapter,
    StreamChunk,
    Usage,
    http_error_to_adapter_error,
)


class FakeTransport:
    def __init__(self, responses: dict[tuple[str, str], tuple[int, dict[str, str], str]]) -> None:
        self.responses = responses
        self.calls: list[dict[str, Any]] = []

    async def request(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        content: bytes | str | None = None,
        timeout_seconds: float = 30.0,
    ) -> tuple[int, dict[str, str], str]:
        self.calls.append({"method": method, "url": url, "headers": headers, "content": content})
        key = (method.upper(), url)
        if key not in self.responses:
            raise AdapterError("temporary-failure", f"no mock for {key}")
        return self.responses[key]

    async def stream(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        content: bytes | str | None = None,
        timeout_seconds: float = 30.0,
    ):
        self.calls.append({"method": method, "url": url, "headers": headers, "content": content, "stream": True})
        key = (method.upper(), url)
        if key not in self.responses:
            raise AdapterError("temporary-failure", f"no mock for {key}")
        status, headers, body = self.responses[key]
        for line in body.splitlines():
            yield status, headers, line


def openai_chat_response(content: str = "hello", model: str = "gpt-test") -> tuple[int, dict[str, str], str]:
    body = {
        "id": "chatcmpl-1",
        "object": "chat.completion",
        "model": model,
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": content},
                "finish_reason": "stop",
            }
        ],
        "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
    }
    return 200, {"Content-Type": "application/json"}, __import__("json").dumps(body)


def test_openai_chat_maps_headers_and_payload():
    transport = FakeTransport({("POST", "https://example.com/v1/chat/completions"): openai_chat_response()})
    adapter = OpenAICompatibleAdapter(
        base_url="https://example.com/v1",
        api_key="sk-test",
        model="gpt-test",
        transport=transport,
    )
    response = asyncio.run(
        adapter.chat(
            ChatRequest(
                model="gpt-test",
                messages=[
                    ChatMessage(role="system", content="system prompt"),
                    ChatMessage(role="user", content="hello"),
                ],
            )
        )
    )
    assert isinstance(response, ChatResponse)
    assert response.content == "hello"
    assert response.provider == "openai-compatible"
    assert response.usage is not None and response.usage.total_tokens == 15

    call = transport.calls[0]
    assert call["method"] == "POST"
    assert call["url"] == "https://example.com/v1/chat/completions"
    # The real bearer token is sent to the provider over the wire (redaction
    # happens at the logging/diagnostic layer, not on the request itself).
    assert call["headers"].get("Authorization") == "Bearer sk-test"
    assert "sk-test" in call["headers"]["Authorization"]


def test_openai_auth_failed_is_not_retryable():
    transport = FakeTransport({
        ("POST", "https://example.com/v1/chat/completions"): (
            401, {"WWW-Authenticate": "Bearer"}, '{"error":{"message":"invalid key"}}'
        )
    })
    adapter = OpenAICompatibleAdapter(base_url="https://example.com/v1", api_key="sk-test", transport=transport)
    with pytest.raises(AdapterError) as exc:
        asyncio.run(adapter.chat(ChatRequest(model="m", messages=[ChatMessage(role="user", content="hi")])))
    assert exc.value.classification == "auth-failed"
    assert exc.value.retryable is False
    assert "sk-test" not in exc.value.detail
    assert exc.value.provider == "openai-compatible"


def test_openai_rate_limits_honor_retry_after():
    transport = FakeTransport({
        ("POST", "https://example.com/v1/chat/completions"): (
            429, {"Retry-After": "10"}, '{"error":{"message":"rate limit"}}'
        )
    })
    adapter = OpenAICompatibleAdapter(base_url="https://example.com/v1", api_key="sk-test", transport=transport)
    with pytest.raises(AdapterError) as exc:
        asyncio.run(adapter.chat(ChatRequest(model="m", messages=[ChatMessage(role="user", content="hi")])))
    assert exc.value.classification == "rate-limited"
    assert exc.value.retryable is True
    assert exc.value.retry_after == 10.0


def test_openai_model_unavailable_not_retryable():
    transport = FakeTransport({
        ("POST", "https://example.com/v1/chat/completions"): (
            404, {}, '{"error":{"message":"model not found"}}'
        )
    })
    adapter = OpenAICompatibleAdapter(base_url="https://example.com/v1", transport=transport)
    with pytest.raises(AdapterError) as exc:
        asyncio.run(adapter.chat(ChatRequest(model="unknown", messages=[ChatMessage(role="user", content="hi")])))
    assert exc.value.classification == "model-unavailable"
    assert exc.value.retryable is False


def test_openai_streaming_yields_chunks():
    sse_body = "\n".join([
        'data: {"choices":[{"delta":{"content":"Hel"}}]}',
        'data: {"choices":[{"delta":{"content":"lo"}}]}',
        'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}',
        "data: [DONE]",
    ])
    transport = FakeTransport({("POST", "https://example.com/v1/chat/completions"): (200, {}, sse_body)})
    adapter = OpenAICompatibleAdapter(base_url="https://example.com/v1", transport=transport)

    chunks = []
    async def run():
        async for chunk in adapter.stream_chat(ChatRequest(model="m", messages=[ChatMessage(role="user", content="hi")], stream=True)):
            chunks.append(chunk)
    asyncio.run(run())
    assert chunks[0].content == "Hel"
    assert chunks[1].content == "lo"
    assert chunks[2].done is True
    assert chunks[3].done is True


def test_openai_unsafe_scheme_rejected():
    with pytest.raises(ValueError):
        OpenAICompatibleAdapter(base_url="ftp://example.com/v1")


def test_openai_health_healthy():
    transport = FakeTransport({("GET", "https://example.com/v1/models"): (200, {}, '{"data":[{"id":"m"}]}')})
    adapter = OpenAICompatibleAdapter(base_url="https://example.com/v1", transport=transport)
    report = asyncio.run(adapter.health())
    assert report.status == "healthy"
    assert report.latency_ms is not None


def test_openai_embeddings_unsupported_by_default():
    adapter = OpenAICompatibleAdapter(base_url="https://example.com/v1", transport=FakeTransport({}))
    assert adapter.capabilities.embeddings is False
    with pytest.raises(AdapterError) as exc:
        asyncio.run(adapter.embed(EmbeddingRequest(model="m", inputs=["hi"])))
    assert exc.value.classification == "unsupported"


def test_openai_list_models():
    transport = FakeTransport({
        ("GET", "https://example.com/v1/models"): (
            200, {}, '{"data":[{"id":"gpt-test","context_window":128000}]}'
        )
    })
    adapter = OpenAICompatibleAdapter(base_url="https://example.com/v1", transport=transport)
    models = asyncio.run(adapter.list_models())
    assert len(models) == 1
    assert models[0].model_id == "gpt-test"
    assert models[0].context_window == 128000


def test_anthropic_chat_converts_system_message():
    body = {
        "id": "msg_1",
        "model": "claude-test",
        "content": [{"type": "text", "text": "claude reply"}],
        "stop_reason": "end_turn",
        "usage": {"input_tokens": 8, "output_tokens": 4},
    }
    transport = FakeTransport({("POST", "https://api.anthropic.com/v1/messages"): (200, {}, __import__("json").dumps(body))})
    adapter = AnthropicCompatibleAdapter(
        base_url="https://api.anthropic.com/v1", api_key="ant-test", model="claude-test", transport=transport
    )
    response = asyncio.run(
        adapter.chat(
            ChatRequest(
                model="claude-test",
                messages=[
                    ChatMessage(role="system", content="system prompt"),
                    ChatMessage(role="user", content="hello"),
                ],
            )
        )
    )
    assert response.content == "claude reply"
    assert response.provider == "anthropic-compatible"

    call = transport.calls[0]
    # Anthropic uses x-api-key, never Authorization Bearer.
    assert call["headers"].get("x-api-key") == "ant-test"
    assert call["headers"].get("Authorization") is None
    # The body should not contain a system-role message; system is top-level.
    import json as _json
    payload = _json.loads(call["content"])
    roles = [m["role"] for m in payload["messages"]]
    assert "system" not in roles
    assert payload["system"] == "system prompt"


def test_anthropic_streaming_is_unsupported():
    adapter = AnthropicCompatibleAdapter(base_url="https://api.anthropic.com/v1", transport=FakeTransport({}))
    assert adapter.capabilities.streaming is False

    async def run():
        async for _ in adapter.stream_chat(ChatRequest(model="m", messages=[ChatMessage(role="user", content="hi")])):
            pass

    with pytest.raises(AdapterError) as exc:
        asyncio.run(run())
    assert exc.value.classification == "unsupported"


def test_error_taxonomy():
    cases = [
        (401, "auth-failed", False),
        (403, "auth-failed", False),
        (429, "rate-limited", True),
        (404, "model-unavailable", False),
        (400, "invalid-request", False),
        (422, "invalid-request", False),
        (500, "temporary-failure", True),
        (503, "temporary-failure", True),
        (999, "provider-error", False),
    ]
    for status, classification, retryable in cases:
        err = http_error_to_adapter_error(status, "body", provider="p")
        assert err.classification == classification, status
        assert err.retryable == retryable, status
        assert err.provider == "p"
        assert err.to_dict()["classification"] == classification


def test_capabilities_represent_unsupported_explicitly():
    assert OpenAICompatibleAdapter(base_url="https://example.com/v1", transport=FakeTransport({})).capabilities.chat is True
    c = AnthropicCompatibleAdapter(base_url="https://api.anthropic.com", transport=FakeTransport({})).capabilities
    assert c.chat is True
    assert c.streaming is False
    assert c.embeddings is False
    assert c.model_listing is False


def test_health_unhealthy_on_network_error():
    class BrokenTransport:
        async def request(self, method, url, *, headers=None, content=None, timeout_seconds=30.0):
            raise RuntimeError("dns failure")
        async def stream(self, method, url, *, headers=None, content=None, timeout_seconds=30.0):
            raise RuntimeError("dns failure")

    adapter = OpenAICompatibleAdapter(base_url="https://example.com/v1", transport=BrokenTransport())
    report = asyncio.run(adapter.health())
    assert report.status == "unhealthy"
    assert report.error is not None
