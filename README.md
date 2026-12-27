# Mordecai

Mordecai-AI-Android is a modular Android-native AI operating layer focused on automation, hardware integration, hybrid local/cloud routing, and intelligent device control across supported Android phones.

This repository is the canonical home of the Mordecai Android runtime project. It currently contains the working Mordecai runtime plus the device, sandbox, voice, proxy, and self-modification structure that the broader multi-phone system will grow into.

Mordecai itself is a policy-bound AI runtime for Android phones. The current implementation provides a formal assistant identity, a restricted outbound network surface, a dashboard and HTTP API, git-backed backups, Android control hooks, a sandboxed self-improvement workflow, and a Phase 1 Termux installer for portable Mode A deployment.

The AndroidHarness plugin lifecycle now uses a repository-owned manifest policy and weekly/manual workflow to validate semver, MCP tool schemas/dispatch, Python runtime compatibility, changelog/release metadata and secret/blocked-state behavior. Live plugin-manager inspect/install acceptance remains blocked and no installed plugin mutation or approval bypass is performed.

The plugin includes skills for Collabora Office Android development and LibreOfficeKit integration. Both distinguish CI builds from physical-device evidence; the Collabora guidance requires explicit authorization before installation or launch.

The Phase 0 remediation repaired the MCP Streamable HTTP transport (`mordecai-plugin/mcp/http_server.py` bearer extraction, concurrency semaphore, `src/` path resolution, `_is_cancelled` async/sync mismatch), synchronized the plugin release provenance to the exact Git HEAD, and fixed the manifest `url` field for the HTTP transport. The stdio and HTTP MCP test suites pass (40/40) and `validate_androidharness_plugin.py` reports `verified`.

**CI Repair (2026-12-23):** Aligned the `dev` extra Pillow version range with the runtime `pillow` range to fix a conflicting-constraint pip resolution failure. Removed the impossible `sourceRevision == Git HEAD` equality check from `scripts/validate_androidharness_plugin.py` — a commit cannot contain its own SHA — while preserving all other provenance validations (full 40-hex revision format, release/compatibility revision equality). Synchronized `release-metadata.json` `sourceRevision` and `upstream-compatibility.json` `pinnedRevision` to the current `main` HEAD.

- **CI repair (repository intelligence symlink safety):** `src/mordecai/engineering/repository/repo_intel.py` `_iter_source_files()` now uses `os.walk(followlinks=False)` so Python 3.12 accepts the traversal and incremental repository indexing no longer hangs following symlink cycles; unchanged files still reuse cached symbols by sha256.
- **CI repair (starlette compatibility):** `pyproject.toml` adds `starlette>=0.28,<3.0` so `httpx.Client.__init__` receives `app` positionally and `TestClient` works with httpx 0.28+ (Starlette 0.27.0 passed `app=` as a keyword argument that httpx 0.28+ removed).
- **CI repair (ScreenshotManager Kotlin compatibility):** corrected Java-style bitwise operators, made the ARGB overlay default explicitly `Int`, and wrote GIF palette channels through the supported integer `OutputStream.write` overload. The existing GIF encoder limitation remains documented in the source and was not silently treated as a production-quality compressor.

- **CI repair (PersonalityMode import):** fixed `ImportError: cannot import name 'PersonalityMode' from 'mordecai._config_pydantic_v1'` by adding `PersonalityMode` and `PersonalityModeConfig` classes to `_config_pydantic_v1.py`; fixed corrupted `voices.py` with duplicated imports and methods.
- **CI repair:** added `mordepi/VERSION` as canonical version source (`version: 1.0.0`), `mordepi/parity_check.sh` for build target parity validation, and `parity-check` job to `.github/workflows/ci.yml`.
- **MordePi:** added `docs/roadmap/raspberry-pi-edition.md` with roadmap details and mode documentation.



- **CI repair (voice imports):** restored the voice-design re-exports (`probe_engines`, `voice_design_summary`, `ACCENT_STYLES`, `select_profile`, `generation_payload`, `phone_fit`, `DEFAULT_PROFILE_ID`, `KOKORO_ALTERNATIVE`, `VOICE_DESIGN_PROFILES`) in `src/mordecai/engineering/voices.py` so legacy flat imports resolve again.
- **CI repair (parity gate):** the `parity-check` job now fails when any required dependency (MordePi, Android shell, Python test) does not succeed, and the MordePi image workflow path filter references the actual workflow file.
- **Workflow compatibility:** the MordePi workflow uses Node 24-compatible action versions, publishes tagged images with the GitHub CLI, and the CI structure tests assert the current `Mordecai_Engineering` APK artifact and rolling-release names.
- **Mordeflori Garden image:** added `.github/workflows/build-mordeflori-image.yml` to build, QEMU-smoke-test, and publish the garden-edition Raspberry Pi image on version tags, with artifact upload for PRs and manual runs.
That portable installer now provisions `ccache` alongside the Linux `llama.cpp` build toolchain, keeps `setuptools` below the current CPU-only `torch` incompatibility ceiling used by the local voice stack, avoids false policy blocks on the signed Hugging Face/Xet download URLs used by managed model bundle installs, and now tries a targeted `llama-cli` plus `llama-server` build before falling back to the broader upstream default build for compatibility.

The shipped `start.sh` launcher now waits for the backend `/health` endpoint before declaring success and prints the recent backend log tail if startup fails, so phone-side bootstrap issues surface as concrete runtime errors instead of repeated blind connection failures.

## Cinematic pixel-art overhaul status

The `main` branch contains the Lantern & Iron visual system, a pooled living-world renderer with lifecycle-aware scene clocks, original creature sprite sheets, and release-blocking animation validation. The creature catalog now has ten project-authored profiles (firefly, moth, beetle, mouse, cat, frog, bird, mushroom, spider, and automaton) with synchronized Android/backend sheets and non-blocking state metadata. The current automated animation gate covers 34 registered sequences and 424 authored frames, with no duplicate stored frames and Android/backend asset synchronization checks. Android CI remains the authoritative APK build route; local APK validation is diagnostic only. The latest debug-smoke run also verifies that the Compose pixel renderer, world clock, creature, and particle sources assemble successfully on the CI Android toolchain; the Android unit-test import path for the shared quality budget is kept aligned with the pixel package.

## Current audit and compatibility status

The plugin registry now gates both MCP transports. `mordecai_plugin_manifest_audit` reports registry, handler, advertised-tool and schema parity. Legacy aliases remain callable without duplicate advertisement; unavailable personality and home-automation capabilities are disabled until real handlers exist. Plugin documentation now reflects this registry-backed surface and its authorization limits. The pydantic compatibility shim selects `BaseSettings` from the correct package on both supported pydantic generations.

The pydantic v1 compatibility path now uses environment-backed `BaseSettings` and resolves the same runtime prompt/avatar defaults as the pydantic v2 path. Focused compatibility tests pass in the AndroidHarness environment. The current zero-trust audit artifacts are in [`docs/audit/FULL_SYSTEM_AUDIT.md`](docs/audit/FULL_SYSTEM_AUDIT.md), [`docs/audit/DEFECT_REGISTER.json`](docs/audit/DEFECT_REGISTER.json), and [`docs/audit/RELEASE_ACCEPTANCE_MATRIX.json`](docs/audit/RELEASE_ACCEPTANCE_MATRIX.json). They record full-test, production-signing, physical-device, native-inference, distributed-trust, and MordePi blockers explicitly; this source revision is not release-ready.

## Mordeflori Garden (Raspberry Pi OS image)

**Mordeflori Garden** is Mordecai's Raspberry Pi OS distribution for greenhouse automation, built as a first-class Linux distribution on Raspberry Pi OS. It shares the same Mordecai core and plugin infrastructure as the mobile and desktop deployments.

- `.github/workflows/build-mordeflori-image.yml` builds the Mordeflori Garden image in `garden` mode.
- Versioning derives from `mordepi/VERSION`, which is the canonical release source shared by Ubuntu, Windows, APK, MordePi, and Mordeflori targets.
- Build outputs include the compressed image (`.img.xz`), SHA-256 checksum file, and release manifest.
- Tagged `v*` builds publish to GitHub Releases; PRs and manual dispatches upload diagnostic artifacts instead.
- QEMU ARM emulation performs a smoke-test boot of the image.

See [`mordepi/README.md`](mordepi/README.md) for the full Raspberry Pi OS deployment guide, supported hardware, operating modes, first-boot configuration, and update/rollback behavior.

## Pixel-art user interface (Lantern & Iron)

The Android shell uses a unified pixel-art design system, "Lantern & Iron," that unifies the interface across onboarding, home, chat, coding workspace, terminal, projects, files, Git, models, providers, agents, devices, tools, plugins, tasks, history, diagnostics, and settings.

The Compose adapter keeps design tokens compatible with the current Material 3 API: pixel shape factories use supported `Shape` implementations, typography uses platform font fallbacks until bundled fonts are supplied, the shared `Int.toColor()` adapter converts integer palette tokens to `Color` exactly once at the UI boundary, frame content slots are passed explicitly when modifiers are present, layout metadata uses the foundation `PaddingValues` type, and pixel validation tests use portable Kotlin math, explicit JSON iteration, signed-Int assertions, repository-root discovery, and reference-aware token resolution.

