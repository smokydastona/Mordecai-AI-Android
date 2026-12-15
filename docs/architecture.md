# Mordecai AI OS — Architecture

## Overview

Mordecai is a personal AI operating environment that runs primarily on Android hardware, with optional external computers and cloud services. It combines a persistent personal AI assistant, local language-model execution, optional cloud-model providers, tool-using agents, voice input and output, Android integration, and a native Android application.

The system prioritizes local operation, user ownership, privacy, modularity, and resilience. Cloud services are optional rather than mandatory for core functionality.

## Runtime Stack Layers

### 1. Device Layer

Supported Android phone hardware, radios, sensors, power management, and physical recovery surfaces. Device capability profiles (not hardcoded to one device) contain: manufacturer, brand, model, product/codename, hardware platform, SoC, Android version, build fingerprint, security patch level, bootloader state, Verified Boot state, AVB information, OEM unlocking setting, fastboot capabilities, root status, Magisk status, and relevant partition information. Every field has a source and confidence level; missing properties are reported as unknown.

### 2. Android OS Layer

The handset operating system, with explicit control over updates, radios, and developer access. Manifest permissions are reviewed for necessity and scope; cleartext traffic is not allowed by default; backup settings are appropriate; exported components are protected.

### 3. Control Layer

ADB access, package allowlists, guarded automation hooks, and accessibility/overlay drivers. This layer remains opt-in and recoverable. Android control tools (adb-driven actions, accessibility dumps) are hidden in Mode A and only appear when `MORDECAI_ENABLE_ANDROID_CONTROL=true` and root is available.

### 4. Sandbox Layer

The Termux plus proot Linux environment where Python services, model runtimes, and experiments run without mutating the base OS directly. Phase 1 freezes this layer into a portable backend contract rooted at `$HOME/mordecai`, with `backend/`, `env/`, `data/`, and `scripts/` as the stable install layout for Mode A.

### 5. Runtime Layer

The active FastAPI runtime currently implemented in `src/mordecai/`. This layer owns:

- **Chat orchestration** — message sending, provider routing, conversation flow.
- **API serving** — FastAPI endpoints under `/api/...`.
- **Dashboard rendering** — HTML page at `/` serving as operator surface.
- **State storage** — `StateStore` persists all structured records under `state_dir`.
- **Service wiring** — composes runtime components via `build_runtime()`.

The package catalog endpoints (`GET /api/v1/packages/catalog` and `GET /api/v1/packages/{name}`) report host-visible tools only; they do not install packages. The install route requires the runtime mutation guard and a JSON boolean approval value, then reports approval, availability or blocked status; no compatible app-managed package repository is configured. Credential status exposes encrypted-store presence flags, never credential values.

The runtime distinguishes between short-term conversation state and structured long-term memory records. Categories: preference, project, contact, task, fact, episode. Each has `memory_id`, `category`, `content`, `tags`, `source`, `importance` (1-5), `pinned`, `created_at`, `updated_at`.

Three additional operator-visible state systems make the assistant more agentic:

- **Android perception snapshots** — typed snapshots (accessibility XML, visible text, clickable labels, app package, notification summaries) rather than hidden in screenshots.
- **Planner/agent execution plans** — persisted as explicit `GoalRecord` and `RoutineRecord` state; the dashboard can inspect individual saved plan records.
- **Persisted background voice sessions** — wake-word state, partial/final transcript ingestion, interruption counts, pending commands, last responses, optional synthesized reply output. Voice commands can enter the planner loop directly and execute manifest-backed tools.

### 6. Execution Layer

The modular execution surface in `mordecai_core/` and `providers/`. Includes:

- **Tool registry and manifests** — each tool has a `ToolManifest` with name, provider, permissions, description, input/output schemas, risk level, confirmation policy, safe-mode behavior, sandbox profile.
- **Runtime context and execution IDs** — every tool execution gets an `execution_id`; results are recorded in `ToolExecutionRecord` with status, attempts, duration, output, error.
- **Timeout and retry boundaries** — configurable `timeout_seconds` (default 10) and `max_retries` (default 0) on `ToolExecutionRequest`; `_run_with_timeout()` enforces limits.
- **Structured failure taxonomy** — `ToolExecutionError` with `code`, `message`, `retryable`, `details`; `PolicyDecision` with `allowed`/`reason`; `PermissionDenied` and `AutomationMismatch` exceptions.
- **Provider capability routing** — `ProviderCatalog.choose(requirements)` ranks candidates by `(prefer_local, tool_calling, max_context)`; `_supports()` validates streaming/vision/tool_calling/max_context/local against requirements.
- **Developer trace surfaces** — `provider_registry_snapshot()`, `tool_manifest_snapshot()`, runtime events, policy audits.

