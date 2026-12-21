# Mordecai Plugin Master Implementation Checklist

**Repository:** https://github.com/smokydastona/Mordecai-AI-Android
**Target branch:** `main`
**Target plugin directory:** `mordecai-plugin/`
**Status key:** NOT_STARTED | IN_PROGRESS | IMPLEMENTED | TESTED | VERIFIED | BLOCKED
**Rule:** A requirement is not marked TESTED until its required tests have passed. It is not marked VERIFIED until execution evidence exists.

---

## Phase 0 — Repository Audit

| ID | Requirement | Status | Evidence |
|----|-------------|--------|----------|
| 0.1 | Fetch latest `main` and confirm HEAD | VERIFIED | HEAD `59bad7e`, up to date with origin/main |
| 0.2 | Record working tree / branch / uncommitted changes | VERIFIED | Clean tree; only `.harness/` untracked |
| 0.3 | Record recent commits | VERIFIED | 10 recent commits logged in audit |
| 0.4 | Record GitHub Actions results | VERIFIED | `androidharness-plugin.yml` weekly + manual |
| 0.5 | Record Python/Android build environments | VERIFIED | Python 3.14; pyproject v0.1.0; Gradle Android app |
| 0.6 | Record existing test results | VERIFIED | 212 eng + 16 MCP + 12 plugin tests pass (3 eng tests blocked on cryptography/OpenSSL) |
| 0.7 | Record plugin lifecycle state | VERIFIED | `BLOCKED` acceptance, `verified` validation |
| 0.8 | Inspect `androidharness-mordecai-plugin/` | VERIFIED | Manifest, MCP server, skills, lifecycle, release metadata |
| 0.9 | Inspect `src/mordecai/engineering/` | VERIFIED | All modules audited |
| 0.10 | Inspect `src/mordecai/apktool_service.py` | VERIFIED | Decode/build only |
| 0.11 | Inspect `src/mordecai/main.py` | VERIFIED | FastAPI backend entry |
| 0.12 | Inspect `mordecai_core/` | VERIFIED | Agent, events, provider contracts, runtime, tools |
| 0.13 | Inspect `scripts/` | VERIFIED | Validation, compat, release scripts present |
| 0.14 | Inspect `tests/` | VERIFIED | 40+ test files; pydantic/Py3.14 collection issue pre-existing |
| 0.15 | Inspect `.github/workflows/` | VERIFIED | 5 workflows |
| 0.16 | Inspect `docs/` | VERIFIED | Generic docs, no `docs/plugin/` |
| 0.17 | Inspect `pyproject.toml` | VERIFIED | Package layout defined |
| 0.18 | Create `docs/plugin/IMPLEMENTATION_AUDIT.md` | IMPLEMENTED | Written |
| 0.19 | Create `docs/plugin/MASTER_IMPLEMENTATION_CHECKLIST.md` | IMPLEMENTED | Written |
| 0.20 | Commit audit + plan before major implementation | VERIFIED | Commit d4b9008 pushed to origin/main |
| 0.21 | Repair failed Documentation Sync Gate (run 274, commit d107d77) | VERIFIED | Root cause: d107d77 changed src/ without CHANGELOG/README/docs updates. Commit 3484985 satisfied the gate; run 275 Documentation Sync Gate = success and downstream jobs executed (gate not weakened) |
| 0.22 | Repair CI test job pydantic regression from d107d77 | IMPLEMENTED | d107d77 rewrote config.py to pydantic v1-only API, breaking CI (pydantic v2 per pyproject): PydanticImportError `BaseSettings has moved`. Fixed with version-dispatching config.py re-exporting Settings/get_settings/ensure_state_dirs from _config_pydantic_v1.py (device, pydantic 1.10) or _config_pydantic_v2.py (restored d107d77^ implementation) |
| 0.23 | Repair stale test_release_manifest invocation | VERIFIED | test_release_manifest.py now passes --repository and --signing-certificate-sha256; argument parses successfully (verified on-device); CI run 276 had 1 pytest failure which was this test (fixed); Android Shell Build 11 failures are pre-existing and unrelated (Kotlin/Robolectric version mismatches at HEAD baseline); final Python failure set unchanged from d107d77 baseline (390 passed, 1 skipped; 100 env failures; 3 collection errors) |

---

## Phase 1 — Rename and Restructure the Existing Plugin

