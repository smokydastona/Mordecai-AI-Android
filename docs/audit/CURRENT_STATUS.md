# Mordecai Consolidated Current Status

**Status:** NOT RELEASE READY

**Canonical baseline:** `e785450a954d74c16addb9273272e242641615a3`
**Transformation branch:** `transformation/nuclear-standalone-audit`
**As of:** 2026-12-14

This document is the current evidence source for implementation status. Older audit and roadmap documents are historical records unless this file or the canonical JSON explicitly says otherwise.

## Evidence Summary

| Gate | Status | Evidence |
|---|---|---|
| Full Python pytest suite | VERIFIED | 317 passed, 1 deprecation warning |
| MCP stdio suite | VERIFIED | 16 tests passed |
| Documentation sync | VERIFIED | `scripts/check_docs_sync.py` passed |
| Python package build | VERIFIED | sdist and wheel generated |
| Main CI | VERIFIED SUCCESS | GitHub Actions run 49320987838 for commit 2c86c71: docs, Android Shell Build, Ubuntu/Windows test matrix and release publication passed. |
| Android Debug Smoke | VERIFIED SUCCESS | GitHub Actions run 49320988024 for commit 2c86c71: debug bundle and preserved diagnostics artifacts passed. |
| Android APK build | VERIFIED in CI | Debug APK/rolling release evidence produced by GitHub Actions |
| Upstream mobile-agent pattern audit | VERIFIED | Official Android AI samples/skills, mobile-agent topics, Andee and AndroidHarness reviewed; adopted patterns documented in `docs/UPSTREAM_MOBILE_AGENT_PATTERNS.md`; incompatible unauthenticated/silent/unbounded patterns remain excluded |
| AndroidHarness immutable bundle policy | VERIFIED | Lifecycle policy enforces reviewed archive/download limits, immutable GitHub ref resolution, no silent background updates and namespaced MCP/host-approval boundaries |
| Local Android SDK and emulator | VERIFIED | Android SDK configured locally; `Mordecai_API35` booted API 35/x86_64 and APK `0.1.0` (`versionCode 1`) installed |
| Emulator install/launch/lifecycle | VERIFIED | Welcome, settings cog, notification/microphone permission grants, relaunch, adb reverse and Start/Refresh/Stop backend controls exercised |
| Emulator backend/API smoke | VERIFIED | `/health` reached by Chrome through `adb reverse`; app UI reported backend online; process remained live with no Mordecai crash |
| Compose API 35 emulator smoke | VERIFIED | Latest APK cold-launched and rendered Home with navigation drawer; Runtime Healthy, rule-based provider and plugin diagnostics were live; `hello.` chat received a real rule-based assistant reply with no Mordecai crash marker |
| Mobile approval, lease and APKtool integration | VERIFIED software | Argument-bound approvals, strictest-wins policy, resource leases, origin/file browser target authorization and workspace-confined APKtool decode/build/search are implemented. Live apktool/browser/device endpoints remain external evidence. |
| Device and vulnerability intelligence | VERIFIED software | Exact fingerprint fields, SELinux/recovery/regional/ADB/battery/storage evidence, provenance-backed advisory records, exact patch/kernel applicability and NVD lookup are implemented. No exploitability or payload execution is inferred. |
| Root operation execution foundation | VERIFIED in automated tests | Typed contracts, journal, registry, preflight, SHA-256 verification, Platform Tools discovery and MCP/UI status implemented. Mutating operations and physical-device acceptance remain BLOCKED. |
| P0 Android updater implementation | PARTIAL | `:android-shell:compileDebugKotlin` and `:android-shell:testDebugUnitTest` pass locally; strict manifest, mismatch, missing-key, history and recovery tests pass. No production Ed25519 public key or signed release assets are configured; physical PackageInstaller acceptance remains BLOCKED. |
| Managed model/provider slice | VERIFIED software / external runtime gates | Key pools, live key rotation, custom headers, measured Ollama/OpenAI model discovery and secret-safe profiles are implemented. Native GGUF/Vulkan inference and live third-party endpoints remain external gates. |
| Android Keystore credential store | VERIFIED JVM behavior / physical Android validation pending | AES-GCM credential encryption and AndroidKeyStore production path are implemented with unit coverage. |
| Plugin archive/runtime slice | VERIFIED software | Explicit approval, workspace confinement, traversal rejection, hash-pinned trust and MCP archive tools are implemented. Live marketplace feeds and plugin-manager installation acceptance remain external. |
 Compose Models and `/api/local-models` catalog/activate/remove/routing contracts are implemented; Android JVM tests pass for malformed catalogs, checksum mismatch, interrupted `.part` state, cancellation, active removal denial and routing. Measured Ollama/OpenAI-compatible probe fields are exposed. No model weights are APK-embedded; real downloads, signed catalog digests and live physical-device inference remain external gates. |
