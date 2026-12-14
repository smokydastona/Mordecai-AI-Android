# Root Operation Architecture

## Execution Layers

1. Discovery: evidence-backed fingerprint and module assessment.
2. Registry: exact procedure and compatibility records.
3. Preflight: exact fingerprint, artifacts, partitions and procedure checks.
4. Authorization: device-bound, procedure-bound, artifact-bound and expiring consent.
5. Execution: serial-bound, argument-array Platform Tools adapter.
6. Verification: independent post-operation state checks.
7. Recovery: recovery plan and failure classification.
8. Journal: durable operation and transition evidence.

## Implemented

- `RootOperationContract`: typed operation identity and evidence fields.
- `DeviceOperationRegistry`: exact procedure/version registration.
- `DeviceOperationPreflight`: identity, procedure and artifact blockers.
- `DeviceAuthorizationService`: device/procedure/artifact/partition-bound consent checks.
- `DeviceOperationJournal`: atomic durable operation and transition journal.
- `FirmwareArtifactVerifier`: staged file, size and SHA-256 verification and archive traversal checks.
- `FirmwareAcquisitionService`: HTTPS-only acquisition, redirect validation and independent expected-hash verification.
- `AdbDeviceService` and `FastbootDeviceService`: serial and connection discovery.
- `RealPlatformToolsAdapter`: validated executable discovery and argument-array read/mutation methods. Mutation is disabled by default.
- `BootloaderUnlockService`, `PartitionOperationService` and `DeviceStateVerifier`: fail-closed operation boundaries.
- Root procedure and Platform Tools status in Compose Devices.
- MCP diagnostics for assessment, Platform Tools, procedures and artifact verification.

## Hard Boundaries

No exploit payload is acquired, staged, reconstructed or executed. No unregistered partition or arbitrary command is accepted. No procedure is enabled solely by repository source or an AI recommendation.

Mutating operations require exact physical procedure validation, verified artifacts, individual local authorization and independent post-operation verification.

The default Google procedure record is intentionally disabled. It is not advertised as supported.

## Verification Classes

- `VERIFIED_SUCCESS`: independent state evidence confirms the expected result.
- `PARTIAL_SUCCESS`: only some expected properties are confirmed.
- `FAILED`: an operation or postcheck failed.
- `UNKNOWN`: the result cannot be independently verified.
- `RECOVERY_REQUIRED`: the device needs a documented recovery action.