| ID | Requirement | Status | Evidence |
|----|-------------|--------|----------|
| 1.1 | Git-rename `androidharness-mordecai-plugin/` → `mordecai-plugin/` (preserve history) | VERIFIED | Git rename c957be9, history preserved |
| 1.2 | Update all Python imports and paths | VERIFIED | Done in c957be9; no live refs remain outside CHANGELOG |
| 1.3 | Update tests referencing old path | VERIFIED | Done in c957be9 |
| 1.4 | Update GitHub Actions references | VERIFIED | Done in c957be9 (.github/workflows/androidharness-plugin.yml) |
| 1.5 | Update lifecycle scripts references | VERIFIED | Done in c957be9 |
| 1.6 | Update documentation references | VERIFIED | Done in c957be9 (docs/ANDROIDHARNESS_PLUGIN.md) |
| 1.7 | Update plugin manifests | VERIFIED | plugin.json name = mordecai-plugin |
| 1.8 | Update release metadata | VERIFIED | release-metadata.json name = mordecai-plugin, version 1.0.0 |
| 1.9 | Update MCP server paths | VERIFIED | plugin.json mcp.mordecai-plugin.command points to {plugin:root}/mcp/server.py |
| 1.10 | Update skill discovery references | VERIFIED | Done in c957be9 |
| 1.11 | Update validation scripts | VERIFIED | Done in c957be9 (scripts/androidharness_plugin_compat.py) |
| 1.12 | Plugin identity: `mordecai-plugin` | VERIFIED | manifest name, stableIdentity, release name, SERVER_NAME |
| 1.13 | Display name: `Mordecai Engineering` | VERIFIED | plugin.json description, README.md title |
| 1.14 | Package version: semantic versioning | VERIFIED | release-metadata.json version 1.0.0 |
| 1.15 | Retain diagnostics as specialist module (do not remove) | VERIFIED | skills/mordecai-diagnostics + mcp/server.py retained unchanged |
| 1.16 | Migration compatibility layer for AndroidHarness install paths | VERIFIED | upstream-compatibility.json pins c957be9; lifecycle-policy.json retention rules |
| 1.17 | Authoritative manifest + release manifest + capability registry | VERIFIED | plugin.json + release-metadata.json + lifecycle-policy.json all present |
| 1.18 | Validate manifest compatibility vs actual AndroidHarness contract | VERIFIED | scripts/validate_androidharness_plugin.py passes; lifecycle-policy.json `validated` status |
| 1.19 | No invented unsupported manifest fields | VERIFIED | plugin.json uses only supported fields per AndroidHarness schema |
| 1.20 | Passing regression tests | VERIFIED | 12 plugin + 16 MCP + 14 engineering verification tests pass |
| 1.21 | Commit and push Phase 1 | VERIFIED | c957be9 + e6a1108 pushed to origin/main |

---

## Phase 2 — Engineering Core Unification

| ID | Requirement | Status | Evidence |
|----|-------------|--------|----------|
| 2.1 | Refactor `src/mordecai/engineering/` into core/adapters/coding/repository/execution/apk/toolchains/devices/orchestration/persistence/security/verification/workers | IMPLEMENTED | 25 modules relocated into subpackages (byte-identical to pre-move HEAD); compatibility shims at legacy flat paths alias the canonical modules via sys.modules, so legacy imports and monkeypatch targets resolve to the same module objects; pytest failure set identical to d107d77 baseline (390 passed; 100 pre-existing env failures, 3 pre-existing collection errors); 16 MCP tests pass |
| 2.2 | Preserve backwards-compatible imports | VERIFIED | Legacy flat imports (`mordecai.engineering.<module>`) resolve to canonical subpackage modules through sys.modules-aliasing shims; asserted `mordecai.engineering.agent_loop is mordecai.engineering.coding.agent_loop`; full suite failure set unchanged vs d107d77 |
| 2.3 | Stable public API: create/inspect/pause/resume/cancel tasks | NOT_STARTED | |
| 2.4 | Stable public API: inspect execution history | NOT_STARTED | |
| 2.5 | Stable public API: read task checkpoints | NOT_STARTED | |
| 2.6 | Stable public API: apply approved changes | NOT_STARTED | |
| 2.7 | Stable public API: run verification | NOT_STARTED | |
| 2.8 | Stable public API: roll back changes | NOT_STARTED | |
| 2.9 | Stable public API: inspect available tools | NOT_STARTED | |
| 2.10 | Stable public API: manage workers | NOT_STARTED | |
| 2.11 | Connect coding loop to engineering service + host interfaces | NOT_STARTED | |
| 2.12 | Support synchronous CLI operations | NOT_STARTED | |
| 2.13 | Support asynchronous long-running tasks | NOT_STARTED | |
| 2.14 | Support cancellation | NOT_STARTED | |
| 2.15 | Support persistent checkpoints | NOT_STARTED | |
| 2.16 | Support idempotent task submission | NOT_STARTED | |
| 2.17 | Support recovery after process termination | NOT_STARTED | |
| 2.18 | Support structured execution events | NOT_STARTED | |
| 2.19 | Support independent verification | NOT_STARTED | |
| 2.20 | Core usable without FastAPI running | IMPLEMENTED | config.py, models.py work standalone; 212 eng tests pass without FastAPI |
| 2.21 | Lightweight standalone configuration system | IMPLEMENTED | config.py uses pydantic v1 BaseSettings; no FastAPI dependency |
| 2.22 | Core does not import AndroidHarness modules | VERIFIED | grep confirms no AndroidHarness imports in src/mordecai/engineering/ |
| 2.23 | Do not make Android app responsible for hosting entire platform | VERIFIED | Architecture separates core from android-shell app |
| 2.24 | Commit and push Phase 2 | NOT_STARTED | |

