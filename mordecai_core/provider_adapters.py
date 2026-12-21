"""Unified provider adapters for Mordecai Provider Intelligence.

This module defines a rich, capability-explicit provider interface and concrete
adapters for OpenAI-compatible and Anthropic-compatible endpoints.

Design principles:
* Every adapter declares exactly the capabilities it actually supports.
  Unsupported capabilities raise ``AdapterError(classification="unsupported")``
  rather than silently fabricating behaviour.
* OpenAI requests are never sent to Anthropic endpoints and vice versa -- each
  adapter performs explicit protocol conversion.
* Errors are normalised into a small taxonomy (auth-failed, rate-limited,
  model-unavailable, invalid-request, temporary-failure, unsupported,
  provider-error) so the router and failover logic can decide what to do.
* Rate-limit responses honour ``Retry-After`` and are marked retryable.
* Authentication credentials are never logged or included in error details.
* The HTTP transport is injected so adapters are testable with deterministic
  mocks and reusable across hosts without httpx being mandatory.
"""

from __future__ import annotations

import asyncio
import json
import re
import time
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any, AsyncIterator, Callable, Protocol
from urllib.parse import urljoin, urlparse


def _now() -> str:
    return datetime.now(UTC).isoformat()


# ---------------------------------------------------------------------------
# Error taxonomy
# ---------------------------------------------------------------------------


class AdapterError(Exception):
    """Classified provider failure for routing, failover and user reporting."""

    def __init__(
        self,
        classification: str,
        detail: str = "",
        *,
        retryable: bool = False,
        retry_after: float | None = None,
        status_code: int | None = None,
        provider: str | None = None,
    ) -> None:
        super().__init__(f"{classification}: {detail}")
        self.classification = classification
        self.detail = detail
        self.retryable = retryable
        self.retry_after = retry_after
        self.status_code = status_code
        self.provider = provider

    def to_dict(self) -> dict[str, Any]:
        return {
            "classification": self.classification,
            "detail": self.detail,
            "retryable": self.retryable,
            "retry_after": self.retry_after,
            "status_code": self.status_code,
            "provider": self.provider,
        }


def http_error_to_adapter_error(
    status_code: int,
    body: str,
    *,
    provider: str | None = None,
    headers: dict[str, str] | None = None,
) -> AdapterError:
    """Normalise an HTTP error response into a classified AdapterError.

    Credentials and tokens are deliberately excluded from ``detail``.
    """
    headers = headers or {}
    retry_after: float | None = None
    ra = headers.get("Retry-After") or headers.get("retry-after")
    if ra:
        try:
            retry_after = float(ra)
        except ValueError:
            retry_after = None

    # Truncate bodies so large error payloads don't bloat logs/diagnostics.
    detail = body[:500]

    if status_code in (401, 403):
        return AdapterError(
            "auth-failed",
            "authentication or authorization failed",
            retryable=False,
            status_code=status_code,
            provider=provider,
        )
    if status_code == 429:
        return AdapterError(
            "rate-limited",
            detail or "rate limit exceeded",
            retryable=True,
            retry_after=retry_after,
            status_code=status_code,
            provider=provider,
        )
    if status_code == 404:
        return AdapterError(
            "model-unavailable",
            detail or "the requested model or endpoint was not found",
            retryable=False,
            status_code=status_code,
            provider=provider,
        )
    if status_code in (400, 422):
        return AdapterError(
            "invalid-request",
            detail or "the request was rejected by the provider",
            retryable=False,
            status_code=status_code,
            provider=provider,
        )
    if status_code in (500, 502, 503, 504):
        return AdapterError(
            "temporary-failure",
            detail or "the provider returned a transient error",
            retryable=True,
            retry_after=retry_after,
            status_code=status_code,
            provider=provider,
        )
    return AdapterError(
        "provider-error",
        detail or f"unexpected HTTP {status_code}",
        retryable=False,
        status_code=status_code,
        provider=provider,
    )


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Usage:
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ModelReference:
    model_id: str
    name: str
    context_window: int | None = None
    capabilities: list[str] = field(default_factory=list)
    free_tier_eligible: bool | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ChatMessage:
    role: str  # system | user | assistant | tool
    content: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ChatRequest:
    model: str
    messages: list[ChatMessage]
    temperature: float | None = None
    max_tokens: int | None = None
    stream: bool = False
    tools: list[dict[str, Any]] | None = None
    tool_choice: str | None = None
    response_format: dict[str, Any] | None = None  # structured output hint
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "model": self.model,
            "messages": [m.to_dict() for m in self.messages],
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "stream": self.stream,
            "tools": self.tools,
            "tool_choice": self.tool_choice,
            "response_format": self.response_format,
            "extra": self.extra,
        }


@dataclass(frozen=True)
class ChatResponse:
    model: str
    provider: str
    content: str
    finish_reason: str | None = None
    usage: Usage | None = None
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "model": self.model,
            "provider": self.provider,
            "content": self.content,
            "finish_reason": self.finish_reason,
            "usage": self.usage.to_dict() if self.usage else None,
            "tool_calls": self.tool_calls,
            "raw": self.raw,
        }


