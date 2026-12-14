# Mordecai Master Audit

> **HISTORICAL SNAPSHOT — NOT CURRENT AUTHORITY**
> This document records an earlier baseline and may contain older commit SHAs and test counts. Use [CURRENT_STATUS.md](CURRENT_STATUS.md) and [CURRENT_STATUS.json](CURRENT_STATUS.json) for the current evidence and release verdict.

## Baseline

- Branch at audit start: `e21b31a130754847fe24d99bf82e37fcdbf4ed58`
- Dedicated branch: `master-implementation-audit`
- Python: `3.12.10`
- Java: `21.0.13.1`
- Gradle wrapper: `8.9`
- Relevant file scope: `1741` files
- Dirty baseline: `src/mordecai/engineering/patch_engine.py` modified; `.vscode/` untracked

## Implementation Evidence

- Implementation commit: `3c8b60f`
- Pull request: PR 1 targeting `main`
- Final local tests: `266 pytest passed, 16 MCP unittest passed`
- Package build: PASS

## Executed Evidence

- Python compileall: PASS
- Full pytest baseline: `250 passed, 1 warning`
- AndroidHarness unittest: `15 passed`
- Python package build: completed baseline
- Android assembly: BLOCKED locally: stale JDK path/SDK unavailable in Windows environment
- Baseline CI for `e21b31a`: Windows test failure identified; Ubuntu/Android Debug smoke results require per-job review

## Confirmed Critical and High Findings

- F-001: sandbox isolation detection and execution can disagree; required namespace isolation silently falls back.
- F-002: remote pairing and worker transport are placeholders; mutation transport has no authenticated worker identity.
- F-003: snapshot records are mutable and rollback does not validate every applied state hash.
- F-004: MCP tools share a generic schema and do not enforce individual server-side schemas.
- F-005: Windows verification test fails in GitHub Actions due to missing or unverified subprocess environment details.
- F-006: specialist agents are role metadata rather than independently bound execution identities.
- F-007: task deadlines reset at each run invocation and are not one durable absolute deadline.
- F-008: checkpoint corruption records are memory-only and not persistent across restarts.

## Environmental Limitations

- No Android SDK was present at the baseline Windows SDK path.
- No attached physical Android device or emulator evidence was available.
- No paired Linux/Android remote worker was available.
- CI status is evidence only for jobs actually completed; no release verdict is inferred from a running workflow.