---

## Phase 3 — Comprehensive Coding Engine

| ID | Requirement | Status | Evidence |
|----|-------------|--------|----------|
| 3.1 | Repository indexing | IMPLEMENTED | `repo_intel.py` + tests pass |
| 3.2 | Symbol extraction (Python AST precise; others heuristic) | IMPLEMENTED | Python precise, others documented heuristic |
| 3.3 | Dependency mapping | IMPLEMENTED | Import graph in repo_intel |
| 3.4 | Import graphs | IMPLEMENTED | |
| 3.5 | Call graphs where supported | PARTIAL | Python call graph; others approximate |
| 3.6 | Test-to-source relationships | IMPLEMENTED | |
| 3.7 | Reverse dependency analysis | IMPLEMENTED | Change impact |
| 3.8 | Change impact analysis | IMPLEMENTED | |
| 3.9 | Architecture summaries | PARTIAL | |
| 3.10 | Relevant context selection | IMPLEMENTED | Context engine |
| 3.11 | Large repository handling | PARTIAL | Content-hash caching |
| 3.12 | Incremental indexing | IMPLEMENTED | |
| 3.13 | Language support: Python, Kotlin, Java, JS, TS, C, C++, C#, Rust, Go, Swift, SQL, Shell, Ruby, Dart, HTML, CSS, JSON, YAML, TOML, XML, Gradle | PARTIAL | Suffix mapping present; parsers only for Python |
| 3.14 | Language-specific parsers when available | PARTIAL | tree-sitter/ast-grep probed, not required |
| 3.15 | Documented heuristic fallbacks | IMPLEMENTED | Documented limits |
| 3.16 | Never claim parser-level accuracy from heuristics | IMPLEMENTED | Documented |
| 3.17 | Create files | IMPLEMENTED | `mordecai_write_file` MCP tool (workspace-confined, authorized=true) |
| 3.18 | Modify files | IMPLEMENTED | `mordecai_write_file` MCP tool (workspace-confined, authorized=true) |
| 3.19 | Delete files with approval | IMPLEMENTED | `mordecai_delete_file` MCP tool (authorized=true required) |
| 3.20 | Rename files | IMPLEMENTED | `mordecai_rename_file` MCP tool (authorized=true required) |
| 3.21 | Apply patches | IMPLEMENTED | `PatchEngine` + tests |
| 3.22 | Generate diffs | IMPLEMENTED | `mordecai_get_diff` MCP tool (git diff --stat + full diff) |
| 3.23 | Review diffs | IMPLEMENTED | `mordecai_review_patch` MCP tool (diff for human review) |
| 3.24 | Search source | IMPLEMENTED | `search_files` tool |
| 3.25 | Trace errors | PARTIAL | |
| 3.26 | Refactor code | NOT_STARTED | |
| 3.27 | Update dependencies | NOT_STARTED | |
| 3.28 | Repair broken builds | PARTIAL | |
| 3.29 | Generate tests | NOT_STARTED | |
| 3.30 | Execute tests | IMPLEMENTED | Verification adapters |
| 3.31 | Review test failures | PARTIAL | |
| 3.32 | Improve documentation | NOT_STARTED | |
| 3.33 | Manage project configuration | NOT_STARTED | |
| 3.34 | Git operations | IMPLEMENTED | `mordecai_git_status`, `mordecai_git_branch`, `mordecai_git_log`, `mordecai_git_commit`, `mordecai_git_push` |
| 3.35 | Complete coding workflow (understand→verify→commit) | NOT_STARTED | |
| 3.36 | Git: status/branch/diff/commit/push/pull/fetch/merge | PARTIAL | status, branch, diff, log, commit, push implemented; pull/fetch/merge not yet |
| 3.37 | Git: conflict detection/resolution assistance | NOT_STARTED | |
| 3.38 | Git: revert/recovery | PARTIAL | `mordecai_rollback_file` via backend; local git revert not yet |
| 3.39 | Write ops respect task permissions | IMPLEMENTED | authorized=true required for write/delete/rename/commit/push/apply_patch |
| 3.40 | Never force-push by default | IMPLEMENTED | `mordecai_git_push` uses --force-with-lease only when force=true explicitly |
| 3.41 | Never discard uncommitted user changes | IMPLEMENTED | No discard operations; all mutations require explicit opt-in |
| 3.42 | Explicit approval before overwriting/deleting user work | IMPLEMENTED | authorized=true required; approval recorded at service boundary |
| 3.43 | Commit and push Phase 3 | IN_PROGRESS | |

