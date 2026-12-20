# Mordecai Provider Intelligence — Repository Audit Baseline

**Recorded at commit:** `428d0d33a311a2445a94edb02ded5464c0f1dcd6` (`main`, origin/main)
**Working tree:** clean
**Task branch target:** `main`

## 1. Existing architecture

Mordecai is a hybrid repository:

- **Android shell** (`android-shell/`): Kotlin + Jetpack Compose app, namespace `ai.mordecai.shell`, compileSdk 35. Contains `MainActivity`, `SettingsActivity`, `ShellRepository`, `AppViewModel`, backend execution routing (`ExecutionRouter`, `CloudProviderBackend`), Android Keystore credential store (`SecureCredentialStore`), and the update/signed-release pipeline.
- **Python core** (`mordecai-ai` package, `src/mordecai/`, `mordecai_core/`, `providers/`): a sandboxed, policy-driven AI runtime. Requires Python >= 3.12. Packaged via `pyproject.toml` (setuptools). Distributed as sdist/wheel; CI also builds the Android APK.
- **`mordecai-plugin/`**: MCP plugin server and tooling (added in the most recent upstream commits).

The AI-provider infrastructure lives primarily in the Python core:

- `mordecai_core/provider_contracts.py` — `AIProvider` protocol (`chat(ProviderRequest) -> ProviderResult`), `ProviderCapabilities`, `ProviderRequirements`, `ProviderError`, and four providers: `OpenAICompatibleProvider`, `OllamaProvider`, `LlamaCppProvider`, `RuleBasedProvider`, plus `ProviderCatalog` (capability-based `choose`).
- `src/mordecai/providers.py` — `ProviderRouter`: key pool, fallback order, health cache, `generate()`, `recent_decisions()`, profile-based selection (`rule-based`, `openai-compatible`, `ollama-local`, `llama-cpp-local`, `mordecai-cloud`).
- `src/mordecai/provider_pool.py` — `ProviderKeyPool`: rotating provider API keys with per-key cooldown.
- `src/mordecai/proxy.py` — `SafeHttpClient`: outbound rate limiting, policy gating, response-size cap, redirect handling, proxy request records.
- `src/mordecai/credentials.py` — `FernetCredentialStore` (file-backed Fernet), `redact_secret_text`, `migrate_settings_secrets`.
- `src/mordecai/store.py` — `StateStore`: event, proxy-record, and snapshot persistence.
- `src/mordecai/models.py` — pydantic models incl. `ProviderHealthRecord`, `LocalModelRoutingRequest` (preference: `local-only|free|user-selected|cloud-permitted|automatic`).
- `src/mordecai/config.py` — `Settings` (pydantic v1 and v2 variants): `openai_*`, `ollama_*`, `provider_keys`, `provider_fallback_order`, `provider_custom_headers`, `allowed_domains`, `model_routing_preference`, `selected_model_profile`.
- `src/mordecai/engineering/routing.py` — compatibility shim to `mordecai.engineering.orchestration.routing`.
- `src/mordecai/engineering/discovery.py` — compatibility shim to `mordecai.engineering.repository.discovery`.

Android exposes provider introspection through `ShellRepository` (`providerRegistry()`, `providerHealth()`, `providerParity()`) and `AppViewModel`.

## 2. Reusable components (to preserve and build on)

| Component | Role | Reuse notes |
|---|---|---|
| `AIProvider` protocol / `ProviderCatalog` | Capability-based provider selection | Keep; extend registry on top |
| `ProviderRouter` | Fallback ordering, key rotation, health cache | Keep as the routing fallback layer |
| `ProviderKeyPool` | Rotating API keys with cooldown | Reuse for credential rotation |
| `SafeHttpClient` | Policy-gated, rate-limited HTTP client | Reuse for all provider discovery/adapter HTTP |
| `FernetCredentialStore` / `redact_secret_text` | Encrypted credential at-rest + redaction | Keep; Android uses `SecureCredentialStore` (Keystore) |
| `StateStore` | Append-only event/proxy-record persistence | Reuse for verification/benchmark/quota records |
| `Settings` (`openai_*`, `ollama_*`, `provider_keys`, `allowed_domains`) | Existing provider config | Preserve; extend additively, never rename/remove |
| `ProviderError(classification, detail)` | Classified failures for routing/reporting | Reuse as the error taxonomy |
| `Allowed domains` list | Already includes `api.openai.com`, `api.anthropic.com`, `api.groq.com`, `api.sambanova.ai`, `api.cloudflare.com`, `openrouter.ai`, `ai-gateway.kilo.ai`, `gen.pollinations.ai`, `api.cohere.ai`, `generativelanguage.googleapis.com` | Discovery/adapter targets must be validated against this list |

