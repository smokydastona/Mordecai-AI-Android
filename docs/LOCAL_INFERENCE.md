# Local Inference

**Status:** implemented and verified offline (Python test suite). Local inference is a first-class component, not an afterthought.

## Overview

Mordecai integrates self-hosted local inference servers so coding assistance can run entirely on the user's device with no external API quota consumed and no conversation content leaving the device. Local inference is eligible for automatic routing only after explicit user authorization and live verification.

## Supported local inference servers

| Server | Endpoint (default) | Protocol | Adapter | Notes |
|---|---|---|---|---|
| Ollama | `http://127.0.0.1:11434` | ollama | ollama | Local inference server; requires user-authorized endpoint configuration. |
| LM Studio | `http://127.0.0.1:1234` | openai | openai-compatible | Exposes a local OpenAI-compatible chat-completions API. |
| llama.cpp server | `http://127.0.0.1:8080` | llama-cpp | llama-cpp | Compatible llama.cpp server endpoint. |
| Jan, GPT4All, KoboldCpp, Text Generation WebUI | configurable | openai-compatible | openai-compatible | Any OpenAI-compatible local server can be added as a custom endpoint. |

Helper URL builders exist in `mordecai_core/provider_integrations.py`: `ollama_base_url()`, `lm_studio_base_url()`, `llama_cpp_base_url()`.

## Local endpoint discovery and authorization

1. **Explicit user authorization for network discovery** — private/loopback provider URLs are rejected by default; adding a local endpoint requires `allow_private=True`.
2. **Model enumeration** — the server's `/v1/models` (or equivalent) endpoint is queried to list installed models.
3. **Hardware capability assessment** — measured hardware capabilities and available RAM determine suitable workloads; a model is not assumed suitable merely because its endpoint responds.
4. **Memory and resource checks** — performed before loading or routing to large models.
5. **Model availability checks** — confirm the requested model is actually loaded.
6. **Health monitoring** — a minimal completion verifies the server responds.
7. **Local inference benchmarking** — reproducible coding benchmark runs against local models.
8. **Automatic local/cloud selection** — local hardware suitability is a routing factor.
9. **Local-only mode** — blocks all external routing; Mordecai uses only authorized local endpoints.

## Security

* Never expose a local inference endpoint to the internet automatically.
* Never automatically download a model without user approval and adequate storage/resource checks.
* Local inference is optional; local-only mode can be enabled to prevent any external routing.
* Credentials for local servers (if any future version adds auth) are encrypted with Android Keystore-backed storage.

## Configure LM Studio (example)

Add LM Studio as a custom provider endpoint:

* Base URL: `http://127.0.0.1:1234` (or the host/port LM Studio reports)
* Protocol: `openai`
* Adapter: `openai-compatible`
* API key: not required by LM Studio's local server (leave empty)
* Model: the model ID currently loaded in LM Studio (from `/v1/models`)

See `docs/LOCAL_INFERENCE_LM_STUDIO.md` for the detailed LM Studio guide.

## Tests

`tests/test_provider_adapters.py` and `tests/test_intelligent_router.py` cover local-inference adapter behavior and local-only routing using deterministic mocks — no network access.