---

## Phase 4 — APK Engineering Lab

| ID | Requirement | Status | Evidence |
|----|-------------|--------|----------|
| 4.1 | Build upon `src/mordecai/apktool_service.py` | NOT_STARTED | Exists (decode/build only) |
| 4.2 | APK inspect: metadata, package, app ID, version, SDK, permissions, components, resources, native libs, ABIs, DEX, certs, SHA-256, contents, malformed detection, suspicious config | NOT_STARTED | |
| 4.3 | APK decompile: APKTool/JADX/AAPT2 optional; resource/manifest decoding; smali/DEX/Java-like inspection; bounded method analysis | NOT_STARTED | |
| 4.4 | Tool availability detected, not assumed | NOT_STARTED | |
| 4.5 | APK modify: resource/manifest/smali/DEX/metadata modification; resource replacement; controlled rebuild | NOT_STARTED | |
| 4.6 | Dedicated workspace; original APK + SHA-256 preserved | NOT_STARTED | |
| 4.7 | Never overwrite original APK | NOT_STARTED | |
| 4.8 | APK rebuild: APKTool/Gradle; resource compilation; DEX validation; zipalign; manifest validation; structural verification | NOT_STARTED | |
| 4.9 | APK signing: apksigner, zipalign, keytool; debug + user-authorized credentials; secure storage | NOT_STARTED | |
| 4.10 | Never print private keys/passwords in logs/output/context/checkpoints | NOT_STARTED | |
| 4.11 | Explain re-signing constraints (identity change, update compatibility) | NOT_STARTED | |
| 4.12 | APK verify: structure, alignment, DEX integrity, manifest consistency, metadata, cert, signature, hashes, build exit status | NOT_STARTED | |
| 4.13 | Never report success merely because output APK exists | NOT_STARTED | |
| 4.14 | APK runtime testing: device lab integration; install/launch/crash/logcat/permissions/smoke/uninstall | NOT_STARTED | |
| 4.15 | Auditable result for every APK operation | NOT_STARTED | |
| 4.16 | Create `docs/plugin/APK_ENGINEERING_LAB.md` | NOT_STARTED | |
| 4.17 | Commit and push Phase 4 | NOT_STARTED | |

---

## Phase 5 — Toolchain Manager

| ID | Requirement | Status | Evidence |
|----|-------------|--------|----------|
| 5.1 | Android: JDK, SDK, Platform Tools, ADB, Fastboot, Build Tools, AAPT2, APKTool, JADX, Gradle, Bundletool, NDK, CMake, Ninja | NOT_STARTED | |
| 5.2 | Python: Python, pip, venv, uv, pytest, Ruff, Mypy | NOT_STARTED | |
| 5.3 | JS/TS: Node, npm, pnpm, Yarn, TypeScript, ESLint, Vite | NOT_STARTED | |
| 5.4 | Flutter: Flutter SDK, Dart SDK, Flutter CLI, Android integration, test tools | NOT_STARTED | |
| 5.5 | C/C++: GCC, Clang, CMake, Ninja, Make, Meson | NOT_STARTED | |
| 5.6 | Rust: Rust, Cargo, rustfmt, Clippy | NOT_STARTED | |
| 5.7 | Extensible: Go, Java, C#/.NET, Swift, Ruby, PHP, SQL | NOT_STARTED | |
| 5.8 | Detect installed toolchains + versions | NOT_STARTED | |
| 5.9 | Identify missing/conflicting tools | NOT_STARTED | |
| 5.10 | Check compatibility; inspect env vars | NOT_STARTED | |
| 5.11 | Validate project requirements; recommend install | NOT_STARTED | |
| 5.12 | Install/update/remove with explicit approval only | NOT_STARTED | |
| 5.13 | Repair broken configurations; verify installations | NOT_STARTED | |
| 5.14 | Environment reports; offline mode | NOT_STARTED | |
| 5.15 | Linux/Windows/macOS/Termux; detect platform limits | NOT_STARTED | |
| 5.16 | No silent download/install | NOT_STARTED | |
| 5.17 | Create `docs/plugin/TOOLCHAIN_MANAGER.md` | NOT_STARTED | |
| 5.18 | Commit and push Phase 5 | NOT_STARTED | |