## 3. Missing functionality (gaps vs. the Provider Intelligence mission)

None of the following exist today:

- Persistent provider registry with schema versioning, provider/model IDs, categories, free-tier classification, verification status, health, quota, rate limits, terms/privacy URLs, provenance, known limitations.
- Source-adapter discovery system for community provider directories (RitOnchain, OuterSpacee, cheahjs, mnfst repos) with caching, incremental updates, change detection, conflict detection, provenance.
- GitHub Models availability check (historical vs. active separation).
- Anthropic-compatible provider adapter.
- Dedicated Cloudflare Workers AI adapter.
- Custom HTTP adapter with URL validation and unsafe-scheme rejection.
- Provider verification engine (DNS, TLS, auth, model availability, completion, streaming, tools, rate-limit handling).
- Reproducible coding-benchmark suite (code generation, bug identification, explanation, refactoring, test generation, multi-file reasoning, structured output, context retention).
- Intelligent task-aware model router (task categories, quota/latency/benchmark/privacy-aware selection, user overrides).
- Persistent quota manager (daily/monthly usage, remaining quota, reset time, rate-limit windows).
- Intelligent failover (error classification, Retry-After, bounded backoff, no paid fallback, no credential rotation).
- Multi-model coding workflows (research → implementation → review → verification, conflict detection, approval gates).
- Android provider-management UI screen and model-details view; chat active-provider display.
- Local-only mode that blocks external provider routing.
- Local inference discovery with user authorization + network trust (Ollama server exists as a provider but no discovery/trust layer).
- Deterministic mock-server integration tests; credential-redaction security tests.
- Live-provider smoke tests (opt-in, credentials required).

## 4. Security weaknesses

- Python credential storage (`FernetCredentialStore`) is file-backed (`credentials.key` + `credentials.enc` under `data_dir`), **not** Android Keystore-backed. The Android side (`SecureCredentialStore.kt`) does use Android Keystore (`KeyStore.getInstance(ANDROID_KEYSTORE)`, `AES/GCM/NoPadding`), and `test_secure_credentials.py` asserts this, but the Python fallback path is not Keystore-backed.
- Authorization header handling: `OpenAICompatibleProvider` writes the header as a redacted placeholder in some paths; need to confirm headers never leak into logs/events/proxy records.
- `provider_custom_headers` is a free-form map that could carry credentials into arbitrary headers; no validation that it doesn't override `Authorization`.
- No explicit SSRF / private-network / redirect credential-leakage guard on custom provider endpoints beyond the general policy engine.
- No local-only enforcement at the router level.
- `migrate_settings_secrets` moves plaintext `.env` secrets into the Fernet store, but legacy `.env` lines are stripped only for a fixed key list.
- Diagnostic exports (`ShellRepository`, `StateStore`) may include provider health records that could indirectly reveal configuration; need explicit credential redaction before export.

## 5. Compatibility problems

- `cryptography` rust extension cannot resolve `libssl.so.4` through the Android dynamic linker in this environment (`test_secure_credentials.py` fails at collection). This is pre-existing and affects any code importing `mordecai.credentials`. Implementation must still reference `cryptography`/`FernetCredentialStore` for correctness on real devices and CI, but tests depending on it cannot run here.
- Gradle wrapper cannot initialize native services (`libnative-platform.so` for Linux aarch64) in this shell, so the Android APK cannot be built locally. CI builds it with `android-actions/setup-android`.
- pydantic v1/v2 dual-settings maintenance: any new `Settings` fields must be added to both `_config_pydantic_v1.py` and `_config_pydantic_v2.py`.
- Existing tests import `from mordecai.engineering.routing import ...` through the compatibility shim; new modules should not break `tests/test_engineering_routing_workflow.py`.