@dataclass(frozen=True)
class StreamChunk:
    content: str = ""
    finish_reason: str | None = None
    done: bool = False
    tool_calls: list[dict[str, Any]] = field(default_factory=list)


@dataclass(frozen=True)
class EmbeddingRequest:
    model: str
    inputs: list[str]
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class EmbeddingResponse:
    model: str
    provider: str
    embeddings: list[list[float]]
    usage: Usage | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "model": self.model,
            "provider": self.provider,
            "embeddings": self.embeddings,
            "usage": self.usage.to_dict() if self.usage else None,
        }


@dataclass(frozen=True)
class HealthReport:
    status: str  # healthy | degraded | unhealthy | unknown
    latency_ms: float | None = None
    error: str | None = None
    checked_at: str = field(default_factory=_now)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


# ---------------------------------------------------------------------------
# Provider capability flags
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class AdapterCapabilities:
    streaming: bool = False
    chat: bool = True
    tools: bool = False
    structured_output: bool = False
    vision: bool = False
    embeddings: bool = False
    model_listing: bool = False
    auth: bool = False


# ---------------------------------------------------------------------------
# HTTP transport (injectable)
# ---------------------------------------------------------------------------


class HttpTransport(Protocol):
    async def request(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        content: bytes | str | None = None,
        timeout_seconds: float = 30.0,
    ) -> tuple[int, dict[str, str], str]:
        ...

    async def stream(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        content: bytes | str | None = None,
        timeout_seconds: float = 30.0,
    ) -> AsyncIterator[tuple[int, dict[str, str], str]]:
        """Yield (status, headers, line) for SSE-style streaming responses."""


class HttpxTransport:
    """Real httpx-backed transport."""

    def __init__(self, client) -> None:
        self._client = client

    async def request(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        content: bytes | str | None = None,
        timeout_seconds: float = 30.0,
    ) -> tuple[int, dict[str, str], str]:
        import httpx

        try:
            response = await self._client.request(
                method,
                url,
                headers=headers,
                content=content,
                timeout=timeout_seconds,
            )
            body = response.text
            return response.status_code, dict(response.headers), body
        except httpx.HTTPStatusError as exc:  # pragma: no cover - pass-through
            body = exc.response.text
            return exc.response.status_code, dict(exc.response.headers), body
        except httpx.RequestError as exc:
            raise AdapterError(
                "temporary-failure",
                f"network request failed: {type(exc).__name__}",
                retryable=True,
            ) from exc

    async def stream(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        content: bytes | str | None = None,
        timeout_seconds: float = 30.0,
    ) -> AsyncIterator[tuple[int, dict[str, str], str]]:
        import httpx

        try:
            async with self._client.stream(
                method, url, headers=headers, content=content, timeout=timeout_seconds
            ) as response:
                headers_dict = dict(response.headers)
                async for raw_line in response.aiter_lines():
                    yield response.status_code, headers_dict, raw_line
        except httpx.RequestError as exc:
            raise AdapterError(
                "temporary-failure",
                f"streaming request failed: {type(exc).__name__}",
                retryable=True,
            ) from exc


# ---------------------------------------------------------------------------
# Base adapter
# ---------------------------------------------------------------------------


class AIProviderAdapter(ABC):
    """Base provider adapter.

    Subclasses override the methods for the capabilities they support.
    Unsupported capabilities raise ``AdapterError("unsupported")``.
    """

    name: str = "base"
    capabilities: AdapterCapabilities = AdapterCapabilities()

    def __init__(self, *, transport: HttpTransport | None = None) -> None:
        self.transport = transport or HttpxTransport(None)  # type: ignore[arg-type]

    # -- authentication -----------------------------------------------------

    async def authenticate(self) -> None:
        """Validate credentials without performing a real completion."""
        raise AdapterError(
            "unsupported", "authentication is not implemented by this adapter"
        )

    # -- model listing ------------------------------------------------------

    async def list_models(self) -> list[ModelReference]:
        raise AdapterError(
            "unsupported", "model listing is not implemented by this adapter"
        )

    # -- chat ---------------------------------------------------------------

    async def chat(self, request: ChatRequest) -> ChatResponse:
        raise AdapterError("unsupported", "chat is not implemented by this adapter")

    async def stream_chat(self, request: ChatRequest) -> AsyncIterator[StreamChunk]:
        """Default streaming: buffer a single non-streaming chat into chunks."""
        if not self.capabilities.streaming:
            raise AdapterError(
                "unsupported", "streaming is not supported by this adapter"
            )
        response = await self.chat(request)
        # Yield the content in one chunk so callers get a uniform stream API.
        yield StreamChunk(content=response.content, finish_reason=response.finish_reason, done=True)

    # -- embeddings ---------------------------------------------------------

    async def embed(self, request: EmbeddingRequest) -> EmbeddingResponse:
        raise AdapterError(
            "unsupported", "embeddings are not implemented by this adapter"
        )

    # -- health -------------------------------------------------------------

    async def health(self) -> HealthReport:
        raise AdapterError("unsupported", "health checks are not implemented by this adapter")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _redacted_headers(api_key: str | None, extra: dict[str, str] | None) -> dict[str, str]:
    headers: dict[str, str] = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = "[redacted]"
    if extra:
        headers.update(extra)
    return headers