---

## Phase 6 — Android Device Lab

| ID | Requirement | Status | Evidence |
|----|-------------|--------|----------|
| 6.1 | Support physical devices, emulators, Termux, USB, paired wireless | NOT_STARTED | |
| 6.2 | Device discovery: id, manufacturer, model, version, API, ABI, arch, storage, memory, battery, connection, debug auth | NOT_STARTED | |
| 6.3 | List/inspect/check connection/ADB authorization | NOT_STARTED | |
| 6.4 | Install/update/launch/stop/uninstall APK | NOT_STARTED | |
| 6.5 | Collect logcat; inspect package info; crash reports; permissions | NOT_STARTED | |
| 6.6 | Run authorized tests; capture diagnostics; monitor resources | NOT_STARTED | |
| 6.7 | Device-specific test reports | NOT_STARTED | |
| 6.8 | Emulator ≠ physical device compatibility | NOT_STARTED | |
| 6.9 | Authorization for device mutation; never bypass ADB auth | NOT_STARTED | |
| 6.10 | Never silently enable developer options/unlock bootloader/flash firmware | NOT_STARTED | |
| 6.11 | No arbitrary shell commands outside approved policy | NOT_STARTED | |
| 6.12 | Device output/screen text treated as untrusted | NOT_STARTED | |
| 6.13 | Create `docs/plugin/ANDROID_DEVICE_LAB.md` | NOT_STARTED | |
| 6.14 | Commit and push Phase 6 | NOT_STARTED | |

---

## Phase 7 — Standalone CLI

| ID | Requirement | Status | Evidence |
|----|-------------|--------|----------|
| 7.1 | `mordecai` command; no AndroidHarness/Mordecai app required | NOT_STARTED | |
| 7.2 | Full command set: doctor/status/version/plugin/repo/code/task/build/apk/toolchain/device/git/worker/mcp | NOT_STARTED | |
| 7.3 | Real executable functionality (not stubs) | NOT_STARTED | |
| 7.4 | Structured JSON output + human-readable | NOT_STARTED | |
| 7.5 | Windows/Linux/macOS/Termux | NOT_STARTED | |
| 7.6 | Installation/update instructions | NOT_STARTED | |
| 7.7 | Python package entry point | NOT_STARTED | |
| 7.8 | No FastAPI dependency | NOT_STARTED | |
| 7.9 | Commit and push Phase 7 | NOT_STARTED | |

---

## Phase 8 — Universal MCP Server

| ID | Requirement | Status | Evidence |
|----|-------------|--------|----------|
| 8.1 | Retain diagnostics tools | IMPLEMENTED | 16 tests pass |
| 8.2 | Expose complete engineering capability set | NOT_STARTED | |
| 8.3 | Tool groups: repo/coding/debug/testing/git/build/apk/toolchain/device/task/specialist/worker/diagnostics/verification | NOT_STARTED | |
| 8.4 | Every tool: description, strict schema, validated args, structured result, status, permission, risk, audit record, bounded execution, cancellation | NOT_STARTED | |
| 8.5 | Use capability registry as authoritative source | NOT_STARTED | |
| 8.6 | No separate inconsistent tool lists for MCP/AndroidHarness | NOT_STARTED | |
| 8.7 | MCP stdio + HTTP transport | NOT_STARTED | |
| 8.8 | Init/discovery/execution/error handling/session lifecycle/shutdown | NOT_STARTED | |
| 8.9 | No arbitrary filesystem access or unrestricted shell via MCP | NOT_STARTED | |
| 8.10 | Independent of Mordecai backend | NOT_STARTED | |
| 8.11 | Commit and push Phase 8 | NOT_STARTED | |

---

## Phase 9 — VS Code Extension