- Centralized design tokens live in `design-system/tokens/` and are consumed by Compose adapters under `ai.mordecai.shell.ui.pixel`. Token parity tests compare JSON RGB against Kotlin ARGB after normalizing JSON to opaque `0xFF` alpha, and error-surface contrast is validated against the 4.5:1 minimum.
- All navigation icons come from a curated pixel catalog (`PixelIconCatalog`) with recorded licenses and accessibility labels; generic repeated Material icons are removed.
- Reusable pixel components support default, focused, pressed, selected, disabled, loading, error, and success states, with 48dp minimum touch targets and screen-reader labels.
- Mordecai and Morticia avatars keep their defining identities across 12 expressions x 16 frames, with manifest-driven 120ms playback shared by Compose and the accessibility overlay. Animation quality is enforced by `scripts/check_avatar_assets.py` (Android `preBuild`) and the generalized `scripts/animation/validate_all.py`, which reject duplicate authored frames (including first/last loop closure), trivial changes, and discontinuous loops for every registered animation.
- Original button and state SVGs are provenance-tracked under `design-system/assets/` and validated by `scripts/check_ui_assets.py` in CI and Android `preBuild`.
- Pixel-art icon assets are additionally validated by `scripts/pixel/validate_pixel_assets.py` to enforce strict `viewBox="0 0 24 24"`, tintable `fill="currentColor"`, raster-free SVG, icon-map parity, recognized licenses, provenance completeness, and accessibility labels.
- The active drawer, top bar, chat bubbles, avatar selector, onboarding actions, confirmation dialog, and accessibility overlay share the same pixel borders, colors, typography, and touch-target rules.
- Engineering inputs use editable pixel fields, while the live terminal and code editor retain their native selection, scrollback, syntax, and keyboard behavior inside pixel frames.
- The active XML settings fallback uses the same Lantern & Iron palette, square panel borders, and 48dp pixel button targets as the Compose shell.
- The main Compose shell keeps one authoritative pixel component import path; duplicate Material import drift is removed.
- The embedded web dashboard uses the same Lantern & Iron CSS variables, square geometry, focus states, and technical charcoal fields. MordePi parity is documented against its actual headless/service interfaces without inventing an unsupported GUI.
- The engineering CLI supports opt-in `--decorated` Lantern & Iron status output on stderr; stdout remains stable JSON for automation, redirection, and machine-readable consumers.
- Pixel art is an aesthetic layered over a serious engineering application: code, terminal, diff, and log surfaces remain quiet, sharp, selectable, and readable.

## Dual assistant avatars

The Android chat and accessibility overlay support two independently persisted assistant identities:

- `mordecai` — the original elderly male character and default profile
- `morticia` — an elderly, silver-haired female counterpart with a dignified, sharp-witted New York character

Both profiles use the same 12-expression vocabulary and lifecycle expression engine. Profile selection does not change providers, credentials, models, permissions or safety policy. Backend discovery and validation are documented in [docs/avatar-dual-profiles.md](docs/avatar-dual-profiles.md).

Morticia's 12-expression set uses `surprised` as the canonical character reference. Every frame preserves the same silver curly hair, reading glasses, sunglasses pushed into the hair, gold earrings and necklace, leopard-print blouse, burgundy cardigan, face proportions, scale and framing.

Both profiles ship cached horizontal sprite sheets for micro-animation: 8 frames for neutral, proud, concerned, unimpressed and sleep; 12 frames for happy, intrigued, thinking, focus and wise-smirk; 16 frames for laughing and surprised. Every sheet frame is distinct. Compose chat and the accessibility overlay play them locally at restrained 120 ms timing, with static rendering when reduced motion disables animation.

For the most capable local deployment path, the intended target remains a rooted Android VM or Linux chroot hosting Termux plus `proot-distro` Ubuntu, so Mordecai can run Linux-hosted AI runtimes such as Whisper and Piper while the Android shell supervises the localhost backend.

The backend hardening pass (`5690385`) fixed StateStore truncation of keyed records (memory/goals/routines are no longer dropped), blocked loopback/private/reserved SSRF destinations even when allowlisted, capped streamed proxy responses with a new `max_response_bytes` setting, moved latency recording off the event loop, and locked the Android shell to loopback-only cleartext (`usesCleartextTraffic=false`, `allowBackup=false`). That commit also added the research-only **Unlock Intelligence** subsystem under `src/mordecai/unlock_intel/` (device profiles with per-field source/confidence, capability profiles, contradiction-aware feasibility; it never modifies a device). Mission evidence, defects, and the device test matrix are tracked in `docs/HARNESS_EXECUTION_STATUS.md`, `docs/HARNESS_DEFECT_REGISTER.md`, and `docs/HARNESS_DEVICE_TEST_MATRIX.md`; anything not actually executed there is marked BLOCKED rather than passed. Follow-up CI evidence: the docs-sync repair passed GitHub Actions on `main` (Documentation Sync Gate and Android Shell Build green; backend suite 161/162 on ubuntu+windows), and the single failure — a test that depended on the live GitHub API — was fixed with a hermetic mock transport plus proxy error-event recording in `SafeHttpClient`. The `mordecai-plugin/` directory contains the Mordecai Engineering plugin for AndroidHarness (plugin id `mordecai-engineering`), which retains the original read-only MCP diagnostics server (health, config, providers, live OpenAPI surface, policy audits + executed SSRF probe, logs/latency, repo test state, device/APK inventory, evidence-cited repair plan) plus its skills — designed so no check is ever reported as passed unless it actually ran (see `mordecai-plugin/README.md`). The engineering core backing it lives in `src/mordecai/engineering/`, organized into domain subpackages (`core/`, `coding/`, `repository/`, `execution/`, `apk/`, `orchestration/`, `persistence/`, `security/`, `verification/`, `workers/`) with compatibility shims preserving the legacy flat import paths. Backend settings (`mordecai.config`) support both pydantic v2 (CI, desktop installs) and pydantic v1 (the current on-device Android/Termux environment) through a version-dispatching module. CI status and per-phase evidence for the engineering-platform build-out are tracked in `docs/plugin/MASTER_IMPLEMENTATION_CHECKLIST.md`.

## Remediation status

The Python backend now has a centralized encrypted credential store backed by Fernet ciphertext in app data, migration from legacy secret `.env` keys, redaction helpers and secret-safe credential status reporting. Android provider credentials remain protected by the existing Android Keystore AES-GCM implementation. Credential rotation, Unicode, shell-metacharacter and ciphertext checks are covered by tests; physical Android Keystore and live secret-leakage acceptance remain external.

The runtime package API reports host-visible executables through `/api/v1/packages/catalog` and `/api/v1/packages/{name}`. This is discovery only: the install route requires runtime mutation authorization and a strict JSON boolean `approved` field, then reports approval/availability/block status without installing anything because no compatible package repository is configured. Credential status reports encrypted-store presence without returning secret values.

Execution isolation now exposes a machine-readable `strongly_isolated` capability predicate and a policy gate that rejects strong-isolation requests under restricted or weak backends. Linux namespace, Windows process/resource and physical Android isolation claims still require host-executed evidence.

When namespace wrapping is enabled and available, bubblewrap and nsjail use the individual command's network request, subject to the policy ceiling, to select their network namespace. The non-namespace fallback does not enforce network isolation; these wrapper settings have not yet been verified on a live Linux host.

Self-improvement changes are confined to the configured workspace, with policy checks repeated on apply and rollback. Backups record newly created paths and are saved before live writes, so interrupted applications remain rollbackable; legacy records without creation metadata fail closed if a backup is missing. Workspace copies are not security sandboxes: candidate tests fail closed until a verified strong-isolation backend is available. Current bubblewrap and nsjail configurations do not meet that requirement.

Coding tasks now use a canonical persisted state lifecycle with validated transitions and legacy status migration. On registry startup, interrupted execution/testing/repair/review/verification tasks are checkpointed as paused and receive a recovery event. Completed steps and evidence are retained; an explicit resume re-drives any in-progress step. That replay is at-least-once for arbitrary tool side effects, not an exactly-once guarantee.

New task completions require unchanged checkpointed verification records; the verifier's approval records their digest. Existing completed checkpoints retain their legacy approval format and are not retroactively digest-bound.

The coding-agent loop exposes registry-backed, permission-gated repository trees, bounded multi-file reads, relevance-ranked source context with citations, literal search across bounded documentation files, dependency inspection for PEP 621 `pyproject.toml`, npm `package.json`, and root `requirements*.txt` manifests, literal reference search, file metadata, project-type detection, sandbox capability reporting, symbol lookup, read-only Git status/diff/log/branch inspection, command execution, diff preview and rollback. Context retrieval is capped by a character budget; documentation search scans no more than 100 indexed documentation files, reads at most 64,000 characters per file, and returns at most 20 snippets. Dependency inspection reads at most 12 manifests of 256,000 bytes each, returns at most 20 dependencies, and reports unsupported formats or unresolved directives; it does not install or resolve packages. Git inspection uses fixed, shell-free arguments through the sandbox with a timeout of at most 10 seconds, disabled network/global Git configuration, and bounded output; the diff includes staged and unstaged changes relative to `HEAD`. Read tools remain workspace-confined; unsupported registered tools are hidden until their handlers and authorization paths are implemented. File changes remain snapshot-backed and workspace-confined.

Single-file inspection reads at most 80,001 bytes and returns at most 20,000 decoded characters. Its truncation flag also reports unexamined input, including malformed UTF-8 that would otherwise be discarded during decoding.
Multi-file inspection reads at most 16,001 bytes per file and documentation search at most 256,001 bytes per file; their existing character limits still apply. Incomplete reads are reported as truncated.

Indexed source search and repository-context selection re-resolve indexed paths within the workspace and reject files that have grown beyond 512,000 bytes. Read failures are surfaced rather than silently omitted. These path checks are not race-free against concurrent filesystem replacement.
The separate context engine applies the same checks to symbol snippets and changed-file paths; relative changed-file paths are resolved from the workspace.
Coding-agent diff previews recheck that each snapshot still resolves to its original workspace path before reading it; this check does not eliminate concurrent filesystem replacement races.
Coding-agent file mutations and snapshot operations reject leaf symlinks before resolution, including dangling links. Workspace-contained parent symlinks remain allowed; these checks are not race-free against concurrent filesystem replacement.

The Android Files screen applies the same workspace boundary to reads and writes using canonical path-component checks; absolute paths, traversal, and symlink escapes are rejected. Files are loaded explicitly after the initial workspace load, avoiding replacement of editor text while changing the filename. The focused JVM regression tests passed in CI run `49437905400`; a later local Android test/build passed using a JAXB override, while device acceptance remains separate.

Provider tool schemas now come from the engineering tool registry, and each specialist is offered only tools with implemented loop handlers allowed by its role and task permissions. Registry entries without a live handler are not advertised to the model.