_SSE_DATA_RE = re.compile(r"^data:\s*(.*)$", re.MULTILINE)


def _parse_sse_lines(lines: AsyncIterator[tuple[int, dict[str, str], str]]):
    """Yield parsed SSE data payloads from a streaming transport."""
    # This is implemented inside adapters that stream; kept as a shared helper.
    raise NotImplementedError


# ---------------------------------------------------------------------------
# OpenAI-compatible adapter
# ---------------------------------------------------------------------------


class OpenAICompatibleAdapter(AIProviderAdapter):
    """Adapter for OpenAI-compatible chat-completions endpoints.

    Supports configurable base URL, API key, model, headers, timeouts and
    custom request parameters. Used for Groq, OpenRouter, Cloudflare Workers AI
    (OpenAI-compatible mode), Cerebras, NVIDIA NIM, Google AI Studio where the
    contract matches, and any user-configured compatible endpoint.
    """

    name = "openai-compatible"
    capabilities = AdapterCapabilities(
        streaming=True,
        chat=True,
        tools=True,
        structured_output=True,
        model_listing=True,
        auth=True,
    )

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str | None = None,
        model: str | None = None,
        headers: dict[str, str] | None = None,
        timeout_seconds: float = 30.0,
        transport: HttpTransport | None = None,
        extra_params: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(transport=transport)
        if not base_url:
            raise ValueError("base_url is required")
        parsed = urlparse(base_url)
        if parsed.scheme not in ("http", "https"):
            raise ValueError(f"unsafe scheme in base URL: {base_url!r}")
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model or ""
        self.headers = dict(headers or {})
        self.timeout_seconds = timeout_seconds
        self.extra_params = dict(extra_params or {})

    def _chat_url(self) -> str:
        return urljoin(self.base_url + "/", "chat/completions")

    def _models_url(self) -> str:
        return urljoin(self.base_url + "/", "models")

    def _embeddings_url(self) -> str:
        return urljoin(self.base_url + "/", "embeddings")

    def _request_headers(self) -> dict[str, str]:
        headers = dict(self.headers)
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def _convert_messages(self, request: ChatRequest) -> list[dict[str, Any]]:
        messages = []
        for message in request.messages:
            entry: dict[str, Any] = {"role": message.role, "content": message.content}
            messages.append(entry)
        return messages

    async def authenticate(self) -> None:
        """Lightweight credential validation: list models or an empty chat."""
        try:
            await self.list_models()
        except AdapterError as exc:
            if exc.classification == "auth-failed":
                raise
            # Some endpoints don't expose /models; that alone isn't auth failure.
            return

    async def list_models(self) -> list[ModelReference]:
        status, headers, body = await self.transport.request(
            "GET",
            self._models_url(),
            headers=self._request_headers(),
            timeout_seconds=self.timeout_seconds,
        )
        if status >= 400:
            raise http_error_to_adapter_error(status, body, provider=self.name, headers=headers)
        try:
            data = json.loads(body)
        except ValueError:
            raise AdapterError("invalid-request", "non-JSON response from /models", provider=self.name)
        models = []
        for item in (data.get("data") or []) if isinstance(data, dict) else []:
            if not isinstance(item, dict):
                continue
            models.append(
                ModelReference(
                    model_id=str(item.get("id", "")),
                    name=str(item.get("id", "")),
                    context_window=item.get("context_window") or item.get("max_context"),
                    capabilities=list(item.get("capabilities") or []),
                )
            )
        return models

    async def chat(self, request: ChatRequest) -> ChatResponse:
        payload: dict[str, Any] = {
            "model": request.model or self.model,
            "messages": self._convert_messages(request),
        }
        if request.temperature is not None:
            payload["temperature"] = request.temperature
        if request.max_tokens is not None:
            payload["max_tokens"] = request.max_tokens
        if request.stream:
            payload["stream"] = True
        if request.tools:
            payload["tools"] = request.tools
        if request.tool_choice:
            payload["tool_choice"] = request.tool_choice
        if request.response_format is not None:
            payload["response_format"] = request.response_format
        payload.update(self.extra_params)

        status, headers, body = await self.transport.request(
            "POST",
            self._chat_url(),
            headers=self._request_headers(),
            content=json.dumps(payload),
            timeout_seconds=self.timeout_seconds,
        )
        if status >= 400:
            raise http_error_to_adapter_error(status, body, provider=self.name, headers=headers)
        try:
            data = json.loads(body)
        except ValueError as exc:
            raise AdapterError(
                "invalid-request", "non-JSON response from chat endpoint",
                provider=self.name,
            ) from exc

        try:
            choice = data["choices"][0]
            message = choice.get("message") or {}
            content = message.get("content") or ""
            finish_reason = choice.get("finish_reason")
            tool_calls = message.get("tool_calls") or []
        except (KeyError, IndexError, TypeError) as exc:
            raise AdapterError(
                "malformed-response", f"unexpected payload shape: {type(exc).__name__}",
                provider=self.name,
            ) from exc

        usage = None
        if isinstance(data.get("usage"), dict):
            u = data["usage"]
            usage = Usage(
                prompt_tokens=u.get("prompt_tokens"),
                completion_tokens=u.get("completion_tokens"),
                total_tokens=u.get("total_tokens"),
            )

        return ChatResponse(
            model=str(data.get("model", request.model or self.model)),
            provider=self.name,
            content=str(content),
            finish_reason=finish_reason,
            usage=usage,
            tool_calls=tool_calls,
            raw=data,
        )

    async def stream_chat(self, request: ChatRequest) -> AsyncIterator[StreamChunk]:
        if not self.capabilities.streaming:
            raise AdapterError(
                "unsupported", "streaming is not supported by this adapter"
            )
        payload: dict[str, Any] = {
            "model": request.model or self.model,
            "messages": self._convert_messages(request),
            "stream": True,
        }
        if request.temperature is not None:
            payload["temperature"] = request.temperature
        if request.max_tokens is not None:
            payload["max_tokens"] = request.max_tokens
        if request.tools:
            payload["tools"] = request.tools
        if request.tool_choice:
            payload["tool_choice"] = request.tool_choice
        payload.update(self.extra_params)

        try:
            async for status, resp_headers, line in self.transport.stream(
                "POST",
                self._chat_url(),
                headers=self._request_headers(),
                content=json.dumps(payload),
                timeout_seconds=self.timeout_seconds,
            ):
                if status >= 400:
                    raise http_error_to_adapter_error(
                        status, line, provider=self.name, headers=resp_headers
                    )
                if not line.startswith("data:"):
                    continue
                data_str = line[len("data:"):].strip()
                if data_str == "[DONE]":
                    yield StreamChunk(done=True)
                    return
                try:
                    data = json.loads(data_str)
                except ValueError:
                    continue
                try:
                    choice = data["choices"][0]
                    delta = choice.get("delta") or {}
                    content = delta.get("content") or ""
                    finish_reason = choice.get("finish_reason")
                    tool_calls = delta.get("tool_calls") or []
                except (KeyError, IndexError, TypeError):
                    continue
                yield StreamChunk(
                    content=content,
                    finish_reason=finish_reason,
                    done=finish_reason is not None,
                    tool_calls=tool_calls,
                )
        except AdapterError:
            raise

    async def embed(self, request: EmbeddingRequest) -> EmbeddingResponse:
        if not self.capabilities.embeddings:
            raise AdapterError(
                "unsupported", "embeddings are not supported by this adapter"
            )
        payload: dict[str, Any] = {
            "model": request.model or self.model,
            "input": request.inputs,
        }
        payload.update(request.extra)
        status, headers, body = await self.transport.request(
            "POST",
            self._embeddings_url(),
            headers=self._request_headers(),
            content=json.dumps(payload),
            timeout_seconds=self.timeout_seconds,
        )
        if status >= 400:
            raise http_error_to_adapter_error(
                status, body, provider=self.name, headers=headers
            )
        try:
            data = json.loads(body)
        except ValueError as exc:
            raise AdapterError(
                "invalid-request", "non-JSON response from embeddings endpoint",
                provider=self.name,
            ) from exc
        embeddings = []
        for item in (data.get("data") or []):
            if isinstance(item, dict) and "embedding" in item:
                embeddings.append(list(item["embedding"]))
        usage = None
        if isinstance(data.get("usage"), dict):
            u = data["usage"]
            usage = Usage(
                prompt_tokens=u.get("prompt_tokens"),
                total_tokens=u.get("total_tokens"),
            )
        return EmbeddingResponse(
            model=str(data.get("model", request.model)),
            provider=self.name,
            embeddings=embeddings,
            usage=usage,
        )

    async def health(self) -> HealthReport:
        start = time.monotonic()
        try:
            # A minimal model listing is the cheapest health probe.
            await self.list_models()
            latency_ms = (time.monotonic() - start) * 1000.0
            return HealthReport(status="healthy", latency_ms=latency_ms)
        except AdapterError as exc:
            latency_ms = (time.monotonic() - start) * 1000.0
            if exc.classification == "auth-failed":
                return HealthReport(status="unhealthy", latency_ms=latency_ms, error="auth-failed")
            if exc.classification == "rate-limited":
                return HealthReport(status="degraded", latency_ms=latency_ms, error="rate-limited")
            return HealthReport(status="unhealthy", latency_ms=latency_ms, error=exc.classification)
        except Exception as exc:  # noqa: BLE001
            latency_ms = (time.monotonic() - start) * 1000.0
            return HealthReport(
                status="unhealthy", latency_ms=latency_ms, error=f"{type(exc).__name__}"
            )


