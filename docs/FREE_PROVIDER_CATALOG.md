# Free Provider Catalog

**Status:** documentation of configured providers. Classification reflects what discovery sources and integration hints document; it is **not** a guarantee a provider works or remains free. Every provider enters the registry `unverified` and `auto_routable = False` until the verification engine confirms it live.

This catalog is derived from `mordecai_core/provider_integrations.py` (integration hints) and `mordecai_core/provider_seed.py` (default discovery sources). It describes how each provider can be configured, not which models are currently free.

## Classification rules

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

A model's eligibility is evaluated independently from its provider's eligibility. A provider being documented here does not make it routable.

## Cloud inference providers (OpenAI-compatible)

| Provider | Endpoint pattern | Auth | Adapter | Notes |
|---|---|---|---|---|
| Groq | `https://api.groq.com/openai/v1` | API key required | openai-compatible | Free-tier rate limits and model list must be verified live. |
| OpenRouter | `https://openrouter.ai/api/v1` | API key required | openai-compatible | Routes to many models; free model availability is dynamic. Verify each model before routing. |
| Cloudflare Workers AI | `https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1` | Account ID + API token | openai-compatible | Free allocation documented as 10,000 Neurons/day; not all models are free. Hard free-usage boundary enforced. |
| Cerebras | `https://api.cerebras.ai/v1` | API key required | openai-compatible | Free eligibility must be verified. |
| NVIDIA NIM | `https://integrate.api.nvidia.com/v1` | API key required | openai-compatible | Determine which endpoints are accessible without paid billing. |
| Z.AI | `https://api.z.ai/api/v1` | API key required | openai-compatible | API compatibility and free eligibility must be verified. |
| GitHub Models | `https://models.github.ai/inference` | GitHub PAT or fine-grained token (`read:models`) | openai-compatible | Never request repository write permissions. Inference availability is distinct from GitHub repository access. |
| SambaNova | `https://api.sambanova.ai/v1` | API key required | openai-compatible | Free eligibility must be verified. |
| Kilo AI Gateway | `https://ai-gateway.kilo.ai` | None (anonymous) | openai-compatible | Anonymous gateway candidate; verify model availability and limits. |
| Pollinations | `https://gen.pollinations.ai` | None (anonymous) | openai-compatible | Anonymous candidate; verify model availability and limits. |
| FreeInference | `https://api.freeinference.ai/v1` | None documented | openai-compatible | Community research endpoint; confirm the real URL and auth requirements from provider docs. |

## Cloud inference providers (Anthropic-compatible)

| Provider | Endpoint pattern | Auth | Adapter | Notes |
|---|---|---|---|---|
| Anthropic-compatible custom | `https://{host}/v1` | API key required | anthropic-compatible | For any provider exposing an Anthropic-compatible `/v1/messages` API. |
| Z.AI | `https://api.z.ai/api/v1` | API key required | anthropic-compatible | Separate endpoint configuration from Z.AI's OpenAI-compatible API. |
| OpenRouter | `https://openrouter.ai/api/v1` | API key required | anthropic-compatible | Separate endpoint configuration from OpenRouter's OpenAI-compatible API. |

Maintain separate endpoint configurations when a provider exposes different OpenAI and Anthropic APIs. An OpenAI endpoint is never treated as Anthropic-compatible.

## Google AI Studio (Gemini, native adapter)

| Provider | Endpoint pattern | Auth | Adapter | Notes |
|---|---|---|---|---|
| Google AI Studio (Gemini) | `https://generativelanguage.googleapis.com/v1beta` | Google AI Studio API key | gemini | Authenticate with an API key, not a Google Cloud billing account. Do not silently enable Google Cloud billing or paid endpoints. Not every Gemini model is free; model eligibility is checked per-model. Free tier has regional restrictions and rate limits. |

## Local inference (self-hosted)

| Provider | Endpoint pattern | Auth | Adapter | Notes |
|---|---|---|---|---|
| Ollama | `http://{host}:{port}` (default 11434) | None | ollama | Local server; requires user-authorized endpoint configuration. Never expose to the internet automatically. |
| LM Studio | `http://{host}:{port}` (default 1234) | None | openai-compatible | Exposes a local OpenAI-compatible API. Configure the server endpoint and select installed models. |
| llama.cpp server | `http://{host}:{port}` (default 8080) | None | llama-cpp | Compatible llama.cpp server endpoint. |

Local inference requires explicit user authorization for network/endpoint configuration (`allow_private=True`). Never expose a local endpoint to the internet automatically.

## Paid / card-required providers (disabled by default)

| Provider | Endpoint pattern | Auth | Notes |
|---|---|---|---|
| Mistral / Codestral | `https://api.mistral.ai/v1` | API key required | Eligibility must be verified; not assumed free. |
| Cohere | `https://api.cohere.ai/v1` | API key required | Eligibility must be verified; not assumed free. |

These providers must never enter automatic routing unless independently verified as free-eligible and explicitly enabled.

## Default discovery sources

The four community discovery sources are retained as defaults:

1. https://github.com/RitOnchain/awesome-free-ai-apis
2. https://github.com/OuterSpacee/free-ai-apis
3. https://github.com/cheahjs/free-llm-api-resources
4. https://github.com/mnfst/awesome-free-llm-apis

Community repositories are discovery indexes, not proof of availability or free access. Additional sources can be registered through the provider registry without changing application source code.

## Verification status

Every provider above is configurable but none is pre-verified for automatic routing. A provider becomes eligible for automatic routing only when:

1. It is enabled in the registry.
2. Its category is free-eligible (never card-required, trial/promotional, or paid).
3. Its `verification_status` is `verified` (the verification engine confirmed it works).
4. Its `auto_routable` flag is explicitly `true`.
5. The model being used is independently eligible (free, verified, quota available).

The policy gate rejects any provider whose free status is unknown. Paid fallback is impossible even when all free providers fail.
