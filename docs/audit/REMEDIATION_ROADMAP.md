# Mordecai Remediation Roadmap

## Master Implementation Status

- T0-01/T0-03/T0-04 implementation started and partially verified.
- T0-02 worker auth primitives implemented; real worker transport remains blocked.
- T0-05 exact Windows test and environment fix implemented; GitHub rerun required.
- T1-01 role tool permissions implemented; independent execution identities remain.
- T1-02 Android discovery/module implemented; build/device acceptance remains blocked.
- T1-03 remote worker listener remains blocked.
- T1-04/05 task deadlines/corruption health implemented with tests.

## Phase 0 — Security and Verification Blockers

1. M0-01 Chat contract and session isolation
2. M0-02 Canonical task repository and corruption health
3. M0-03 Canonical runtime composition and cache lifecycle
4. M0-04 Executed verification and commit gates
5. M0-05 Sandbox backend interface and fail-closed isolation status
6. M0-06 MCP transport security and strict schemas
7. M0-07 Green CI and Android build environment

## Phase 1 — Stabilization

1. M1-01 Event observability
2. M1-02 Provider consolidation
3. M1-03 Conversational task router
4. M1-04 Durable rollback
5. M1-05 AndroidHarness coding integration
6. M1-06 Remote Linux worker foundation

## Phase 2 — Architecture Repair

1. M2-01 Unified tool registry and permission contract
2. M2-02 Repository intelligence upgrades
3. M2-03 Resource-aware routing

## Phase 3 — Quality

1. M3-01 Failure and integration test expansion
2. M3-02 Documentation reconciliation
3. M3-03 Performance benchmarks

## Phase 4 — Release

1. M4-01 Automated release gates
2. M4-02 Physical device acceptance

## Required Execution Sequence

- Session isolation before coding activation
- Durable task repository before autonomous execution
- Executed verification before task promotion
- Strict MCP transport before exposing coding tools
- Canonical runtime lifecycle before provider consolidation
- AndroidHarness remote features only after backend pairing authentication exists