# ---------------------------------------------------------------------------
# Anthropic-compatible adapter
# ---------------------------------------------------------------------------


class AnthropicCompatibleAdapter(AIProviderAdapter):
    """Adapter for Anthropic-compatible message APIs (e.g. /v1/messages).

    Performs explicit OpenAI-style -> Anthropic message conversion. Never sends
    an OpenAI request to an Anthropic endpoint or vice versa.
    """

    name = "anthropic-compatible"
    capabilities = AdapterCapabilities(
        streaming=False,
        chat=True,
        tools=True,
        model_listing=False,
        auth=True,
    )

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str | None = None,
        model: str | None = None,
        headers: dict[str, str] | None = None,
        timeout_seconds: float = 30.0,
        transport: HttpTransport | None = None,
        extra_params: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(transport=transport)
        if not base_url:
            raise ValueError("base_url is required")
        parsed = urlparse(base_url)
        if parsed.scheme not in ("http", "https"):
            raise ValueError(f"unsafe scheme in base URL: {base_url!r}")
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model or ""
        self.headers = dict(headers or {})
        self.timeout_seconds = timeout_seconds
        self.extra_params = dict(extra_params or {})

    def _messages_url(self) -> str:
        return urljoin(self.base_url + "/", "messages")

    def _request_headers(self) -> dict[str, str]:
        headers = dict(self.headers)
        if self.api_key:
            headers["x-api-key"] = self.api_key
        headers["Content-Type"] = "application/json"
        headers["anthropic-version"] = "2023-06-01"
        return headers

    @staticmethod
    def _convert_messages(request: ChatRequest) -> tuple[str | None, list[dict[str, Any]]]:
        """Convert OpenAI-style messages to Anthropic system + messages.

        Anthropic does not use a "system" role in the messages array; system
        instructions are a top-level parameter. Assistant/tool messages are
        preserved.
        """
        system_parts: list[str] = []
        messages: list[dict[str, Any]] = []
        for message in request.messages:
            if message.role == "system":
                system_parts.append(message.content)
                continue
            entry: dict[str, Any] = {"role": message.role, "content": message.content}
            messages.append(entry)
        system = "\n".join(system_parts) if system_parts else None
        return system, messages

    async def authenticate(self) -> None:
        try:
            await self.chat(
                ChatRequest(
                    model=self.model,
                    messages=[ChatMessage(role="user", content="ping")],
                    max_tokens=1,
                )
            )
        except AdapterError as exc:
            if exc.classification == "auth-failed":
                raise
            return

    async def chat(self, request: ChatRequest) -> ChatResponse:
        system, messages = self._convert_messages(request)
        payload: dict[str, Any] = {
            "model": request.model or self.model,
            "messages": messages,
            "max_tokens": request.max_tokens or 512,
        }
        if system:
            payload["system"] = system
        if request.temperature is not None:
            payload["temperature"] = request.temperature
        if request.tools:
            payload["tools"] = request.tools
        if request.tool_choice:
            payload["tool_choice"] = request.tool_choice
        payload.update(self.extra_params)

        status, headers, body = await self.transport.request(
            "POST",
            self._messages_url(),
            headers=self._request_headers(),
            content=json.dumps(payload),
            timeout_seconds=self.timeout_seconds,
        )
        if status >= 400:
            raise http_error_to_adapter_error(status, body, provider=self.name, headers=headers)
        try:
            data = json.loads(body)
        except ValueError as exc:
            raise AdapterError(
                "invalid-request", "non-JSON response from messages endpoint",
                provider=self.name,
            ) from exc

        try:
            content_blocks = data.get("content") or []
            content = "".join(
                block.get("text", "") for block in content_blocks if isinstance(block, dict)
            )
            finish_reason = data.get("stop_reason")
        except (AttributeError, TypeError) as exc:
            raise AdapterError(
                "malformed-response", f"unexpected payload shape: {type(exc).__name__}",
                provider=self.name,
            ) from exc

        usage = None
        if isinstance(data.get("usage"), dict):
            u = data["usage"]
            usage = Usage(
                prompt_tokens=u.get("input_tokens"),
                completion_tokens=u.get("output_tokens"),
                total_tokens=(u.get("input_tokens") or 0) + (u.get("output_tokens") or 0)
                if u.get("input_tokens") is not None and u.get("output_tokens") is not None
                else None,
            )

        return ChatResponse(
            model=str(data.get("model", request.model or self.model)),
            provider=self.name,
            content=content,
            finish_reason=finish_reason,
            usage=usage,
            raw=data,
        )

    async def stream_chat(self, request: ChatRequest) -> AsyncIterator[StreamChunk]:
        if not self.capabilities.streaming:
            raise AdapterError(
                "unsupported", "streaming is not supported by this adapter"
            )
        # Fall back to a single-shot chat (streaming not advertised).
        response = await self.chat(request)
        yield StreamChunk(content=response.content, finish_reason=response.finish_reason, done=True)

    async def embed(self, request: EmbeddingRequest) -> EmbeddingResponse:
        raise AdapterError(
            "unsupported", "embeddings are not supported by this adapter"
        )

    async def health(self) -> HealthReport:
        start = time.monotonic()
        try:
            await self.chat(
                ChatRequest(
                    model=self.model,
                    messages=[ChatMessage(role="user", content="ping")],
                    max_tokens=1,
                )
            )
            latency_ms = (time.monotonic() - start) * 1000.0
            return HealthReport(status="healthy", latency_ms=latency_ms)
        except AdapterError as exc:
            latency_ms = (time.monotonic() - start) * 1000.0
            if exc.classification == "auth-failed":
                return HealthReport(status="unhealthy", latency_ms=latency_ms, error="auth-failed")
            if exc.classification == "rate-limited":
                return HealthReport(status="degraded", latency_ms=latency_ms, error="rate-limited")
            return HealthReport(status="unhealthy", latency_ms=latency_ms, error=exc.classification)
        except Exception as exc:  # noqa: BLE001
            latency_ms = (time.monotonic() - start) * 1000.0
            return HealthReport(
                status="unhealthy", latency_ms=latency_ms, error=f"{type(exc).__name__}"
            )


