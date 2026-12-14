# AndroidHarness Audit

## Working

- MCP stdio initialization and tool enumeration.
- Diagnostics and transport security tests.
- Loopback default backend and paired HTTPS allowlist.
- Redirect blocking and bounded response reads.
- Coding, repository, provider and rollback route exposure.

## Not Operational

- Remote worker pairing and submission remain explicit blocked tools.
- Android project/build/device tool categories are not implemented as typed backend operations.
- APK build can be verified only if JDK/SDK/toolchain and build environment are present.
- Physical install/launch/logcat require a connected device or emulator.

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
