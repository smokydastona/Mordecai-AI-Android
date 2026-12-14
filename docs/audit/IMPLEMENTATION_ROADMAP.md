# Mordecai Nuclear Implementation Roadmap

**Baseline:** `b19f85d969d2d6de8ce62f1eed02e2dac5a2d18f`
**Branch:** `transformation/nuclear-standalone-audit`
**Verdict:** NOT RELEASE READY

## Dependency Order

1. **P0-01 Secure credentials and shell boundaries** — Replace string interpolation, add Android encrypted storage and atomic configuration rollback.
2. **P0-02 Runtime architecture decision** — Validate Android-compatible CPython/package wheels or a maintained alternative against the actual dependency graph.
3. **P0-03 Standalone runtime packaging** — Bundle/provision the backend, dependencies, health supervisor and app-private versioned storage.
4. **P0-03 Provisioning state machine** — Implement and test all states, resumable downloads, checksums, cancellation, retry, rollback and migration checkpoints.
5. **P0-04 Signed releases and updater** — Manifest, Ed25519 public key, SHA-256, PackageInstaller flow, history and recovery.
6. **P1-01 Native Compose architecture** — Migrate Home, Chat, Code, Models, Tools, History and Settings with lifecycle-aware state.
7. **P1-02 First-run onboarding and provider/model gates** — Device assessment, explicit provider/model selection and real inference health checks.
8. **P1-03 Coding interface completion** — End-to-end task UI, pause/resume/cancel, repository operations, diffs and verification.
9. **P1-04 Independent specialist and worker acceptance** — Separate execution identities and verifier; demonstrate real LAN/TLS/mTLS tasks.
10. **P1-05 Plugin lifecycle** — Repository-owned schema validation, semver/release metadata and scheduled/manual compatibility evidence implemented. Live upstream plugin-manager inspect/install acceptance remains external evidence-gated.
11. **P2-01 Physical acceptance** — API/ABI/device matrix, performance, battery, process death and older-device tests.
12. **P2-02 Release gate** — Signed APK, manifest, runtime bundle, plugin release, final CI and published evidence.

## Preservation Rules

- Preserve `mordecai_core`, `src/mordecai/engineering`, policy enforcement, repository intelligence, patch/sandbox/rollback, task checkpoints and AndroidHarness diagnostics.
- Do not replace functioning subsystems with mock or UI-only implementations.
- Keep Termux support until standalone parity passes equivalent acceptance tests.
- Record external infrastructure blockers honestly; do not downgrade severity to obtain a green verdict.
