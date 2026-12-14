# Coding-Agent Implementation Status

> **HISTORICAL SNAPSHOT — NOT CURRENT AUTHORITY**
> Use [audit/CURRENT_STATUS.md](audit/CURRENT_STATUS.md) and [audit/CURRENT_STATUS.json](audit/CURRENT_STATUS.json) for current evidence and test counts.

## VERIFIED

- Session-keyed conversation persistence
- Typed chat option propagation including paid-provider authorization
- Real pytest verification and compile-only evidence separation
- Restart-safe agent write snapshots
- Binary write rejection
- Backend file/task rollback routes
- MCP external URL/redirect/oversized-response protection
- MCP coding, repository, provider, diff, and verification tool enumeration
- Full pytest suite: 246 passed
- AndroidHarness unittest: 15 passed
- Python sdist/wheel build
- Documentation sync gate
- Compileall across runtime/test sources

## IMPLEMENTED_NOT_VERIFIED

- Remote provider execution probe against a real hosted/local inference endpoint
- MCP task lifecycle against a live Mordecai backend
- Android APK build on this Windows host
- Android device installation and acceptance

## PARTIAL

- Canonical runtime cache lifecycle
- Sandbox namespace backend parity
- Specialist-agent orchestration
- Provider gateway consolidation
- Repository symbol extraction remains partly heuristic

## BLOCKED

- Android SDK/physical device acceptance: no local SDK root or attached physical/emulator profile
- Remote worker pairing, encrypted transport, revocation, checkpoint transfer: worker implementation absent
- Green CI for this change set: requires push and rerun

## NOT_IMPLEMENTED

- Remote worker services and authenticated network protocol
- Physical-device API 29-35 matrix
- Live Linux ARM64/x86-64 worker benchmark matrix