## 6. Migration requirements

- All existing `Settings` fields (`openai_api_key`, `openai_base_url`, `openai_model`, `ollama_base_url`, `ollama_model`, `provider_keys`, `provider_fallback_order`, `provider_custom_headers`, `model_routing_preference`, `selected_model_profile`) must remain functional; new registry settings are additive.
- Provider credentials already in `FernetCredentialStore` / Android Keystore must remain readable; no re-encryption that loses access.
- Existing `RuleBasedProvider` default (`default_provider = "rule-based"`) preserves offline behavior when no cloud provider is configured.
- `ProviderCatalog.choose()` signature and `AIProvider` protocol must remain source-compatible for `CloudLLMToolProvider`, `LocalLLMToolProvider`, and `ModelGateway`.

## 7. Implementation sequence (phases)

1. **Phase 0 — Audit (this document)** — baseline commit `audit: establish provider intelligence implementation baseline`.
2. **Phase 1 — Core Architecture** — `mordecai_core/provider_registry.py`: registry, schema versioning, categories, free-tier classification, provider/model records, persistence migrations; add registry-backed settings fields to both Settings variants.
3. **Phase 2 — Discovery** — source-adapter system for the four GitHub directories; parsing, provenance, caching, incremental updates, change/conflict detection, retry/rate-limit handling; no script execution.
4. **Phase 3 — Provider Adapters** — unified `AIProvider` interface extension (auth, models, chat, streaming, tools, structured output, vision, embeddings, usage, errors, rate limits, cancellation, health); OpenAI-compatible and Anthropic-compatible adapters with protocol detection.
5. **Phase 4 — Initial Integrations** — Groq, OpenRouter, Google AI Studio, NVIDIA NIM, Z.AI, Cerebras, Cloudflare Workers AI, Cohere, Kilo, Pollinations, SambaNova, Mistral/Codestral; only those passing free-tier + technical verification; mark others ineligible/retired.
6. **Phase 5 — Verification** — verification engine + manual/scheduled health checks; reproducible coding-benchmark suite.
7. **Phase 6 — Routing** — task-aware router (task categories, capabilities, quota, health, latency, benchmarks, privacy, local hardware, user preferences).
8. **Phase 7 — Quotas and Failover** — persistent quota manager; intelligent failover with error classification, Retry-After, bounded backoff, no paid fallback.
9. **Phase 8 — Multi-Model Workflows** — research/implement/review/verify orchestration, conflict detection, approval gates, budgets, cancellation.
10. **Phase 9 — Android UI** — provider-management screen, model-details view, active-provider chat display, local-only toggle, advanced area.
11. **Phase 10 — Security** — credential redaction, TLS validation, unsafe-URL rejection, SSRF/redirect guards, local-only mode, documentation of data flows.
12. **Phase 11 — Hive Readiness** — provider capability exchange protocol; coordinator/worker/gateway/executor roles; measured benchmarks; no mandatory cloud.
13. **Phase 12 — Release Validation** — tests pass, CI workflows green, APK builds/installs, documentation complete, final push and remote verification.

## 8. Environment notes for this session

- Python 3.14.10, pytest 9.2.0 available; `PYTHONPATH=src` and `LD_LIBRARY_PATH=/data/user/0/com.androidharness.app/files/linux/lib` needed to run the Python test suite.
- `cryptography` extension cannot load in this shell (pre-existing `libssl.so.4` soname resolution failure) → `test_secure_credentials.py` and Fernet-dependent tests cannot execute here.
- Gradle cannot initialize natively in this shell → Android APK cannot be built locally; verify via CI.

## Open decision: local/remote main relationship

Local `main` was at `a4339fe`; remote `main` was ahead at `428d0d33` (local was an ancestor). Local `main` was fast-forwarded to `428d0d33` before this audit so all new work builds on the latest upstream state. No force-push will be used.
