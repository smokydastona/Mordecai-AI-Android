# Root Cause Analysis

## 2026-12-14 Nuclear Audit

| Finding | Immediate Cause | Underlying Cause | Architectural Cause | Process Cause | Prevention |
|---|---|---|---|---|---|
| NUCLEAR-001 | `start.sh` requires proot and a virtualenv | No app-managed Android CPython runtime | The app supervises external Termux/Linux instead of bundling the product runtime | Standalone, no-Termux installation is not tested | Runtime compatibility matrix and Termux-free emulator acceptance |
| NUCLEAR-002 | Settings and `.env` hold plaintext secrets and shell heredocs interpolate raw values | No credential-at-rest and structured-config boundary | Configuration spans UI, shell, Python and providers without secret ownership | No injection/secret-leak/rollback tests across the full path | Keystore storage, typed config API, redaction and rollback tests |
| NUCLEAR-003 | CI publishes an unsigned rolling debug APK | Release pipeline has no manifest/signature/PackageInstaller module | APK, runtime, model and plugin have no compatibility manifest | Build/release evidence does not include secure update execution | Signed release workflow and end-to-end upgrade tests |
| NUCLEAR-004 | Shell provisioning has no Android state machine or atomic switches | External setup scripts own provisioning and mutable directories | Runtime, data and executable files have no versioned Android storage contract | Interrupted install/recovery is not tested | State machine, staged downloads, migration checkpoints and rollback |
| NUCLEAR-005 | Native XML/Activities are the primary UI | UI architecture is shell-supervisor-oriented | Coding/runtime/provider state lacks Compose repositories/ViewModels | UI tests focus on screenshots and selectors, not state/navigation | Compose navigation/state UI tests and dead-route checks |
| NUCLEAR-006 | Provider/model surfaces lack actual end-to-end inference gates | Unit/mock tests do not prove real local/cloud execution | READY is not connected to verified provider health and model capabilities | No real model/provider credentials or infrastructure evidence | Real inference smoke and capability checks |
| NUCLEAR-007 | Specialists use role metadata and a shared loop | No independent executor/verifier identity | Verification is not an external trust boundary | Identity separation not executed end to end | Process/provider provenance and write-denied verifier tests |
| NUCLEAR-008 | Worker protocol remains loopback/mocked in current evidence | Real second-host TLS/mTLS infrastructure is absent | Authorization exists without cross-host acceptance | No two-machine test record | Real network pairing/cancel/revoke/recovery evidence |
| NUCLEAR-009 | Only emulator evidence exists | Physical devices/APIs/ABIs are not part of CI | Compatibility claims have no hardware acceptance model | No performance/resource/older-device matrix | Instrumented physical-device evidence |

## Earlier Findings

| Finding | Immediate Cause | Underlying Cause | Architectural Cause | Process Cause | Prevention |
|---|---|---|---|---|---|
| F-001 | Missing namespace backend falls back to argv confinement | Isolation detection and execution use separate conditions | Security guarantees are not part of a typed execution result | No required-isolation platform matrix | Contract tests and fail-closed backend discovery |
| F-002 | Remote mutation calls have no worker identity | Pairing and MCP transport were never integrated | Backend authorization and transport identity are disconnected | No remote integration acceptance test | Authenticated transport tests and revocation tests |
| F-003 | Original state is mutable and rollback omits hash checks | Snapshot capture and write state share mutable in-memory data | Snapshot lifecycle lacks an immutable store | Repeated-write restart test absent | SnapshotStore contract and external-modification tests |
| F-004 | Shared generic MCP schema is used | Tool registration is separate from argument validation | MCP contract is not authoritative | Tests enumerate names, not every invocation | Per-tool schemas and dispatch validation |
| F-005 | Windows verification test false | Subprocess environment and Windows behavior not fully verified | Sandbox evidence is boolean rather than structured | No Windows subprocess diagnostic evidence | Environment-capable test and structured evidence |
| F-006 | Roles invoke a shared loop | Specialist roles lack independent identities/tools/context | Verification roles are metadata | Independence tests absent | Role executor binding and evidence provenance |
| F-007 | Monotonic deadline starts per run call | No durable absolute deadline field | Task lifecycle omits deadline persistence | Pause/resume tests incomplete | Persisted deadline with restart validation |
| F-008 | Quarantine state is memory-only | Corruption list is not a checkpoint | Recovery state has no independent store | Restart corruption test absent | Quarantine records and last-known-good checkpoint |

This nuclear root-cause section supersedes the historical table for transformation planning; it does not erase earlier findings.