# ---------------------------------------------------------------------------
# Google AI Studio / Gemini native adapter
# ---------------------------------------------------------------------------


def _classify_gemini_error(
    status_code: int, body: str, headers: dict[str, str] | None = None
) -> AdapterError:
    """Classify a Google AI Studio / Gemini error response into the shared taxonomy.

    The error message is retained for user reporting but never includes the API key.
    """
    headers = headers or {}
    detail = body[:500]
    classification = "provider-error"
    retryable = False
    retry_after: float | None = None

    try:
        data = json.loads(body)
        error = data.get("error") if isinstance(data, dict) else None
        if isinstance(error, dict):
            code = error.get("code")
            status = error.get("status")
            message = str(error.get("message") or "")[:500]
            detail = f"{status}: {message}" if status else message
            if code in (401, 403) or status in ("UNAUTHENTICATED", "PERMISSION_DENIED"):
                classification = "auth-failed"
            elif code == 429 or status == "RESOURCE_EXHAUSTED":
                classification = "rate-limited"
                retryable = True
            elif code == 404 or status == "NOT_FOUND":
                classification = "model-unavailable"
            elif code == 400 or status in ("INVALID_ARGUMENT", "FAILED_PRECONDITION", "OUT_OF_RANGE"):
                classification = "invalid-request"
            elif isinstance(code, int) and 500 <= code < 600:
                classification = "temporary-failure"
                retryable = True
    except (ValueError, AttributeError, TypeError):
        pass

    retry_after_raw = headers.get("Retry-After") or headers.get("retry-after")
    if retry_after_raw:
        try:
            retry_after = float(retry_after_raw)
        except ValueError:
            retry_after = None

    return AdapterError(
        classification,
        detail,
        retryable=retryable,
        retry_after=retry_after,
        status_code=status_code,
        provider="gemini",
    )