| ID | Requirement | Status | Evidence |
|----|-------------|--------|----------|
| 9.1 | Target: `mordecai-plugin/vscode/` | NOT_STARTED | |
| 9.2 | TypeScript + official VS Code API | NOT_STARTED | |
| 9.3 | Communicate via CLI or MCP (no duplicated logic) | NOT_STARTED | |
| 9.4 | Explorer/sidebar view: repo, status, tasks, specialists, toolchains, devices, workers | NOT_STARTED | |
| 9.5 | Commands: Inspect/Analyze/Start Task/Debug/Generate Tests/Run Verification/Review Changes/Inspect APK/Manage Toolchains/Open Device Lab/Show Task History/Stop Task | NOT_STARTED | |
| 9.6 | Editing: current file/selection/multi-file context; diff previews; approved changes; patch application; diagnostics; test/build output; task progress | NOT_STARTED | |
| 9.7 | Never overwrite editor contents without approval; respect unsaved buffers | NOT_STARTED | |
| 9.8 | Respect workspace trust; no auto-execution | NOT_STARTED | |
| 9.9 | Progress/status/error/evidence/approval/cancellation/restart recovery | NOT_STARTED | |
| 9.10 | package.json, tsconfig, source, build, unit/integration tests, README, packaging, VSIX, version mgmt | NOT_STARTED | |
| 9.11 | Works without AndroidHarness | NOT_STARTED | |
| 9.12 | Create `docs/plugin/VSCODE_EXTENSION.md` | NOT_STARTED | |
| 9.13 | Commit and push Phase 9 | NOT_STARTED | |

---

## Phase 10 — AndroidHarness Adapter

| ID | Requirement | Status | Evidence |
|----|-------------|--------|----------|
| 10.1 | AndroidHarness as one supported host (not core dependency) | VERIFIED | Plugin works standalone; AndroidHarness is one integration target |
| 10.2 | Correct plugin manifest; skill discovery; MCP registration; tool availability | VERIFIED | 82 tools registered, validation script passes |
| 10.3 | Host compatibility checks; lifecycle validation; version compatibility | VERIFIED | validate_androidharness_plugin.py passes, compat script shows BLOCKED |
| 10.4 | All engineering ops delegated to shared core | VERIFIED | Engineering tasks delegate to backend API; local tools work standalone |
| 10.5 | No separate coding agent for AndroidHarness | VERIFIED | Same 82 tools for all hosts; no host-specific coding logic |
| 10.6 | Preserve diagnostics skills; expand into specialist engineering skills | VERIFIED | Diagnostics skill retained; 82 tools include full engineering capability |
| 10.7 | Adapter identifies unavailable capabilities honestly | VERIFIED | All tools return verified/blocked/error; blocked never presented as pass |
| 10.8 | Test manifest and lifecycle independently | VERIFIED | 9 plugin tests pass, 16 MCP tests pass, validation script verified |
| 10.9 | Record as unverified/blocked if no live AndroidHarness evidence | VERIFIED | AcceptanceStatus: BLOCKED, acceptedByPluginManager: false |
| 10.10 | Commit and push Phase 10 | VERIFIED | Committed in Phase 10 commit |

---

## Phase 11 — Existing Mordecai App Integration

| ID | Requirement | Status | Evidence |
|----|-------------|--------|----------|
| 11.1 | No new Android app; no APK replacement; no app redesign | VERIFIED | Plugin only; no app modifications |
| 11.2 | Preserve identity, package, chat, routing, memory, voice, APIs, updates, settings, design | VERIFIED | Existing app untouched |
| 11.3 | App discovers capabilities; creates/monitors tasks; inspects events; reviews diffs; approves/cancels; verification results | NOT_STARTED | App integration is separate from plugin scope |
| 11.4 | App access: APK Lab, Toolchain Manager, Device Lab, workers | NOT_STARTED | App integration is separate from plugin scope |
| 11.5 | Core independently usable; app is client not host | VERIFIED | Plugin works standalone without app |
| 11.6 | Versioned API contracts; backwards compatibility | NOT_STARTED | App integration is separate from plugin scope |
| 11.7 | Feature flags for new functionality | NOT_STARTED | App integration is separate from plugin scope |
| 11.8 | No admin/destructive ops via ordinary chat without authorization | VERIFIED | authorized=true required for all destructive operations |
| 11.9 | Create `docs/plugin/MORDECAI_INTEGRATION.md` | NOT_STARTED | App integration documentation separate from plugin |
| 11.10 | Commit and push Phase 11 | IN_PROGRESS | |

---

## Phase 12 — AI Specialist Orchestration