Engineering task transitions now use one validated lifecycle boundary. Only the verifier role can transition a task to `completed`, so operator status updates cannot bypass the verification path. Task state and API status stay aligned, interrupted work is persisted as paused for explicit resumption, terminal states cannot be restarted by ordinary execution, and duplicate submissions reuse the persisted task. Task event records preserve specialist identity across restart. These software controls do not establish independent verifier process/provider acceptance.

Coding specialists now receive tool permissions from one registry-derived toolset. Read/write/command authorization is enforced before agent-loop dispatch, and verifier identities reject write tools.

Snapshot rollback now records whether files exist after an agent operation. Deletions restore the original bytes when unchanged, and externally recreated or replaced files trigger explicit conflicts instead of overwrite.

Verification records now distinguish syntax, static analysis, discovery, execution, integration, build, device install/runtime and independent review. Completion evidence carries task/source/command/timing/output/executor/environment fields rather than model-only assertions.

The Android shell has a live API 35 emulator usability audit and remediation package in `docs/audit/EMULATOR_USABILITY_AUDIT.md`, `docs/audit/UX_REMEDIATION_TRACKER.md`, and `docs/audit/EMULATOR_VALIDATION_REPORT.md`. The current design and onboarding specifications are in `docs/design/MORDECAI_DESIGN_SYSTEM.md` and `docs/design/ONBOARDING_EXPERIENCE.md`. The verified small-screen remediation makes all Compose destinations reachable through a scrollable drawer and provides a centralized dark technical theme; native runtime, inference, signed updater and physical-device acceptance remain separately gated.

Mordecai now includes evidence-backed Termux capability surfaces: a central execution router, app-sandbox terminal sessions, a terminal hardline, architecture-aware package discovery, maintained Sora/Termux terminal components, Android battery/network/sensor/audio/clipboard/vibration/TTS/notification capabilities and operator-visible approval boundaries. Native package installation, a packaged Linux/Python runtime, desktop/X11, real local inference and physical two-device acceptance remain blocked until independently executed evidence exists.

The current `main` implementation includes typed execution backends, a central router, persisted runtime lifecycle contracts, app-sandbox terminal sessions, maintained Sora source editing, maintained Termux terminal emulation, Compose onboarding and workstation navigation, QR/manual challenge-response device pairing, versioned device/task/terminal APIs and secret-gated signed release tooling. Native packaged Python runtime installation, real on-device inference, signed production secrets, live two-device TLS/physical-device acceptance and independent specialist execution are still blocked until evidence exists.

The nuclear transformation branches have completed Stage Zero and implementation checkpoints for P0/P1 Android surfaces. An evidence review of official Android AI samples, Android skills and mobile-agent projects added explicit Android-development guidance plus AndroidHarness/Andee-inspired archive, source-update, permission, credential, resumable-job and device-evidence boundaries. Mordecai does not copy upstream code, does not expose unauthenticated LAN command sockets, and does not treat model-only prompts or provider catalogs as security or inference success. The Android shell now includes P0/P1 runtime-provisioning infrastructure with explicit lifecycle states, app-private versioned storage, resumable HTTPS staging, SHA-256 and signature-hook verification, staged extraction, active-version switching and rollback evidence. It also preserves the existing Termux/proot fallback. This infrastructure is not evidence that a native Android Python backend exists: there is currently no packaged Chaquopy or standalone CPython backend, so native provisioning reports that fact and remains BLOCKED until a real compatible bundle is supplied. Provider credentials no longer use plaintext Android SharedPreferences keys or raw heredoc interpolation: Android provider secrets use AES-GCM ciphertext protected by the Android Keystore, legacy values migrate out of plaintext preferences, Pydantic secret fields are excluded from representations, and provider arguments are passed as encoded values. This is not yet standalone runtime or real-inference acceptance.


Remote worker infrastructure now includes LAN discovery, challenge-response pairing, scoped bearer auth, nonce replay protection, persistent task ownership, bounded event polling, certificate pinning support and HTTP revoke. AndroidHarness MCP exposes exact discovery/pair/status/submit/cancel/revoke contracts; real two-machine TLS acceptance remains an external gate.


Cross-platform Android tooling tests are hermetic: missing-ADB behavior is tested with SDK variables cleared and executable discovery patched, so GitHub runner platform-tools do not make the negative test environment-dependent.


The live remediation completed AndroidHarness manifest/skill compatibility, Android adb lifecycle tools, challenge-response worker pairing, task ownership/idempotency, execution backend discovery and immutable specialist identities. It also added typed verification/provider contracts and dedicated MCP tools. Verified evidence includes 305 Python tests, 16 MCP tests, documentation sync, package build, CI and a live API 35 emulator lifecycle smoke. The emulator is verified for install, launch, permissions, settings, adb reverse, backend Start/Refresh/Stop controls and `/health`; real attached-device hardware and two-machine remote-worker acceptance remain explicitly gated in [docs/audit/CURRENT_STATUS.md](docs/audit/CURRENT_STATUS.md).

## Canonical audit status

Current implementation evidence and release verdict are consolidated in [docs/audit/CURRENT_STATUS.md](docs/audit/CURRENT_STATUS.md), with the machine-readable source of truth at [docs/audit/CURRENT_STATUS.json](docs/audit/CURRENT_STATUS.json). Older audit, roadmap and test-count documents are historical snapshots and must not override that canonical state.

The active multi-phase transformation checklist, including current execution evidence and the next bounded task, is [docs/transformation/MASTER_EXECUTION_CHECKLIST.md](docs/transformation/MASTER_EXECUTION_CHECKLIST.md).

The commit-scoped source inventory, checked component dependency graph, and runtime architecture are documented in [REPOSITORY_INVENTORY.md](docs/transformation/REPOSITORY_INVENTORY.md), [DEPENDENCY_GRAPH.md](docs/transformation/DEPENDENCY_GRAPH.md), and [RUNTIME_ARCHITECTURE.md](docs/transformation/RUNTIME_ARCHITECTURE.md). These documents distinguish source-checked relationships from heuristic index output and external acceptance evidence.

## Project hygiene

- `CHANGELOG.md` tracks notable repository changes.
- `README.md`, `docs/`, and `.github/copilot-instructions.md` are treated as first-class project surfaces and must be updated with implementation and workflow changes.
- CI now includes a documentation sync gate that fails when implementation changes are pushed without the changelog and required docs updates.
- The Android CI job runs JVM unit tests before assembling the debug APK. Robolectric runtime artifacts use Maven Central's `repo.maven.apache.org` endpoint to avoid rate-limited `repo1.maven.org` fetches. Debug Smoke captures pytest, app-import and Gradle output, then uploads its bundle even when an earlier check fails.
- Recent CI workflow fixes also require matching README, changelog, and docs updates even when the code change is only in `.github/`, including the Android shell rolling-release publication path handling.

## What is implemented

