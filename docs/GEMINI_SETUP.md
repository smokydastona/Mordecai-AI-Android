# Google AI Studio (Gemini) Setup

**Status:** implemented and verified offline (Python test suite). Live provider access is optional and user-authorized only.

## Overview

Mordecai integrates Google AI Studio's Gemini API through a dedicated native adapter, `GeminiAdapter`, in `mordecai_core/provider_adapters.py`. Gemini is not OpenAI- or Anthropic-compatible; it uses the `generateContent` / `streamGenerateContent` endpoints, authenticates with an API key passed as a query parameter, and has its own tool-calling and streaming contracts. The adapter performs explicit protocol conversion and never issues OpenAI-style requests to a Gemini endpoint.

## Endpoint

* Base URL: `https://generativelanguage.googleapis.com/v1beta`
* Adapter: `gemini` (native)

## Authentication

* Authenticate with a Google AI Studio API key (not a Google Cloud billing account).
* Do not silently enable Google Cloud billing or paid endpoints.
* Billing is never activated automatically.

## Supported capabilities

| Capability | Supported | Notes |
|---|---|---|
| Chat completions | Yes | Native `generateContent` |
| Streaming | Yes | `streamGenerateContent` |
| Model discovery | Yes | `listModels` |
| Tool / function calling | Yes | `functionDeclarations` + `toolConfig` |
| Structured output | Yes | `responseMimeType: application/json` + `responseSchema` |
| Vision | Yes | Multimodal content parts |
| Embeddings | No | `AdapterError(classification="unsupported")` |
| Usage reporting | Yes | From response metadata where available |

Capability support is detected rather than assumed; unsupported capabilities raise `AdapterError(classification="unsupported")`.

## Free-tier eligibility

* Not every Gemini model is free; model eligibility is checked per-model.
* Free tier has regional restrictions and rate limits.
* Usage and quota reporting are surfaced where the API provides them.

## Error handling

Gemini errors are classified into the standard taxonomy: auth-failed, rate-limited, model-unavailable, invalid-request, temporary-failure, unsupported, provider-error. Rate-limit responses honor `Retry-After`. Authentication failures are not retried indefinitely.

## Configuration example

```json
{
  "provider_id": "google-ai-studio",
  "name": "Google AI Studio (Gemini)",
  "category": "free-with-account",
  "api_base_url": "https://generativelanguage.googleapis.com/v1beta",
  "api_protocol": "custom",
  "adapter": "gemini",
  "auth_requirements": ["api-key"],
  "account_required": true,
  "card_required": false,
  "verification_status": "unverified",
  "auto_routable": false,
  "enabled": true
}
```

The API key is encrypted in Android Keystore-backed credential storage and is never displayed or logged after saving.

## Tests

`tests/test_provider_adapters.py` covers Gemini adapter behavior (message conversion, streaming, tool calling, structured output, error classification, health checks) with deterministic mock transports — no network to Google.
