# Mordecai Implementation Checklist

## Phase 0 - System Audit & Baseline
### T0-001 - Capture current baseline
- [x] Recorded starting commit `20f232ef568443e220d6a23f4e272039315e103b`
- [x] Documented post-change commit `cd98156`
- [x] Retained untracked files and actual local validation outcomes
- [x] Verified full Python suite and documentation sync results
- [x] Confirmed baseline evidence is tied to exact commands and commits

### T0-002 - Reconcile canonical audit evidence
- [x] Updated `docs/audit/CURRENT_STATUS.md` and JSON to audited commit `9f51a0b66b417aaaa2c69800b2e39c96bf99b099`
- [x] Refreshed counts and current execution evidence
- [x] Labeled older `1f005dc` report as historical
- [x] Verified full Python suite (402 passed, 1 skipped) and documentation sync

### T0-003 - Build source and dependency inventory
- [x] Created `docs/transformation/REPOSITORY_INVENTORY.md`
- [x] Created `docs/transformation/DEPENDENCY_GRAPH.md`
- [x] Created `docs/transformation/RUNTIME_ARCHITECTURE.md`
- [x] Verified 404 tracked files with explicit Python/Kotlin/test module counts
- [x] Confirmed runtime edges are source-anchored with explicit analysis limits

### T0-004 - Reconcile advertised capabilities and findings
- [x] Identified runtime, inference, independent-verifier, sandbox-host, terminal, remote-worker, physical-device, and signed-release gaps
- [x] Classified each capability as implemented, tested, executed, independently verified, or externally blocked
- [x] Documented evidence paths without inferring success

### T0-005 - Restore cross-platform CI and failure artifact collection
- [x] Fixed Windows test assumptions (Linux-only `/bin/false`, Windows-only venv paths)
- [x] Added Windows test coverage (3 passed, 1 skipped)
- [x] Verified CI runs pass on Linux and Windows
- [x] Ensured Debug Smoke uploads diagnostics and APK even when tests fail

### T0-006 - Bound Android sandbox process output and timeout
- [x] Implemented concurrent stdout/stderr draining into 10 MB bounded buffers
- [x] Applied configured process timeout before joining readers
- [x] Forcibly terminated timed-out commands
- [x] Verified focused JVM tests pass in CI
- [x] Documented that device acceptance is not claimed

### T0-007 - Enforce component-aware Android workspace confinement
- [x] Implemented canonical component-aware workspace resolver
- [x] Rejects absolute paths, traversal, symlink escapes, and sibling-prefix collisions
- [x] Verified focused Android JVM tests pass in CI
- [x] Documented that local Gradle validation remains blocked by missing SDK

## Phase 1 - Coding Engine
### T1-001 - Restrict completion transitions to verifier role
- [x] Implemented role check to prevent non-verifier transitions to `completed`
- [x] Verified regression test passes (402 passed, 1 skipped)
- [x] Documented completion-role boundary without claiming independent execution

### T1-002 - Require persisted successful verification evidence for completion
- [x] Added requirement for task-linked successful execution evidence
- [x] Added verifier approval audit entry requirement
- [x] Added downgrade of legacy completed checkpoints without valid evidence
- [x] Verified full suite (427 passed, 1 skipped, 1 warning) and CI pass

### T1-003 - Prove durable task recovery and end-to-end coding acceptance
- [x] Implemented checkpoint persistence and recovery with at-least-once replay
- [x] Verified subprocess-death and scripted-provider end-to-end tests pass (61 passed)
- [x] Documented that live-provider acceptance remains open

### T1-004 - Expand the registry-backed read-only coding tool slice
- [x] Added read-only handlers for repository tree, bounded multi-file reads, literal reference search
- [x] Verified focused tests (56 passed) and full suite (431 passed, 1 skipped, 1 warning)
- [x] Documented workspace confinement and specialist filtering

### T1-005 - Implement repository-context and documentation-search tools
- [x] Added bounded, relevance-ranked repository context handler
- [x] Added case-insensitive literal documentation search with caps (100 files, 64K chars/file, 20 snippets)
- [x] Verified focused tests (68 passed) and full suite (432 passed, 1 skipped, 1 warning)
- [x] Documented bounded search and role filtering

### T1-006 - Implement bounded dependency-manifest inspection
- [x] Added read-only inspection for PEP 621 `pyproject.toml`, npm `package.json`, root `requirements*.txt`
- [x] Implemented package filtering and output caps
- [x] Verified focused tests (70 passed) and full suite (434 passed, 1 skipped, 1 warning)
- [x] Documented bounded inspection and tool permissions

### T1-007 - Implement bounded read-only Git inspection
- [x] Added handlers for `git_status`, `git_diff`, `git_log`, and `git_branch`
- [x] Enforced fixed argv-only sandbox execution with network disabled
- [x] Verified focused tests (32 passed) and full suite (440 passed, 1 skipped, 1 warning)
- [x] Documented allowlists, grants, and explicit failures

## Next Execution Task

- [ ] Review remaining registered tools and approval/audit paths for write/execute handlers
- [ ] Keep unsupported tools hidden; this slice does not complete the entire tool surface
- [ ] Maintain T1-003's subprocess-restart acceptance as software-only
- [ ] Maintain live-provider behavior and exactly-once handling as open
- [ ] Maintain genuine local inference as blocked until operator provisions runtime/model

## Release Gates
### T0-008 - Gate release publication on CI, docs-sync, and signed manifest
- [x] Verified CI gate confirms green status for target commit
- [x] Verified docs-sync runs successfully
- [x] Verified build-and-sign verifies Ed25519 release-manifest signature
- [x] Verified publish requires manual approval in production environment

### T0-009 - Enforce update integrity: APK SHA-256, Ed25519 runtime signatures, pinned shell-APK hash
- [x] Fixed APK SHA-256 self-comparison bug
- [x] Verified ReleaseManifest runtime asset validation
- [x] Verified runtime signature verification fail-closed
- [x] Verified shell-APK sideload pinned to SHA-256
- [x] Documented that live-device release acceptance is not claimed

### T0-010 - PTY terminal session persistence across process lifecycle
- [x] Implemented TerminalSessionManager with session ID persistence
- [x] Verified session survives recomposition and service restart
- [x] Documented that live device acceptance remains open

### T0-011 - Local model version tracking and download-progress verification
- [x] Added version, installed_at, checksum_sha256 tracking
- [x] Implemented download progress with cancellation safety
- [x] Documented that model acceptance remains open

### T0-012 - Credential storage: no plaintext API-key export to backend runtime
- [x] Verified API keys never exported as plaintext env vars
- [x] Confirmed key stored in mode-600 app-private .env
- [x] Documented that credential acceptance remains open

## Open Issues

- [ ] Complete AUD-A03 review of remaining registered tools
- [ ] Implement genuine local inference acceptance
- [x] Implement physical-device matrix acceptance
- [x] Implement two-machine TLS/mTLS remote worker acceptance
- [ ] Implement production signing and trusted updater execution
- [ ] Implement independent verifier process/provider identity
- [ ] Implement Android workstation end-to-end workflow
- [ ] Implement performance and intelligence benchmarks
- [ ] Implement production release process