- Repository graph integration now provides bounded blast-radius analysis, heuristic edge confidence and `[cite:path:start-end]` context provenance; a persistent global engineering stop switch blocks task and coding-loop execution until explicitly cleared. Proofbench-inspired evidence and stop concepts are implemented independently under Mordecai policy, repo2graph patterns use its MIT-licensed design only, OpenBot remains a noncommercial design reference, and ZilongAI remains closed-source/no-reuse.
- Mobile security integration now includes session/device/lease/tool/argument-bound approvals, strictest-wins policy decisions, named resource leases, origin/file-authorized browser targets and workspace-confined APKtool decode/build/search. No upstream exploit, arbitrary shell, firmware mutation or unlicensed source was adopted.
- Cross-repository safety integration now includes deterministic scoped retrieval with evidence and explicit abstention, hashed scoped API-key/temporary-grant/audit primitives, bounded raw-email normalization and thread hints, policy-gated explicit-file Git commits with provenance trailers and expected-head checks, persisted argument-bound approvals, and voice defaults that require foreground consent and do not auto-execute. CallCue interview/overlay/system-audio behavior, OmniHarness broad authority, Botroom unrestricted computer control, IdentityHub plaintext refresh patterns, arbitrary repository hooks, and manufacturing operational instructions were not adopted.
- The engineering catalogue now supports local bounded search and filters for category, disposition, license status, Android compatibility and offline capability. Bundled/user/project skills are fail-closed against oversized or explicitly unsafe policy-bypass, secret-exfiltration, destructive-command and prompt-injection patterns. Dashboard dynamic values are HTML-escaped, and request latency/audit correlation accepts only bounded alphanumeric request-ID headers. This adapts catalog, skill-supply-chain and UI-safety patterns from the reviewed ecosystem/Maarifa sources; it does not adopt Maarifa's Django/PostgreSQL stack, PWA claims, browser-memory drafts or hosted-agent roadmap.
- Device vulnerability intelligence fingerprints exact model/codename, build/patch/kernel/OEM/recovery/security state and matches supplied public advisory evidence with confirmed/likely/potential/not-affected/unknown confidence. Root feasibility alternatives group Shizuku/ADB and recovery/firmware options independently. Read-only NVD lookup and exact-device assessment APIs/MCP tools are included; no payload execution or autonomous exploitation is supported.
- Device Intelligence & Privilege Engineering (DIPE) integrates device fingerprinting, root discovery, vulnerability evidence, capability references and workspace-confined APK structural analysis into a provenance-backed report. DIPE reports are exposed through the API and Android shell; static APK counts and manifest observations do not establish exploitability or runtime behavior.
- DIPE reports include investigation steps derived from missing evidence. NVD lookup requires an explicit `opt_in=true` on `/api/android/vulnerability/cve/{CVE-ID}` and uses the configured safe proxy and allowlist; only the CVE ID is sent. The lookup returns references, not verified device applicability. Invalid advisory records are rejected instead of silently discarded. Device-wide online research, comprehensive reverse engineering and physical-device validation are not yet implemented.
- `POST /api/android/apktool/method-context` provides read-only Smali method text, source line numbers and invocation instructions for a selected decoded-project file and exact method signature. Files are limited to 256 KiB and methods to 64 KiB; the endpoint does not execute, rename, or send code to a model.
- `POST /api/android/apktool/inspect` summarizes decoded-manifest permissions, components and explicitly declared settings. Missing attributes remain unknown rather than being treated as effective device settings.
- APK search and metadata inspection reject file targets resolving outside the decoded project and report read failures; concurrent filesystem replacement is not covered by this path check.
- Android command and wake recognition discard callbacks from stopped or replaced recognizers; wake detection is delivered once per recognition cycle. This does not cancel an already submitted backend command.
- Root operation execution now has typed device-bound contracts, durable operation journaling, procedure registry/preflight, exact authorization binding, SHA-256 artifact verification, Platform Tools/serial discovery and MCP/read-only UI status. Mutating adapters remain disabled until physical procedure validation; exploit payload execution and arbitrary shell/partition writes remain prohibited.
- Root acquisition now uses an evidence-backed discovery engine spanning manufacturer unlock policy, fastboot, established root solutions, recovery, firmware, vulnerability intelligence and existing root state. Assessments distinguish verified compatible, likely compatible, possible/unverified, incompatible, unavailable and missing-evidence states, integrate with onboarding/Devices, require individual expiring consent for consequential operations and use hash-chained audit records. Mutation remains fail-closed and exploit payload execution, flashing and bootloader changes are prohibited. It remains usable without root, requires an explicit confirmation dialog before privileged workflows, and never downloads or executes exploit payloads or performs destructive mutations.
- Samsung Galaxy reference integration now includes executable read-only exact-build and privileged-surface lookups for SM-A507FN/A507FNXXS7DWD1, DeX UID-2000/Shizuku status, DirtyInit exploit provenance and A50s recovery boundaries, source/licensing boundaries for DeX Advanced, DirtyInit and the A50s root repository, and explicit no-payload/no-flashing rules. DeX concepts remain UID-2000/Shizuku diagnostics only; init/kernel exploits and bootloader/Odin/GSI/ROM mutation workflows remain blocked.
- Centralized engineering task permissions intersect global settings with per-task grants and persist them in checkpoints; file writes, commands and paid providers remain opt-in and direct tool calls enforce the same limits. The unified-diff patch engine validates context and line counts, rejects workspace escapes and symlinks, supports creation/deletion, and prevents partial multi-file application. Project-aware verification discovers Python, Gradle, JavaScript, Rust, Go and CMake commands. Sandbox execution now streams bounded output and terminates Unix process groups or Windows process trees on timeout. Runtime caches reset together, the dashboard exposes persisted coding-task summaries, and loopback remote workers support HMAC bearer scopes, nonce replay protection, revoke, task status/checkpoints and persistent client state. Two-device TLS acceptance and physical Android-device acceptance remain separately gated until infrastructure and SDK evidence are available.
- Sandbox status recognizes only the `bwrap` and `nsjail` execution backends, not `unshare` alone; bubblewrap does not claim process isolation because the current invocation does not create a PID namespace. Binary presence does not prove a backend works on the current device.
- Engineering knowledge deduplication is scoped to the record's project; explicitly searching or exporting the empty project no longer selects every project. Existing unscoped-hash records remain readable and deduplicate within their original project. Search results include matched query tokens alongside lexical and hashed-vector scores; these are not calibrated semantic confidence.
- Chat uses an `AgentOrchestrator`, a shared `ConversationSessionManager`, and a `ModelGateway` exposing the provider catalog's `ModelCapability` records. Existing chat and policy contracts remain in place; independent text sessions and a chat-to-coding-agent connection are not implemented.
- FastAPI dashboard and API surface for chat, status, policy, memory, git state, outbound fetches, web search, GitHub search, runtime events, proxy logs, and self-improvement candidates
- Structured long-term memory for preferences, projects, tasks, facts, contacts, and episodic context, with explicit save/search endpoints and retrieval-backed chat context construction
- Structured planning and agent execution on top of the tool registry, with plan generation, tool execution, and context assembly from both memory retrieval and the latest Android perception snapshot
- Operator-facing dashboard surfaces for live perception state, planner inspection/execution, and active voice-session inspection and event injection
- Planner history is now persisted and operator-visible through the dashboard and API, with per-record selection in the dashboard for full inspection after the latest response scrolls away, while the permanent avatar remains part of the operator surface
- Formal Mordecai identity with wake words and personality modes
- Policy engine that protects core safety files and execution surfaces, blocks destructive shell patterns, and enforces an outbound domain allowlist
- Outbound policy now also blocks commerce/checkout endpoints and personal-data exfiltration patterns, even on otherwise allowlisted hosts
- Safe HTTP client with per-minute request throttling and request logging
- Policy-gated home automation tools for Home Assistant and direct Philips Hue, with explicit backend config, allowlisted lights/scenes only, and normalized entity/scene records exposed through the shared tool execution surface
- Git integration for local backups and optional pushes
- Self-improvement manager that stages file changes in a sandbox workspace, runs tests there, supports rollback, previews diffs, and only applies candidates whose tests passed
- Self-improvement perimeter with protected-path enforcement, hidden-persistence diff filters, sandboxed test gating, and rollback snapshots
- Resource watchdog that reports CPU and memory usage
- Android control hooks through `adb` for safe allowlisted actions when explicitly enabled
- Direct Android screen injection for `tap`, `swipe`, and `type` is now policy-blocked so Mordecai cannot automate purchases or enter personal/payment data into arbitrary apps
- Structured Android perception ingestion for app package, activity, visible text, clickable actions, clipboard hints, notifications, and parsed accessibility UI dumps so planning can reason over current screen context
- Perception snapshots now also preserve focused-node metadata and notification action metadata when the shell producer can collect them
- Canonical architecture foundations for a unified tool registry, replaceable provider contracts, and an observable event bus in `mordecai_core/`
- Structured tool execution engine with runtime context, permission checks, validation, retries, timeouts, cooperative cancellation, and execution telemetry
- Developer trace and capability surfaces for provider routing, tool policy metadata, and runtime event inspection
- Formal runtime contract exports for providers and tools through `/api/runtime/provider-registry`, `/api/runtime/tool-manifest`, and `python -m mordecai.runtime_contracts`
- Persisted execution history and an operator-facing dashboard tool runner for direct invocation of registered tools
- Phase 1 Termux installer and lifecycle scripts for portable Mode A deployment under `$HOME/mordecai`
- AndroidHarness parity now includes skill discovery with bundled/user/project precedence, live OpenAI-compatible key rotation with failed-key cooldown, custom provider headers, measured Ollama/OpenAI model-catalog discovery, hash-pinned local plugin trust, traversal-safe approval-gated ZIP plugin installation, approved MCP path resolution and stdio/HTTP MCP primitives. Native GGUF/Vulkan inference, remote marketplace/live third-party installation, production signing and physical plugin-manager acceptance remain evidence-gated; AndroidHarness FULL_ACCESS and silent-install patterns are not adopted.
- Eleven-repository source audit now informs Android SAF file access, capability/task facades, recovery/compatibility matrices and remote TLS/mTLS boundaries. SAF open/save is user-selected and policy-bounded; no upstream exploit payload, raw storage dependency or destructive firmware workflow was adopted.
- Native Android shell app with a Material 3 Compose dashboard (Home, Chat, Code, Models, Tools, Plugins, History, Settings), foreground supervision service, wake-phrase listening, real backend/engineering controls, Termux command bridge, and root-gated advanced mode controls
- Android launcher icon uses the supplied `assets/icon.png` image for both regular and round app icons.
- The Android Files screen confines local reads and writes through a canonical, component-aware workspace resolver; absolute paths, traversal, and symlinks escaping the workspace are rejected.
- The Android shell now includes a first-run welcome screen, explicit permission review popups, and a settings cog that opens a dedicated in-app settings screen with a permissions/status summary plus cloud/local AI provider controls, so shell setup stays guided instead of exposing all operator controls at launch
- The Android shell voice and settings Kotlin surfaces are kept aligned with CI compile validation, including explicit wake-phrase callback wiring, single-source partial transcript handling, and a single settings companion block for AI profile preferences
- The Android shell architecture docs now include `docs/android-shell-refactor-plan.md`, which records the proposed `ShellCoordinator` and `StartupOrchestrator` split, the duplicated voice-session responsibilities across the shell services, and the smallest safe extraction path
- The Android shell now shares one `VoiceSessionController` between the foreground service and accessibility overlay path, separates backend HTTP transport from Termux runtime command dispatch behind a temporary `BackendSupervisor` facade, and now also ships a real `ShellCoordinator`, `ShellState`, and `StartupOrchestrator` so Android shell surfaces consume one shared runtime/status snapshot instead of recomputing state independently
- Android shell voice command loop with wake phrase, speech capture, backend chat dispatch, spoken replies, notification action entrypoint, and quick-settings tile activation
- Android shell now streams continuous accessibility-derived perception snapshots and wake/command transcript events into the localhost backend so planning and memory can use live device context instead of only manual API posts
- Android shell accessibility service with lock-screen overlay feedback, accessibility onboarding actions, and overlay-backed voice command delegation
- Accessibility overlay now supports a restricted local action set for back, home, notifications, quick settings, recents, and a center-screen tap without bypassing the backend policy surface
- Accessibility overlay now renders as a compact top-corner card so lock-screen feedback stays visible without covering a large part of the phone screen
- Android shell accessibility resource config now uses the platform-correct `android:accessibilityFlags` attribute so CI Android resource linking succeeds
- Android shell release publication now resolves the downloaded artifact path dynamically before invoking `gh release create`, so the rolling `android-shell-latest` asset survives artifact-directory nesting in GitHub Actions
- Permanent avatar system with immutable old-man emotion frames, asset-driven SVG discovery, backend emotion selection, and dashboard rendering
- Local dashboard memory browser for recent conversation inspection, plus API-visible long-term memory records and ranked retrieval for assistant context reuse
- Persisted long-term goals and daily routines surfaced through API and dashboard panels
- Local model registry is now exposed through the runtime API and capabilities dashboard, including Whisper, Piper, cloud, Ollama, `llama.cpp`, and `llamafile` chat profiles
- The Compose Models screen now manages existing local-model catalog bundles/assets, app-private installed-version metadata, storage checks, active-profile protection/removal, resumable cancellation-aware downloads with supplied SHA-256 verification, routing preferences, and measured provider/model health diagnostics. Model weights are not embedded in the APK; catalog entries without real hashes are reported as checksum-unverified rather than treated as verified.
- Voice runtime APIs now support local engine discovery, Piper-based speech synthesis, and Whisper CLI transcription with explicit error reporting when binaries or model files are missing
- Background voice sessions now support wake-word detection, streaming partial/final transcript events, interruption handling, planner-backed command execution, and persisted session state through `/api/voice/sessions`
- The dashboard now exposes those voice sessions directly so operators can start sessions, inspect active state, and inject transcript events without leaving the console
- Voice ecosystem discovery is now exposed through `GET /api/voice/catalog` and the dashboard, with categorized open-source repositories spanning TTS, cloning, ASR, pipelines, training toolkits, enhancement, and multimodal audio research
- Voice catalog discovery now supports filtering by query, category, runtime fit, and runtime-supported status so operators can narrow the ecosystem view to phone-safe or currently integrated stacks
- The dashboard model installer now shows bundle metadata and supports explicit approval acknowledgement for gated voice bundles before install
- The dashboard now includes operator-facing transcription controls so local audio files can be run through `whisper`, `whisper.cpp`, or `sherpa-onnx` directly from the console
- Mode B rooted shell automation for Galaxy S10e reference device, with two-tier control: Magisk-based input injection and settings queries, plus custom TWRP recovery tree integration for boot-time state capture and device verification
- Mode B API endpoints for rooted actions: input tap/swipe, property queries, settings get, dumpsys battery/display, and process queries, all gated behind `enable_mode_b=True` configuration and policy enforcement
- Mode B recovery state API queries boot-time device state including bootloader status, ROM fingerprint, system-as-root detection, and Magisk presence
- Mode B comprehensive documentation at `docs/mode-b-automation.md` covering two-tier architecture, safe defaults, operational checklists, and custom device tree build instructions for S10e

