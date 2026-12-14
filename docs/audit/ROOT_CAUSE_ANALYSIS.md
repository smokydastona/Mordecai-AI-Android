# Root Cause Analysis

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
