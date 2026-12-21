# Mordecai Provider Intelligence

**Status:** implemented and verified offline (Python test suite). Live provider access is optional and user-authorized only.

This document describes the Mordecai Provider Intelligence system: a free-first, provider-independent multi-provider AI inference layer for coding assistance. It is an extension of the existing Mordecai application and Python backend, not a replacement.

## Core components

All components live under `mordecai_core/` and are standard-library-only where possible so they can be reused by Mordecai Android, mordecai-plugin, Mordecai Cloud, Hive nodes, and the CLI.

| Module | Responsibility |
|---|---|
| `provider_registry.py` | Versioned, persistent provider + model registry (schema version 2). Single source of truth for provider metadata. |
| `provider_discovery.py` | Source-adapter discovery engine: caching, ETag/Last-Modified, incremental refresh, conflict detection, provenance. |
| `provider_seed.py` | Seeds default discovery sources and provider records from the four community discovery indexes. |
| `provider_verification.py` | Deterministic verification engine; minimal-token checks, results recorded back to the registry. |
| `provider_adapters.py` | OpenAI-compatible adapter, Anthropic-compatible adapter, native Gemini adapter (`GeminiAdapter`). Error taxonomy + credential redaction. |
| `provider_integrations.py` | Configuration hints, base-URL builders, URL safety validation (SSRF/private-address/redirect). |
| `provider_policy.py` | Centralized free-only policy gate consulted before every external inference request. |
| `quota_manager.py` | Persistent quota/rate-limit tracking and failover manager (`QuotaManager`, `FailoverManager`). |

## Provider registry

The registry is the single source of truth. There is no independent Android-side registry; Android reads the same provider metadata through the Python runtime API.

Records are split into provider-level and model-level metadata. Each record carries:

* Stable identifier, name, endpoint configuration, protocol
* Authentication requirements, free-tier classification, card/billing/trial flags
* Model catalog with capabilities, context window, max output, rate limits
* Daily/monthly quotas, remaining quota, quota reset time, usage history
* Health status, verification status, last successful/failed verification
* Terms of service, privacy policy, geographic/commercial restrictions
* Source provenance (source URL, source id, retrieved-at timestamp, field)
* User enable/disable preference and `auto_routable` flag

**Discovery status is separate from verification status.** A discovered provider enters with `verification_status = "unverified"` and `auto_routable = False`; it can never be selected by automatic routing until verification passes.

Backward-compatible migrations are supported; existing credentials and model configurations are never erased during migration.

## Free-only policy (mandatory)

The policy gate (`PolicyGate`) executes before every external inference request and checks:

1. Provider enabled
2. Category is not card-required, trial/promotional, or paid
3. Category is free-eligible
4. Verification status is `verified`
5. Free quota is available (remaining quota must be known and > 0; unknown quota blocks routing)
6. No card requirement
7. Account requirements met (credentials present)

Classification table:

| Classification | Automatic routing |
|---|---|
| Permanent free | Allowed after verification |
| Free renewable quota | Allowed after verification |
| Anonymous free | Allowed after verification |
| Free account required | Allowed after verification |
| Card required | Blocked |
| Trial/promotional credits | Blocked |
| Paid | Blocked |
| Self-hosted/local | Allowed after authorization and verification |
| Unknown | Blocked pending verification |

**Paid fallback is impossible.** Even when all free providers fail, the gate never yields paid/trial/card/unknown providers. `tests/test_provider_policy.py` includes `test_paid_fallback_impossible_even_when_all_free_providers_fail`.

A user-controlled extension point for future paid providers exists as a separately controlled option; paid inference is not an active feature.

## Discovery ecosystem

Four community discovery sources are integrated (retained as defaults):

1. https://github.com/RitOnchain/awesome-free-ai-apis
2. https://github.com/OuterSpacee/free-ai-apis
3. https://github.com/cheahjs/free-llm-api-resources
4. https://github.com/mnfst/awesome-free-llm-apis

The source-adapter system:

* Fetches current repository contents (raw README / structured files)
* Detects default branch changes
* Uses ETags and Last-Modified headers for conditional refresh
* Caches retrieved information
* Detects changed/new/removed providers, endpoints, models, free-tier eligibility, authentication requirements, card requirements, and discontinued free tiers
* Detects conflicting information between sources and records them as unresolved conflicts
* Records retrieval timestamps and source provenance
* Never lets one unavailable source block other sources
* Never executes scripts, downloaded code, or installation instructions from discovery repositories
* Treats all external content as untrusted data

Community repositories are discovery indexes, not proof of availability or free access. Additional sources (GitHub repos, official docs, model catalogs, pricing pages, status pages) can be registered through the provider registry without changing application source code.

## Provider adapters

**OpenAI-compatible adapter** (`OpenAICompatibleAdapter`): chat completions, streaming, model discovery, tool calling, structured output, vision, embeddings where supported. Capabilities are detected, never assumed.

**Anthropic-compatible adapter** (`AnthropicCompatibleAdapter`): Messages API, system instructions, message conversion, streaming events, tool definitions/results, usage info, stop reasons. OpenAI and Anthropic endpoints are kept separate; an OpenAI endpoint is never treated as Anthropic-compatible.