The planner now includes Android workflows when the corresponding tool is present (allowlisted app launching, notification/navigation actions), selected against the registered manifest surface and executed through the runtime context and permission model, with memory references and device-state context from the perception layer.

The engineering coding loop separately derives its provider schemas from registered tool descriptors. Its explicit handler map bounds the executable tools, and specialist schemas and recorded tool permissions are intersected with that set and effective task grants so unimplemented or unauthorized registry entries are not advertised.

### 7. Policy Layer

The hard boundary that keeps experimentation from escaping into unsafe control. Includes:

- **Protected paths** — `ensure_state_dirs()` creates required directories; `StateStore._resolve_workspace_path()` prevents path traversal outside workspace.
- **Command guards** — `PolicyEngine.validate_command()` checks against `FORBIDDEN_ANDROID_ACTIONS` (`{tap, swipe, type}`), `FORAGE_PURCHASE_PATH_PATTERNS`, `SENSITIVE_QUERY_KEY_PATTERNS`, `SENSITIVE_FIELD_PATTERNS`, `SENSITIVE_VALUE_PATTERNS`, purchase patterns.
- **Outbound allowlists** — `SafeHttpClient._is_safe_download_query_parameter()` restricts downloads to safe hosts (`huggingface.co`, `hf.co`, `cas-bridge.xethub.hf.co`, `cdn-lfs.hf.co` variants) and safe query keys (`download`, `expires`, `policy`, `signature`, `key-pair-id`, `x-amz-*`, `x-xet-*`).
- **Rate limits** — max_requests_per_minute (default 30) tracked via deque of timestamps; excess requests raise `RuntimeError`.
- **Permission gating** — `AndroidControlToolProvider` requires `MORDECAI_ENABLE_ANDROID_CONTROL=true`; `AccessibilityToolProvider` requires `enable_android_control` setting; home automation requires `home_automation_require_confirmation`.

The policy engine additionally enforces:

- Safe download: only allowed hosts and query parameters.
- Sensitive query fields: `(^|_)email|phone|address|ssn|social_security|card|card_number|credit_card|cvv|cvc|expiry|billing|shipping|dob|birthdate` patterns.
- Sensitive field patterns in payload text.
- Sensitive value patterns (email regex, phone regex, credit card regex).
- Purchase patterns detecting payment/checkout/total references.
- Avatar emotion classification stays within the protected SVG set; identity updates require explicit asset changes.

### 8. Model and Voice Layer

- **Cloud and local model routing** — `ProviderCatalog.choose()` with `ProviderRequirements` (`min_context_window`, `prefer_local`, `requires_streaming`, `requires_vision`, `requires_tool_calling`).
- **Selected local chat** — Ollama uses the loopback-only transport; the selected `llama.cpp` profile runs a fixed `llama-cli` one-shot command against the managed local GGUF file in offline mode, with execution-time, generation-token, and output-byte bounds. It does not expose model output as tool execution.
- **Local model discovery** — `LocalModelService` exposes `GET /api/local-models/catalog` with profiles, assets, bundles. Downloads are explicit opt-in; every redirect target validated against outbound allowlist before bytes written.
- **Voice operations** — explicit fail-loud when required binaries/model assets are missing.

**Voice engines** (three offline ASR paths):

1. **Whisper CLI** — existing route; uses `whisper` binary with model file.
2. **whisper.cpp** — managed `ggml` model assets plus optional local VAD.
3. **sherpa-onnx** — extracted whisper encoder/decoder/tokens manifest from managed archive.

**TTS** — Piper backend via `POST /api/voice/synthesize`; model assets downloadable but opt-in with acknowledgement.

**Wake word** — wake-word detection APIs (`GET /api/voice/engines`) with ecosystem catalog (`GET /api/voice/catalog`); no continuous microphone operation unless user explicitly enables.

**Avatar** — policy-protected identity surface; assets and behavior not mutable through self-improvement path. Available expressions derived from protected SVG set in `assets/avatar/`.

The voice layer now carries a structured catalog of open-source speech repositories grouped by TTS, voice cloning, ASR, pipelines, training frameworks, enhancement, multimodal audio, and master indexes. Model discovery is operator-visible and policy-aware: cloning-capable repos are marked approval-gated; only explicitly supported runtimes (Piper, Whisper) are treated as active integrations.

