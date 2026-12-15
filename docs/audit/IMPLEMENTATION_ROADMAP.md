# Mordecai Implementation Roadmap

**Source baseline:** `2772066` (registry-alignment verification is from the uncommitted working tree)
**Status:** NOT RELEASE READY

## Dependency Order

1. T002: complete credential audit and prove secret non-leakage.
2. T003: verify sandbox capabilities on actual host backends.
3. T004: complete and execute Standard Mode acceptance.
4. T005/T006: select and package a real app-managed runtime, then prove recovery.
5. T008-T010: execute real provider/local model inference and capability routing.
6. T011-T013: persist, isolate and independently verify coding tasks.
7. T014-T015: complete repository and interactive terminal workflows.
8. T016: demonstrate two-machine TLS/mTLS workers.
9. T017: validate AndroidHarness with the actual installed plugin manager.
10. T018: configure trusted signing and execute signed updates.
11. T019-T023: complete guided UI, workstation, accessibility and resource profiles.
12. T024-T025: run complete regression and release gate.

## Current Next Action

Complete registry-backed permission, approval and audit enforcement, then add missing coding-loop handlers in bounded increments. Keep unsupported tools hidden from providers until their handler and authorization paths are implemented. The next major acceptance gate is durable task recovery across a real process restart.

## Preservation Rules

- Preserve the existing policy, patch, snapshot, task, remote-worker, provider and AndroidHarness architecture.
- Do not fabricate runtime, inference, physical-device or plugin-manager evidence.
- Do not bypass authorization or execute destructive/root operations.