## Advanced engineering subsystem (Phases 1–12)

Mordecai's advanced software-engineering platform lives in
`src/mordecai/engineering/` — a **stdlib-only** subsystem (works on the phone
and in CI with no new dependencies): a 208-resource vetted catalogue
(`resources.json`, licence/disposition rules enforced by
`scripts/audit_resources.py`), incremental repository intelligence
(symbols/imports/call graphs, test mapping, change impact, budgeted context
selection), a specialist-role coding workflow with evidence gates and an
8-stage repair cycle, model-independent routing that **never silently selects
a paid provider**, SQLite-backed hybrid memory, an argv-allowlisted sandboxed
runner with secret redaction and audit logging, levelled verification
(collection ≠ execution), a plugin-contract checker, and propose-only
continuous discovery. Providers can also be **executed** for real
(stdlib HTTP health probes + chat with classified errors, bounded retry,
and fallback reporting — never silent-paid), coding tasks checkpoint to
disk and resume after interruption without re-running completed steps,
and repository intelligence covers C/C++/C#/Swift/SQL/Go/Rust/TS in
addition to Python/Kotlin/Java. It also adds focus-aware repository ranking,
in-loop file snapshots with unified-diff and rollback tools, persisted
task forking without bypassing workspace, sandbox, approval, or evidence gates,
Continue-style context-provider composition over repository symbols/dependencies/tests,
explicit provider tool/stream/vision capability declarations instead of URL-based assumptions,
deterministic task branches, titles, progress, overall duration limits, keep-alive metadata,
and agent-session IDs,
session-keyed conversation history, fail-closed namespace requirements,
immutable task snapshots, per-tool MCP validation, worker auth primitives, and
real Android toolchain discovery/Gradle/APK operations with explicit environment evidence, restart-safe task snapshots, real
pytest/compile verification evidence, and a hardened AndroidHarness MCP
transport. Task completion requires persisted, task-linked successful execution
or build evidence from the verifier; collection-only, failed, timed-out, and
foreign-task records do not authorize completion. Legacy completed checkpoints
without valid evidence are downgraded to blocked with an audit entry. Samsung
exact-build references are read-only: model/build catalog matches,
root/bootloader fields remain separate, and no exploit payload or partition mutation
is executed. Remote-worker pairing and physical-device acceptance remain
explicitly blocked until their infrastructure is available. Read-only APIs are exposed under `/api/engineering/*`
and a CLI via `python -m mordecai.engineering` (packaging shape — including
the quoted `mordecai.engineering` package-data key for `resources.json` — is
regression-tested; the subsystem also imports cleanly on Windows where
unix-only modules such as `resource` are absent), and Brooklyn/New York
Qwen3-TTS VoiceDesign voice profiles (male/female × authentic/general/
classic, Apache-2.0; Kokoro-82M as phone-class alternative — accents are
steered, never guaranteed, and the 1.7B engine is server/quantized-host
class while Piper stays on-phone). Full architecture, integration
decisions, and honest limitations: [docs/advanced-engineering.md](docs/advanced-engineering.md).

## Clean-Build Configuration

- Coding writes require `MORDECAI_ENABLE_CODING_WRITES=true`; the default is false.
- Ollama configuration is explicitly declared in `Settings` with `MORDECAI_OLLAMA_BASE_URL` and `MORDECAI_OLLAMA_MODEL` support.
- Local `llama.cpp` inference runs only after its profile is selected and requires `llama-cli` on `PATH` plus the GGUF file in the models directory. The one-shot command runs offline; `MORDECAI_LOCAL_MODEL_TIMEOUT_SECONDS` (default `300`) and `MORDECAI_LOCAL_MODEL_MAX_OUTPUT_TOKENS` (default `512`) bound execution.

## Reliability and Security

- Self-improvement test execution now includes comprehensive error handling, timeouts, and detailed failure reporting
- State store uses atomic file operations and now raises explicit failures when persistence or state reads break
- Long-term memory remains operator-visible and stored in explicit state files instead of hidden prompt-only context, so remembered preferences and project context can be inspected, searched, and audited
- Planner and voice-session state are also explicit and inspectable: perception snapshots, generated plans, and background voice session status are surfaced through typed APIs rather than hidden in transient prompt glue
- Policy engine uses immutable collections to prevent runtime tampering
- Configuration validation detects incomplete optional configs and logs warnings
- Exception handling preserves system interrupts for graceful shutdown
- Git operations handle binary output and encoding errors gracefully
- Runtime composition now resolves through a dedicated bootstrap module so the core execution layer no longer depends on the FastAPI entrypoint for wiring

## Release engineering

- Release publication (`.github/workflows/release.yml`) is gated on four checks: CI must be green for the target commit, `scripts/check_docs_sync.py` must pass, the release manifest Ed25519 signature must be verified before publishing, and publication requires manual approval in a `production` environment.
- APK integrity is verified before installation prompts: SHA-256 hash, single signing-certificate fingerprint, package name, version code/name all checked against the signed release manifest.
- Standalone runtime archive signatures use functional Ed25519 verification (`java.security.Signature("Ed25519")`) via `Ed25519RuntimeSignatureVerifier`, wired into both `UpdateManager` and `RuntimeInstaller`. Fail-closed when the build-time key is absent.
- API keys are no longer exported as plaintext environment variables into the backend runtime; they are written to the app-private `.env` (mode 600) and read via pydantic-settings `env_file`. `MORDECAI_OPENAI_API_KEY_B64` remains the ephemeral transport from `TermuxCommandClient` to `start.sh`, decoded and persisted to `.env` without shell interpolation.

## Local model management

- `ModelProfile` tracks `version`, `installed_at`, and `checksum_sha256` so installed model versions are visible and auditable.
- `LocalModelRegistry.mark_installed()` records installation metadata after a successful asset download; `installed_models()` lists profiles with a recorded version.
- `ManagedModelAsset` carries an optional `version` field, populated for known assets (piper 1.0.0, silero VAD 6.2.0). The install path records `asset.version` instead of a hardcoded placeholder.
- `SafeHttpClient.download_file()` and `LocalModelService.install()` support `DownloadProgress` with per-chunk byte tracking, cancellation support, and temp-file cleanup on cancel or error.

## Strategic direction

- Mordecai is being positioned as an Android-native control layer for supported Android phones, not a generic chat app.
- The strongest differentiation is hardware integration, device automation, controller and HID workflows, and hybrid local/cloud AI routing.
- Architectural growth is anchored on modular interfaces, execution observability, and progressive permission unlocking.

## Project layout

```text
docs/
android/
android-shell/
sandbox/
mordecai_core/
self_mod/
net_proxy/
voice/
providers/
src/mordecai/
  agent.py
  android_control.py
  config.py
  dashboard.py
  git_tools.py
  main.py
  models.py
  policy.py
  providers.py
  proxy.py
  self_improvement.py
  store.py
  voice.py
  watchdog.py
prompts/system_prompt.txt
scripts/proot-setup.sh
scripts/first_boot.sh
scripts/start.sh
scripts/stop.sh
scripts/start_server.ps1
scripts/termux_boot.sh
scripts/update.sh
tests/
```

## Canonical repo structure

- `docs/` holds high-level architecture, persona, and device setup guidance.
- `android/` is reserved for device-specific operating-system and control notes.
- `android-shell/` contains the native Android app shell that supervises the portable localhost backend.
- `sandbox/` contains compatibility wrappers and Linux bootstrap notes for Termux and proot.
- `mordecai_core/` defines the logical home of the AI runtime while the packaged implementation remains in `src/mordecai/`.
- `providers/` holds concrete tool-provider implementations that bind safe runtime services into the unified execution engine.
- `self_mod/` documents the self-improvement subsystem and its guardrails.
- `net_proxy/` captures the safe internet boundary and its configuration model.
- `voice/` defines the wake-word, STT, and TTS expansion surface.
- `scripts/` contains the supported Phase 1 installer and lifecycle entry points.

## Architecture priorities

- Unified tool registry: self-describing tools with stable contracts and explicit permission requirements.
- Tool execution engine: registry-backed execution IDs, structured failures, retries, and timeout boundaries.
- High-risk execution providers: shell and accessibility-class tooling now share the same permission, sandbox, and failure taxonomy.
- Event bus: observable execution flow and loose coupling between runtime subsystems.
- Replaceable provider layer: cloud and local providers routed behind stable contracts and a declared capability matrix.
- Reliable Android integration: progressive permissions, defensive automation, and OEM-fragility isolation.
- Structured runtime context: execution metadata, provider state, permission state, and device state travel through a typed execution surface instead of ad hoc dictionaries.
- Developer observability: runtime trace and capability inspection are exposed through the API and dashboard for debugging-first operation.
- Operator control surface: the dashboard can invoke registered tools directly and review persisted execution history across restarts.