The discovery layer feeds the local model registry directly for selected phone-safe stacks. The runtime exposes explicit install manifests for `whisper.cpp` and `sherpa-onnx` model packages; policy-sensitive bundles require operator acknowledgement before the proxy is allowed to download them; archive-backed manifests expand into managed setup directories with a machine-readable sherpa manifest.

### 9. Self-Modification and Operator Layer

- **Candidate proposal** — `SelfImprovementManager.apply_change()` stages changes in an isolated workspace; creates backup before modifications; surfaces diffs for review.
- **Sandbox execution** — candidate changes stage in a workspace copy, which is not an OS security boundary. Candidate tests run only through the shared `require_strong_isolation` gate; known weak/namespace-only backends are denied, so this host blocks candidate testing and promotion until a verified strong backend is available.
- **Promotion and rollback** — Persist backups and creation metadata before live writes so failed partial applications remain rollbackable. Legacy backup records without creation metadata fail closed for missing backup files. Git commits require authorization; no automatic pushes to remote repositories.
- **Observability** — every candidate change has an `ImprovementBackupRecord`; `ImprovementCandidate` tracks `test_results`, `status` (`pending`, `approved`, `rejected`, `applied`); audit logs persist.

**Structured long-term memory** follows the same rule: remembered state must be inspectable, auditable, and retrievable through explicit APIs rather than smuggled into opaque prompt history. Ranked retrieval favors token overlap, recency, pinning, and operator-assigned importance.

**Structured Android perception** — screen and app context ingested as typed snapshots rather than hidden in screenshots alone. Parsed accessibility XML, visible text, clickable labels, app package, and notification summaries remain available.

**On-device producers** — the Android accessibility service streams continuous perception updates into the localhost backend on relevant window and notification events.

**Local model profiles** — first-class runtime state; operators can inspect configured chat, STT, and TTS backends through dashboard and API. These are declarative integration targets, not proof that model weights are already present.

**Managed local model assets and bundles** — downloads remain explicit and opt-in; every redirect validated against outbound allowlist; machine-readable sherpa manifest in managed setup directories. The backend exposes activation/removal/routing actions, storage bounds and persisted diagnostics, while Android exposes resumable `.part` downloads, cancellation/retry and SHA-256 verification for catalog assets that supply authentic digests. Active profiles cannot be removed, and missing or malformed catalog/checksum data produces a diagnostic instead of success.

## Repository Mapping

| Path | Contents |
|------|----------|
| `src/mordecai/` | Working runtime implementation and HTTP/dashboard surface |
| `mordecai_core/` | Execution primitives, eventing, runtime composition, provider contracts |
| `providers/` | Concrete tool providers (Android control, git operations, local/cloud LLM) |
| `src/mordecai/home_automation.py` | Home Assistant and Philips Hue backend clients + normalized response layer |
| `tests/` | Enforcement layer for API behavior, tool contracts, proxy allowlists, policy protection, sandboxed self-modification |
| `prompts/system_prompt.txt` | Active operator-facing directive surface |
| `scripts/proot-setup.sh` | Canonical public installer for the portable Termux backend |
| `scripts/start.sh` | Canonical runtime launcher for Phase 1 |
| `scripts/termux_boot.sh` | Optional wrapper for Termux:Boot users |
| `android-shell/` | Native Android shell supervising localhost backend, foreground lifecycle, wake phrase, root-gated advanced mode |
| `.github/workflows/` | CI, documentation sync enforcement, debug-bundle automation |

## Architectural Boundaries That Must Hold

- `src/mordecai/policy.py` — policy enforcement surface; all command validation, outbound allowlists, sensitive pattern detection.
- `src/mordecai/proxy.py` — `SafeHttpClient` with rate limiting, SSRF protection, policy-aware URL validation.
- `src/mordecai/self_improvement.py` — sandboxed candidate application with test-gated promotion and backup/rollback.
- `src/mordecai/config.py` — `Settings` model with `env_prefix="MORDECAI_"`, `env_file=".env"`, `extra="ignore"`; `get_settings()` cached via `lru_cache`.
- `src/mordecai/store.py` — `StateStore` with per-path locks (`threading.Lock`), atomic file operations via temp-file+rename, all CRUD for conversation, proxy log, candidates, events, backups, tool executions, goals, routines, memory, perception, voice sessions, plans, policy audits, provider health, request latency.
- `mordecai_core/provider_contracts.py` — `ProviderCatalog`, `ProviderRequirements`, `ProviderCapabilities` dataclasses, `AIProvider` protocol, `OpenAICompatibleProvider`, and loopback-only `OllamaProvider`.
- `mordecai_core/tool_registry.py` — `ToolRegistry`, `ToolExecutionRequest/Result/Error`, `RuntimeContext`, `_run_with_timeout()`.
- `android-shell/src/main/AndroidManifest.xml` — Android manifest with reviewed permissions, no exported components exposing backend, cleartext traffic restricted to 127.0.0.1.

