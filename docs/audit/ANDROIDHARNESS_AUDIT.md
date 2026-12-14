# AndroidHarness Audit

## Working

- MCP stdio initialization and tool enumeration.
- Diagnostics and transport security tests.
- Loopback default backend and paired HTTPS allowlist.
- Redirect blocking and bounded response reads.
- Coding, repository, provider and rollback route exposure.

## Partially Operational

- Remote worker pairing and submission remain explicit blocked tools until real worker infrastructure is available.
- Android environment/project/Gradle/APK/device lifecycle tools are implemented and backed by typed backend operations.
- APK build is locally verifiable with JDK/SDK/toolchain installed; API 35 emulator install and launch are now verified locally.
- Physical real-hardware install/launch/logcat remains blocked until a device is attached and a physical matrix is recorded.

## Samsung and Galaxy Reference

- `mordecai_samsung_firmware_reference` performs exact model/build catalog lookup only.
- Android root, su, Magisk, bootloader and Verified-Boot fields remain separate.
- No MCP tool accepts, stages or executes upstream exploit payloads.

## Required

- Individual schemas for every tool.
- Server-side argument validation and permission scopes.
- Authenticated mutation endpoints.
- Android environment/project/Gradle/APK/device operations.
- Actual plugin-host installation and invocation evidence.
