# Anthropic Compatibility

**Status:** implemented and verified offline (Python test suite). Live provider access is optional and user-authorized only.

## Overview

Mordecai extends the existing `AnthropicCompatibleAdapter` in `mordecai_core/provider_adapters.py` to support Anthropic-compatible endpoints. OpenAI requests are never sent to Anthropic endpoints and vice versa; each adapter performs explicit protocol conversion.

## Supported capabilities

| Capability | Supported | Notes |
|---|---|---|
| Messages API | Yes | `/v1/messages` |
| System instructions | Yes | Converted from OpenAI-style messages |
| Message conversion | Yes | Bidirectional OpenAI<->Anthropic message format |
| Streaming events | Yes | Server-sent events parsed into `StreamChunk` |
| Tool definitions | Yes | Converted to Anthropic tool definitions |
| Tool results | Yes | Tool result messages supported |
| Usage information | Yes | Input/output tokens from response |
| Stop reasons | Yes | Mapped to standard finish reasons |
| Provider-specific error handling | Yes | Classified into the standard taxonomy |
| Context-window handling | Yes | Per-model context window from registry |

## Providers with native Anthropic-compatible endpoints

Evaluated providers include Z.AI, OpenRouter, FreeInference, and other providers identified by discovery. Each provider maintains a separate endpoint configuration when it exposes different OpenAI and Anthropic APIs. An OpenAI endpoint is never treated as Anthropic-compatible merely because both accept text prompts.

## Configuration

| Field | Value |
|---|---|
| Protocol | `anthropic` |
| Adapter | `anthropic-compatible` |
| Auth | API key (Authorization header) |

## Error handling

Anthropic errors are classified into the standard taxonomy: auth-failed, rate-limited, model-unavailable, invalid-request, temporary-failure, unsupported, provider-error. Rate-limit responses honor `Retry-After`. Authentication failures are not retried indefinitely.

## Tests

`tests/test_provider_adapters.py` covers Anthropic-compatible adapter behavior (message conversion, streaming, tool calling, tool results, usage, error classification, health checks) with deterministic mock transports — no network access.