## Quick start

1. Create or reuse the workspace virtual environment.
2. Install the project in editable mode:

```powershell
python -m pip install -e .[dev]
```

3. Copy `.env.example` to `.env` and fill in any optional values.
4. Start the API:

```powershell
./scripts/start_server.ps1
```

5. Open `http://127.0.0.1:8000`.

## Android shell build

The repository now includes a checked-in Gradle wrapper, so the native shell can be built from a clean checkout without a system Gradle install.

### ARM64 fallback (Termux + proot-distro)

On ARM64 Android devices where the native SDK only ships x86-64
build-tools, use
[alwansan/android-builder-mcp](https://github.com/alwansan/android-builder-mcp)
as the recommended fallback. It wraps the full Gradle-to-APK flow behind
MCP tools, including a Box64 aapt2 wrapper (`build_apk`, `fix_aapt2`,
`doctor`, `diagnose_build`). Install is opt-in and modifies the device
toolchain:

```bash
curl -fsSL https://raw.githubusercontent.com/alwansan/android-builder-mcp/main/install.sh | bash
```

It is a separate MCP server, not embedded in the Mordecai APK. Use it
when `scripts/build_android_apk.sh` reports an AAPT2/native-platform
blocker.

### Guided local build (recommended)

Use `scripts/build_android_apk.sh` for a guarded build that validates
the toolchain before invoking Gradle:

```bash
# Validate toolchain, run unit tests, then assemble debug APK
./scripts/build_android_apk.sh all

# Run unit tests only
./scripts/build_android_apk.sh test

# Assemble debug APK only
./scripts/build_android_apk.sh assemble
```

### Manual Gradle build

1. Install JDK 17.
2. Install Android SDK platform 35, build-tools 35.0.0, and platform-tools.
3. Set `ANDROID_SDK_ROOT` or open the project in Android Studio.
4. Build the debug APK:

```powershell
.\gradlew.bat :android-shell:assembleDebug
```

On Unix-like shells:

```bash
./gradlew :android-shell:assembleDebug
```

The output APK is written under `android-shell/build/outputs/apk/debug/`.

### Java 17 MCP Bridge (standalone diagnostics service)

A standalone Java 17 MCP bridge lives under `mcp-java/` (outside
`settings.gradle.kts`, so it never enters the Android APK dependency
graph). It uses FastMCP4J 0.5.0-beta on MCP Java SDK 2.0.1 and exposes
read-only diagnostics tools over MCP stdio:

```bash
cd mcp-java
./gradlew compileJava
./gradlew test
./gradlew run
```

Verify with MCP Inspector:

```bash
npx @modelcontextprotocol/inspector
```

Tools exposed: `mordecai_health`, `mordecai_toolchain_detect`,
`mordecai_android_project_detect`, `android_gradle_build`,
`android_gradle_test`. All network access is loopback-only by default.

The Java bridge is a separate diagnostic service. It does not replace
the Python MCP server (`mordecai-plugin/mcp/server.py`), which remains
the authoritative MCP implementation for AndroidHarness plugin
registration. No MCP dependency is added to the APK. MCP JDWP Inspector
is available for JVM debugging only as an opt-in development workflow.

The Android runtime provisioning package lives under `android-shell/src/main/java/ai/mordecai/shell/runtime/`. It keeps download, archive, staging, version, active, previous and diagnostics data under app-private `filesDir/mordecai-runtime/`; it does not use external storage or claim silent success. Native bundles require a real compatibility manifest, packaged backend, archive checksum, configured signature key and loopback health proof. Until those exist, the manager reports `FAILED`/`BLOCKED` and the existing Termux bridge remains the supported runtime path.

## Phase 1 phone install

Phase 1 is the portable Mode A backend contract for Termux-based Android installs.

On Android and Termux, the installer now prepares the runtime inside a pinned `ubuntu-24.04` `proot-distro` layer instead of relying on Android-native Python packaging or the moving upstream `ubuntu` alias. The runtime also falls back to a standard-library resource watchdog when `psutil` is unavailable.

If a previous failed Termux-native install already created `$HOME/mordecai/env`, rerunning the installer now detects that Android-native virtual environment and rebuilds it inside the Linux `proot-distro` layer automatically.

The pinned `ubuntu-24.04` profile is generated locally by the installer and targets Canonical `cloud-images.ubuntu.com` `noble` root tarballs instead of the current upstream `ubuntu` alias, which now tracks Ubuntu 25.10.

If the configured `proot-distro` rootfs download host fails, the installer reads the distro plug-in URL directly, downloads the rootfs itself with `curl --http1.1`, verifies the plug-in SHA-256 when one is present, and retries `proot-distro` from that local archive.
The fallback still exports an empty `PD_OVERRIDE_TARBALL_SHA256`, which is required by `proot-distro` when overriding the tarball URL.

Install from Termux with one command:

```bash
bash <(curl -fsSL https://raw.githubusercontent.com/smokydastona/Mordecai-AI-Android/main/scripts/proot-setup.sh)
```

Then start the backend:

```bash
$HOME/mordecai/scripts/start.sh
```

Or use the first-boot verifier to export the runtime contracts, save the live policy report, verify the baseline proxy allowlist, and start the dashboard in one pass:

```bash
$HOME/mordecai/scripts/first_boot.sh
```

This install flow creates:

- `$HOME/mordecai/backend`
- `$HOME/mordecai/env`
- `$HOME/mordecai/data`
- `$HOME/mordecai/scripts`

The virtual environment is created and used inside the Linux `proot-distro` layer, while the checked-out files and runtime state stay under `$HOME/mordecai`.

If you need a different distro alias, set `MORDECAI_PROOT_DISTRO` before running the installer. If you need to retarget the pinned Ubuntu profile to a different `noble` image serial or mirror, set `MORDECAI_UBUNTU_24_04_RELEASE` and optionally `MORDECAI_UBUNTU_24_04_BASE_URL` before running `proot-setup.sh`.

Phase 1 runs only on `127.0.0.1` by default and does not expose Android automation, daemon mode, or other Mode B-only behavior.

Mode B remains an explicit advanced-device path layered on top of a working Mode A install. The install split and operational expectations are documented in `docs/modeA-vs-modeB.md`.

## Important operating constraints

- Core policy modules are protected from self-modification.
- Git pushes are disabled unless `MORDECAI_ALLOW_GIT_PUSH=true`.
- Android control is disabled unless `MORDECAI_ENABLE_ANDROID_CONTROL=true`.
- Outbound networking is restricted to the configured allowlist in `config.py` or environment overrides.

## On-device models

Mordecai does not silently ship a bundled LLM, Whisper checkpoint, Piper voice, or wake-word neural model onto the phone by default.

What exists in the repository today is a local model registry and integration surface:

- `mordecai-cloud` uses the configured OpenAI-compatible backend and downloads nothing onto the phone by itself
- `ollama-local` routes chat to an Ollama-managed local model if you install Ollama separately. Chat and model discovery accept only a loopback IP endpoint; this local transport does not use environment proxies or follow redirects. When this profile is explicitly selected, unavailable Ollama service or model errors are surfaced instead of silently returning a rule-based answer.
- `llama.cpp-qwen2.5-3b` routes to a one-shot `llama-cli` chat adapter when selected. It requires `Qwen2.5-3B-Instruct-Q4_K_M.gguf` under Mordecai's models directory and `llama-cli` on `PATH`; the process is run offline with bounded runtime, token generation, and captured output. Missing runtime/model and process failures are surfaced rather than replaced with rule-based output.
- `llamafile-gemma-3-1b` expects a `gemma-3-1b-it-Q4_K_M.llamafile` executable model under Mordecai's models directory
- `whisper-cli` expects the Whisper CLI and whatever Whisper checkpoint you choose to download separately
- `piper-tts` expects a Piper voice model and config that you place under the models directory or reference directly

The `llama.cpp-qwen2.5-3b` chat adapter is implemented, but live inference has not been accepted on a supported host/device. Code and mocked-process tests are not proof that the installed CLI and model work together on the target hardware.

The runtime now includes a managed `phone-starter` local model bundle that installs:

- `Qwen2.5-3B-Instruct-Q4_K_M.gguf` for the `llama.cpp-qwen2.5-3b` profile, downloaded from the public official `Qwen/Qwen2.5-3B-Instruct-GGUF` repository so phone installs do not depend on an auth-gated mirror
- `en_US-lessac-medium.onnx` and `en_US-lessac-medium.onnx.json` for the `piper-tts` profile

You can install that bundle explicitly from the runtime environment with:

```bash
python -m mordecai.local_models --install-root "$HOME/mordecai" --install-bundle phone-starter
```

The phone installer now downloads that bundle automatically by default. Set `MORDECAI_INSTALL_DEFAULT_MODELS=false` before running `scripts/proot-setup.sh` if you want to skip the model download.

On a phone install, Mordecai creates the models directory under `$HOME/mordecai/data/models` and now populates it with the default bundle unless you disable that step.

The one-command phone installer now also provisions the default phone-supported local runtime binaries by default:

- `llama.cpp` built locally to provide `llama-cli`
- `openai-whisper` to provide the `whisper` CLI
- `piper-tts` to provide the `piper` CLI

The installer now configures `llama.cpp` with its server-backed CLI target enabled while keeping the embedded web UI off, so current upstream builds still emit `llama-cli`. It also tolerates current and legacy output layouts by preferring upstream `llama-cli`, accepting `llama-run` or legacy `main` when needed, and linking the resolved binary to Mordecai's stable `tools/bin/llama-cli` path. If a future upstream checkout still omits the expected front-end binary entirely, the installer makes one explicit `llama-cli` target build attempt before failing.

On portable phone installs, the `llama.cpp` build now also forces `GGML_NATIVE=OFF` and `LLAMA_OPENSSL=OFF` so proot environments do not get stuck in noisy or fragile host-CPU feature probes like `-mcpu=native` or optional OpenSSL detection for disabled HTTPS paths.

On the Linux runtime used by the phone installer, the bootstrap now preinstalls CPU-only PyTorch from the PyTorch CPU wheel index before installing `openai-whisper`. That keeps pip from selecting unsupported CUDA/NVIDIA wheel families in CPU-only phone or VM runtimes, including ARM/ARM64 Termux plus proot installs where packages such as `nvidia-cusparselt-cu13` are not valid.

It now also verifies the Python runtime dependency graph with `pip check`, validates the core Mordecai imports after installation, checks that required local-runtime build tools such as `ffmpeg` and `cmake` are present, verifies that the installed Whisper stack is CPU-only, and confirms that the default phone-starter model assets were actually downloaded.

Each installer run now also recreates any missing standard runtime subdirectories under `$HOME/mordecai` and self-heals a broken `tools/llama.cpp` checkout in place by deleting the damaged checkout/build tree and recloning it before you need to reach for `MORDECAI_FORCE_REINSTALL=true`.

The backend checkout now self-heals too: if `$HOME/mordecai/backend` exists but is not a valid Mordecai git work tree, the installer removes that broken checkout and reclones it in place.

At the end of install, the script now runs a real smoke check using the shipped lifecycle scripts. If the backend is already running, the smoke check reuses that process instead of stopping it. It verifies `/api/status`, checks `/api/runtime/provider-registry`, `/api/runtime/tool-manifest`, and `/api/voice/engines` for the expected runtime contracts, verifies `llama-cli`, `whisper`, and `piper` are visible on `PATH` when local model runtimes are enabled, and only stops the backend when the smoke check had to start it itself. The result is written as JSON to `$HOME/mordecai/data/logs/install-verification-report.json`, failed runs include the tail of `$HOME/mordecai/data/logs/backend.log`, and every report now carries a UTC timestamp plus the installer version and checkout commit for correlation across reruns.

The shell APK update path is now version-aware. On reinstall, the script queries the installed `ai.mordecai.shell` package first, inspects the downloaded APK version with `aapt` when available, falls back to comparing the installed APK file hash against the downloaded APK hash, and only launches the Android install flow when the APK is newer or otherwise different.

If you want a fresh runtime reinstall without losing models or state, set `MORDECAI_FORCE_REINSTALL=true` before running `scripts/proot-setup.sh`. That path wipes only the backend checkout, `env/`, `tools/`, and copied `scripts/`, then rebuilds them while preserving `data/models`, `data/state`, logs, and caches.

The runtime also exposes a policy-aware voice ecosystem catalog at `GET /api/voice/catalog`. That catalog does not auto-install or auto-enable upstream projects; it exists to make operator-visible routing, evaluation, and future explicit integrations possible without hiding model choices behind prompt state.

The local model registry now also promotes additional explicit voice integrations beyond the Piper and Whisper CLI defaults, including `whisper.cpp` and `sherpa-onnx` profiles plus phone-oriented install bundles. Some bundles are policy-gated and require explicit operator acknowledgement before download. Archive-based bundles now extract into a managed helper directory, emit a machine-readable sherpa manifest, and write a setup note so they become runnable preparation paths instead of download-only blobs.

`POST /api/voice/transcribe` now supports an explicit `provider` selection. The default remains `whisper`, `whisper.cpp` is available as a second offline transcription path when the `whisper-cli` binary and managed ggml model are present, and `sherpa-onnx` is available as a third offline path when the managed archive has been extracted and the `sherpa-onnx-offline` binary is present.

Set `MORDECAI_INSTALL_LOCAL_MODEL_BINARIES=false` before running `scripts/proot-setup.sh` if you want to skip that provisioning step. The optional `ollama-local` and `llamafile-gemma-3-1b` profiles remain external integrations and are not part of the one-command phone bootstrap.

## Cloud model configuration

Mordecai supports OpenAI-compatible chat providers through the same safe proxy used for other outbound traffic.

Provider Intelligence (`mordecai_core/`) maintains a versioned provider registry, free-tier classification, discovery, verification, routing, quotas, and failover. Default free-tier providers from the four community discovery sources (RitOnchain, OuterSpacee, cheahjs, mnfst) are seeded as **unverified and non-routable** entries via `mordecai_core.provider_seed`; they become routable only after live verification. LM Studio can be added as a private local-inference endpoint — see `docs/LOCAL_INFERENCE_LM_STUDIO.md` for setup, security, and verification details. Optional live-provider smoke tests live in `tests/test_provider_smoke_live.py` and run only with `MORDECAI_LIVE_PROVIDER=1` plus user-provided credentials.

Set these environment values in `.env`:

```text
MORDECAI_OPENAI_BASE_URL=https://api.openai.com/v1
MORDECAI_OPENAI_API_KEY=your-key
MORDECAI_OPENAI_MODEL=gpt-4o-mini
```

Notes:

- Requests still flow through the allowlist and request-rate controls in the proxy layer.
- The default allowlist includes common model API hosts such as `api.openai.com`, `api.anthropic.com`, `generativelanguage.googleapis.com`, and `openrouter.ai`.
- If `MORDECAI_OPENAI_*` values are unset, Mordecai falls back to the built-in rule-based provider.

## Home automation configuration

Mordecai now supports two explicitly configured smart-home backends through the same tool registry and safe proxy surface used by other runtime actions:

- Home Assistant REST API
- Philips Hue CLIP v2 bridge API

This feature is off by default and does not auto-discover devices, bridges, or cloud routes. You must explicitly enable it, configure the backend URLs and credentials, and add the backend hosts or bridge IPs to the dedicated allowlist settings. State-changing actions remain high-risk tools with confirmation metadata and are disabled in safe mode.

Set these environment values in `.env` to enable both backends:

```text
MORDECAI_ENABLE_HOME_AUTOMATION=true
MORDECAI_HOME_AUTOMATION_MODE=both
MORDECAI_HOME_AUTOMATION_REQUIRE_CONFIRMATION=true

MORDECAI_HOME_ASSISTANT_BASE_URL=https://ha.internal
MORDECAI_HOME_ASSISTANT_ACCESS_TOKEN=your-home-assistant-token
MORDECAI_HOME_ASSISTANT_ALLOWED_HOSTS=["ha.internal"]
MORDECAI_HOME_ASSISTANT_ALLOWED_ENTITY_IDS=["light.kitchen","light.desk"]
MORDECAI_HOME_ASSISTANT_ALLOWED_SCENE_IDS=["scene.relax","scene.movie"]

MORDECAI_PHILIPS_HUE_BRIDGE_URL=https://192.168.1.20
MORDECAI_PHILIPS_HUE_APPLICATION_KEY=your-hue-application-key
MORDECAI_PHILIPS_HUE_ALLOWED_HOSTS=["192.168.1.20"]
MORDECAI_PHILIPS_HUE_ALLOWED_LIGHT_IDS=["a1b2c3d4-light-id"]
MORDECAI_PHILIPS_HUE_ALLOWED_SCENE_IDS=["e5f6g7h8-scene-id"]
```

Notes:

- Host allowlisting remains explicit. Configuring a backend URL alone does not bypass the outbound proxy policy.
- The current slice intentionally supports only allowlisted light and scene listing plus allowlisted light toggles and scene activation.
- The generic tool execution API is the primary operator surface for this feature. The runtime manifest will surface `home.list_entities`, `home.list_scenes`, `home.toggle_light`, and `home.activate_scene` when the feature is configured.
- Backend failures are surfaced explicitly in tool results instead of silently falling back to whichever backend still responds.

See `docs/home_automation.md` for backend-specific setup details and example tool calls.

## Android deployment notes

This codebase is designed to run inside the sandboxed Linux layer described in the blueprint, such as Termux plus proot Ubuntu on the target phone. `scripts/proot-setup.sh` is now the canonical public installer entry point for the portable Phase 1 backend, while `sandbox/proot-setup.sh` remains a compatibility wrapper for older references. The native shell app in `android-shell/` supervises that localhost backend from Android.

The Phase 1 installer now also downloads the latest published Android shell APK release asset by default. On rooted devices it attempts a silent `pm install -r`; otherwise it launches the normal Android package installer through `termux-open` so the shell app can be installed from the same Termux flow.

The installer can also add an optional debugging toolkit when you set `MORDECAI_INSTALL_DEBUG_TOOLKIT=true` before running `scripts/proot-setup.sh`. That toolkit installs `py-spy`, `viztracer`, and `mitmproxy` into the Linux runtime plus core Linux debugging utilities such as `strace`, `lsof`, and `procps`.

## CI and debugging

- Fixed Android observation tests by replacing Canvas.drawColor/Canvas.drawRect with Bitmap.eraseColor/Bitmap.setPixel in VisualComparator tests for better Robolectric compatibility.
- Fixed Android observation tests NPE failures by applying `RobolectricTestRunner` to `ObservationUnitTest`.
- Fixed Android shell test override: removed default parameter value from `FakeSupervisor.checkHealth` override.
- Android JVM CI annotations now include full error message lines without truncation.
- Fixed Android shell test override return type by letting Kotlin infer it from the `RuntimeSupervisor.Health` constructor expression.
- Fixed Android shell test override return type in `FakeSupervisor.checkHealth` to use `RuntimeSupervisor.Health` matching the base class signature.
- Fixed Android shell test override return type in `FakeSupervisor.checkHealth` to match base class `Health` signature.
- Fixed Android shell test override errors in `FakeSupervisor` (`checkHealth` missing `timeoutMillis`, `recover` repeating default parameter).
- Fixed Android shell test compilation by making `RuntimeSupervisor` and its `checkHealth`/`recover` methods `open`.
- Fixed remaining Kotlin compile errors in `UpdateManager.kt`, `StrictJsonObject.kt`, and `Ed25519RuntimeSignatureVerifier.kt` so the Android shell JVM build compiles.
- Android JVM CI failure summarizer now uses case-insensitive error pattern matching so any Gradle or Kotlin compile error appears as a check-run annotation.
- Fixed remaining Kotlin compile errors in `StrictJsonObject.kt` and `Ed25519RuntimeSignatureVerifier.kt` so the Android shell JVM build compiles.
- Fixed Kotlin compile errors in `ReleaseManifest.kt`, `RuntimeHealthMonitor.kt`, and `Ed25519RuntimeSignatureVerifier.kt` so the Android shell JVM build compiles.
- Fixed Kotlin compile errors in `ReleaseManifest.kt`, `RuntimeHealthMonitor.kt`, and `Ed25519RuntimeSignatureVerifier.kt` so the Android shell JVM build compiles.
- Android JVM CI step now emits check-run `::error` annotations for Kotlin compile errors (`^e: ` lines) and Gradle build errors.
- Android JVM test step in `ci.yml` now captures Gradle output and emits check-run `::error` annotations for failing tests and build errors.
- Android JVM test failures in `ci.yml` now emit `::error` annotations (failing tests and Gradle error lines) readable via the GitHub Checks API.
- Fixed CI test regressions in `src/mordecai/config.py`, `src/mordecai/orchestrator.py`, `src/mordecai/providers.py`, and two stale test assertions so pytest and the Android JVM suite run green.
- The Android shell JVM test command stays literal (`./gradlew :android-shell:testDebugUnitTest`); failing test names are summarized to the job summary by a separate `if: failure()` step.
- CI test steps (`ci.yml`) now write failing Python pytest and Android JVM test lines to the GitHub job summary, so failures are readable without downloading artifacts.
- The avatar sprite-sheet validator runs in Android `preBuild` and requires Pillow and NumPy, declared in the `dev` extra. Every workflow invoking Gradle must set up Python 3.12 and install `.[dev]` first.
- Kotlin daemon diagnostics under `.kotlin/` are generated local state and are ignored; do not commit them.
- P0-01: Fixed Android test suite - environment & test logic: `java.io.tmpdir`/`user.home` now point to `test-workdir`, added `org.json:json` dependency for host-JVM unit tests, `FakeSupervisor.reachable` is now `var`, fixed AvatarAnimationManifest parseJson. Added `org.conscrypt:conscrypt-openjdk:2.5.2` as a testImplementation for Robolectric NativeCrypto support on x86_64 CI runners (native lib is x86_64 only, not aarch64). Also fixed StrictJsonObject nested JSON parsing (recursive JSONObject-to-Map conversion), `StrictJsonObject.array()` return type (now `List<Any?>?`), Ed25519 SPKI public key construction (removed NULL parameter per RFC 8410), UpdateManager runtime staging directory creation (`archive.parentFile?.mkdirs()`), AvatarComponents.kt nullable default for `sha256`, MordecaiApp.kt nullable `lastWorkingDir` passed to `File()` constructor, and fixed `strictManifestParserRequiresRuntimeSignaturesWhenRuntimeAssetPresent` test fixture removal. Added regression tests for StrictJsonObject array parsing. Results: 88/150 tests pass (all non-Robolectric); remaining 62 failures are Robolectric Conscrypt UnsatisfiedLinkError on this device's OpenJDK port.

- GitHub Actions now runs cross-platform install, compile, test, and app-smoke checks through `.github/workflows/ci.yml`.
- GitHub Actions now compiles every shipped Python package surface and builds wheel plus sdist artifacts during CI.
- Android sandbox commands drain stdout and stderr concurrently into separate 10 MB bounded buffers and enforce the configured process timeout; focused JVM coverage is in `ProcessOutputCaptureUnitTest`.
- GitHub Actions now also builds the native Android shell debug APK through the checked-in Gradle wrapper and uploads the APK artifact.
- The Android CI job runs JVM unit tests before APK assembly; Debug Smoke uploads captured diagnostics and the APK even when earlier checks fail.
- GitHub Actions now also republishes a rolling `android-shell-latest` release asset on pushes to `main`, staging the built APK to a stable `android-shell-debug.apk` filename before publication so the phone installer has a fixed download URL.
- GitHub Actions now stamps each Android shell build with a monotonic `versionCode` from the workflow run number and a commit-tagged `versionName`, so the phone installer can compare the installed shell app against the downloaded APK reliably across pushes.
- The Android shell now contains a P0 in-app updater slice: strict `mordecai-release/v1` parsing, stable GitHub release asset discovery, resumable app-private staged downloads, build-time Ed25519 key configuration, SHA-256/package/version/signing-certificate checks, PackageInstaller confirmation, history, and recovery state. Release manifests declare runtime assets with `assetName`, `downloadUrl` (HTTPS, allowlisted GitHub hosts), `assetSize`, and `assetSha256`; runtime verification is fail-closed — a missing, malformed, or failed signature, a checksum mismatch, or an interrupted download blocks the update, and `Unavailable` is never accepted as successful when a runtime asset exists. The release generator (`scripts/release/generate_manifest.py`) and `.github/workflows/release.yml` emit one shared v1 schema. It does not invent a production public key or release manifest; no production signed release or physical update acceptance is claimed. Local updater compilation and unit tests pass, while real signed assets and device acceptance remain blocked.
- A Mordecai-specific debugging guide now lives in `docs/debugging-guide.md`, including a top-5-by-scenario matrix for startup issues, battery drain, slow replies, APK install failures, and model download failures.
- Android SDK provisioning in CI now uses `android-actions/setup-android@v4` package installation directly, which avoids the fragile manual `sdkmanager --licenses` pipe.
- Linux CI jobs now also force `chmod +x ./gradlew`, and the repository tracks `gradlew` as executable so wrapper-based Android builds survive Windows-authored commits.
- The Android shell module now declares the AndroidX lifecycle service dependency required by the foreground supervision service.
- Workflow dependencies now track current major versions for artifact uploads and CodeQL so Node 24 migration warnings do not accumulate in CI. Every pinned action major is verified to declare a Node 24+ runtime upstream (including `actions/download-artifact@v8`, upgraded from the Node 20 `@v5`), `FORCE_JAVASCRIPT_ACTIONS_TO_NODE24: true` is set in all workflows, `.nvmrc` pins Node 24 locally, and `tests/test_node24_workflows.py` guards the floor. Mordecai ships no JS application code, so this is the complete Node surface.
- GitHub Actions now runs a documentation sync gate before test execution.
- The Python test suite is verified on GitHub runners via `ci.yml`; local on-device runs are not supported because pydantic 2 (`pydantic-core`) cannot build under the Android aarch64 Python.
- Every CI run uploads debug artifacts including pytest output, JUnit XML, Python version, and `pip freeze`.
- Manual deep triage is available through `.github/workflows/debug-smoke.yml`, which now also captures Android build output and uploads the debug APK when available.
- Security scanning is handled by `.github/workflows/codeql.yml`.
- GitHub issue templates in `.github/ISSUE_TEMPLATE/` now match Mordecai and are structured around reproducible debugging evidence.

## Reference docs

- `docs/architecture.md`
- `docs/android_setup.md`
- `docs/android-shell.md`
- `docs/debugging-guide.md`
- `docs/home_automation.md`
- `docs/phase1-contract.md`
- `docs/phase1-install.md`
- `docs/modeA-vs-modeB.md`
- `docs/persona.md`
- `docs/mordecai_persona.md`
- `docs/architecture/modular-foundations.md`
- `docs/roadmap/foundation.md`
- `net_proxy/config.md`

## Diagnostics surface

- `GET /api/events` returns recent runtime events such as candidate creation, apply, rollback, and proxy activity.
- `GET /api/proxy/logs` returns the outbound request log with allow / deny decisions, plus query, decision, method, and domain filters for operator triage.
- `GET /api/runtime/trace` returns recent execution and provider-routing events from the modular runtime surface.
- `GET /api/runtime/trace` also returns persisted tool execution history, policy audits, request-latency samples and summary statistics, execution timelines, and provider-health snapshots so completed tool chains survive process restarts.
- `GET /api/runtime/capabilities` returns the provider capability matrix plus tool permission, sandbox metadata, and cached provider-health status.
- `GET /api/runtime/provider-health` returns cached readiness snapshots for built-in providers.
- `GET /api/runtime/latency` returns recent request-latency records, percentile summaries, and per-path rollups.
- `GET /api/runtime/timelines` returns persisted planner or tool execution timeline records with step-level status and duration data.
- `GET /api/policy/audits` returns structured policy decisions so blocked commands, paths, URLs, and Android actions remain operator-visible.
- `GET /api/avatar` returns the immutable avatar style, current emotion, and all protected frame assets.
- `POST /api/tools/execute` is the operator and agent execution spine for registered tools.
- `GET /api/improvement/backups` lists rollback metadata for applied candidates.
- `GET /api/improvement/candidates/{candidate_id}/test-output` returns preserved test stdout or stderr for sandbox candidates.
- `POST /api/improvement/rollback/{candidate_id}` restores backed-up files for a previously applied candidate.
- `GET /api/android/diagnostics` and `POST /api/android/diagnostics/{category}` expose persisted and on-demand Android diagnostics for Mode B operators, including battery, logcat, process-memory, and thermal snapshots.

## Network surface

- The default outbound allowlist includes the Hugging Face Xet bridge host `cas-bridge.xethub.hf.co` because current managed model downloads can redirect there from `huggingface.co` during bundle installation.
- SSRF DNS checks unwrap IPv4-mapped IPv6 candidates (`::ffff:a.b.c.d`) and judge the embedded IPv4 address; this matters on Python 3.12, where `ipaddress` otherwise flags the entire mapped range as private and intermittently false-blocked allowlisted public hosts in CI (mapped RFC1918 answers remain blocked).

## Operator dashboard

- The dashboard now surfaces policy-audit history, provider-health status, request-latency summaries, planner execution timelines, filtered proxy activity, Android diagnostics, and candidate test output in addition to the earlier runtime trace and capability views.
- Proxy activity can now be filtered directly in the console by search text, HTTP method, domain, and allow or deny decision before escalating to external tooling.
- The Android diagnostics panel can trigger new Mode B captures for battery, logcat, process-memory, and thermal state while preserving the resulting records under the runtime state directory.

- CI repair: fixed pydantic v2 compatibility, MCP test import path, and device_logcat blocked-branch evidence.