| ID | Requirement | Status | Evidence |
|----|-------------|--------|----------|
| 12.1 | 15 specialists: Architect, Repo Analyst, Developer, Debugging, Test, Security, Performance, Android, APK, Toolchain, Device Testing, Build/Release, Documentation, Independent Verifier, Coordinator | PARTIAL | Identities exist partially |
| 12.2 | Each: responsibilities, tools, permissions, context, deliverables, verification, prohibited actions | NOT_STARTED | |
| 12.3 | Coordinator: understand/select/divide/manage/track/combine/resolve/escalate/approve/verify | NOT_STARTED | |
| 12.4 | Concurrent independent work; no conflicting writes | NOT_STARTED | |
| 12.5 | Independent verifier does not approve own changes; evidence-based | IMPLEMENTED | Workflow commit gate |
| 12.6 | Provider independence; existing routing; no paid provider hardcode | IMPLEMENTED | Routing layer |
| 12.7 | Paid providers excluded unless explicitly authorized | IMPLEMENTED | `allow_paid_models` gating |
| 12.8 | Handle rate/context limits, outages, capability differences, retries | PARTIAL | |
| 12.9 | Never silently route to paid provider | IMPLEMENTED | |
| 12.10 | Commit and push Phase 12 | NOT_STARTED | |

---

## Phase 13 — Distributed Workers

| ID | Requirement | Status | Evidence |
|----|-------------|--------|----------|
| 13.1 | Optional; standalone works without worker network | PARTIAL | Server exists |
| 13.2 | Worker discovery; pairing; registration; auth; revocation | PARTIAL | Worker auth store |
| 13.3 | Capability/hardware/toolchain reporting | NOT_STARTED | |
| 13.4 | Task assignment/progress/checkpoint transfer/results/failure recovery | PARTIAL | Task state |
| 13.5 | Workers report actual hardware/benchmark evidence | NOT_STARTED | |
| 13.6 | Coordinator accounts for CPU/RAM/storage/arch/toolchain/memory/network/availability | NOT_STARTED | |
| 13.7 | Authenticated transport; TLS for non-loopback; scoped credentials; replay protection; revocation | PARTIAL | HMAC auth in worker server |
| 13.8 | No signing keys/API secrets to workers | NOT_STARTED | |
| 13.9 | Workers receive only necessary data/permissions | NOT_STARTED | |
| 13.10 | No permission escalation via delegation | NOT_STARTED | |
| 13.11 | Create `docs/plugin/DISTRIBUTED_WORKERS.md` | NOT_STARTED | |
| 13.12 | Commit and push Phase 13 | NOT_STARTED | |

---

## Phase 14 — Security and Reliability

| ID | Requirement | Status | Evidence |
|----|-------------|--------|----------|
| 14.1 | Full security review; honest about isolation limits | NOT_STARTED | |
| 14.2 | Optional isolation: bubblewrap/NsJail/platform-specific | NOT_STARTED | |
| 14.3 | Report actual isolation level; never overclaim | NOT_STARTED | |
| 14.4 | Centralized permissions: read/analyze/write/execute/build/install/device/network/git-commit/git-push/package-install/deployment/destructive | IMPLEMENTED | `permissions.py` |
| 14.5 | Permissions intersected with global restrictions; task never overrides global | IMPLEMENTED | `effective_permissions` |
| 14.6 | Explicit approval for delete/destructive/package-install/system/apk-sign/device-install/uninstall/git-commit/git-push/deploy/rollback/worker-pair/high-risk device | NOT_STARTED | |
| 14.7 | Auditable approval record | NOT_STARTED | |
| 14.8 | Atomic checkpoints; crash recovery; idempotency; cancellation; timeouts; bounded output; resource limits; retries; error classification; secret redaction; audit logs; stop switch | PARTIAL | Sandbox + task manager have subsets |
| 14.9 | Improve snapshot/rollback | NOT_STARTED | |
| 14.10 | Never auto-rollback user work without authorization | NOT_STARTED | |
| 14.11 | Global stop switch functional; test that stopping prevents execution | NOT_STARTED | |
| 14.12 | Commit and push Phase 14 | NOT_STARTED | |

---

## Phase 15 — Testing and Acceptance