**Gemini adapter** (`GeminiAdapter`, native): Google AI Studio `generateContent` and `streamGenerateContent`, OpenAI-style message and tool conversion, streaming, multimodal content parts, error classification, usage reporting. API keys are never logged or included in error details. Not every Gemini model is free; eligibility is checked per-model. Google Cloud billing is never silently enabled.

Adapters depend on an injected HTTP transport, so they are testable with deterministic mocks and reusable across hosts.

## Provider integration hints

`provider_integrations.py` documents how each provider family can be configured (Groq, OpenRouter, GitHub Models, Cohere, Mistral/Codestral, Hugging Face, Cloudflare Workers AI, SambaNova, Cerebras, Z.AI, Ollama, LM Studio, llama.cpp, local servers, custom proxies). These are configuration hints only — nothing is hardcoded as guaranteed free, and nothing is claimed live-verified until the verification engine confirms it.

Cloudflare Workers AI is configured against `https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1` with account ID and API token; free-model identification, neuron/daily quota tracking, and a hard free-usage boundary are required before any Cloudflare model enters automatic routing.

## Verification

The verification engine runs a deterministic checklist per provider using minimal tokens (short prompts, `max_tokens=1` where possible). Authentication failures are not retried. Credentials never appear in results. Verification results update `verification_status`, `health_status`, `last_verification_timestamp`, model catalog, and `auto_routable` in the registry.

## Quota and rate-limit management

`QuotaManager` tracks requests/tokens per day and month, remaining allowance, reset timestamps, rate-limit windows, error rates, and last success/failure. It honors HTTP 429 and `Retry-After`, uses bounded exponential backoff with jitter, never invents quotas, and distinguishes measured from estimated values. When a quota is exhausted, the affected model is marked unavailable until reset or successful re-verification. `FailoverManager` drives free-provider failover and never falls back to paid services.

## Coding benchmarks

`tests/test_coding_benchmarks.py` covers the benchmark fixture infrastructure. Benchmarks separate model quality, provider reliability, latency, token consumption, tool compatibility, and context capacity, and store results with model version, benchmark version, timestamp, and environment. Users may benchmark only selected models to avoid consuming free quotas unnecessarily.

## Security

* HTTPS only for external providers; certificate validation
* SSRF prevention, private-address restrictions, DNS rebinding protection, redirect validation
* Credential redaction in logs, diagnostics, and crash reports
* Safe custom headers, response-size limits, connection/request timeouts
* Provider domain allowlists; explicit authorization for private endpoints
* No unrestricted LAN scanning; no automatic exposure of local servers
* Model responses and retrieved provider documentation are treated as untrusted input

See `tests/test_policy.py` for SSRF/private-address regression coverage.

## Tests

Offline deterministic tests (mock transports, no live provider access):

* `tests/test_provider_registry.py`
* `tests/test_provider_discovery.py`
* `tests/test_provider_seed.py`
* `tests/test_provider_verification.py`
* `tests/test_provider_adapters.py`
* `tests/test_provider_router.py`
* `tests/test_provider_key_pool.py`
* `tests/test_quota_manager.py`
* `tests/test_provider_policy.py` (free-only guarantees)
* `tests/test_coding_benchmarks.py`
* `tests/test_engineering_routing_workflow.py`

Live-provider smoke tests (`tests/test_provider_smoke_live.py`) are disabled by default (`MORDECAI_LIVE_PROVIDER=1` + user-provided credentials required) and skipped in CI.

### Verified locally

204 provider/policy/quota/router tests pass. Pre-existing environment failures unrelated to this work: pydantic v1/v2 mismatch on this device (pydantic-core cannot be rebuilt without maturin), missing `libssl.so.4` for `cryptography`, and fastapi/pydantic incompatibility; these affect `tests/test_api.py`, `tests/test_runtime_v1_contract.py`, and `tests/test_secure_credentials.py` collection only. Two further failures in `tests/test_policy_protection.py` are pre-existing: this environment has Pydantic 1.10.13, while `src/mordecai/store.py` uses the Pydantic v2 `model_dump()` API (self-improvement subsystem, not provider intelligence).

## Related docs

* `docs/FREE_PROVIDER_CATALOG.md` — provider catalog entries and classification
* `docs/PROVIDER_DISCOVERY.md` — discovery source operation, caching, conflict resolution and provenance
* `docs/PROVIDER_SECURITY.md` — security requirements and SSRF/redaction controls
* `docs/PROVIDER_ROUTING.md` — routing and failover
* `docs/LOCAL_INFERENCE.md` — Ollama/LM Studio/llama.cpp setup (see also `docs/LOCAL_INFERENCE_LM_STUDIO.md`)
* `docs/GITHUB_MODELS_SETUP.md` — GitHub Models setup
* `docs/GEMINI_SETUP.md` — Gemini setup
* `docs/CLOUDFLARE_WORKERS_AI_SETUP.md` — Cloudflare setup
* `docs/ANTHROPIC_COMPATIBILITY.md` — Anthropic compatibility
* `docs/CODING_MODEL_BENCHMARKS.md` — benchmark methodology