## Key Contracts

### ProviderCatalog

```python
class ProviderCatalog:
    def available_providers(self) -> dict[str, dict[str, object]]: ...
    def choose(self, requirements: ProviderRequirements, *, preferred_name: str | None = None) -> AIProvider: ...
    def list(self) -> dict[str, AIProvider]: ...
```

### ToolRegistry

```python
class ToolRegistry:
    def register(self, manifest: ToolManifest, handler: ToolHandler) -> None: ...
    def execute(self, tool_name: str, arguments: dict, context: RuntimeContext | None = None) -> ToolExecutionResult: ...
    def list_tools(self) -> list[ToolManifest]: ...
```

### StateStore

Thread-safe (per-path lock) CRUD for all structured records. Uses atomic file operations (temp-file + rename) for concurrent safety. Persists under `state_dir/`.

### RuntimeComponents (from `bootstrap.py`)

```python
@dataclass(frozen=True, slots=True)
class RuntimeComponents:
    runtime: MordecaiRuntime
    proxy: SafeHttpClient
    git_service: GitService
    improvement_manager: SelfImprovementManager
    android_controller: AndroidController
    policy: PolicyEngine
    store: StateStore
    event_bus: EventBus
    tool_registry: ToolRegistry
    provider_catalog: ProviderCatalog
```

## First-Boots Flow

1. Run `bash <(curl -fsSL https://raw.githubusercontent.com/smokydastona/Mordecai-AI-Android/main/scripts/proot-setup.sh)` from Termux.
2. Run `$HOME/mordecai/scripts/first_boot.sh` to verify the runtime contract, export provider and tool manifests, and start the dashboard.
3. Open `http://127.0.0.1:8000` from the device browser or Android shell.

## Architectural Principles

1. **Safety boundaries are real** — network, git, Android control, and self-modification must remain behind explicit policy and approval surfaces.
2. **Capabilities stay decoupled from implementations** — tools, providers, and runtime services are selected through contracts and registries rather than hard-wired call chains.
3. **Execution must be inspectable** — high-impact actions need execution IDs, trace events, structured failures, and retained context.
4. **Automation is progressive, not assumed** — device control, overlays, accessibility, and shell-class behaviors must unlock through explicit permissions and safe-mode constraints.
5. **Self-modification is reversible or it does not ship** — candidates stage in a workspace copy, surface diffs, and preserve rollback paths; tests must run in a measured strong sandbox or fail closed, and promotion remains blocked until tests pass.

## Mode A vs Mode B

- **Mode A** (default, portable) — localhost FastAPI server, dashboard, Android shell supervision, policy-bound outbound web access, local git backup with push disabled by default, reversible self-improvement. Does not include Android automation, adb-driven control, daemon mode, root-only behaviors, or APK-specific service orchestration.
- **Mode B** (explicitly gated) — future advanced-device mode for rooted or specially configured phones. May include deeper device automation, broadened long-running service behavior, rooted-device integrations, expanded Android shell controls. Must remain explicitly gated and must not silently activate. Galaxy S10e-specific recovery instructions are not universal; device capability profiles should be used instead.

## Mode A Install Path

Prerequisites: Termux installed on the phone; outbound access to GitHub, Hugging Face, and the pinned Ubuntu cloud-image host; enough storage for the backend, Linux runtime, and optional model assets.

Install sequence:

1. Run `bash <(curl -fsSL https://raw.githubusercontent.com/smokydastona/Mordecai-AI-Android/main/scripts/proot-setup.sh)` from Termux.
2. Run `$HOME/mordecai/scripts/first_boot.sh` to verify the runtime contract, export the provider and tool manifests, and start the dashboard.
3. Open `http://127.0.0.1:8000` from the device browser or Android shell.

## Architectural Diagrams

[Diagrams would be inserted here as SVG, showing the layer boundaries and data flow. The actual diagrams are maintained in the repository's docs/ directory.]