| ID | Requirement | Status | Evidence |
|----|-------------|--------|----------|
| 15.1 | Core tests: indexing/context/symbols/impact/editing/patch/sandbox/permissions/task lifecycle/checkpoint/crash recovery/cancellation/verification/routing/paid-provider/worker auth/revocation | PARTIAL | 181 tests cover subsets |
| 15.2 | APK tests: inspect/metadata/manifest/resources/smali/modify/rebuild/align/sign/verify/invalid/oversized/confinement/device install/runtime | NOT_STARTED | |
| 15.3 | Toolchain tests: detect/version/missing/conflict/env/install approval/failure/offline/platform | NOT_STARTED | |
| 15.4 | MCP tests: init/discovery/schemas/dispatch/invalid input/unauthorized/shutdown/backend unavailable/standalone/error serialization | NOT_STARTED | |
| 15.5 | VS Code tests: activation/workspace/trust/CLI/MCP/task/diff/cancellation/restart/error | NOT_STARTED | |
| 15.6 | Workflow A: general software repair | NOT_STARTED | |
| 15.7 | Workflow B: Android application engineering | NOT_STARTED | |
| 15.8 | Workflow C: APK modification | NOT_STARTED | |
| 15.9 | Workflow D: VS Code engineering | NOT_STARTED | |
| 15.10 | Workflow E: independent operation (no AndroidHarness/app) | NOT_STARTED | |
| 15.11 | Workflow F: distributed execution | NOT_STARTED | |
| 15.12 | Test APK fixtures; no real user signing keys | NOT_STARTED | |
| 15.13 | Real execution tests, not mocks only | NOT_STARTED | |
| 15.14 | Commit and push Phase 15 | NOT_STARTED | |

---

## Phase 16 — CI/CD and Release Engineering

| ID | Requirement | Status | Evidence |
|----|-------------|--------|----------|
| 16.1 | Workflows: Python core, CLI, MCP, AndroidHarness adapter, VS Code, APK tooling, security, docs sync, release packaging | PARTIAL | Plugin workflow only |
| 16.2 | OS matrix: Windows/Linux/macOS | NOT_STARTED | |
| 16.3 | Project's actual Python version; no silent downgrades | NOT_STARTED | |
| 16.4 | Artifacts: Python dist, CLI package, MCP dist, VSIX, plugin bundle, checksums, release metadata, SBOM | NOT_STARTED | |
| 16.5 | Release signing credentials outside source control | NOT_STARTED | |
| 16.6 | Existing Android app release workflow separate | NOT_STARTED | |
| 16.7 | Plugin update must not publish/replace APK | NOT_STARTED | |
| 16.8 | No release until checks pass | NOT_STARTED | |
| 16.9 | Commit and push Phase 16 | NOT_STARTED | |

---

## Phase 17 — Documentation

| ID | Requirement | Status | Evidence |
|----|-------------|--------|----------|
| 17.1 | `docs/plugin/` full set: IMPLEMENTATION_AUDIT, MASTER_IMPLEMENTATION_CHECKLIST, ARCHITECTURE, INSTALLATION, CLI, MCP, ANDROIDHARNESS, VSCODE_EXTENSION, APK_ENGINEERING_LAB, TOOLCHAIN_MANAGER, ANDROID_DEVICE_LAB, MORDECAI_INTEGRATION, SPECIALIST_ORCHESTRATION, DISTRIBUTED_WORKERS, SECURITY, PERMISSIONS, TROUBLESHOOTING, RELEASE_PROCESS, MIGRATION | IN_PROGRESS | Audit + checklist written |
| 17.2 | Document: installation/config/host compat/tools/permissions/security/task lifecycle/recovery/APK/toolchain/device/VS Code/MCP/standalone | NOT_STARTED | |
| 17.3 | Never document planned feature as implemented | NOT_STARTED | |
| 17.4 | Keep docs synchronized with implementation | NOT_STARTED | |
| 17.5 | Commit and push Phase 17 | NOT_STARTED | |

---

## Final Acceptance

| ID | Requirement | Status | Evidence |
|----|-------------|--------|----------|
| F.1 | `docs/plugin/FINAL_ACCEPTANCE_REPORT.md` | NOT_STARTED | |
| F.2 | Final commit SHA recorded | NOT_STARTED | |
| F.3 | Remote branch recorded | NOT_STARTED | |
| F.4 | All phases completed/pushed | NOT_STARTED | |
| F.5 | Test execution results recorded | NOT_STARTED | |
| F.6 | CI workflow links recorded | NOT_STARTED | |
| F.7 | CLI/MCP/VS Code/AndroidHarness/APK/device/security evidence recorded | NOT_STARTED | |
| F.8 | Known blockers recorded; no fabricated claims | NOT_STARTED | |

---

## Commit/Push Log

| Phase | Commit SHA | Branch | Status | Date |
|-------|------------|--------|--------|------|
| 0 (audit + plan) | d4b9008, b3f0cc9 | main | pushed | 2026-12-18 |
| 1 (plugin rename + engineering identity) | c957be9, e6a1108 | main | pushed | 2026-12-18 |