| Physical attached-device matrix | BLOCKED | No Galaxy/real-hardware install/launch/logcat matrix has been recorded |
| Remote two-device pairing | PARTIAL/BLOCKED | Loopback auth/task protocol is implemented and tested; two-device TLS evidence is unavailable |
| Independent specialist identities | PARTIAL | Role tool boundaries exist; independent provider/execution identities are not fully proven |

## Historical Count Rule

Counts such as 240, 246, 250, 266, 269, 278, 281, 285, 299, and 305 are test snapshots from earlier commits or environments. They are not authoritative for the current baseline. Only current commands and the commit/branch associated with them may be used for release claims.

## Implemented at the Current Baseline

- Centralized task permissions persisted with engineering checkpoints.
- Unified-diff patch engine with context, line-count, traversal and symlink checks.
- Optional engineering bearer boundary and per-tool MCP argument validation.
- Project-aware verification discovery for Python, Gradle, JavaScript, Rust, Go and CMake.
- Bounded sandbox output and process-group/process-tree timeout termination.
- SnapshotStore external-modification and rollback integrity checks.
- Loopback remote-worker listener with challenge-response pairing, scoped HMAC auth, nonce replay prevention and revoke.
- Dashboard persisted coding-task summary view.
- Authoritative execution-backend discovery for bubblewrap, nsjail, Windows, Termux and restricted fallback.
- Immutable specialist identities and typed verification/provider capability contracts.
- LAN remote-worker discovery, persisted ownership, certificate pinning support, HTTP revoke and exact AndroidHarness MCP remote tools.
- Samsung exact-build and read-only privileged-surface catalog, including DeX UID-2000, DirtyInit exclusions and A50s recovery exclusions.
- Compose native app navigation for Home, Chat, Code, Models, Tools, Plugins, History and Settings, backed by existing HTTP engineering/provider/runtime APIs.
- AndroidHarness plugin lifecycle policy, semver/manifest/server/release freshness, MCP registry/schema/dispatch and Python compatibility validation, plus scheduled/manual lifecycle workflow evidence. AndroidHarness-style immutable GitHub refs, archive limits, namespaced MCP servers and explicit host approval are represented in Mordecai's lifecycle policy.
- Android official AI/skills and Andee-style permission/degradation patterns are recorded in the upstream pattern register; prompt-injection, unauthenticated LAN control and model-only safety caveats remain explicitly excluded. Live plugin-manager inspect/install acceptance remains BLOCKED and no installed plugin mutation or approval bypass was performed.

## Release-Blocking Remainers

1. Deliver a Termux-free app-managed Android runtime with package/dependency compatibility evidence.
2. Replace plaintext/shell-interpolated credentials with Android Keystore-backed encrypted storage and atomic configuration rollback.
3. Demonstrate signed APK manifests, PackageInstaller upgrades and backend/runtime staged rollback.
4. Migrate the product UI to lifecycle-aware Compose and complete native onboarding/model/provider gates.
5. Demonstrate real local and approved cloud inference, not mock/provider-registration success.
6. Demonstrate authenticated remote pairing and execution across two real machines.
7. Demonstrate independent specialist execution identities and verifier separation end to end.
8. Complete physical attached-device and broader Android API/device install/launch/runtime acceptance.
9. Complete benchmark and resource-routing acceptance evidence.
10. Preserve a final green signed-release CI result.

## Historical Documents

The following remain useful but are snapshot records, not current authority:

- `docs/audit/MASTER_AUDIT.md`
- `docs/audit/IMPLEMENTATION_EVIDENCE.md`
- `docs/audit/RELEASE_READINESS.md`
- `docs/audit/MASTER_EXECUTION_CHECKLIST.md`
- `docs/audit/NUCLEAR_AUDIT.md`
- `docs/CODING_AGENT_IMPLEMENTATION_AUDIT.md`
- `docs/CODING_AGENT_IMPLEMENTATION_STATUS.md`
- `docs/HARNESS_EXECUTION_STATUS.md`
- `docs/HARNESS_DEFECT_REGISTER.md`