class GeminiAdapter(AIProviderAdapter):
    """Native adapter for the Google AI Studio Gemini API.

    Gemini is not OpenAI- or Anthropic-compatible: it uses the
    :generateContent/:streamGenerateContent endpoints, authenticates with an API key
    passed as a query parameter, and has its own tool-calling and streaming contracts.
    This adapter performs explicit protocol conversion and never issues OpenAI-style
    requests to a Gemini endpoint.

    Configuration hints live in ``mordecai_core.provider_integrations.GOOGLE_AI_STUDIO_HINTS``.
    Billing is never activated automatically and paid Google Cloud endpoints are never
    used as a hidden fallback.
    """

    name = "gemini"
    capabilities = AdapterCapabilities(
        streaming=True,
        chat=True,
        tools=True,
        structured_output=False,
        vision=True,
        model_listing=True,
        auth=True,
    )

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str | None = None,
        model: str | None = None,
        headers: dict[str, str] | None = None,
        timeout_seconds: float = 30.0,
        transport: HttpTransport | None = None,
        extra_params: dict[str, Any] | None = None,
        api_version: str = "v1beta",
    ) -> None:
        super().__init__(transport=transport)
        if not base_url:
            raise ValueError("base_url is required")
        parsed = urlparse(base_url)
        if parsed.scheme not in ("http", "https"):
            raise ValueError(f"unsafe scheme in base URL: {base_url!r}")
        if not api_key:
            raise ValueError("Gemini API key is required")
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model or ""
        self.headers = dict(headers or {})
        self.timeout_seconds = timeout_seconds
        self.extra_params = dict(extra_params or {})
        self.api_version = api_version or "v1beta"
        # Accept base URLs with or without the API version segment.
        version_suffix = "/" + self.api_version
        if self.base_url.endswith(version_suffix):
            self.base_url = self.base_url[: -len(version_suffix)]

    def _separator(self) -> str:
        return "&" if "?" in self.base_url else "?"

    def _authenticated(self, url: str) -> str:
        return f"{url}{self._separator()}key={self.api_key}"

    def _models_url(self) -> str:
        return self._authenticated(f"{self.base_url}/{self.api_version}/models")

    def _generate_url(self, model: str, *, stream: bool = False) -> str:
        verb = "streamGenerateContent" if stream else "generateContent"
        return self._authenticated(f"{self.base_url}/{self.api_version}/models/{model}:{verb}")

    def _request_headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        headers.update(self.headers)
        return headers

    @staticmethod
    def _convert_messages(
        request: ChatRequest,
    ) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
        """Convert OpenAI-style messages to Gemini contents plus system instruction."""
        contents: list[dict[str, Any]] = []
        system_parts: list[str] = []
        for message in request.messages:
            if message.role == "system":
                system_parts.append(message.content)
                continue
            role = "model" if message.role == "assistant" else message.role
            if role not in ("user", "model"):
                role = "user"
            contents.append({"role": role, "parts": [{"text": message.content}]})
        system_instruction: dict[str, Any] | None = None
        if system_parts:
            system_instruction = {"parts": [{"text": "\n".join(system_parts)}]}
        return contents, system_instruction

    @staticmethod
    def _convert_tools(tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Convert OpenAI tool definitions to Gemini function declarations."""
        declarations: list[dict[str, Any]] = []
        for tool in tools:
            if not isinstance(tool, dict):
                continue
            fn = tool.get("function") if tool.get("type") == "function" else tool
            if not isinstance(fn, dict):
                continue
            declarations.append(
                {
                    "name": fn.get("name", ""),
                    "description": fn.get("description", ""),
                    "parameters": fn.get("parameters") or {},
                }
            )
        return declarations

    @staticmethod
    def _tool_choice_mode(tool_choice: str | bool | dict[str, Any] | None) -> str:
        if tool_choice is None or tool_choice is False:
            return "NONE"
        if tool_choice == "required" or tool_choice is True:
            return "ANY"
        return "ANY"

    async def authenticate(self) -> None:
        """Validate the API key by listing models (minimal, no generation)."""
        try:
            await self.list_models()
        except AdapterError as exc:
            if exc.classification == "auth-failed":
                raise
            return

    async def list_models(self) -> list[ModelReference]:
        status, headers, body = await self.transport.request(
            "GET",
            self._models_url(),
            headers=self._request_headers(),
            timeout_seconds=self.timeout_seconds,
        )
        if status >= 400:
            raise _classify_gemini_error(status, body, headers)
        try:
            data = json.loads(body)
        except ValueError as exc:
            raise AdapterError(
                "invalid-request", "non-JSON response from Gemini models endpoint",
                provider=self.name,
            ) from exc
        models: list[ModelReference] = []
        items = (data.get("models") or []) if isinstance(data, dict) else []
        for item in items:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name", ""))
            model_id = name.split("/", 1)[1] if "/" in name else name
            methods = list(item.get("supportedGenerationMethods") or [])
            capabilities = list(methods)
            if "generateContent" in methods:
                capabilities.append("chat")
            if "streamGenerateContent" in methods:
                capabilities.append("streaming")
            models.append(
                ModelReference(
                    model_id=model_id,
                    name=str(item.get("displayName") or model_id),
                    context_window=item.get("inputTokenLimit"),
                    capabilities=capabilities,
                )
            )
        return models

    def _build_payload(self, request: ChatRequest) -> dict[str, Any]:
        contents, system_instruction = self._convert_messages(request)
        payload: dict[str, Any] = {"contents": contents}
        if system_instruction:
            payload["systemInstruction"] = system_instruction
        generation_config: dict[str, Any] = {}
        if request.temperature is not None:
            generation_config["temperature"] = request.temperature
        if request.max_tokens is not None:
            generation_config["maxOutputTokens"] = request.max_tokens
        if request.response_format is not None:
            generation_config["responseMimeType"] = "application/json"
            generation_config["responseSchema"] = request.response_format
        if generation_config:
            payload["generationConfig"] = generation_config
        if request.tools:
            payload["tools"] = [{"functionDeclarations": self._convert_tools(request.tools)}]
        if request.tool_choice is not None:
            payload["toolConfig"] = {
                "functionCallingConfig": {"mode": self._tool_choice_mode(request.tool_choice)}
            }
        payload.update(self.extra_params)
        return payload

    @staticmethod
    def _parse_generate_response(data: Any, model: str) -> ChatResponse:
        content_parts: list[str] = []
        tool_calls: list[dict[str, Any]] = []
        finish_reason: str | None = None
        candidates = data.get("candidates") if isinstance(data, dict) else None
        if isinstance(candidates, list):
            for candidate in candidates:
                if not isinstance(candidate, dict):
                    continue
                if finish_reason is None:
                    finish_reason = candidate.get("finishReason")
                content = candidate.get("content") or {}
                parts = content.get("parts") if isinstance(content, dict) else None
                if isinstance(parts, list):
                    for part in parts:
                        if not isinstance(part, dict):
                            continue
                        if part.get("text"):
                            content_parts.append(str(part.get("text") or ""))
                        if "functionCall" in part:
                            fc = part.get("functionCall") or {}
                            if not isinstance(fc, dict):
                                fc = {}
                            tool_calls.append(
                                {
                                    "id": f"call_{len(tool_calls)}",
                                    "type": "function",
                                    "function": {
                                        "name": str(fc.get("name", "")),
                                        "arguments": json.dumps(fc.get("args") or {}),
                                    },
                                }
                            )
        usage = None
        if isinstance(data, dict) and isinstance(data.get("usageMetadata"), dict):
            u = data["usageMetadata"]
            usage = Usage(
                prompt_tokens=u.get("promptTokenCount"),
                completion_tokens=u.get("candidatesTokenCount"),
                total_tokens=u.get("totalTokenCount"),
            )
        return ChatResponse(
            model=model,
            provider="gemini",
            content="".join(content_parts),
            finish_reason=finish_reason,
            usage=usage,
            tool_calls=tool_calls,
            raw=data if isinstance(data, dict) else {},
        )

    async def chat(self, request: ChatRequest) -> ChatResponse:
        status, headers, body = await self.transport.request(
            "POST",
            self._generate_url(request.model or self.model),
            headers=self._request_headers(),
            content=json.dumps(self._build_payload(request)),
            timeout_seconds=self.timeout_seconds,
        )
        if status >= 400:
            raise _classify_gemini_error(status, body, headers)
        try:
            data = json.loads(body)
        except ValueError as exc:
            raise AdapterError(
                "invalid-request", "non-JSON response from Gemini generateContent",
                provider=self.name,
            ) from exc
        return self._parse_generate_response(data, request.model or self.model)

    async def stream_chat(self, request: ChatRequest) -> AsyncIterator[StreamChunk]:
        if not self.capabilities.streaming:
            raise AdapterError(
                "unsupported", "streaming is not supported by this adapter"
            )
        try:
            async for status, resp_headers, line in self.transport.stream(
                "POST",
                self._generate_url(request.model or self.model, stream=True),
                headers=self._request_headers(),
                content=json.dumps(self._build_payload(request)),
                timeout_seconds=self.timeout_seconds,
            ):
                if status >= 400:
                    raise _classify_gemini_error(status, line, resp_headers)
                if not line.startswith("data:"):
                    continue
                data_str = line[len("data:"):].strip()
                if not data_str or data_str == "[DONE]":
                    continue
                try:
                    data = json.loads(data_str)
                except ValueError:
                    continue
                candidates = data.get("candidates") if isinstance(data, dict) else None
                if isinstance(candidates, list):
                    for candidate in candidates:
                        if not isinstance(candidate, dict):
                            continue
                        content = candidate.get("content") or {}
                        parts = content.get("parts") if isinstance(content, dict) else None
                        if isinstance(parts, list):
                            for part in parts:
                                if isinstance(part, dict) and part.get("text"):
                                    yield StreamChunk(content=str(part.get("text") or ""))
                        if candidate.get("finishReason"):
                            yield StreamChunk(
                                done=True, finish_reason=candidate.get("finishReason")
                            )
                            return
        except AdapterError:
            raise
        yield StreamChunk(done=True)

    async def embed(self, request: EmbeddingRequest) -> EmbeddingResponse:
        raise AdapterError(
            "unsupported", "embeddings are not supported by the Gemini adapter",
        )

    async def health(self) -> HealthReport:
        start = time.monotonic()
        try:
            await self.chat(
                ChatRequest(
                    model=self.model,
                    messages=[ChatMessage(role="user", content="ping")],
                    max_tokens=1,
                )
            )
            latency_ms = (time.monotonic() - start) * 1000.0
            return HealthReport(status="healthy", latency_ms=latency_ms)
        except AdapterError as exc:
            latency_ms = (time.monotonic() - start) * 1000.0
            if exc.classification == "auth-failed":
                return HealthReport(status="unhealthy", latency_ms=latency_ms, error="auth-failed")
            if exc.classification == "rate-limited":
                return HealthReport(status="degraded", latency_ms=latency_ms, error="rate-limited")
            return HealthReport(status="unhealthy", latency_ms=latency_ms, error=exc.classification)
        except Exception as exc:  # noqa: BLE001
            latency_ms = (time.monotonic() - start) * 1000.0
            return HealthReport(
                status="unhealthy", latency_ms=latency_ms, error=f"{type(exc).__name__}"
            )
